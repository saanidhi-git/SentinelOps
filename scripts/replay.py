"""Ask today's rules about every reviewed incident in the database. Nothing is changed.

Usage: python scripts/replay.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/api-server/src"))

from agents.rootcause_agent.agent import RootCauseAgent  # noqa: E402
from core.config import get_settings  # noqa: E402
from core.resilience.provider_chain import ProviderChain  # noqa: E402
from core.resilience.resilient_llm_client import ResilientLLMClient  # noqa: E402
from db.session import create_engine, create_session_factory  # noqa: E402
from evaluation.replay import Replay, replay_reviewed  # noqa: E402
from feedback.reviews import Assessment  # noqa: E402


async def run() -> list[Replay]:
    engine = create_engine(get_settings().sqlalchemy_url)
    try:
        async with create_session_factory(engine)() as session:
            # Without an LLM, so the same evidence always gives the same answer.
            return await replay_reviewed(
                session, RootCauseAgent(ResilientLLMClient(ProviderChain([])))
            )
    finally:
        await engine.dispose()


def main() -> None:
    # psycopg cannot use the default event loop on Windows.
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    replays = asyncio.run(run())
    if not replays:
        sys.exit("No incident has both a finished investigation and a review yet")
    for item in replays:
        change = "" if item.then == item.now else f"  (was {item.then})"
        print(f"{item.now:8} {item.title[:60]:60} real: {item.real_cause}{change}")
    then, now = [
        sum(getattr(item, when) is Assessment.CORRECT for item in replays)
        for when in ("then", "now")
    ]
    print(f"\nCorrect: {now} of {len(replays)} now, {then} at the time")


if __name__ == "__main__":
    main()
