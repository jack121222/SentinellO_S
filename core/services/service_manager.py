"""
SentinelOS Service Manager

Handles registration and lifecycle of background services.
"""


class ServiceManager:

    def __init__(self):
        self.services = {}

    def register(self, name: str, service):

        self.services[name] = service

    def get(self, name: str):

        return self.services.get(name)

    def start_all(self):

        for service in self.services.values():

            if hasattr(service, "start"):
                service.start()

    def stop_all(self):

        for service in self.services.values():

            if hasattr(service, "stop"):
                service.stop()

    def restart_all(self):

        self.stop_all()
        self.start_all()

    def list_services(self):

        return list(self.services.keys())
