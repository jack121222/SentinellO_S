"""Maps execution plan intents to workflow steps.

The INTENT_TO_MODULES mapping drives how the WorkflowEngine is populated
when SentinelBrain receives a user command.
"""
from __future__ import annotations
from typing import Any, Dict, List, TYPE_CHECKING
from core.logging.logger import get_logger

if TYPE_CHECKING:
    from core.ai.planner import ExecutionPlan
    from core.workflow.engine import WorkflowEngine

log = get_logger(__name__)

#: Maps intent names to ordered lists of recon module names to execute.
INTENT_TO_MODULES: Dict[str, List[str]] = {
    "network_scan":      ["host_discovery", "port_scan"],
    "full_scan":         ["host_discovery", "port_scan", "version_detection", "os_detection", "banner_grab"],
    "web_scan":          ["port_scan", "tech_detection", "dir_enum", "vuln_enum"],
    "sqli_scan":         ["port_scan", "tech_detection", "vuln_enum"],
    "smb_enum":          ["port_scan", "vuln_enum"],
    "credential_attack": ["port_scan"],
    "osint_recon":       ["subdomain_enum", "dns_enum"],
    "stealth_scan":      ["host_discovery", "port_scan"],
    "recon":             ["host_discovery", "port_scan", "banner_grab", "dns_enum"],
}

def build_workflow_from_plan(plan: "ExecutionPlan", engine: "WorkflowEngine") -> None:
    """Populate *engine* with steps derived from *plan*.

    Each step wraps the corresponding recon module's ``run`` method.
    Steps are ordered according to :data:`INTENT_TO_MODULES`.

    Args:
        plan: The :class:`~core.ai.planner.ExecutionPlan` to convert.
        engine: The :class:`~core.workflow.engine.WorkflowEngine` to populate.
    """
    from core.workflow.engine import WorkflowStep

    modules = INTENT_TO_MODULES.get(plan.intent, ["port_scan"])
    prev: str = ""
    for mod_name in modules:
        def make_step(name: str, tgt: str):
            def _step(ctx: Dict[str, Any]) -> Dict[str, Any]:
                try:
                    mod = _load_module(name)
                    if mod:
                        return mod.run(tgt)
                except Exception as exc:
                    log.warning("Module %s failed: %s", name, exc)
                return {}
            return _step

        step = WorkflowStep(
            name=mod_name,
            func=make_step(mod_name, plan.target),
            depends_on=[prev] if prev else [],
        )
        try:
            engine.add_step(step)
        except Exception:
            pass  # already registered
        prev = mod_name
    log.info("Workflow built for intent '%s': %d steps.", plan.intent, len(modules))


def _load_module(name: str) -> Any:
    """Lazy-load a recon module by name.

    Args:
        name: Module name key (e.g. ``'host_discovery'``).

    Returns:
        Instantiated recon object or ``None``.
    """
    mapping = {
        "host_discovery":   ("core.recon.host_discovery", "HostDiscovery"),
        "port_scan":        ("core.recon.port_scan", "PortScanner"),
        "version_detection":("core.recon.version_detection", "VersionDetector"),
        "os_detection":     ("core.recon.os_detection", "OSDetector"),
        "banner_grab":      ("core.recon.banner_grab", "BannerGrabber"),
        "dns_enum":         ("core.recon.dns_enum", "DNSEnumerator"),
        "subdomain_enum":   ("core.recon.subdomain_enum", "SubdomainEnumerator"),
        "dir_enum":         ("core.recon.dir_enum", "DirEnumerator"),
        "tech_detection":   ("core.recon.tech_detection", "TechDetector"),
        "vuln_enum":        ("core.recon.vuln_enum", "VulnerabilityEnumerator"),
    }
    if name not in mapping:
        return None
    mod_path, cls_name = mapping[name]
    import importlib
    mod = importlib.import_module(mod_path)
    return getattr(mod, cls_name)()
