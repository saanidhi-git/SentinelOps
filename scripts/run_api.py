"""Start the API. Usage: python scripts/run_api.py [port]

On Windows, use this instead of the plain uvicorn command: PostgreSQL's driver cannot use
the event loop that uvicorn picks there.
"""

import asyncio
import sys
from pathlib import Path

import uvicorn


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    source = Path(__file__).resolve().parents[1] / "apps/api-server/src"
    # loop="none" keeps the policy set above. On other systems it means the normal loop.
    uvicorn.run("main:app", app_dir=str(source), port=port, loop="none")


if __name__ == "__main__":
    main()
