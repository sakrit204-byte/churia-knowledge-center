"""
BRCRN Knowledge Center — Database Seeding Script
Seeds default administrative, operator, reviewer, and publisher accounts.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path
import bcrypt
import asyncpg

# Add backend directory to path so we can import app modules if needed
sys.path.append(str(Path(__file__).parent.parent))

DATABASE_URL = "postgresql://postgres:149198131@localhost:5432/brcrn_knowledge_center"

USERS_TO_SEED = [
    {
        "email": "superadmin@brcrn.gov.np",
        "password": "BRCRNAdmin@2025!",
        "full_name": "Super Admin",
        "role": "superadmin",
        "organization": "BRCRN Central Office",
    },
    {
        "email": "operator@brcrn.gov.np",
        "password": "BRCRNOps@2025!",
        "full_name": "System Operator",
        "role": "operator",
        "organization": "BRCRN Data Management Unit",
    },
    {
        "email": "reviewer1@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer One",
        "role": "reviewer",
        "organization": "Ministry of Forests and Environment",
    },
    {
        "email": "reviewer2@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer Two",
        "role": "reviewer",
        "organization": "Churia Conservation Committee",
    },
    {
        "email": "reviewer3@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer Three",
        "role": "reviewer",
        "organization": "Forest Research and Training Centre",
    },
    {
        "email": "publisher1@brcrn.gov.np",
        "password": "BRCRNPublish@2025!",
        "full_name": "FUG Publisher",
        "role": "publisher",
        "organization": "DFO Sindhuli",
    }
]


def hash_password(plain: str) -> str:
    """Return bcrypt hash of plain password."""
    password_bytes = plain.encode("utf-8")
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


async def seed():
    print(f"Connecting to database at {DATABASE_URL}...")
    try:
        conn = await asyncpg.connect(DATABASE_URL)
    except Exception as e:
        print(f"Failed to connect to the database. Make sure it exists. Error: {e}")
        return

    print("Database connection established. Seeding users...")
    
    success_count = 0
    for user in USERS_TO_SEED:
        # Check if email exists
        exists = await conn.fetchval("SELECT EXISTS(SELECT 1 FROM users WHERE email = $1)", user["email"])
        if not exists:
            pwd_hash = hash_password(user["password"])
            try:
                await conn.execute(
                    """
                    INSERT INTO users (email, password_hash, full_name, role, organization, is_active, email_verified)
                    VALUES ($1, $2, $3, $4, $5, TRUE, TRUE)
                    """,
                    user["email"],
                    pwd_hash,
                    user["full_name"],
                    user["role"],
                    user["organization"]
                )
                print(f"Seeded user: {user['email']} ({user['role']})")
                success_count += 1
            except Exception as exc:
                print(f"Failed to seed user {user['email']}: {exc}")
        else:
            print(f"User already exists: {user['email']}")

    await conn.close()
    print(f"Seeding completed successfully. Seeded {success_count} new accounts.")


if __name__ == "__main__":
    asyncio.run(seed())
