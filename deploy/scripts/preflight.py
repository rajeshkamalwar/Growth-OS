#!/usr/bin/env python3
"""Fail-closed deployment preflight without printing database credentials."""

from __future__ import annotations

import asyncio
import os
import platform
import shutil

import asyncpg


def fail(message: str) -> None:
    raise SystemExit(f"preflight: FAIL: {message}")


async def check_database() -> None:
    database_url = os.environ.get("GROWTH_OS_DATABASE_URL")
    expected_database = os.environ.get("GROWTH_OS_EXPECTED_DATABASE")
    if not database_url:
        fail("GROWTH_OS_DATABASE_URL is required")
    if not expected_database:
        fail("GROWTH_OS_EXPECTED_DATABASE is required")
    if not database_url.startswith("postgresql+asyncpg://"):
        fail("database URL must use postgresql+asyncpg")

    connection = await asyncpg.connect(
        database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    )
    try:
        actual_database = await connection.fetchval("SELECT current_database()")
        server_version = int(await connection.fetchval("SHOW server_version_num"))
        if actual_database != expected_database:
            fail(f"expected database {expected_database!r}, got {actual_database!r}")
        if server_version < 160000 or server_version >= 170000:
            fail("PostgreSQL 16.x is required")
    finally:
        await connection.close()


def main() -> None:
    if platform.system() != "Linux":
        current_system = platform.system()
        print(f"preflight: WARN: production target is Linux, current system is {current_system}")
    for command in ("alembic", "uvicorn"):
        if shutil.which(command) is None:
            fail(f"{command} is not available in PATH")
    asyncio.run(check_database())
    print("preflight: PASS")


if __name__ == "__main__":
    main()
