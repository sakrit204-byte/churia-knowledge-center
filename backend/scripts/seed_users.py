#!/usr/bin/env python3
"""
BRCRN Knowledge Center — Local Database Seed Script
Creates initial SuperAdmin, 3 Reviewer, and 1 Operator accounts directly in local PostgreSQL.

Usage:
    python scripts/seed_users.py
"""

import asyncio
import os
import secrets
import string
import sys
from pathlib import Path
import asyncpg
from dotenv import load_dotenv

# Ensure backend directory is in the path
ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from app.core.security import hash_password

# Passwords are NOT hardcoded. Each account's password comes from its env var
# if set, otherwise a strong random one is generated and printed ONCE below.
INITIAL_USERS = [
    {"email": "superadmin@brcrn.gov.np", "env": "SEED_SUPERADMIN_PASSWORD",
     "full_name": "BRCRN System Administrator", "role": "superadmin", "organization": "BRCRN PMU"},
    {"email": "reviewer1@brcrn.gov.np", "env": "SEED_REVIEWER1_PASSWORD",
     "full_name": "Reviewer One", "role": "reviewer", "organization": "BRCRN Review Panel"},
    {"email": "reviewer2@brcrn.gov.np", "env": "SEED_REVIEWER2_PASSWORD",
     "full_name": "Reviewer Two", "role": "reviewer", "organization": "BRCRN Review Panel"},
    {"email": "reviewer3@brcrn.gov.np", "env": "SEED_REVIEWER3_PASSWORD",
     "full_name": "Reviewer Three", "role": "reviewer", "organization": "BRCRN Review Panel"},
    {"email": "operator@brcrn.gov.np", "env": "SEED_OPERATOR_PASSWORD",
     "full_name": "BRCRN Content Operator", "role": "operator", "organization": "BRCRN PMU"},
]


def _strong_password() -> str:
    """A 20-char password satisfying the policy (upper/lower/digit/symbol)."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(20))
        if (any(c.islower() for c in pw) and any(c.isupper() for c in pw)
                and any(c.isdigit() for c in pw) and any(c in "!@#$%^&*-_" for c in pw)):
            return pw


async def seed():
    load_dotenv(ROOT / ".env")

    dsn = os.getenv("DATABASE_URL")
    if not dsn:
        print("ERROR: DATABASE_URL must be set in .env")
        sys.exit(1)

    # Convert asyncpg DSN scheme if needed
    if dsn.startswith("postgresql+asyncpg://"):
        dsn = dsn.replace("postgresql+asyncpg://", "postgresql://")

    print("\nBRCRN Knowledge Center — Local Database User Seeding")
    print("=" * 60)

    try:
        conn = await asyncpg.connect(dsn)
    except Exception as exc:
        print(f"ERROR: Could not connect to PostgreSQL database: {exc}")
        sys.exit(1)

    try:
        # Enforce that the users table exists before inserting
        table_exists = await conn.fetchval(
            "SELECT EXISTS (SELECT FROM information_schema.tables WHERE table_name = 'users')"
        )
        if not table_exists:
            print("ERROR: 'users' table does not exist. Please start the FastAPI server once to initialize the database schema, then run this script.")
            await conn.close()
            sys.exit(1)

        created: list[tuple[str, str]] = []
        for user in INITIAL_USERS:
            print(f"\nCreating/updating {user['role']}: {user['email']}")
            password = os.getenv(user["env"]) or _strong_password()
            pwd_hash = hash_password(password)

            try:
                # Insert or update user credentials
                await conn.execute(
                    """
                    INSERT INTO users (email, password_hash, full_name, role, organization, is_active, email_verified)
                    VALUES ($1, $2, $3, $4, $5, TRUE, TRUE)
                    ON CONFLICT (email) DO UPDATE
                    SET password_hash = EXCLUDED.password_hash,
                        full_name = EXCLUDED.full_name,
                        role = EXCLUDED.role,
                        organization = EXCLUDED.organization,
                        is_active = TRUE,
                        email_verified = TRUE
                    """,
                    user["email"],
                    pwd_hash,
                    user["full_name"],
                    user["role"],
                    user["organization"],
                )
                print(f"  [SUCCESS] User {user['email']} created/updated successfully.")
                created.append((user["email"], password))
            except Exception as e:
                print(f"  [FAILED] Failed to create user: {e}")

    finally:
        await conn.close()

    print("\n" + "=" * 60)
    print("Seeding complete! Store these credentials now — they are not saved:")
    for email, password in created:
        print(f"  {email:<28} {password}")
    print("\nIMPORTANT: rotate these passwords after first login.")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    asyncio.run(seed())
