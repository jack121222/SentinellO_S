"""Technology fingerprinting from HTTP headers and HTML content."""
from __future__ import annotations
import re
from typing import Any, Dict, List
from core.logging.logger import get_logger
log = get_logger(__name__)

TECH_SIGNATURES = {
    "WordPress": [r"wp-content", r"wp-includes", r"WordPress"],
    "Django": [r"csrfmiddlewaretoken", r"django"],
    "Laravel": [r"laravel_session", r"Laravel"],
    "React": [r"__REACT_DEVTOOLS", r"react\.js"],
    "Angular": [r"ng-version", r"angular\.js"],
    "Vue.js": [r"vue\.js", r"__vue__"],
    "jQuery": [r"jquery"],
    "Bootstrap": [r"bootstrap"],
    "PHP": [r"X-Powered-By: PHP", r"\.php"],
    "ASP.NET": [r"ASP\.NET", r"__VIEWSTATE"],
    "Nginx": [r"nginx"],
    "Apache": [r"Apache"],
    "IIS": [r"Microsoft-IIS"],
}

class TechDetector:
    """Identify web technologies from response headers and body."""

    def run(self, url: str) -> Dict[str, Any]:
        """Detect technologies used by *url*.

        Args:
            url: URL to fingerprint.

        Returns:
            Dict with technologies list [{name, version, confidence}].
        """
        techs: List[Dict[str, Any]] = []
        try:
            import requests
            r = requests.get(url, timeout=8, headers={"User-Agent": "SentinelOS/1.0"})
            content = r.text + "\n" + str(r.headers)
            for name, patterns in TECH_SIGNATURES.items():
                for pattern in patterns:
                    if re.search(pattern, content, re.I):
                        # Extract version hint
                        version = ""
                        vm = re.search(pattern + r"[/\s]+([\d.]+)", content, re.I)
                        if vm:
                            version = vm.group(1)
                        techs.append({"name": name, "version": version, "confidence": "medium"})
                        break
            # Parse explicit headers
            for hdr in ("Server", "X-Powered-By", "X-Generator"):
                val = r.headers.get(hdr, "")
                if val:
                    techs.append({"name": hdr, "version": val, "confidence": "high"})
        except ImportError:
            log.warning("requests not installed.")
        except Exception as e:
            log.warning("Tech detection failed: %s", e)
        return {"technologies": techs, "total": len(techs)}
