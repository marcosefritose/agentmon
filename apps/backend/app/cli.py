"""CLI commands for AgentMon backend."""

import asyncio
import sys

from sqlalchemy import select

from app.core.database import async_session_maker
from app.core.security import get_password_hash
from app.models import User, UserRole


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


def main():
    """CLI entry point."""
    if len(sys.argv) < 2:
        print("Usage: python -m app.cli <command>")
        print("Commands: create-admin, create-reviewer")
        sys.exit(1)

    command = sys.argv[1]

    if command == "create-admin":
        asyncio.run(create_user("admin@agentmon.dev", "admin123", UserRole.ADMIN))
    elif command == "create-reviewer":
        asyncio.run(
            create_user("reviewer@agentmon.dev", "reviewer123", UserRole.REVIEWER)
        )
    else:
        print(f"Unknown command: {command}")
        sys.exit(1)


if __name__ == "__main__":
    main()
