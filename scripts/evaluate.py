"""Measure root cause analysis on made-up incidents with known causes.

Usage: python scripts/evaluate.py [--llm]     (--llm also asks the LLM providers from .env)
"""

import argparse
import asyncio
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api-server/src"))

import structlog  # noqa: E402
from core.config import Settings  # noqa: E402
from core.resilience.provider_chain import ProviderChain  # noqa: E402
from core.resilience.resilient_llm_client import ResilientLLMClient, open_llm  # noqa: E402
from evaluation.evaluator import Evaluation, evaluate  # noqa: E402
from simulation.scenario import load_scenarios  # noqa: E402


def show(result: Evaluation) -> None:
    print(f"{'':6} {'scenario':46} {'expected':14} {'found':14} verdict")
    for case in result.cases:
        mark = "ok" if case.correct else "WRONG"
        print(
            f"{mark:6} {case.scenario:46} {case.expected or '-':14} {case.found or '-':14} "
            f"{case.verdict} {case.confidence:.2f}"
        )
    print(f"\nCorrect: {result.accuracy:.0%} of {len(result.cases)}")
    print(f"Always blaming the newest deployment: {result.simple_accuracy:.0%}")
    for verdict, (right, total) in result.by_verdict().items():
        print(f'When it said "{verdict}": {right} of {total} right')


async def run(use_llm: bool) -> Evaluation:
    scenarios = load_scenarios(ROOT / "configs/scenarios.yaml")
    if not use_llm:
        return await evaluate(scenarios, ResilientLLMClient(ProviderChain([])))
    async with open_llm(Settings()) as llm:
        return await evaluate(scenarios, llm)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Measure root cause analysis")
    parser.add_argument("--llm", action="store_true", help="ask the configured LLM providers too")
    options = parser.parse_args()
    # Only errors, so that the table stays readable.
    structlog.configure(wrapper_class=structlog.make_filtering_bound_logger(40))
    show(asyncio.run(run(options.llm)))
