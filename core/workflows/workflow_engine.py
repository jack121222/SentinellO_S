from core.tools.tool_manager import ToolManager


class WorkflowEngine:

    def __init__(self):

        self.tools = ToolManager()

    def execute(self, workflow):

        results = []

        for step in workflow.steps:

            tool = self.tools.get(step["tool"])

            if tool is None:

                results.append({

                    "error": f"Tool {step['tool']} not found"

                })

                continue

            if step["action"] == "scan":

                target = step["params"]["target"]

                result = tool.scan(target)

                results.append(result)

        return results

