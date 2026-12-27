from agent_helpers import NO_LLM, FakeTools, make_incident
from agents._base.report import Quality
from agents._base.summarizer import Summarizer
from agents.metrics_agent.agent import MetricsAgent

STEADY = {"has_data": True, "average": 1, "average_before": 1, "change_ratio": 1}


async def report_for(answer):
    tools = FakeTools(get_service_metric=answer)
    return await MetricsAgent(tools, Summarizer(NO_LLM)).investigate(make_incident())


async def test_unusual_metric_is_reported():
    def answer(arguments):
        assert arguments["service"] == "payment-api"
        if arguments["metric"] == "latency_p95":
            return STEADY | {"average": 4, "change_ratio": 4}
        return STEADY | {"average": 0}

    report = await report_for(answer)
    assert [item.id for item in report.evidence] == ["metrics:latency_p95"]
    assert report.quality is Quality.GOOD
    assert "latency rose to 4.0 times" in report.summary


async def test_missing_data_is_not_reported_as_healthy():
    def answer(arguments):
        return {"has_data": False} if arguments["metric"] == "cpu" else STEADY | {"average": 0}

    report = await report_for(answer)
    assert report.quality is Quality.PARTIAL
    assert report.problems == ["cpu: no data for this service"]


async def test_prometheus_down():
    report = await report_for("Prometheus could not be reached")
    assert (report.quality, len(report.problems)) == (Quality.MISSING, 5)
    assert report.summary == "Metrics could not be checked."
