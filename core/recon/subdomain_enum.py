"""Subdomain enumeration using wordlist-based probing."""
from __future__ import annotations
import socket
from typing import Any, Dict, List
from core.tools.tool_manager import get_tool_manager
from core.logging.logger import get_logger
log = get_logger(__name__)

WORDLIST = [
    "www", "mail", "ftp", "admin", "api", "dev", "staging", "test",
    "vpn", "remote", "smtp", "pop", "imap", "mx", "ns", "webmail",
    "portal", "cdn", "static", "media", "shop", "blog", "forum",
    "support", "help", "status", "ops", "git", "ci", "proxy",
]

class SubdomainEnumerator:
    """Enumerate subdomains via wordlist probing and passive tools."""

    def __init__(self) -> None:
        """Initialise with the global tool manager."""
        self._tm = get_tool_manager()

    def run(self, domain: str) -> Dict[str, Any]:
        """Enumerate subdomains for *domain*.

        Args:
            domain: Base domain (e.g. ``'example.com'``).

        Returns:
            Dict with subdomains list [{subdomain, ip, source}].
        """
        found: List[Dict[str, str]] = []
        seen: set = set()

        # Passive: try subfinder and amass
        for tool_name in ("subfinder", "amass"):
            tool = self._tm.get_or_none(tool_name)
            if tool and tool.detect():
                try:
                    result = tool.run(domain)
                    for sub in result.get("subdomains", []):
                        if sub not in seen:
                            seen.add(sub)
                            found.append({"subdomain": sub, "ip": "", "source": tool_name})
                except Exception as e:
                    log.warning("%s failed: %s", tool_name, e)

        # Active: wordlist probing
        for word in WORDLIST:
            fqdn = f"{word}.{domain}"
            if fqdn in seen:
                continue
            try:
                ip = socket.gethostbyname(fqdn)
                seen.add(fqdn)
                found.append({"subdomain": fqdn, "ip": ip, "source": "wordlist"})
            except socket.gaierror:
                pass

        log.info("Subdomain enum for %s: %d found.", domain, len(found))
        return {"subdomains": found, "total": len(found)}
