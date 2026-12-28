"""Known responses for each kind of root cause.

The list is fixed on purpose. An LLM never invents an action.
"""

from enum import StrEnum

from causality.signals import SignalKind
from pydantic import BaseModel, Field

from agents._base.report import Evidence
from agents.rootcause_agent.agent import RootCause, Verdict


class ActionKind(StrEnum):
    ROLLBACK = "rollback_deployment"
    RESTART = "restart_service"
    SCALE_OUT = "scale_out"
    MANUAL = "manual"  # only a person can do this


class Action(BaseModel):
    kind: ActionKind
    title: str
    reason: str
    parameters: dict[str, str] = Field(default_factory=dict)


_MANUAL_STEPS = {
    SignalKind.OUT_OF_MEMORY: "Check whether the memory limit is too low or memory leaks",
    SignalKind.MEMORY: "Look for a memory leak",
    SignalKind.DISK_FULL: "Free disk space or enlarge the disk",
    SignalKind.NETWORK: "Check DNS, network routes and certificates",
    SignalKind.CONNECTION: "Check the dependency it cannot connect to, and connection limits",
    SignalKind.TIMEOUT: "Check the dependency that answers slowly",
    SignalKind.ACCESS_DENIED: "Check credentials and permissions for recent changes",
    SignalKind.OTHER_ERROR: "Read the error and fix the code that raises it",
}
_RESTART_HELPS = {SignalKind.MEMORY, SignalKind.OUT_OF_MEMORY}
_MORE_COPIES_HELP = {SignalKind.TRAFFIC_RISE, SignalKind.CPU}


def actions_for(service: str, root_cause: RootCause, evidence: list[Evidence]) -> list[Action]:
    """Best first."""
    if root_cause.cause is None or root_cause.verdict is Verdict.UNKNOWN:
        return [
            Action(
                kind=ActionKind.MANUAL,
                title=f"Look at {service} by hand",
                reason="The root cause is not clear enough to suggest a fix.",
            )
        ]
    kind = root_cause.cause.kind
    actions = []
    if kind is SignalKind.CHANGE:
        change = next(item for item in evidence if item.id == root_cause.cause.evidence_id).data
        actions.append(
            Action(
                kind=ActionKind.ROLLBACK,
                title=f"Roll back commit {change['sha'][:7]} of {service}",
                reason="The incident most likely started with this deployment.",
                parameters={
                    "service": service,
                    "undo_sha": change["sha"],
                    "environment": change["environment"],
                },
            )
        )
    if kind in _RESTART_HELPS:
        actions.append(
            Action(
                kind=ActionKind.RESTART,
                title=f"Restart {service}",
                reason="A restart frees memory for now, but does not remove the cause.",
                parameters={"service": service},
            )
        )
    if kind in _MORE_COPIES_HELP:
        actions.append(
            Action(
                kind=ActionKind.SCALE_OUT,
                title=f"Run more copies of {service}",
                reason="More copies share the load.",
                parameters={"service": service},
            )
        )
    if kind in _MANUAL_STEPS:
        actions.append(
            Action(kind=ActionKind.MANUAL, title=_MANUAL_STEPS[kind], reason=root_cause.title)
        )
    return actions
