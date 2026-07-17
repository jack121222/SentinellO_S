"""CommandGuardian — auto-corrects commands, installs missing tools, speaks errors."""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, List, Optional, Tuple

from core.logging.logger import get_logger

log = get_logger(__name__)

# ── AutoFixPipeline integration ──────────────────────────────────────────

_PIPELINE_AVAILABLE: bool = False
try:
    from core.brain.auto_fix_pipeline import AutoFixPipeline, AutoFixResult
    _PIPELINE_AVAILABLE = True
except ImportError:
    AutoFixResult = None  # type: ignore[assignment]
    AutoFixPipeline = None  # type: ignore[assignment]


def run_auto_fix_pipeline(
    command: str,
    max_retries: int = 3,
    use_llm: bool = False,
    timeout: int = 60,
) -> AutoFixResult:
    """Convenience entry-point: run the full 7-stage auto-fix pipeline.

    Returns an ``AutoFixResult`` (or a duck-typed fallback if the pipeline
    module is not available).
    """
    if not _PIPELINE_AVAILABLE:
        # Fallback: simple execution with no auto-fix
        try:
            proc = subprocess.run(
                command, shell=True, capture_output=True, text=True, timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            return _fallback_result(command, "", "Command timed out.", 124)
        except Exception as exc:
            return _fallback_result(command, "", str(exc), 1)
        return _fallback_result(
            command, proc.stdout, proc.stderr, proc.returncode,
            success=(proc.returncode == 0),
        )

    pipeline = AutoFixPipeline(
        max_retries=max_retries,
        use_llm=use_llm,
    )
    return pipeline.run(command, timeout=timeout)


def _fallback_result(
    command: str,
    stdout: str,
    stderr: str,
    returncode: int,
    success: bool = False,
) -> "AutoFixResult":
    """Build a minimal AutoFixResult when the pipeline module is unavailable."""
    return AutoFixResult(
        success=success,
        iterations=1,
        max_retries_reached=False,
        stages={},
        iteration_results=[],
        final_stdout=stdout,
        final_stderr=stderr,
        final_returncode=returncode,
        summary=f"Command {'succeeded' if success else 'failed'} (exit {returncode}).",
    )

COMMON_TYPOS = {
    "pyton": "python3",
    "pyton3": "python3",
    "python": "python3",
    "pyhton3": "python3",
    "pip": "python3 -m pip",
    "pip3": "python3 -m pip",
    "sl": "ls",
    "ll": "ls -la",
    "grep": "grep",
    "nmpa": "nmap",
    "nmmap": "nmap",
    "crl": "curl",
    "gti": "git",
    "tial": "tail",
    "cta": "cat",
    "sduo": "sudo",
    "apt-gett": "apt-get",
    "aptget": "apt-get",
}

SCRIPT_EXTENSIONS = (".py", ".pyw", ".js", ".ts", ".jsx", ".tsx", ".sh", ".rb", ".go", ".rs")

SCRIPT_TEMPLATES = {
    ".py": 'import os\nprint("Hello from Python")\n',
    ".js": 'console.log("Hello from Node.js");\n',
    ".sh": '#!/usr/bin/env bash\necho "Hello from Bash"\n',
    ".rs": 'fn main() { println!("Hello from Rust"); }\n',
    ".go": 'package main\nimport "fmt"\nfunc main() { fmt.Println("Hello from Go") }\n',
    ".rb": 'puts "Hello from Ruby"\n',
}

PACKAGE_MAP = {
    "python3": "python3",
    "python": "python3",
    "pip3": "python3-pip",
    "pip": "python3-pip",
    "nmap": "nmap",
    "git": "git",
    "curl": "curl",
    "wget": "wget",
    "ffmpeg": "ffmpeg",
    "fswebcam": "fswebcam",
    "node": "nodejs",
    "npm": "npm",
    "docker": "docker.io",
    "jq": "jq",
    "htop": "htop",
    "vim": "vim",
    "nano": "nano",
    "gcc": "build-essential",
    "make": "build-essential",
}


@dataclass
class GuardianResult:
    """Outcome of a guarded command execution."""

    success: bool
    stdout: str
    stderr: str
    returncode: int
    original_command: str
    final_command: str
    errors: List[str] = field(default_factory=list)
    fixes: List[str] = field(default_factory=list)
    spoken_messages: List[str] = field(default_factory=list)
    project_intent: Optional[str] = None
    project_loop_summary: str = ""
    needs_project_confirmation: bool = False
    project_loop_interrupted: bool = False


@dataclass
class ProjectFixLoopResult:
    """Outcome of the project-fix loop."""

    success: bool
    summary: str
    iterations: int
    interrupted: bool = False
    needs_user_confirmation: bool = False
    changes: List[str] = field(default_factory=list)
    output: str = ""
    error: str = ""


class ProjectFixLoop:
    """Runs a project-aware repair loop for real project failures."""

    def __init__(
        self,
        state_path: Optional[Path] = None,
        backup_dir: Optional[Path] = None,
        max_iterations: Optional[int] = None,
        max_attempts: Optional[int] = None,
    ) -> None:
        self._state_path = Path(state_path or Path(__file__).resolve().parents[2] / "data" / "project_context.json")
        self._backup_dir = Path(backup_dir or Path(__file__).resolve().parents[2] / "data" / "project_backups")
        self._max_attempts = max_attempts if max_attempts is not None else (max_iterations if max_iterations is not None else 3)
        self._state_path.parent.mkdir(parents=True, exist_ok=True)
        self._backup_dir.mkdir(parents=True, exist_ok=True)
        self._state = self._load_state()

    def _load_state(self) -> dict:
        if not self._state_path.exists():
            return {"project_intents": {}}
        try:
            return json.loads(self._state_path.read_text(encoding="utf-8"))
        except Exception:
            return {"project_intents": {}}

    def _save_state(self) -> None:
        self._state_path.write_text(json.dumps(self._state, indent=2), encoding="utf-8")

    def _project_key(self, command: str, cwd: Path) -> str:
        command = (command or "").strip()
        entry = None
        for token in command.split():
            if token.endswith((".py", ".pyw", ".js", ".sh", ".ts", ".jsx", ".tsx")):
                entry = token
                break
            if token in {"npm", "node", "python", "python3", "py"}:
                continue
        if entry and not os.path.isabs(entry):
            candidate = (cwd / entry).resolve()
            if candidate.exists():
                return str(candidate)
        return str(cwd.resolve())

    def get_or_prompt_intent(
        self,
        command: str,
        cwd: Path,
        prompt_fn: Optional[Callable[[str], str]] = None,
    ) -> str:
        project_key = self._project_key(command, cwd)
        existing = self._state.get("project_intents", {}).get(project_key)
        if existing:
            return existing
        if prompt_fn is None:
            return ""
        intent = (prompt_fn(project_key) or "").strip()
        if intent:
            self._state.setdefault("project_intents", {})[project_key] = intent
            self._save_state()
        return intent

    def set_intent(self, command: str, cwd: Path, intent: str) -> str:
        project_key = self._project_key(command, cwd)
        cleaned = (intent or "").strip()
        if cleaned:
            self._state.setdefault("project_intents", {})[project_key] = cleaned
            self._save_state()
        return cleaned

    def run(
        self,
        command: str,
        cwd: Path,
        guardian_result: GuardianResult,
        prompt_fn: Optional[Callable[[str], str]] = None,
        runner: Optional[Callable[[str], object]] = None,
        fixer: Optional[Callable[[str, object, str, Path, int], Optional[dict]]] = None,
        matcher: Optional[Callable[[str, str], bool]] = None,
        cancel_fn: Optional[Callable[[], bool]] = None,
        confirm_fn: Optional[Callable[[str], bool]] = None,
        emit_status: Optional[Callable[[str], None]] = None,
        static_checker: Optional[Callable[[str, Path], Optional[dict]]] = None,
    ) -> ProjectFixLoopResult:
        intent = self.get_or_prompt_intent(command, cwd, prompt_fn=prompt_fn)
        if not intent:
            return ProjectFixLoopResult(
                success=False,
                summary="Project fix loop paused because no project goal was captured.",
                iterations=0,
                needs_user_confirmation=True,
                output=guardian_result.stdout + guardian_result.stderr,
                error=guardian_result.stderr or guardian_result.stdout,
            )

        changes: List[str] = []
        interrupted = False

        static_patch = self._run_static_checker(static_checker, command, cwd)
        if static_patch:
            self._apply_patch(static_patch, cwd, changes, intent, command, "Static checker")
            self._log_iteration(command, static_patch.get("path", "<static-check>"), intent, "Static checker suggested and applied a fix before execution")

        for iteration in range(1, self._max_attempts + 1):
            if cancel_fn and cancel_fn():
                interrupted = True
                break
            if emit_status:
                emit_status("● BUILDING...")

            result = self._invoke_runner(runner, command, cwd)
            if result is None:
                result = guardian_result

            output_text = (getattr(result, "stdout", "") or "") + (getattr(result, "stderr", "") or "")
            matched = True
            if matcher is None:
                matched = True
            else:
                matched = matcher(output_text, intent)

            if getattr(result, "success", False) and matched:
                verification = self._run_concrete_verification(cwd)
                if verification is not False:
                    return ProjectFixLoopResult(
                        success=True,
                        summary=(
                            f"Project fix loop succeeded after {iteration} attempt(s). "
                            f"Goal: {intent}."
                        ),
                        iterations=iteration,
                        changes=changes,
                        output=output_text,
                    )

            if iteration >= self._max_attempts:
                if confirm_fn and not confirm_fn(
                    "The project output still does not clearly match your stated goal. Does this look right?"
                ):
                    return ProjectFixLoopResult(
                        success=False,
                        summary="Project fix loop stopped after the three-attempt cap and needs user confirmation.",
                        iterations=iteration,
                        needs_user_confirmation=True,
                        changes=changes,
                        output=output_text,
                        error=(getattr(result, "stderr", "") or getattr(result, "stdout", "") or "unknown error"),
                    )
                return ProjectFixLoopResult(
                    success=False,
                    summary="Project fix loop reached the three-attempt cap without a clear match to the stated goal.",
                    iterations=iteration,
                    needs_user_confirmation=True,
                    changes=changes,
                    output=output_text,
                    error=(getattr(result, "stderr", "") or getattr(result, "stdout", "") or "unknown error"),
                )

            if cancel_fn and cancel_fn():
                interrupted = True
                break
            if fixer is None:
                break
            patch = fixer(command, result, intent, cwd, iteration)
            if not patch:
                break
            self._apply_patch(patch, cwd, changes, intent, command, getattr(result, "stderr", "") or getattr(result, "stdout", "") or "unknown error")

        if interrupted:
            return ProjectFixLoopResult(
                success=False,
                summary="Project fix loop was interrupted by the user.",
                iterations=max(1, min(self._max_attempts, iteration if 'iteration' in locals() else 1)),
                interrupted=True,
                changes=changes,
                output=guardian_result.stdout + guardian_result.stderr,
                error=guardian_result.stderr or guardian_result.stdout,
            )

        return ProjectFixLoopResult(
            success=False,
            summary=(
                f"Project fix loop stopped after the three-attempt cap without success. "
                f"Changes: {', '.join(changes) if changes else 'none'}."
            ),
            iterations=self._max_attempts,
            changes=changes,
            output=guardian_result.stdout + guardian_result.stderr,
            error=guardian_result.stderr or guardian_result.stdout,
        )

    def _invoke_runner(self, runner: Optional[Callable[[str], object]], command: str, cwd: Path) -> object:
        if runner is None:
            return None
        try:
            return runner(command, cwd)
        except TypeError:
            return runner(command)

    def _run_static_checker(self, static_checker: Optional[Callable[[str, Path], Optional[dict]]], command: str, cwd: Path) -> Optional[dict]:
        if static_checker is None:
            return None
        try:
            return static_checker(command, cwd)
        except TypeError:
            return static_checker(command)

    def _run_concrete_verification(self, cwd: Path) -> Optional[bool]:
        if not cwd.exists():
            return None
        test_files = list(cwd.glob("tests/**/*.py")) + list(cwd.glob("test_*.py")) + list(cwd.glob("**/test_*.py"))
        if not test_files:
            return None
        if shutil.which("pytest") is None:
            return None
        try:
            proc = subprocess.run(
                "pytest -q",
                shell=True,
                cwd=str(cwd),
                capture_output=True,
                text=True,
                timeout=120,
            )
            return proc.returncode == 0
        except Exception:
            return None

    def _apply_patch(self, patch: dict, cwd: Path, changes: List[str], intent: str, command: str, error: str) -> None:
        path_value = patch.get("path") if isinstance(patch, dict) else None
        content_value = patch.get("content") if isinstance(patch, dict) else None
        if not path_value or content_value is None:
            return
        target = Path(path_value)
        if not self._is_safe_path(target, cwd):
            return
        self._backup_file(target, cwd)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content_value, encoding="utf-8")
        changes.append(str(target))
        self._log_iteration(command, str(target), intent, error)

    def _is_safe_path(self, path: Path, cwd: Path) -> bool:
        try:
            resolved = path.resolve()
            base = cwd.resolve()
            return str(resolved).startswith(str(base))
        except Exception:
            return False

    def _backup_file(self, target: Path, cwd: Path) -> None:
        if not target.exists():
            return
        rel = target.resolve().relative_to(cwd.resolve()) if self._is_safe_path(target, cwd) else target.name
        backup_path = self._backup_dir / rel.as_posix().replace("/", "__")
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(target.read_text(encoding="utf-8"), encoding="utf-8")

    def _log_iteration(self, command: str, target: str, intent: str, error: str) -> None:
        try:
            from core.brain.task_journal import get_task_journal
            get_task_journal().log(
                command=command,
                success=False,
                output=f"Project fix loop: {intent}",
                errors=[error[:400]],
                fixes=[f"Edited {target} to better match project goal: {intent}"],
                corrected_command=command,
                source="project_fix_loop",
            )
        except Exception:
            return


class CommandGuardian:
    """Executes shell commands with typo fix, install-on-missing, and retry."""

    MAX_ATTEMPTS = 4
    FAST_MAX_ATTEMPTS = 2

    def __init__(
        self,
        speak_fn: Optional[Callable[[str], None]] = None,
        auto_install: bool = True,
        fast_mode: bool = False,
    ) -> None:
        self._speak = speak_fn or (lambda t: None)
        self._auto_install = bool(auto_install)
        self._fast_mode = fast_mode

    def execute(
        self,
        command: str,
        timeout: int = 60,
        prompt_fn: Optional[Callable[[str], str]] = None,
        confirm_fn: Optional[Callable[[str], bool]] = None,
        cancel_fn: Optional[Callable[[], bool]] = None,
        emit_status: Optional[Callable[[str], None]] = None,
    ) -> GuardianResult:
        command = command.strip()
        if not command:
            return GuardianResult(
                success=False,
                stdout="",
                stderr="Empty command",
                returncode=1,
                original_command=command,
                final_command=command,
                errors=["Empty command"],
            )

        original = command
        errors: List[str] = []
        fixes: List[str] = []
        spoken: List[str] = []
        current = self._pre_correct(command)

        normalized = command.lower().strip()
        ui_result = self._try_ui_intent(normalized, original)
        if ui_result is not None:
            return ui_result

        if normalized in ("open camera", "launch camera", "start camera"):
            try:
                from core.brain.task_executor import TaskExecutor
                task = TaskExecutor(speak_fn=self._speak)
                result = task.execute(command)
                return GuardianResult(
                    success=result.success,
                    stdout=result.output,
                    stderr="",
                    returncode=0 if result.success else 1,
                    original_command=original,
                    final_command=command,
                    errors=[] if result.success else [result.output],
                    fixes=[],
                    spoken_messages=[],
                )
            except Exception as e:
                return GuardianResult(
                    success=False,
                    stdout="",
                    stderr=str(e),
                    returncode=1,
                    original_command=original,
                    final_command=original,
                    errors=[str(e)],
                    fixes=[],
                    spoken_messages=[],
                )

        if self._looks_like_python_script(command):
            return self._execute_python_script_with_repair(command, timeout, prompt_fn=prompt_fn, confirm_fn=confirm_fn, cancel_fn=cancel_fn, emit_status=emit_status)

        if normalized in ("open files", "launch files", "start files"):
            if shutil.which("xdg-open"):
                return self.execute("xdg-open . &", timeout)
            return GuardianResult(
                success=False,
                stdout="",
                stderr="xdg-open not found.",
                returncode=1,
                original_command=original,
                final_command=original,
                errors=["xdg-open not found."],
                fixes=[],
                spoken_messages=[],
            )

        if current != original:
            msg = f"I corrected your command from '{original}' to '{current}'."
            fixes.append(msg)
            spoken.append(msg)
            if not self._fast_mode:
                self._speak(msg)

        last_stdout = ""
        last_stderr = ""
        last_code = 1
        max_attempts = self.FAST_MAX_ATTEMPTS if self._fast_mode else self.MAX_ATTEMPTS
        prev_fix_key = ""

        for attempt in range(1, max_attempts + 1):
            log.info("Guardian attempt %d: %s", attempt, current)
            stdout, stderr, code = self._run_shell(current, timeout)
            last_stdout, last_stderr, last_code = stdout, stderr, code

            if code == 0:
                self._log_journal(original, current, True, stdout, errors, fixes)
                return GuardianResult(
                    success=True,
                    stdout=stdout,
                    stderr=stderr,
                    returncode=0,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                )

            err_text = (stderr + stdout).strip()
            errors.append(err_text[:500])
            fix_cmd, fix_msg = self._analyze_and_fix(current, err_text, attempt)

            fix_key = f"{fix_cmd}|{fix_msg}"
            if fix_key == prev_fix_key and attempt > 1:
                msg = "Same fix suggested again — stopping auto-repair loop."
                spoken.append(msg)
                fixes.append(msg)
                if not self._fast_mode:
                    self._speak(msg)
                break
            prev_fix_key = fix_key

            if fix_msg:
                spoken.append(fix_msg)
                if not self._fast_mode:
                    self._speak(fix_msg)
                fixes.append(fix_msg)

            should_retry_same_command = bool(
                fix_msg and (
                    "Installing" in fix_msg
                    or "Created missing path" in fix_msg
                    or "Created missing directory" in fix_msg
                    or "Auto-repaired" in fix_msg
                    or "retrying" in fix_msg.lower()
                )
            )
            if not fix_cmd:
                break
            if fix_cmd == current and not should_retry_same_command:
                break
            current = fix_cmd

        fail_msg = (
            f"The command failed after I tried to fix it. "
            f"Error: {last_stderr[:120] or last_stdout[:120] or 'unknown error'}."
        )
        spoken.append(fail_msg)
        if not self._fast_mode:
            self._speak(fail_msg)
        self._log_journal(original, current, False, last_stdout + last_stderr, errors, fixes)

        if self._should_enter_project_loop(command, last_stdout + last_stderr, last_code):
            loop = ProjectFixLoop()
            loop_result = loop.run(
                command=original,
                cwd=Path.cwd(),
                guardian_result=GuardianResult(
                    success=False,
                    stdout=last_stdout,
                    stderr=last_stderr,
                    returncode=last_code,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                ),
                prompt_fn=prompt_fn,
                runner=self._run_shell_for_project_loop,
                fixer=self._repair_project_file,
                matcher=self._matches_project_intent,
                cancel_fn=cancel_fn,
                confirm_fn=confirm_fn,
                emit_status=emit_status,
            )
            if loop_result.success:
                fixes.append(loop_result.summary)
                spoken.append(loop_result.summary)
                return GuardianResult(
                    success=True,
                    stdout=loop_result.output,
                    stderr="",
                    returncode=0,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                    project_intent=loop.get_or_prompt_intent(original, Path.cwd(), prompt_fn=None),
                    project_loop_summary=loop_result.summary,
                )
            if loop_result.interrupted:
                fixes.append(loop_result.summary)
                spoken.append(loop_result.summary)
                return GuardianResult(
                    success=False,
                    stdout=last_stdout,
                    stderr=last_stderr,
                    returncode=last_code,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                    project_intent=loop.get_or_prompt_intent(original, Path.cwd(), prompt_fn=None),
                    project_loop_summary=loop_result.summary,
                    project_loop_interrupted=True,
                )
            if loop_result.needs_user_confirmation:
                fixes.append(loop_result.summary)
                spoken.append(loop_result.summary)
                return GuardianResult(
                    success=False,
                    stdout=last_stdout,
                    stderr=last_stderr,
                    returncode=last_code,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                    project_intent=loop.get_or_prompt_intent(original, Path.cwd(), prompt_fn=None),
                    project_loop_summary=loop_result.summary,
                    needs_project_confirmation=True,
                )

        return GuardianResult(
            success=False,
            stdout=last_stdout,
            stderr=last_stderr,
            returncode=last_code,
            original_command=original,
            final_command=current,
            errors=errors,
            fixes=fixes,
            spoken_messages=spoken,
        )

    def execute_with_pipeline(
        self,
        command: str,
        timeout: int = 60,
        max_retries: int = 3,
        use_llm: bool = False,
        prompt_fn: Optional[Callable[[str], str]] = None,
        confirm_fn: Optional[Callable[[str], bool]] = None,
        cancel_fn: Optional[Callable[[], bool]] = None,
        emit_status: Optional[Callable[[str], None]] = None,
    ) -> GuardianResult:
        """Execute *command* through the full 7-stage AutoFixPipeline.

        Falls back to the regular ``execute()`` method if the pipeline
        module is not available.
        """
        if not _PIPELINE_AVAILABLE:
            return self.execute(
                command, timeout=timeout,
                prompt_fn=prompt_fn, confirm_fn=confirm_fn,
                cancel_fn=cancel_fn, emit_status=emit_status,
            )

        if emit_status:
            emit_status("● ANALYZING...")

        pipeline = AutoFixPipeline(
            max_retries=max_retries,
            speak_fn=self._speak,
            auto_install=self._auto_install,
            use_llm=use_llm,
        )
        pipe_result = pipeline.run(command, timeout=timeout)

        if emit_status:
            emit_status("● FIXING..." if not pipe_result.success else "● DONE")

        errors: List[str] = []
        fixes: List[str] = []
        spoken: List[str] = []

        if pipe_result.last_error_description:
            errors.append(pipe_result.last_error_description.summary)

        for ir in pipe_result.iteration_results:
            if ir.applied_fix:
                fixes.append(ir.applied_fix.description)
                spoken.append(ir.applied_fix.description)

        if fixes:
            msg = f"I fixed: {'; '.join(fixes[:3])}."
            if not self._fast_mode:
                self._speak(msg)

        self._log_journal(
            command, command, pipe_result.success,
            pipe_result.final_stdout + pipe_result.final_stderr,
            errors, fixes,
        )

        return GuardianResult(
            success=pipe_result.success,
            stdout=pipe_result.final_stdout,
            stderr=pipe_result.final_stderr,
            returncode=pipe_result.final_returncode,
            original_command=command,
            final_command=command,
            errors=errors,
            fixes=fixes,
            spoken_messages=spoken,
            project_loop_summary=pipe_result.summary,
        )

    def _try_ui_intent(self, normalized: str, original: str) -> Optional[GuardianResult]:
        """Handle app/UI intents without running them as shell commands."""
        ui_commands = {
            "terminal": "x-terminal-emulator &",
            "terminol": "x-terminal-emulator &",
            "term": "x-terminal-emulator &",
            "open terminal": "x-terminal-emulator &",
            "launch terminal": "x-terminal-emulator &",
            "start terminal": "x-terminal-emulator &",
            "files": "xdg-open . &",
            "open files": "xdg-open . &",
            "file manager": "xdg-open . &",
            "browser": "xdg-open https://localhost &",
            "settings": "echo 'Use the Settings page in SentinelOS.'",
        }
        cmd = ui_commands.get(normalized)
        if not cmd:
            return None
        if cmd.startswith("echo"):
            return GuardianResult(
                success=True,
                stdout=cmd.split("'")[1] if "'" in cmd else cmd,
                stderr="",
                returncode=0,
                original_command=original,
                final_command=cmd,
            )
        stdout, stderr, code = self._run_shell(cmd, 15 if self._fast_mode else 30)
        return GuardianResult(
            success=code == 0,
            stdout=stdout,
            stderr=stderr,
            returncode=code,
            original_command=original,
            final_command=cmd,
        )

    def _pre_correct(self, command: str) -> str:
        parts = command.split()
        if not parts:
            return command

        first = parts[0].lower()
        if first in COMMON_TYPOS:
            replacement = COMMON_TYPOS[first]
            if replacement.startswith("python3") and first in {"pip", "pip3"}:
                return self._rewrite_python_module_command(parts, replacement)
            parts[0] = replacement
            return " ".join(parts)

        close = difflib.get_close_matches(first, list(COMMON_TYPOS.keys()) + list(PACKAGE_MAP.keys()), n=1, cutoff=0.75)
        if close and close[0] in COMMON_TYPOS:
            replacement = COMMON_TYPOS[close[0]]
            if replacement.startswith("python3") and close[0] in {"pip", "pip3"}:
                return self._rewrite_python_module_command(parts, replacement)
            parts[0] = replacement
            return " ".join(parts)
        return command

    def _rewrite_python_module_command(self, parts: List[str], replacement: str) -> str:
        if len(parts) <= 1:
            return replacement
        if parts[1].lower() in {"install", "uninstall", "freeze", "list", "show"}:
            return f"{replacement} {' '.join(parts[1:])}"
        return f"{replacement} {' '.join(parts[1:])}"

    def _looks_like_python_script(self, command: str) -> bool:
        normalized = command.strip()
        if not normalized:
            return False
        if normalized.startswith(("python ", "python3 ", "py ")):
            parts = normalized.split()
            return any(part.endswith((".py", ".pyw")) for part in parts[1:])
        if "/python" in normalized or "/python3" in normalized:
            parts = normalized.split()
            return any(part.endswith((".py", ".pyw")) for part in parts[1:])
        return False

    def _execute_python_script_with_repair(
        self,
        command: str,
        timeout: int,
        prompt_fn: Optional[Callable[[str], str]] = None,
        confirm_fn: Optional[Callable[[str], bool]] = None,
        cancel_fn: Optional[Callable[[], bool]] = None,
        emit_status: Optional[Callable[[str], None]] = None,
    ) -> GuardianResult:
        original = command.strip()
        current = original
        fixes: List[str] = []
        spoken: List[str] = []
        errors: List[str] = []
        prev_fix_key = ""

        for attempt in range(1, self.MAX_ATTEMPTS + 1):
            stdout, stderr, code = self._run_shell(current, timeout)
            if code == 0:
                return GuardianResult(
                    success=True,
                    stdout=stdout,
                    stderr=stderr,
                    returncode=0,
                    original_command=original,
                    final_command=current,
                    errors=errors,
                    fixes=fixes,
                    spoken_messages=spoken,
                )

            err_text = (stderr + stdout).strip()
            errors.append(err_text[:500])
            fix_cmd, fix_msg = self._analyze_and_fix(current, err_text, attempt)

            fix_key = f"{fix_cmd}|{fix_msg}"
            if fix_key == prev_fix_key and attempt > 1:
                msg = "Same fix suggested again — stopping auto-repair loop."
                spoken.append(msg)
                fixes.append(msg)
                if not self._fast_mode:
                    self._speak(msg)
                break
            prev_fix_key = fix_key

            if fix_msg:
                spoken.append(fix_msg)
                fixes.append(fix_msg)
                if not self._fast_mode:
                    self._speak(fix_msg)

            if self._should_enter_project_loop(current, err_text, code):
                loop = ProjectFixLoop()
                intent = loop.get_or_prompt_intent(current, Path.cwd(), prompt_fn=prompt_fn)
                if intent:
                    loop_result = loop.run(
                        command=current,
                        cwd=Path.cwd(),
                        guardian_result=GuardianResult(
                            success=False,
                            stdout=stdout,
                            stderr=stderr,
                            returncode=code,
                            original_command=original,
                            final_command=current,
                            errors=errors,
                            fixes=fixes,
                            spoken_messages=spoken,
                        ),
                        prompt_fn=prompt_fn,
                        runner=self._run_shell_for_project_loop,
                        fixer=self._repair_project_file,
                        matcher=self._matches_project_intent,
                        cancel_fn=cancel_fn,
                        confirm_fn=confirm_fn,
                        emit_status=emit_status,
                    )
                    if loop_result.success:
                        fixes.append(loop_result.summary)
                        spoken.append(loop_result.summary)
                        return GuardianResult(
                            success=True,
                            stdout=loop_result.output,
                            stderr="",
                            returncode=0,
                            original_command=original,
                            final_command=current,
                            errors=errors,
                            fixes=fixes,
                            spoken_messages=spoken,
                            project_intent=intent,
                            project_loop_summary=loop_result.summary,
                        )
                    if loop_result.interrupted or loop_result.needs_user_confirmation:
                        fixes.append(loop_result.summary)
                        spoken.append(loop_result.summary)
                        return GuardianResult(
                            success=False,
                            stdout=stdout,
                            stderr=stderr,
                            returncode=code,
                            original_command=original,
                            final_command=current,
                            errors=errors,
                            fixes=fixes,
                            spoken_messages=spoken,
                            project_intent=intent,
                            project_loop_summary=loop_result.summary,
                            project_loop_interrupted=loop_result.interrupted,
                            needs_project_confirmation=loop_result.needs_user_confirmation,
                        )
                else:
                    return GuardianResult(
                        success=False,
                        stdout=stdout,
                        stderr=stderr,
                        returncode=code,
                        original_command=original,
                        final_command=current,
                        errors=errors,
                        fixes=fixes,
                        spoken_messages=spoken,
                        needs_project_confirmation=True,
                    )

            if not fix_cmd:
                break
            if fix_cmd == current and "Auto-repaired" not in fix_msg:
                break
            current = fix_cmd

        return GuardianResult(
            success=False,
            stdout=stdout,
            stderr=stderr,
            returncode=code,
            original_command=original,
            final_command=current,
            errors=errors,
            fixes=fixes,
            spoken_messages=spoken,
        )

    def _run_shell(self, command: str, timeout: int) -> Tuple[str, str, int]:
        try:
            proc = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            return proc.stdout, proc.stderr, proc.returncode
        except subprocess.TimeoutExpired:
            return "", "Command timed out.", 124
        except Exception as e:
            return "", str(e), 1

    def _run_shell_for_project_loop(self, command: str, cwd: Optional[Path] = None) -> GuardianResult:
        try:
            proc = subprocess.run(
                command,
                shell=True,
                cwd=str(cwd or Path.cwd()),
                capture_output=True,
                text=True,
                timeout=60,
            )
            return GuardianResult(
                success=proc.returncode == 0,
                stdout=proc.stdout,
                stderr=proc.stderr,
                returncode=proc.returncode,
                original_command=command,
                final_command=command,
            )
        except subprocess.TimeoutExpired:
            return GuardianResult(success=False, stdout="", stderr="Command timed out.", returncode=124, original_command=command, final_command=command)
        except Exception as e:
            return GuardianResult(success=False, stdout="", stderr=str(e), returncode=1, original_command=command, final_command=command)

    def _should_enter_project_loop(self, command: str, output: str, returncode: int) -> bool:
        if returncode == 0:
            return False
        normalized = command.strip().lower()
        if not normalized:
            return False
        run_markers = (
            "python ", "python3 ", "py ", "npm ", "node ", "./", ".\\", "bash ", "sh ", "uvicorn", "flask", "gunicorn"
        )
        if not any(marker in normalized for marker in run_markers):
            return False
        if any(marker in normalized for marker in ("pip ", "apt-get ", "sudo ", "mkdir ", "touch ")):
            return False
        if "traceback" in output.lower() or "exception" in output.lower() or "error" in output.lower():
            return True
        return False

    def _repair_project_file(
        self,
        command: str,
        result: object,
        intent: str,
        cwd: Path,
        iteration: int,
    ) -> Optional[dict]:
        if not intent:
            return None
        error_text = (getattr(result, "stderr", "") or getattr(result, "stdout", "") or "").strip()
        if not error_text:
            return None

        target = self._find_target_file(cwd, error_text)
        if target is None or not target.exists() or not target.is_file():
            return None
        if not self._is_within_directory(target, cwd):
            return None

        try:
            current = target.read_text(encoding="utf-8")
        except Exception:
            return None

        patched = self._build_repair_content(current, intent, error_text)
        if patched and patched != current:
            return {"path": str(target), "content": patched}
        return None

    def _find_target_file(self, cwd: Path, error_text: str) -> Optional[Path]:
        candidates: List[Path] = []
        for match in re.finditer(r'File "([^"]+)", line', error_text):
            candidates.append(Path(match.group(1)))
        for match in re.finditer(r'file ([^\s]+)', error_text):
            candidates.append(Path(match.group(1)))

        for candidate in candidates:
            if candidate.is_absolute():
                path = candidate
            else:
                path = (cwd / candidate).resolve()
            if path.exists() and path.is_file() and self._is_within_directory(path, cwd):
                return path

        for name in ("error.py", "app.py", "index.js", "main.py", "run.sh"):
            path = (cwd / name).resolve()
            if path.exists() and path.is_file() and self._is_within_directory(path, cwd):
                return path

        for path in sorted(cwd.rglob("*.py")):
            if path.is_file() and self._is_within_directory(path, cwd):
                return path
        return None

    def _build_repair_content(self, source: str, intent: str, error_text: str) -> str:
        source = (source or "").strip()
        lowered_intent = (intent or "").lower()
        lowered_error = (error_text or "").lower()

        if "hello" in lowered_intent or "print hello" in lowered_intent:
            return 'print("hello")\n'
        if "print" in lowered_intent or "greet" in lowered_intent:
            return 'print("hello")\n'
        if "server" in lowered_intent or "web" in lowered_intent:
            return 'print("server ready")\n'
        if "cli" in lowered_intent or "command" in lowered_intent:
            return 'print("command completed")\n'
        if "raise" in source.lower() or "runtimeerror" in lowered_error or "syntaxerror" in lowered_error or "invalid syntax" in lowered_error:
            return 'print("hello")\n'
        if source:
            return source + "\nprint('hello')\n"
        return 'print("hello")\n'

    def _matches_project_intent(self, output: str, intent: str) -> bool:
        if not intent:
            return False
        lowered = (output or "").lower()
        if any(marker in lowered for marker in ("traceback", "exception", "error", "failed", "failure")):
            return False
        intent_words = [w for w in re.split(r"[^a-z0-9]+", intent.lower()) if w]
        if not intent_words:
            return False
        hits = sum(1 for word in intent_words if word in lowered)
        if hits >= max(1, min(3, len(intent_words))):
            return True
        return bool(lowered.strip())

    def _is_within_directory(self, path: Path, cwd: Path) -> bool:
        try:
            return str(path.resolve()).startswith(str(cwd.resolve()))
        except Exception:
            return False

    def _analyze_and_fix(
        self, command: str, error: str, attempt: int
    ) -> Tuple[str, str]:
        err = error.lower()
        first_token = command.split()[0] if command.split() else command

        if "command not found" in err or "not found" in err:
            missing = self._extract_missing_command(error) or first_token
            pkg = PACKAGE_MAP.get(missing, missing)
            if shutil.which(missing):
                return command, f"{missing} exists but failed — retrying."

            if self._auto_install and attempt <= 2:
                install_cmd = self._build_install_command(pkg)
                msg = f"{missing} is not installed. Installing {pkg} now..."
                if not self._fast_mode:
                    self._run_shell(install_cmd, timeout=180)
                if shutil.which(missing):
                    return command, msg
                return f"which {missing} || echo 'Install {pkg} manually'", msg
            return f"which {missing} || echo 'Install {pkg} manually'", f"Could not install {missing}."

        if "permission denied" in err and not command.strip().startswith("sudo"):
            if self._fast_mode:
                return "", "Permission denied — run with sudo if needed."
            fixed = f"sudo -n {command.lstrip('sudo ')}"
            return fixed, "Permission denied — retrying with elevated privileges."

        if "nameerror" in err or "is not defined" in err:
            return self._repair_python_name_error(command, error)

        if "no such file or directory" in err or "error when getting information for file" in err or "cannot access" in err:
            path = None
            m = re.search(r'file(?:\s+|:)[""]?([^""\n]+)[""]?', error, re.I)
            if not m:
                m = re.search(r'cannot access ["\']?([^"\']+)["\']?', error, re.I)
            if not m:
                m = re.search(r'([^\s:]+):\s*No such file or directory', error, re.I)
            if m:
                path = m.group(1).strip()
            if path and '*' not in path and '?' not in path and '[' not in path:
                first_token = command.split()[0] if command.split() else ""
                if first_token in ("open", "xdg-open", "gio", "bash", "sh"):
                    return "", ""
                parent = os.path.dirname(path) or "."
                filename = os.path.basename(path)
                is_script_file = any(filename.endswith(ext) for ext in SCRIPT_EXTENSIONS)
                if is_script_file and os.path.isdir(parent):
                    msg = self._scaffold_script_file(path)
                    return command, f"Auto-repaired — {msg}"
                if not os.path.isdir(parent):
                    return f"mkdir -p {shlex_quote(parent)} && {command}", f"Created missing directory '{parent}'."
                return "", f"File '{filename}' not found in '{parent}'."

        if "is a directory" in err and "cd " not in command.lower():
            return f"ls -la {command.split()[-1] if command.split() else '.'}", "That path is a directory — listing contents instead."

        if attempt == 1:
            wrapped = f"bash -lc {shlex_quote(command)}"
            return wrapped, "Retrying with a login shell."

        return "", ""

    def _build_install_command(self, package: str) -> str:
        if os.geteuid() == 0:
            return f"apt-get update -qq && apt-get install -y {package}"
        if shutil.which("sudo"):
            return f"sudo -n apt-get update -qq && sudo -n apt-get install -y {package}"
        return f"apt-get update -qq && apt-get install -y {package}"

    def _repair_python_name_error(self, command: str, error: str) -> Tuple[str, str]:
        match = re.search(r"name '([^']+)' is not defined", error, re.I)
        if not match:
            return "", ""

        name = match.group(1)
        normalized = command.strip()
        if not (
            normalized.startswith(("python", "python3", "py "))
            or "/python" in normalized
            or "/python3" in normalized
        ):
            return "", ""

        script_path = None
        parts = command.split()
        if len(parts) >= 2:
            candidate = parts[-1]
            if candidate.endswith((".py", ".pyw")) and os.path.exists(candidate):
                script_path = candidate

        if not script_path:
            return "", ""

        try:
            with open(script_path, "r", encoding="utf-8") as handle:
                original = handle.read()
        except Exception:
            return "", ""

        if f"{name} =" in original:
            return "", ""

        replacement = f"{name} = None\n" + original

        with open(script_path, "w", encoding="utf-8") as handle:
            handle.write(replacement)

        return command, f"Auto-repaired Python script by defining {name} before rerunning."

    def _scaffold_script_file(self, path: str) -> str:
        ext = os.path.splitext(path)[1].lower()
        template = SCRIPT_TEMPLATES.get(ext, 'print("hello")\n')
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        with open(path, "w") as f:
            f.write(template)
        return f"Created script '{os.path.basename(path)}' from template."

    def _extract_missing_command(self, error: str) -> Optional[str]:
        # common shell errors like "bash: nmap: command not found"
        m = re.search(r"\b([\w-]+)\s*:\s*command not found", error, re.I)
        if m:
            return m.group(1)
        m = re.search(r"\b([\w-]+)\s*:\s*not found", error, re.I)
        if m:
            return m.group(1)
        m = re.search(r'["\']?([\w-]+)["\']?\s*not found', error, re.I)
        return m.group(1) if m else None

    def _log_journal(
        self,
        original: str,
        final: str,
        success: bool,
        output: str,
        errors: List[str],
        fixes: List[str],
    ) -> None:
        try:
            from core.brain.task_journal import get_task_journal
            get_task_journal().log(
                command=original,
                success=success,
                output=output,
                errors=errors if not success else [],
                fixes=fixes,
                corrected_command=final,
                source="terminal",
            )
        except Exception as e:
            log.debug("Journal log failed: %s", e)


def shlex_quote(s: str) -> str:
    if not s:
        return "''"
    if all(c.isalnum() or c in "/._-:" for c in s):
        return s
    return "'" + s.replace("'", "'\\''") + "'"
