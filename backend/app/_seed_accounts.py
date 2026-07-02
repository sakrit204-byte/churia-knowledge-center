"""One-off: reset all accounts to a single fresh account per role.

Passwords are NOT hardcoded. For each account the password is taken from an
environment variable if present, otherwise a strong random one is generated.
Every credential is printed ONCE at the end — copy them somewhere safe and,
for a real deployment, rotate them after first login.

Env overrides (optional): SEED_SUPERADMIN_PASSWORD, SEED_OPERATOR_PASSWORD,
SEED_REVIEWER_PASSWORD, SEED_RESEARCHER_PASSWORD, SEED_READER_PASSWORD.
"""
import asyncio
import os
import secrets
import string

from app.core.security import hash_password
from app.db.database import init_db_pool, close_db_pool, execute

SYSTEM_EMAIL = "system_importer@ckc.gov.np"

# email, env-var-key, full_name, role, organization, institution_id
ACCOUNTS = [
    ("superadmin@ckc.gov.np", "SEED_SUPERADMIN_PASSWORD", "System Administrator", "superadmin", None, None),
    ("operator@ckc.gov.np", "SEED_OPERATOR_PASSWORD", "Content Operator", "operator", None, None),
    ("reviewer@ckc.gov.np", "SEED_REVIEWER_PASSWORD", "Panel Reviewer", "reviewer", None, None),
    ("researcher@ckc.edu.np", "SEED_RESEARCHER_PASSWORD", "Test Researcher", "publisher", "Chure Research Institute", "CRI-0001"),
    ("reader@ckc.gov.np", "SEED_READER_PASSWORD", "Public Reader", "viewer", None, None),
]


def _strong_password() -> str:
    """A 20-char password satisfying the policy (upper/lower/digit/symbol)."""
    alphabet = string.ascii_letters + string.digits + "!@#$%^&*-_"
    while True:
        pw = "".join(secrets.choice(alphabet) for _ in range(20))
        if (any(c.islower() for c in pw) and any(c.isupper() for c in pw)
                and any(c.isdigit() for c in pw) and any(c in "!@#$%^&*-_" for c in pw)):
            return pw


async def main():
    await init_db_pool()
    # Detach audit references, then remove every account except the system importer.
    await execute(
        "UPDATE audit_logs SET actor_id = NULL WHERE actor_id IN "
        "(SELECT id FROM users WHERE email != $1)",
        SYSTEM_EMAIL,
    )
    await execute("DELETE FROM users WHERE email != $1", SYSTEM_EMAIL)

    created: list[tuple[str, str, str]] = []
    for email, env_key, name, role, org, iid in ACCOUNTS:
        pw = os.environ.get(env_key) or _strong_password()
        await execute(
            "INSERT INTO users (email, password_hash, full_name, role, organization, "
            "institution_id, is_active, email_verified) "
            "VALUES ($1,$2,$3,$4,$5,$6,TRUE,TRUE)",
            email, hash_password(pw), name, role, org, iid,
        )
        created.append((role, email, pw))

    await close_db_pool()

    print("ACCOUNTS_CREATED — store these now (they are not saved anywhere):")
    print("-" * 64)
    for role, email, pw in created:
        print(f"  {role:<11} {email:<28} {pw}")
    print("-" * 64)


if __name__ == "__main__":
    asyncio.run(main())
