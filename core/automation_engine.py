import os
import subprocess


class AutomationEngine:

    def __init__(self, app_context=None):
        self.ctx = app_context

        # SAFE COMMAND WHITELIST
        self.allowed_commands = {
            "list_files": "ls",
            "current_dir": "pwd",
            "whoami": "whoami",
            "system_info": "uname -a"
        }

    def run_command(self, command_key):
        """
        Run ONLY predefined safe commands
        """

        self.ctx.memory.log_event("command", f"Executed: {command_key}")

        if command_key not in self.allowed_commands:
            return "Command not allowed."

        cmd = self.allowed_commands[command_key]

        try:
            result = subprocess.check_output(
                cmd,
                shell=True,
                text=True
            )
            return result.strip()

        except Exception as e:
            return f"Error: {str(e)}"

    def open_app(self, app_name):
        """
        Controlled app launcher
        """

        apps = {
            "terminal": "apps.terminal",
            "files": "apps.file_manager",
            "ai": "apps.ai_assistant"
        }

        return apps.get(app_name, "Unknown app")

    def execute_safe(self, action, value=None):
        """
        Main router for AI / UI actions
        """

        self.ctx.memory.log_event("action", f"{action} -> {value}")

        if action == "command":
            return self.run_command(value)

        if action == "open":
            return self.open_app(value)

        return "Invalid action"
