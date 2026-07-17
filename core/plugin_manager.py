import os
import importlib
from core.plugin_base import PluginBase


class PluginManager:

    def __init__(self, app_context):
        self.ctx = app_context
        self.plugins = {}

    def load_plugins(self):
        """
        Auto-load plugins from /plugins folder
        """

        plugin_dir = "plugins"

        for file in os.listdir(plugin_dir):
            if not file.endswith(".py") or file.startswith("__"):
                continue

            module_name = f"plugins.{file[:-3]}"

            try:
                module = importlib.import_module(module_name)

                for attr in dir(module):
                    obj = getattr(module, attr)

                    if (
                        isinstance(obj, type)
                        and issubclass(obj, PluginBase)
                        and obj is not PluginBase
                    ):
                        instance = obj(self.ctx)
                        self.plugins[instance.name] = instance

            except Exception as e:
                print(f"[PLUGIN ERROR] {file}: {e}")

    def run_plugin(self, name, *args, **kwargs):
        plugin = self.plugins.get(name)

        if not plugin:
            return f"Plugin '{name}' not found"

        return plugin.run(*args, **kwargs)
