"""SentinelOS WorkflowEngine – DAG‑based task executor.

A workflow is a directed acyclic graph (DAG) of :class:`WorkflowStep` objects.
Steps execute sequentially or in parallel branches, with retry support and
conditional execution.

Usage::

    from core.workflow.engine import WorkflowEngine, WorkflowStep

    def scan_host(ctx):
        return {"hosts": ["192.168.1.1"]}

    engine = WorkflowEngine()
    engine.add_step(WorkflowStep("discovery", scan_host))
    result = engine.run(target="192.168.1.0/24")
"""

from __future__ import annotations

import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

from core.errors import WorkflowError, WorkflowStepError
from core.logging.logger import get_logger

log = get_logger(__name__)


# ── Step ──────────────────────────────────────────────────────────────────────

@dataclass
class WorkflowStep:
    """A single unit of work in a workflow.

    Attributes:
        name: Unique step identifier.
        func: Callable that performs the work. Receives a context dict and
            returns a result dict.
        depends_on: Names of steps that must complete before this one.
        retries: Number of additional attempts on failure.
        retry_delay: Seconds to wait between retries.
        condition: Optional callable that receives the accumulated context and
            returns ``True`` if this step should execute.
        parallel: Run this step concurrently with its peers (same dependency
            level) when possible.
    """

    name: str
    func: Callable[[Dict[str, Any]], Any]
    depends_on: List[str] = field(default_factory=list)
    retries: int = 0
    retry_delay: float = 1.0
    condition: Optional[Callable[[Dict[str, Any]], bool]] = None
    parallel: bool = False


# ── Engine ────────────────────────────────────────────────────────────────────

class WorkflowEngine:
    """Execute a DAG of :class:`WorkflowStep` objects.

    Steps are grouped by dependency depth and executed level‑by‑level.
    Within a level, steps marked ``parallel=True`` are run concurrently.
    """

    def __init__(self, max_workers: int = 4) -> None:
        """Create a new WorkflowEngine.

        Args:
            max_workers: Maximum number of threads for parallel steps.
        """
        self._steps: Dict[str, WorkflowStep] = {}
        self._max_workers = max_workers

    def add_step(self, step: WorkflowStep) -> None:
        """Register a step with the engine.

        Args:
            step: The :class:`WorkflowStep` to add.

        Raises:
            WorkflowError: If a step with the same name already exists.
        """
        if step.name in self._steps:
            raise WorkflowError(f"Duplicate step name: '{step.name}'")
        self._steps[step.name] = step
        log.debug("Workflow step added: %s", step.name)

    def clear(self) -> None:
        """Remove all registered steps."""
        self._steps.clear()

    def _topological_levels(self) -> List[List[WorkflowStep]]:
        """Compute execution levels via Kahn's algorithm.

        Returns:
            A list of lists; each inner list is a group of steps that can be
            started once all steps in earlier groups have completed.

        Raises:
            WorkflowError: If a cycle is detected.
        """
        in_degree: Dict[str, int] = {name: 0 for name in self._steps}
        adj: Dict[str, List[str]] = {name: [] for name in self._steps}

        for step in self._steps.values():
            for dep in step.depends_on:
                if dep not in self._steps:
                    raise WorkflowError(
                        f"Step '{step.name}' depends on unknown step '{dep}'."
                    )
                adj[dep].append(step.name)
                in_degree[step.name] += 1

        queue: List[str] = [n for n, d in in_degree.items() if d == 0]
        levels: List[List[WorkflowStep]] = []

        while queue:
            level = [self._steps[n] for n in queue]
            levels.append(level)
            next_queue: List[str] = []
            for name in queue:
                for neighbour in adj[name]:
                    in_degree[neighbour] -= 1
                    if in_degree[neighbour] == 0:
                        next_queue.append(neighbour)
            queue = next_queue

        if sum(len(lvl) for lvl in levels) != len(self._steps):
            raise WorkflowError("Cycle detected in workflow DAG.")

        return levels

    def _execute_step(
        self,
        step: WorkflowStep,
        context: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Run a single step with retry logic.

        Args:
            step: The step to execute.
            context: Shared context dictionary.

        Returns:
            The result returned by the step function.

        Raises:
            WorkflowStepError: If all attempts fail.
        """
        if step.condition and not step.condition(context):
            log.info("Skipping step '%s' (condition not met).", step.name)
            return {}

        last_exc: Optional[Exception] = None
        for attempt in range(step.retries + 1):
            try:
                result = step.func(context)
                log.info("Step '%s' completed (attempt %d).", step.name, attempt + 1)
                return result or {}
            except Exception as exc:
                last_exc = exc
                log.warning(
                    "Step '%s' failed (attempt %d/%d): %s",
                    step.name, attempt + 1, step.retries + 1, exc,
                )
                if attempt < step.retries:
                    time.sleep(step.retry_delay)

        raise WorkflowStepError(
            f"Step '{step.name}' failed after {step.retries + 1} attempt(s).",
            traceback.format_exc(),
        )

    def run(self, context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Execute the workflow.

        Args:
            context: Initial context dict passed to every step function.
                Step results are merged back into this dict under the step name.

        Returns:
            The final accumulated context dict.

        Raises:
            WorkflowError: On DAG cycle or step failure.
        """
        ctx: Dict[str, Any] = dict(context or {})
        levels = self._topological_levels()

        for level_idx, level in enumerate(levels):
            parallel_steps = [s for s in level if s.parallel]
            serial_steps = [s for s in level if not s.parallel]

            # Run serial steps first
            for step in serial_steps:
                result = self._execute_step(step, ctx)
                ctx[step.name] = result

            # Run parallel steps concurrently
            if parallel_steps:
                with ThreadPoolExecutor(max_workers=self._max_workers) as pool:
                    futures = {
                        pool.submit(self._execute_step, step, dict(ctx)): step
                        for step in parallel_steps
                    }
                    for future in as_completed(futures):
                        step = futures[future]
                        try:
                            ctx[step.name] = future.result()
                        except WorkflowStepError:
                            raise
                        except Exception as exc:
                            raise WorkflowStepError(
                                f"Parallel step '{step.name}' raised an unexpected error.",
                                str(exc),
                            ) from exc

            log.debug("Workflow level %d complete.", level_idx)

        log.info("Workflow completed. Steps run: %d", len(self._steps))
        return ctx

    def to_dict(self) -> Dict[str, Any]:
        """Serialise the workflow definition to a plain dictionary.

        Returns:
            Dictionary with step names and their dependencies.
        """
        return {
            "steps": [
                {
                    "name": s.name,
                    "depends_on": s.depends_on,
                    "retries": s.retries,
                    "parallel": s.parallel,
                }
                for s in self._steps.values()
            ]
        }
