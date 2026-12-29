"""Made-up incidents whose real cause is known."""

import hashlib
from pathlib import Path
from typing import Annotated, Literal, Self

import yaml
from causality.effects import SYMPTOMS
from causality.signals import SignalKind
from pydantic import BaseModel, ConfigDict, Field, model_validator
from tools.prometheus.tools import Metric
from tools.registry import ServiceName

Minutes = Annotated[float, Field(ge=0)]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LogEvent(_Strict):
    text: str
    count: int = Field(ge=1)
    since: Minutes = Field(alias="from")


class SimulatedDeployment(_Strict):
    at: Minutes
    message: str
    files: list[str]
    state: str = "success"

    @property
    def sha(self) -> str:
        return hashlib.sha1(f"{self.at} {self.message}".encode()).hexdigest()


class Scenario(_Strict):
    name: str
    title: str
    service: ServiceName
    cause: SignalKind | None
    started: Minutes = 0
    metrics: dict[Metric, tuple[float, float]] = {}
    logs: list[LogEvent] = []
    deployments: list[SimulatedDeployment] = []
    unavailable: set[Literal["prometheus", "loki", "github"]] = set()

    @model_validator(mode="after")
    def check_cause(self) -> Self:
        if self.cause in SYMPTOMS:
            raise ValueError(f"{self.cause} is a symptom, not a cause")
        return self


def load_scenarios(path: Path) -> list[Scenario]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    scenarios = [Scenario.model_validate(item) for item in data["scenarios"]]
    for field in ("name", "service"):
        values = [getattr(scenario, field) for scenario in scenarios]
        if len(set(values)) != len(values):
            raise ValueError(f"Every scenario needs its own {field}")
    return scenarios
