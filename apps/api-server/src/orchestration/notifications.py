"""Tell people that a decision is waiting for them."""

from collections.abc import Awaitable, Callable

import structlog
from db.models import Approval
from tools.registry import ToolRegistry

logger = structlog.get_logger(__name__)
Notify = Callable[[Approval], Awaitable[None]]


def slack_notifier(tools: ToolRegistry, dashboard_url: str) -> Notify | None:
    if "notify_slack" not in tools.names:
        return None

    async def notify(approval: Approval) -> None:
        titles = " or ".join(option["action"]["title"] for option in approval.options)
        text = f"Approval needed: {titles}"
        if dashboard_url:
            text += f"\n{dashboard_url.rstrip('/')}/incidents/{approval.incident_id}"
        # Our own fixed message, not something an LLM decided to send.
        result = await tools.execute("notify_slack", {"text": text[:3000]}, allow_writes=True)
        if not result.ok:
            # The approval still shows up in the dashboard.
            logger.warning("notification_failed", approval=str(approval.id), error=result.error)

    return notify
