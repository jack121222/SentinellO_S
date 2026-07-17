class ScanResult:

    def __init__(self):

        self.host = None
        self.ports = []
        self.services = []

    def to_dict(self):

        return {
            "host": self.host,
            "ports": self.ports,
            "services": self.services
        }
