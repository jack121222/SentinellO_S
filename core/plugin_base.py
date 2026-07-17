class PluginBase:

    name = "base_plugin"
    description = "Base plugin"

    def __init__(self, app_context):
        self.ctx = app_context

    def run(self, *args, **kwargs):
        raise NotImplementedError("Plugin must implement run()")
