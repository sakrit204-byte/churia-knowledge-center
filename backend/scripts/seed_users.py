#!/usr/bin/env python3
"""
BRCRN Knowledge Center — Seed Script
Creates initial SuperAdmin and 3 Reviewer accounts in Supabase Auth + public.users.

Usage:
    python scripts/seed_users.py

Required env vars (in .env):
    SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
"""

import asyncio
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

INITIAL_USERS = [
    {
        "email": "superadmin@brcrn.gov.np",
        "password": "BRCRNAdmin@2025!",   # CHANGE IMMEDIATELY after first login
        "full_name": "BRCRN System Administrator",
        "role": "superadmin",
        "organization": "BRCRN PMU",
    },
    {
        "email": "reviewer1@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer One",
        "role": "reviewer",
        "organization": "BRCRN Review Panel",
    },
    {
        "email": "reviewer2@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer Two",
        "role": "reviewer",
        "organization": "BRCRN Review Panel",
    },
    {
        "email": "reviewer3@brcrn.gov.np",
        "password": "BRCRNReview@2025!",
        "full_name": "Reviewer Three",
        "role": "reviewer",
        "organization": "BRCRN Review Panel",
    },
    {
        "email": "operator@brcrn.gov.np",
        "password": "BRCRNOps@2025!",
        "full_name": "BRCRN Content Operator",
        "role": "operator",
        "organization": "BRCRN PMU",
    },
]


async def seed():
    from dotenv import load_dotenv  # noqa: PLC0415
    load_dotenv()

    supabase_url = os.getenv("SUPABASE_URL")
    service_key = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

    if not supabase_url or not service_key:
        print("ERROR: SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY must be set in .env")
        sys.exit(1)

    from supabase import create_async_client  # noqa: PLC0415
    client = await create_async_client(supabase_url, service_key)

    print("\nBRCRN Knowledge Center — User Seeding")
    print("=" * 50)

    for user in INITIAL_USERS:
        print(f"\nCreating {user['role']}: {user['email']}")
        try:
            # 1. Create Supabase Auth account
            auth_result = await client.auth.admin.create_user({
                "email": user["email"],
                "password": user["password"],
                "email_confirm": True,  # Auto-confirm for admin seeding
            })
            auth_id = auth_result.user.id
            print(f"  ✓ Auth account created: {auth_id}")

            # 2. Create application profile
            profile_result = await client.table("users").insert({
                "auth_id": str(auth_id),
                "email": user["email"],
                "full_name": user["full_name"],
                "role": user["role"],
                "organization": user["organization"],
                "is_active": True,
                "email_verified": True,
            }).execute()

            profile_id = profile_result.data[0]["id"]
            print(f"  ✓ Profile created: {profile_id}")
            print(f"  ⚠ Password: {user['password']} — CHANGE IMMEDIATELY")

        except Exception as exc:
            print(f"  ✗ Failed: {exc}")

    print("\n" + "=" * 50)
    print("Seeding complete!")
    print("\nIMPORTANT: Change all default passwords immediately after first login.")
    print("Enable MFA for all admin accounts (SuperAdmin, Operators, Reviewers).")


if __name__ == "__main__":
    asyncio.run(seed())
