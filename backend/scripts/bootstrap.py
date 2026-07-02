#!/usr/bin/env python3
"""
BRCRN Knowledge Center — Development Bootstrap Script
Run this once after cloning to set up the local development environment.
Usage: python scripts/bootstrap.py
"""

import os
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent


def info(msg: str) -> None:
    print(f"\033[94m[INFO]\033[0m  {msg}")


def ok(msg: str) -> None:
    print(f"\033[92m[OK]\033[0m    {msg}")


def warn(msg: str) -> None:
    print(f"\033[93m[WARN]\033[0m  {msg}")


def error(msg: str) -> None:
    print(f"\033[91m[ERROR]\033[0m {msg}")


def check_python_version() -> None:
    if sys.version_info < (3, 11):
        error(f"Python 3.11+ required. Found {sys.version}")
        sys.exit(1)
    ok(f"Python {sys.version_info.major}.{sys.version_info.minor}")


def create_env_file() -> None:
    env_file = ROOT / ".env"
    example_file = ROOT / ".env.example"

    if env_file.exists():
        warn(".env already exists — skipping creation")
        return

    if not example_file.exists():
        error(".env.example not found")
        sys.exit(1)

    content = example_file.read_text()

    # Auto-generate a strong secret key
    secret_key = secrets.token_hex(64)
    content = content.replace(
        "CHANGE_ME_USE_openssl_rand_hex_64_output",
        secret_key,
    )

    env_file.write_text(content)
    ok(f".env created with auto-generated SECRET_KEY ({len(secret_key)} chars)")
    warn("Set DATABASE_URL in .env to your local PostgreSQL server")


def install_dependencies() -> None:
    info("Installing Python dependencies...")
    result = subprocess.run(
        [sys.executable, "-m", "pip", "install", "-r", "requirements.txt"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        error(f"pip install failed:\n{result.stderr}")
        sys.exit(1)
    ok("Dependencies installed")


def check_redis() -> None:
    """Check if Redis is accessible."""
    import socket
    try:
        s = socket.create_connection(("localhost", 6379), timeout=2)
        s.close()
        ok("Redis is reachable on localhost:6379")
    except OSError:
        warn("Redis not found on localhost:6379 — start with: docker run -d -p 6379:6379 redis:7-alpine")


def check_clamav() -> None:
    import socket
    try:
        s = socket.create_connection(("localhost", 3310), timeout=2)
        s.close()
        ok("ClamAV is reachable on localhost:3310")
    except OSError:
        warn("ClamAV not found — start with: docker run -d -p 3310:3310 clamav/clamav:stable")
        warn("Or set CLAMAV_ENABLED=false in .env for development")


def main() -> None:
    print("\n" + "=" * 60)
    print("  BRCRN Knowledge Center — Development Bootstrap")
    print("  Government of Nepal · Ministry of Forests and Environment")
    print("=" * 60 + "\n")

    check_python_version()
    create_env_file()
    install_dependencies()
    check_redis()
    check_clamav()

    print("\n" + "=" * 60)
    ok("Bootstrap complete!")
    print("\nNext steps:")
    print("  1. Edit .env and set DATABASE_URL to your local PostgreSQL server")
    print("  2. Create the database:  createdb brcrn_knowledge_center")
    print("     (schema in app/db/schema.sql is applied automatically on startup)")
    print("  3. Start the API:  uvicorn app.main:app --reload")
    print("  4. API docs at:    http://localhost:8000/docs")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
