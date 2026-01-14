"""Run the demo agent."""

import asyncio
import sys

# Add paths for imports
sys.path.insert(0, "/app")
sys.path.insert(0, "/app/packages/agentmon/src")

from demos.pydantic_deep_research_agent.agent import main

if __name__ == "__main__":
    asyncio.run(main())
