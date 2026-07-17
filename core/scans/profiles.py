from enum import Enum


class ScanProfile(Enum):
    QUICK = "quick"
    HOST = "host"
    PORT = "port"
    SERVICE = "service"
    OS = "os"
    AGGRESSIVE = "aggressive"
    VULNERABILITY = "vulnerability"
    FULL = "full"
