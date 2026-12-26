"""The LLM entry point for agents: cached, with backup providers and rules as a last resort."""

from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Literal

import httpx
import structlog
from memory.short_term.llm_cache import LLMCache

from core.config import Settings
from core.llm_client import Answer, LLMClient
from core.resilience.fallback_classifier import Classification, classify_by_rules
from core.resilience.operating_mode import OperatingMode, mode_for
from core.resilience.provider_chain import (
    AllProvidersFailedError,
    ChainAnswer,
    Provider,
    ProviderChain,
)
from core.security.sanitizer import UNTRUSTED_NOTICE, wrap_untrusted

logger = structlog.get_logger(__name__)

_CLASSIFY = (
    "You sort production incidents by their most likely kind of cause. "
    'Choose "unknown" when the text does not support a choice. ' + UNTRUSTED_NOTICE
)


class ClassificationResult(Classification):
    source: Literal["llm", "rules"]


class ResilientLLMClient:
    def __init__(self, chain: ProviderChain, cache: LLMCache | None = None) -> None:
        self._chain = chain
        self._cache = cache or LLMCache()

    @property
    def mode(self) -> OperatingMode:
        return mode_for(self._chain.states().values())

    async def generate(
        self, system: str, user: str, answer_type: type[Answer]
    ) -> ChainAnswer[Answer]:
        key = LLMCache.key(self._chain.models, system, user, answer_type.model_json_schema())
        answer = self._cache.get(key)
        if answer is None:
            answer = await self._chain.generate(system, user, answer_type)
            self._cache.set(key, answer)
        # A copy, so a caller that edits its answer does not change the cached one.
        return ChainAnswer(answer.value.model_copy(deep=True), answer.provider)

    async def classify_incident(self, title: str, summary: str) -> ClassificationResult:
        text = f"{title}\n{summary}"
        try:
            answer = await self.generate(_CLASSIFY, wrap_untrusted("alert", text), Classification)
        except AllProvidersFailedError as exc:
            logger.warning("classified_by_rules", problems=exc.problems)
            return ClassificationResult(**classify_by_rules(text).model_dump(), source="rules")
        return ClassificationResult(**answer.value.model_dump(), source="llm")


@asynccontextmanager
async def open_llm(settings: Settings) -> AsyncIterator[ResilientLLMClient]:
    """Connect to every configured provider and disconnect afterwards."""
    options = [
        ("primary", settings.llm_base_url, settings.llm_api_key, settings.llm_model),
        (
            "secondary",
            settings.llm_secondary_base_url,
            settings.llm_secondary_api_key,
            settings.llm_secondary_model,
        ),
        ("local", settings.llm_local_base_url, None, settings.llm_local_model),
    ]
    providers = []
    async with AsyncExitStack() as stack:
        for name, base_url, api_key, model in options:
            if not base_url or not model:
                continue
            key = api_key.get_secret_value() if api_key else ""
            http = await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=base_url,
                    headers={"Authorization": f"Bearer {key}"} if key else {},
                    timeout=settings.llm_timeout_seconds,
                )
            )
            providers.append(Provider(LLMClient(http, name=name, model=model)))
        yield ResilientLLMClient(ProviderChain(providers))
