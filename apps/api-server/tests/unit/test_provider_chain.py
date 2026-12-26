import httpx
import pytest
from core.resilience.circuit_breaker import CircuitBreaker, CircuitState
from core.resilience.provider_chain import AllProvidersFailedError, Provider, ProviderChain
from llm_helpers import GOOD, FakeProvider, Reply, completion


def chain_of(*fakes):
    return ProviderChain([Provider(f.client, CircuitBreaker(failure_limit=2)) for f in fakes])


async def ask(chain):
    return await chain.generate("system", "user", Reply)


async def test_first_working_provider_answers():
    first, second = FakeProvider("a", completion(GOOD)), FakeProvider("b", completion(GOOD))
    assert (await ask(chain_of(first, second))).provider == "a"
    assert second.requests == []


@pytest.mark.parametrize("bad", [httpx.Response(503), completion("nonsense")])
async def test_next_provider_takes_over(bad):
    chain = chain_of(FakeProvider("a", bad), FakeProvider("b", completion(GOOD)))
    answer = await ask(chain)
    assert (answer.provider, answer.value.text) == ("b", "hello")


async def test_failing_provider_is_skipped_after_the_limit():
    broken = FakeProvider("a", httpx.Response(503))
    chain = chain_of(broken, FakeProvider("b", completion(GOOD)))
    for _ in range(4):
        await ask(chain)
    assert len(broken.requests) == 2
    assert chain.states() == {"a": CircuitState.OPEN, "b": CircuitState.CLOSED}


async def test_bad_answers_do_not_block_a_provider():
    confused = FakeProvider("a", completion("nonsense"))
    chain = chain_of(confused, FakeProvider("b", completion(GOOD)))
    for _ in range(4):
        await ask(chain)
    assert len(confused.requests) == 4


async def test_error_explains_every_failure():
    chain = chain_of(FakeProvider("a", httpx.Response(500)), FakeProvider("b", completion("?")))
    with pytest.raises(AllProvidersFailedError) as error:
        await ask(chain)
    assert error.value.problems == {
        "a": "answered with status 500",
        "b": "answer did not match the expected format",
    }


async def test_empty_chain_fails_cleanly():
    with pytest.raises(AllProvidersFailedError):
        await ask(ProviderChain([]))
