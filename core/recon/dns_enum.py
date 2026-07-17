"""DNS enumeration module — resolves common DNS record types."""
from __future__ import annotations
import socket
from typing import Any, Dict, List
from core.logging.logger import get_logger
log = get_logger(__name__)

class DNSEnumerator:
    """Enumerate DNS records for a domain using socket and optionally dnspython."""

    def run(self, domain: str) -> Dict[str, Any]:
        """Resolve common DNS records for *domain*.

        Args:
            domain: Domain name to query.

        Returns:
            Dict with A, MX, NS, TXT, CNAME lists.
        """
        records: Dict[str, List[Any]] = {"A": [], "MX": [], "NS": [], "TXT": [], "CNAME": []}
        # A record via socket
        try:
            infos = socket.getaddrinfo(domain, None)
            records["A"] = list({i[4][0] for i in infos if ":" not in i[4][0]})
        except Exception as e:
            log.debug("A record lookup failed for %s: %s", domain, e)

        # Try dnspython if available for richer record types
        try:
            import dns.resolver  # type: ignore
            for rtype in ("MX", "NS", "TXT", "CNAME"):
                try:
                    answers = dns.resolver.resolve(domain, rtype, lifetime=5)
                    records[rtype] = [str(r) for r in answers]
                except Exception:
                    pass
        except ImportError:
            log.debug("dnspython not installed — only A records available.")

        return records
