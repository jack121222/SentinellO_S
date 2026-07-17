class Workflow:

    def __init__(self, name):

        self.name = name

        self.steps = []

    def add_step(self, tool, action, **kwargs):

        self.steps.append({

            "tool": tool,

            "action": action,

            "params": kwargs

        })
