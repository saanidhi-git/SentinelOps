"""Which services exist and which of them depend on each other."""

from pathlib import Path
from typing import Self

import yaml
from pydantic import BaseModel, ConfigDict, model_validator


class Service(BaseModel):
    model_config = ConfigDict(extra="forbid")

    critical: bool = False
    depends_on: list[str] = []


class Topology(BaseModel):
    model_config = ConfigDict(extra="forbid")

    services: dict[str, Service] = {}

    @model_validator(mode="after")
    def check_names(self) -> Self:
        for name, service in self.services.items():
            if unknown := set(service.depends_on) - set(self.services):
                raise ValueError(f"{name} depends on unknown services: {sorted(unknown)}")
        return self

    @classmethod
    def load(cls, path: Path) -> Self:
        """A missing file means nothing is known. A broken file is an error."""
        if not path.exists():
            return cls()
        return cls.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")) or {})

    def dependents_of(self, name: str) -> list[str]:
        """Services that need this one, directly or through others."""
        found: set[str] = set()
        waiting = [name]
        while waiting:
            current = waiting.pop()
            for other, service in self.services.items():
                if current in service.depends_on and other not in found | {name}:
                    found.add(other)
                    waiting.append(other)
        return sorted(found)
