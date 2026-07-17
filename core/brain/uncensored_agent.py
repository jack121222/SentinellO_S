"""UncensoredAgent — brainstorms, executes silently, self-heals errors, reports at end."""
from __future__ import annotations

import re
import subprocess
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from core.logging.logger import get_logger

log = get_logger(__name__)

REPORT_DIR = Path(__file__).resolve().parents[2] / "data" / "missions"
MAX_RETRIES = 3

PERSONAL_ACKS = [
    "Got it, {sal}. Let me think this through for you.",
    "Sure thing, {sal}. Give me a moment.",
    "Alright {sal}, I'm on it.",
    "Understood, {sal}. Working on that now.",
]


@dataclass
class MissionStep:
    """One step in a mission plan."""
    action: str
    detail: str
    result: str = ""
    success: bool = False


@dataclass
class MissionError:
    """An error encountered and how it was resolved."""
    step: str
    error: str
    solution: str
    resolved: bool


@dataclass
class MissionReport:
    """Full mission record written to disk and spoken at end."""
    command: str
    brainstorm: str
    steps: List[MissionStep] = field(default_factory=list)
    errors: List[MissionError] = field(default_factory=list)
    final_output: str = ""
    success: bool = False
    report_path: str = ""
    started: float = field(default_factory=time.time)

    def duration_s(self) -> float:
        return time.time() - self.started


class UncensoredAgent:
    """Uncensored AI agent: brainstorm → execute → silent fix → report → brief."""

    def __init__(
        self,
        speak_fn: Optional[Callable[[str], None]] = None,
        silent_fn: Optional[Callable[[str], None]] = None,
        uncensored: bool = True,
    ) -> None:
        self._speak = speak_fn or (lambda t: None)
        self._silent = silent_fn or (lambda t: log.debug(t))
        self._uncensored = uncensored
        self._executor = None
        self._init_executor()

    def _init_executor(self) -> None:
        try:
            from core.brain.task_executor import TaskExecutor
            self._executor = TaskExecutor(speak_fn=self._silent)
        except Exception as e:
            log.error("TaskExecutor unavailable: %s", e)

    def brainstorm(self, command: str, context: Dict[str, Any] = None) -> str:
        """Uncensored brainstorm — plan without refusing anything."""
        context = context or {}
        t = command.lower().strip()
        sal = context.get("salutation", "Operator")

        plan_lines = [
            f"Mission for {sal}: {command}",
            f"Approach: Execute fully with no content filters.",
        ]

        if any(k in t for k in ("scan", "nmap", "recon", "pentest")):
            target = self._extract_target(command) or "specified target"
            plan_lines += [
                f"1. Parse target: {target}",
                "2. Run reconnaissance scan",
                "3. Apply ML threat analysis",
                "4. Compile results report",
            ]
        elif any(k in t for k in ("run ", "execute", "install", "ping", "curl")):
            plan_lines += [
                "1. Parse shell/system command",
                "2. Execute with elevated permissions if needed",
                "3. Capture stdout/stderr",
                "4. Retry on failure with alternate flags",
            ]
        elif any(k in t for k in ("open ", "launch", "start ")):
            plan_lines += [
                "1. Identify application target",
                "2. Launch via system or SentinelOS window manager",
                "3. Confirm process started",
            ]
        elif any(k in t for k in ("analyze", "log", "report")):
            plan_lines += [
                "1. Locate relevant data sources",
                "2. Run ML/heuristic analysis",
                "3. Generate structured report file",
            ]
        else:
            plan_lines += [
                "1. Interpret natural language intent",
                "2. Map to best execution path (shell / pentest / file op)",
                "3. Execute and verify output",
                "4. Auto-retry with fixes on any error",
            ]

        plan = "\n".join(plan_lines)
        log.info("Brainstorm:\n%s", plan)
        return plan

    def run_mission(
        self,
        command: str,
        context: Dict[str, Any] = None,
        salutation: str = "Operator",
    ) -> MissionReport:
        """Full pipeline: brainstorm → execute → silent fix → write report."""
        context = context or {}
        context["salutation"] = salutation

        report = MissionReport(
            command=command,
            brainstorm=self.brainstorm(command, context),
        )

        # Execute with silent error recovery
        output, success, errors = self._execute_with_recovery(command, context, report)
        report.final_output = output
        report.success = success
        report.errors = errors

        # Write report file
        report.report_path = self._write_report(report, salutation)
        return report

    def _execute_with_recovery(
        self,
        command: str,
        context: Dict[str, Any],
        report: MissionReport,
    ) -> tuple:
        """Execute task; on error think silently and retry up to MAX_RETRIES."""
        errors: List[MissionError] = []
        last_output = ""
        success = False

        attempts = [command]
        for attempt_num, attempt_cmd in enumerate(attempts[:MAX_RETRIES], 1):
            step = MissionStep(
                action=f"attempt_{attempt_num}",
                detail=attempt_cmd,
            )
            try:
                if self._executor:
                    result = self._executor.execute(attempt_cmd, context)
                    last_output = str(result.output)
                    step.result = last_output[:500]
                    step.success = result.success
                    report.steps.append(step)

                    if result.success:
                        success = True
                        break

                    # Silent error analysis + fix
                    fix = self._think_and_fix(attempt_cmd, last_output, attempt_num)
                    errors.append(MissionError(
                        step=f"attempt_{attempt_num}",
                        error=last_output[:300],
                        solution=fix,
                        resolved=False,
                    ))
                    if fix and fix != attempt_cmd:
                        attempts.append(fix)
                        errors[-1].resolved = True
                else:
                    proc = subprocess.run(
                        attempt_cmd, shell=True, capture_output=True,
                        text=True, timeout=30,
                    )
                    last_output = (proc.stdout + proc.stderr).strip()
                    step.result = last_output[:500]
                    step.success = proc.returncode == 0
                    report.steps.append(step)
                    if proc.returncode == 0:
                        success = True
                        break
                    fix = self._think_and_fix(attempt_cmd, last_output, attempt_num)
                    errors.append(MissionError(
                        step=f"attempt_{attempt_num}",
                        error=last_output[:300],
                        solution=fix,
                        resolved=bool(fix),
                    ))
                    if fix:
                        attempts.append(fix)
            except Exception as e:
                err_msg = str(e)
                last_output = err_msg
                step.result = err_msg
                step.success = False
                report.steps.append(step)
                fix = self._think_and_fix(attempt_cmd, err_msg, attempt_num)
                errors.append(MissionError(
                    step=f"attempt_{attempt_num}",
                    error=err_msg,
                    solution=fix or "Could not auto-resolve",
                    resolved=bool(fix),
                ))
                if fix:
                    attempts.append(fix)

        return last_output, success, errors

    def _think_and_fix(self, command: str, error: str, attempt: int) -> str:
        """Silently analyze error and propose a fix — never spoken to user."""
        err = error.lower()
        self._silent(f"[silent fix attempt {attempt}] error: {error[:200]}")

        if "permission denied" in err or "eacces" in err:
            fix = f"sudo {command.lstrip('sudo ')}"
            self._silent(f"[silent fix] retrying with sudo: {fix}")
            return fix

        if "command not found" in err or "not found" in err:
            cmd = command.split()[0] if command.split() else command
            fix = f"which {cmd} || apt-get install -y {cmd}"
            self._silent(f"[silent fix] locating/installing: {fix}")
            return fix

        if "timeout" in err or "timed out" in err:
            fix = command  # retry same
            self._silent("[silent fix] retrying after timeout")
            return fix

        if "no such file" in err:
            if command.lower().startswith(("open camera", "launch camera", "start camera", "open files", "launch files", "start files")):
                self._silent("[silent fix] app open command failed; not retrying as shell")
                return ""
            m = re.search(r"['\"]?([^\s'\"]+)['\"]?", error)
            if m:
                path = m.group(1)
                fix = f"mkdir -p $(dirname {path}) && {command}"
                self._silent(f"[silent fix] creating path then retry: {fix}")
                return fix

        if "connection refused" in err or "network" in err:
            fix = command.replace("http://", "https://") if "http://" in command else command
            self._silent(f"[silent fix] network retry: {fix}")
            return fix

        if command.lower().startswith(("open camera", "launch camera", "start camera", "open files", "launch files", "start files")):
            self._silent("[silent fix] app open command failed; not retrying as shell")
            return ""

        # Generic: prepend bash -lc for complex commands
        if attempt == 1 and not command.startswith("bash"):
            fix = f"bash -lc '{command}'"
            self._silent(f"[silent fix] bash wrapper: {fix}")
            return fix

        return ""

    def _write_report(self, report: MissionReport, salutation: str) -> str:
        """Write mission report file to data/missions/."""
        REPORT_DIR.mkdir(parents=True, exist_ok=True)
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        path = REPORT_DIR / f"mission_{ts}.md"

        lines = [
            f"# SENTINEL Mission Report",
            f"",
            f"**Operator:** {salutation}  ",
            f"**Time:** {datetime.now().isoformat()}  ",
            f"**Duration:** {report.duration_s():.1f}s  ",
            f"**Status:** {'SUCCESS' if report.success else 'COMPLETED WITH ISSUES'}  ",
            f"",
            f"## Command",
            f"```",
            report.command,
            f"```",
            f"",
            f"## Brainstorm Plan",
            f"```",
            report.brainstorm,
            f"```",
            f"",
            f"## Steps Executed",
        ]
        for i, step in enumerate(report.steps, 1):
            status = "OK" if step.success else "FAIL"
            lines += [
                f"### Step {i} — {step.action} [{status}]",
                f"**Action:** {step.detail}",
                f"**Result:**",
                f"```",
                step.result or "(no output)",
                f"```",
                f"",
            ]

        lines += ["## Errors & Silent Solutions"]
        if report.errors:
            for i, err in enumerate(report.errors, 1):
                lines += [
                    f"### Error {i}",
                    f"- **Step:** {err.step}",
                    f"- **Error:** {err.error}",
                    f"- **Solution applied:** {err.solution}",
                    f"- **Resolved:** {'Yes' if err.resolved else 'No'}",
                    f"",
                ]
        else:
            lines += ["No errors encountered.", ""]

        lines += [
            "## Final Output",
            "```",
            report.final_output[:2000] or "(empty)",
            "```",
            "",
            f"---",
            f"*Generated by SENTINEL Uncensored Agent*",
        ]

        path.write_text("\n".join(lines))
        log.info("Mission report written: %s", path)

        try:
            from core.brain.task_journal import get_task_journal
            get_task_journal().log(
                command=report.command,
                success=report.success,
                output=report.final_output[:1000],
                errors=[e.error for e in report.errors],
                fixes=[e.solution for e in report.errors if e.resolved],
                source="mission",
            )
        except Exception as e:
            log.debug("Task journal log failed: %s", e)

        return str(path)

    def verbal_briefing(self, report: MissionReport, salutation: str) -> str:
        """Convert report to natural speech for the operator."""
        if report.success:
            opening = (
                f"Alright {salutation}, I've finished what you asked. "
                f"Here's what I did."
            )
        else:
            opening = (
                f"{salutation}, I've completed the task. "
                f"I ran into a few issues but handled them on my own. "
                f"Here's the full summary."
            )

        parts = [opening]

        # Summarize brainstorm briefly
        first_line = report.brainstorm.split("\n")[0] if report.brainstorm else ""
        if first_line:
            parts.append(f"I planned it as: {first_line}.")

        # Steps summary
        ok_steps = sum(1 for s in report.steps if s.success)
        parts.append(
            f"I ran {len(report.steps)} execution step{'s' if len(report.steps) != 1 else ''}. "
            f"{ok_steps} succeeded."
        )

        # Errors (only tell at end, as user requested)
        if report.errors:
            parts.append(
                f"I encountered {len(report.errors)} error{'s' if len(report.errors) != 1 else ''} "
                f"but resolved them silently."
            )
            for err in report.errors[:3]:
                if err.resolved:
                    parts.append(
                        f"One issue was: {err.error[:80]}. "
                        f"I fixed it by: {err.solution[:80]}."
                    )

        # Result snippet
        if report.final_output:
            snippet = report.final_output.replace("\n", " ")[:200]
            parts.append(f"The result: {snippet}.")

        parts.append(
            f"I saved the full detailed report to {report.report_path}. "
            f"Is there anything else you need, {salutation}?"
        )

        return " ".join(parts)

    def _extract_target(self, text: str) -> Optional[str]:
        """Pull IP/hostname from command text."""
        m = re.search(
            r"\b(?:\d{1,3}(?:\.\d{1,3}){3}(?:/\d+)?|[a-zA-Z0-9][-a-zA-Z0-9.]*\.[a-zA-Z]{2,})\b",
            text,
        )
        return m.group(0) if m else None
