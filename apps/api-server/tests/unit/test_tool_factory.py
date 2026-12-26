from core.config import Settings
from tools.factory import open_tools


async def test_optional_tools_stay_off_until_configured():
    async with open_tools(Settings(_env_file=None, github_owner="", slack_webhook_url="")) as tools:
        assert tools.names == ["get_service_metric", "search_logs"]


async def test_all_tools_when_configured():
    settings = Settings(
        _env_file=None, github_owner="acme", slack_webhook_url="http://slack.test/hook"
    )
    async with open_tools(settings) as tools:
        assert {"get_recent_deployments", "get_commit_changes", "notify_slack"} < set(tools.names)


async def test_unreachable_service_gives_a_clear_error():
    # Nothing listens on port 1.
    settings = Settings(_env_file=None, loki_url="http://127.0.0.1:1", tool_timeout_seconds=30)
    async with open_tools(settings) as tools:
        result = await tools.execute("search_logs", {"service": "payment-api"})
    assert not result.ok
    assert "Loki could not be reached" in result.error
