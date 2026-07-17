class AIReasoningEngine:

    def __init__(self, app_context):
        self.ctx = app_context

    def plan(self, text: str):
        """
        Convert user input into execution plan
        """

        text = text.lower()

        plan = {
            "intent": None,
            "steps": []
        }

        # ─────────────────────────
        # SYSTEM INFO
        # ─────────────────────────
        if "system" in text or "cpu" in text or "ram" in text:
            plan["intent"] = "system_check"
            plan["steps"].append({"action": "plugin", "name": "system_info"})

        # ─────────────────────────
        # FILES
        # ─────────────────────────
        elif "file" in text:
            plan["intent"] = "file_operation"
            plan["steps"].append({"action": "automation", "name": "list_files"})

        # ─────────────────────────
        # OPEN APPS
        # ─────────────────────────
        elif "open terminal" in text:
            plan["intent"] = "open_app"
            plan["steps"].append({"action": "window", "name": "terminal"})

        elif "open files" in text:
            plan["intent"] = "open_app"
            plan["steps"].append({"action": "window", "name": "files"})

        # ─────────────────────────
        # AI FALLBACK
        # ─────────────────────────
        else:
            plan["intent"] = "ai_fallback"
            plan["steps"].append({"action": "ai", "query": text})

        return plan
