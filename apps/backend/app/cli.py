"""CLI commands for AgentMon backend."""

import asyncio
import sys

from sqlalchemy import select

from app.core.database import async_session_maker
from app.core.security import get_password_hash
from app.models import Agent, User, UserRole


async def create_user(email: str, password: str, role: UserRole) -> None:
    """Create a user in the database."""
    async with async_session_maker() as db:
        # Check if user exists
        result = await db.execute(select(User).where(User.email == email))
        if result.scalar_one_or_none():
            print(f"User {email} already exists")
            return

        user = User(
            email=email,
            password_hash=get_password_hash(password),
            role=role,
        )
        db.add(user)
        await db.commit()
        print(f"Created {role.value} user: {email}")


async def create_research_agent() -> None:
    """Create the pydantic_deep_research_agent in the database."""
    async with async_session_maker() as db:
        # Check if agent exists
        result = await db.execute(
            select(Agent).where(Agent.name == "pydantic_deep_research_agent")
        )
        if result.scalar_one_or_none():
            print("Agent 'pydantic_deep_research_agent' already exists")
            return

        agent = Agent(
            name="pydantic_deep_research_agent",
            description=(
                "Deep research agent using Pydantic AI. Searches the web, synthesizes "
                "information from multiple sources, and produces comprehensive research "
                "reports with references."
            ),
        )
        db.add(agent)
        await db.commit()
        print(f"Created agent: {agent.name} (id={agent.id})")


async def seed_data() -> None:
    """Seed initial data: admin user, reviewer user, and research agent."""
    await create_user("admin@agentmon.dev", "admin123", UserRole.ADMIN)
    await create_user("reviewer@agentmon.dev", "reviewer123", UserRole.REVIEWER)
    await create_research_agent()
    print("Seed data complete!")


def main():
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("Usage: python -m app.cli <command>")
        print("Commands: create-admin, create-reviewer, create-agent, seed")
        sys.exit(1)

    command = sys.argv[1]

    if command == "create-admin":
        asyncio.run(create_user("admin@agentmon.dev", "admin123", UserRole.ADMIN))
    elif command == "create-reviewer":
        asyncio.run(
            create_user("reviewer@agentmon.dev", "reviewer123", UserRole.REVIEWER)
        )
    elif command == "create-agent":
        asyncio.run(create_research_agent())
    elif command == "seed":
        asyncio.run(seed_data())
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
