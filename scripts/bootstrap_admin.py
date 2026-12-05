"""Create the first persistent administrator interactively.

Run from sj_admin after applying the admin schema migration:
    py scripts/bootstrap_admin.py
The script never prints or stores the supplied password in plaintext.
"""
from __future__ import annotations

import getpass
import base64
import json
import re
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.infrastructure.auth_repository import _hash_password, get_admin_user_count
from app.infrastructure.supabase_client import get_service_client, has_supabase


def _jwt_role(token: str) -> str | None:
    """Return the role claim for legacy JWT keys without exposing the key."""
    try:
        payload = token.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        return json.loads(base64.urlsafe_b64decode(payload)).get("role")
    except (IndexError, ValueError, json.JSONDecodeError, UnicodeDecodeError):
        # New-format Supabase secret keys are not JWTs; let the API validate them.
        return None


def main() -> int:
    if not has_supabase():
        print("Supabase service credentials are unavailable; no account was created.", file=sys.stderr)
        return 1
    from app.config import settings

    key_role = _jwt_role(settings.supabase_service_key)
    if key_role == "anon":
        print(
            "SUPABASE_SERVICE_KEY is an anon/publishable key. Replace it with the "
            "project's service_role/secret key in sj_admin/.env, then rerun this script. "
            "Do not grant anon access to admin_users.",
            file=sys.stderr,
        )
        return 1
    if key_role and key_role != "service_role":
        print(
            f"SUPABASE_SERVICE_KEY has role {key_role!r}; this script requires the "
            "service_role/secret key.",
            file=sys.stderr,
        )
        return 1

    username = input("Username: ").strip().lower()
    email = input("Email: ").strip().lower()
    full_name = input("Full name: ").strip()
    password = getpass.getpass("Password (12+ characters): ")
    confirmation = getpass.getpass("Confirm password: ")
    if not re.fullmatch(r"[a-z0-9_.-]{3,40}", username):
        print("Username must be 3-40 letters, numbers, dots, underscores, or hyphens.", file=sys.stderr)
        return 1
    if "@" not in email or not full_name or len(password) < 12 or password != confirmation:
        print("Enter a valid email/name and matching password of at least 12 characters.", file=sys.stderr)
        return 1

    client = get_service_client()
    try:
        existing = getattr(client.table("admin_users").select("id").or_(
            f"username.eq.{username},email.eq.{email}"
        ).execute(), "data", []) or []
        payload = {
            "username": username,
            "email": email,
            "full_name": full_name,
            "password_hash": _hash_password(password),
            "is_active": True,
        }
        if existing:
            result = client.table("admin_users").update(payload).eq("id", existing[0]["id"]).execute()
        else:
            if get_admin_user_count() >= 2:
                print("The maximum of two active administrators already exists.", file=sys.stderr)
                return 1
            result = client.table("admin_users").insert({"id": str(uuid.uuid4()), **payload}).execute()
        if not getattr(result, "data", []):
            print("Supabase did not confirm account creation.", file=sys.stderr)
            return 1
    except Exception as exc:
        print(f"Could not create administrator: {exc}", file=sys.stderr)
        return 1
    print(f"Administrator {username} created.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
