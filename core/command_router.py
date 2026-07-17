class CommandRouter:

    def __init__(self, app_context):
        self.ctx = app_context

    def handle(self, text: str):

        text = text.lower()

        # ─────────────────────────
        # AI EXECUTION
        # ─────────────────────────
        if any(k in text for k in ["ai", "ask", "run ai"]):
            return self.ctx.ai_executor.process(text)

        # ─────────────────────────
        # AI REASONING PIPELINE
        # ─────────────────────────
        if "reason" in text:
            plan = self.ctx.reasoner.plan(text)
            return self.ctx.ai_executor.execute_plan(plan)

        # ─────────────────────────
        # PLUGINS
        # ─────────────────────────
        if "plugin" in text:
            if "system" in text:
                return self.ctx.plugins.run_plugin("system_info")
            return "Plugin not found"

        # ─────────────────────────
        # MEMORY
        # ─────────────────────────
        if "memory" in text or "notes" in text:
            return self.ctx.memory.get_notes()

        if "remember" in text:
            self.ctx.memory.add_note(text)
            return "Saved to memory."

        # ─────────────────────────
        # AUTOMATION
        # ─────────────────────────
        if "list files" in text:
            return self.ctx.automation.run_command("list_files")

        if "system info" in text:
            return self.ctx.automation.run_command("system_info")

        # ─────────────────────────
        # APPS / WINDOWS
        # ─────────────────────────
        if "open terminal" in text:
            return self.ctx.window_manager.open("terminal")

        if "open ai" in text:
            return self.ctx.window_manager.open("ai")

        if "open files" in text:
            return self.ctx.window_manager.open("files")

        if "open camera" in text or "launch camera" in text:
            try:
                from core.brain.task_executor import TaskExecutor
                executor = TaskExecutor()
                return str(executor.execute(text))
            except Exception as e:
                return f"Camera open failed: {e}"

        if "status" in text:
            self.ctx.notify("System", "Status check executed")
            return "Notification sent"

        # ─────────────────────────
        # DEFAULT → AI
        # ─────────────────────────
        return self.ctx.ai_executor.process(text)
