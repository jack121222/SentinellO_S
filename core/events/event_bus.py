"""
SentinelOS Event Bus

Provides communication between independent modules.
"""


class EventBus:

    def __init__(self):
        self.listeners = {}

    def subscribe(self, event_name: str, callback):

        if event_name not in self.listeners:
            self.listeners[event_name] = []

        self.listeners[event_name].append(callback)

    def emit(self, event_name: str, data=None):

        if event_name not in self.listeners:
            return

        for callback in self.listeners[event_name]:
            callback(data)

    def unsubscribe(self, event_name: str, callback):

        if event_name not in self.listeners:
            return

        if callback in self.listeners[event_name]:
            self.listeners[event_name].remove(callback)
