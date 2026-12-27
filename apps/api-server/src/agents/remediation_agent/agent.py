"""Suggest actions for a root cause and say how risky each one is."""

from pydantic import BaseModel

from agents._base.report import IncidentContext
from agents.remediation_agent.playbook import Action, ActionKind, actions_for
from agents.risk_agent.scoring import Risk, score_risk
from agents.risk_agent.topology import Topology
from agents.rootcause_agent.agent import RootCause
from agents.synthesis_agent import Synthesis


class Option(BaseModel):
    action: Action
    risk: Risk | None  # None for manual steps


class RemediationPlan(BaseModel):
    options: list[Option]

    @property
    def needing_approval(self) -> list[Option]:
        return [option for option in self.options if option.risk is not None]


class RemediationAgent:
    def __init__(self, topology: Topology) -> None:
        self._topology = topology

    def propose(
        self, incident: IncidentContext, synthesis: Synthesis, root_cause: RootCause
    ) -> RemediationPlan:
        cause_id = root_cause.cause.evidence_id if root_cause.cause else None
        cause = next((item for item in synthesis.evidence if item.id == cause_id), None)
        risky = cause.data.get("risky", []) if cause else []

        def assess(action: Action) -> Risk | None:
            if action.kind is ActionKind.MANUAL:
                return None
            return score_risk(
                action,
                confidence=root_cause.confidence,
                risky_changes=risky,
                topology=self._topology,
            )

        actions = actions_for(incident.service, root_cause, synthesis.evidence)
        return RemediationPlan(
            options=[Option(action=action, risk=assess(action)) for action in actions]
        )
