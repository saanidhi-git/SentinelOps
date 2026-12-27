from memory.short_term.llm_cache import LLMCache


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def test_entry_expires():
    clock = Clock()
    cache = LLMCache(ttl_seconds=10, clock=clock)
    cache.set("a", 1)
    clock.now = 9
    assert cache.get("a") == 1
    clock.now = 10
    assert cache.get("a") is None


def test_least_recently_used_entry_is_dropped():
    cache = LLMCache(max_entries=2)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.get("a")
    cache.set("c", 3)
    assert (cache.get("a"), cache.get("b"), cache.get("c")) == (1, None, 3)


def test_key_depends_on_every_part():
    assert LLMCache.key("a", {"x": 1, "y": 2}) == LLMCache.key("a", {"y": 2, "x": 1})
    assert LLMCache.key("ab", "c") != LLMCache.key("a", "bc")
