"""Pretend to be Prometheus, Loki and GitHub, with the incidents of configs/scenarios.yaml.

Usage: python scripts/run_demo_monitoring.py [port]
"""

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps/api-server/src"))

import uvicorn  # noqa: E402
from simulation.monitoring import create_monitoring  # noqa: E402
from simulation.scenario import load_scenarios  # noqa: E402

if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 9099
    app = create_monitoring(load_scenarios(ROOT / "configs/scenarios.yaml"))
    # Only this computer can reach it, unless DEMO_HOST says otherwise.
    uvicorn.run(app, host=os.environ.get("DEMO_HOST", "127.0.0.1"), port=port)
