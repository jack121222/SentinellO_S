"""Banner grabbing module — reads service banners via raw TCP sockets."""
from __future__ import annotations
import socket
from typing import Any, Dict, List
from core.logging.logger import get_logger
log = get_logger(__name__)

DEFAULT_PORTS = [21, 22, 23, 25, 80, 110, 143, 443, 3306, 5432, 8080, 8443]

class BannerGrabber:
    """Grab service banners by connecting to well-known ports."""

    def run(self, target: str, ports: List[int] = None) -> Dict[str, Any]:
        """Grab banners from *target* on each port in *ports*.

        Args:
            target: IP or hostname.
            ports: List of TCP ports to probe. Defaults to common ports.

        Returns:
            Dict with banners list [{port, banner}].
        """
        if ports is None:
            ports = DEFAULT_PORTS
        banners: List[Dict[str, Any]] = []
        for port in ports:
            try:
                with socket.create_connection((target, port), timeout=3) as s:
                    try:
                        s.sendall(b"HEAD / HTTP/1.0\r\n\r\n")
                    except Exception:
                        pass
                    data = s.recv(1024)
                    banner = data.decode("utf-8", errors="replace").strip()
                    if banner:
                        banners.append({"port": port, "banner": banner[:512]})
            except Exception:
                pass
        log.info("Banner grab on %s: %d banners captured.", target, len(banners))
        return {"banners": banners, "total": len(banners)}
