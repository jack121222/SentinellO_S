class AIExecutor:

    def __init__(self, app_context):
        self.ctx = app_context

    def process(self, text: str):

        text = text.lower()

        # ─────────────────────────
        # SYSTEM INFO
        # ─────────────────────────
        if "system info" in text:
            return self.ctx.automation.run_command("system_info")

        # ─────────────────────────
        # LIST FILES
        # ─────────────────────────
        if "list files" in text or "files" in text:
            return self.ctx.automation.run_command("list_files")

        # ─────────────────────────
        # CURRENT DIR
        # ─────────────────────────
        if "where am i" in text:
            return self.ctx.automation.run_command("current_dir")

        # ─────────────────────────
        # OPEN APPS
        # ─────────────────────────
        if "open terminal" in text:
            return self.ctx.automation.execute_safe("open", "terminal")

        if "open files" in text:
            return self.ctx.automation.execute_safe("open", "files")

        if "open ai" in text:
            return self.ctx.automation.execute_safe("open", "ai")

        if "open camera" in text or "launch camera" in text:
            try:
                from core.brain.task_executor import TaskExecutor
                executor = TaskExecutor()
                return str(executor.execute(text))
            except Exception as e:
                return f"Camera open failed: {e}"

        if "plugin system info" in text:
            return self.ctx.plugins.run_plugin("system_info")

        if "remember" in text:
            self.ctx.memory.add_note(text)
            return "Saved to memory."

        if "show notes" in text:
            return self.ctx.memory.get_notes()

        if "log event" in text:
            self.ctx.memory.log_event("ai", text)
            return "Event logged."

        return "I didn't understand the command."

    def execute_plan(self, plan: dict):

        results = []

        for step in plan["steps"]:

            action = step["action"]

            # ─────────────────────────
            # PLUGIN
            # ─────────────────────────
            if action == "plugin":
                result = self.ctx.plugins.run_plugin(step["name"])
                results.append(result)

            # ─────────────────────────
            # AUTOMATION
            # ─────────────────────────
            elif action == "automation":
                result = self.ctx.automation.run_command(step["name"])
                results.append(result)

            # ─────────────────────────
            # WINDOW
            # ─────────────────────────
            elif action == "window":
                result = self.ctx.window_manager.open(step["name"])
                results.append(result)

            # ─────────────────────────
            # AI FALLBACK
            # ─────────────────────────
            elif action == "ai":
                result = self.ctx.ai.process(step["query"])
                results.append(result)

        return {
            "intent": plan["intent"],
            "results": results
        }
