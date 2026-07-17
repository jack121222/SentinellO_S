"""Smart Dustbin — modular system junk cleaner for SentinelOS (Linux)."""
from core.tools.dustbin.categories import CATEGORIES, CATEGORY_MAP, CleanCategory, CleanTarget
from core.tools.dustbin.scanner import DustbinScanner
from core.tools.dustbin.cleaner import DustbinCleaner, CleanResult
from core.tools.dustbin.history import CleanHistory, CleanSession

__all__ = [
    "CATEGORIES",
    "CATEGORY_MAP",
    "CleanCategory",
    "CleanTarget",
    "DustbinScanner",
    "DustbinCleaner",
    "CleanResult",
    "CleanHistory",
    "CleanSession",
]
