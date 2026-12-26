"""Try LLM providers in order until one gives a usable answer."""

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Generic

import structlog

from core.llm_client import Answer, LLMClient, LLMError, LLMUnavailableError
from core.resilience.circuit_breaker import CircuitBreaker, CircuitState

logger = structlog.get_logger(__name__)


class AllProvidersFailedError(Exception):
    def __init__(self, problems: dict[str, str]) -> None:
        super().__init__("No LLM provider gave a usable answer")
        self.problems = problems


@dataclass
class Provider:
    client: LLMClient
    breaker: CircuitBreaker = field(default_factory=CircuitBreaker)


@dataclass(frozen=True)
class ChainAnswer(Generic[Answer]):
    value: Answer
    provider: str


class ProviderChain:
    def __init__(self, providers: Sequence[Provider]) -> None:
        self._providers = list(providers)

    @property
    def models(self) -> list[str]:
        return [f"{p.client.name}:{p.client.model}" for p in self._providers]

    def states(self) -> dict[str, CircuitState]:
        """Each provider's circuit state, in the order they are tried."""
        return {p.client.name: p.breaker.state for p in self._providers}

    async def generate(
        self, system: str, user: str, answer_type: type[Answer]
    ) -> ChainAnswer[Answer]:
        problems: dict[str, str] = {}
        for provider in self._providers:
            name, breaker = provider.client.name, provider.breaker
            if not breaker.try_acquire():
                problems[name] = "skipped after repeated failures"
                continue
            try:
                value = await provider.client.generate(system, user, answer_type)
            except LLMUnavailableError as exc:
                breaker.record_failure()
                problems[name] = str(exc)
            except LLMError as exc:
                # It did answer, so the service itself is up.
                breaker.record_success()
                problems[name] = str(exc)
            except BaseException:
                breaker.release()
                raise
            else:
                breaker.record_success()
                return ChainAnswer(value, name)
            logger.warning("llm_provider_failed", provider=name, problem=problems[name])
        raise AllProvidersFailedError(problems)
