"""Persistent admin authentication and recovery operations."""
from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from app.infrastructure.supabase_client import get_service_client, has_supabase

MAX_ADMIN_ACCOUNTS = 2


def _hash_password(password: str) -> str:
    from argon2 import PasswordHasher
    return PasswordHasher().hash(password)


def _verify_password_hash(password: str, stored_hash: str) -> bool:
    if not stored_hash or not stored_hash.startswith("$argon2"):
        return False
    try:
        from argon2 import PasswordHasher
        from argon2.exceptions import VerifyMismatchError, VerificationError
        PasswordHasher().verify(stored_hash, password)
        return True
    except (VerifyMismatchError, VerificationError, ValueError):
        return False


def _client():
    return get_service_client() if has_supabase() else None


def get_admin_user_count() -> int:
    client = _client()
    if not client:
        return 0
    try:
        result = client.table("admin_users").select("id", count="exact").eq("is_active", True).execute()
        return int(getattr(result, "count", 0) or 0)
    except Exception:
        return 0


def can_create_admin_user() -> bool:
    return get_admin_user_count() < MAX_ADMIN_ACCOUNTS


def get_admin_users() -> list[dict[str, Any]]:
    client = _client()
    if not client:
        return []
    try:
        return getattr(client.table("admin_users").select(
            "id, username, email, full_name, is_active, last_login_at, created_at"
        ).order("created_at").limit(MAX_ADMIN_ACCOUNTS).execute(), "data", []) or []
    except Exception:
        return []


def get_admin_user_by_id(user_id: str) -> dict[str, Any] | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("admin_users").select("*").eq("id", user_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def get_admin_user_by_email(email: str) -> dict[str, Any] | None:
    email = (email or "").strip().lower()
    client = _client()
    if not client or not email:
        return None
    try:
        rows = getattr(client.table("admin_users").select("*").ilike("email", email).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def verify_login(identifier: str, password: str) -> dict[str, Any] | None:
    clean_id = (identifier or "").strip().lower()
    client = _client()
    if not client or not clean_id or not password:
        return None
    try:
        users = getattr(client.table("admin_users").select("*").eq("username", clean_id).eq(
            "is_active", True
        ).execute(), "data", []) or []
        if not users and "@" in clean_id:
            users = getattr(client.table("admin_users").select("*").ilike("email", clean_id).eq(
                "is_active", True
            ).execute(), "data", []) or []
        if not users or not _verify_password_hash(password, users[0].get("password_hash", "")):
            return None
        user = users[0]
        changed = client.table("admin_users").update({
            "last_login_at": datetime.now(timezone.utc).isoformat()
        }).eq("id", user["id"]).execute()
        if not getattr(changed, "data", []):
            return None
        return user
    except Exception:
        return None


def create_password_reset_token(email: str) -> tuple[bool, str, str]:
    user = get_admin_user_by_email(email)
    client = _client()
    if not user or not client:
        return False, "Password recovery is unavailable. Contact an administrator.", ""
    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
    expires = datetime.now(timezone.utc) + timedelta(minutes=60)
    try:
        rows = getattr(client.table("admin_users").update({
            "reset_token_hash": token_hash,
            "reset_token_expires_at": expires.isoformat(),
        }).eq("id", user["id"]).execute(), "data", []) or []
        if rows:
            return True, f"Recovery instructions generated for {user.get('full_name', email)}.", token
    except Exception:
        pass
    return False, "Could not save password recovery request.", ""


def verify_reset_token(token: str) -> dict[str, Any] | None:
    token_hash = hashlib.sha256((token or "").strip().encode("utf-8")).hexdigest()
    client = _client()
    if not client or not token:
        return None
    try:
        rows = getattr(client.table("admin_users").select("*").eq(
            "reset_token_hash", token_hash
        ).gt("reset_token_expires_at", datetime.now(timezone.utc).isoformat()).eq(
            "is_active", True
        ).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def revoke_password_reset_token(token: str) -> bool:
    client = _client()
    if not client or not token:
        return False
    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    try:
        rows = getattr(client.table("admin_users").update({
            "reset_token_hash": None,
            "reset_token_expires_at": None,
        }).eq("reset_token_hash", token_hash).execute(), "data", []) or []
        return bool(rows)
    except Exception:
        return False
def reset_password_with_token(token: str, new_password: str) -> tuple[bool, str]:
    if len(new_password) < 12:
        return False, "Password must be at least 12 characters long."
    client = _client()
    user = verify_reset_token(token)
    if not client or not user:
        return False, "This password reset link is invalid or has expired. Please request a new one."
    token_hash = hashlib.sha256(token.strip().encode("utf-8")).hexdigest()
    try:
        rows = getattr(client.table("admin_users").update({
            "password_hash": _hash_password(new_password),
            "reset_token_hash": None,
            "reset_token_expires_at": None,
        }).eq("id", user["id"]).eq("reset_token_hash", token_hash).gt(
            "reset_token_expires_at", datetime.now(timezone.utc).isoformat()
        ).execute(), "data", []) or []
        if rows:
            return True, "Password updated. You can now sign in."
    except Exception:
        pass
    return False, "Password reset failed. Please request a new link."


def update_sister_profile(user_id: str, full_name: str, email: str, new_password: str = "") -> tuple[bool, str]:
    clean_email = (email or "").strip().lower()
    if not full_name.strip() or "@" not in clean_email:
        return False, "A name and valid personal email address are required."
    client = _client()
    if not client:
        return False, "Could not save profile because the database is unavailable."
    if new_password and len(new_password) < 12:
        return False, "New password must be at least 12 characters long."
    try:
        duplicate = getattr(client.table("admin_users").select("id").ilike("email", clean_email).neq(
            "id", user_id
        ).execute(), "data", []) or []
        if duplicate:
            return False, "This email is already in use by another administrator."
        payload: dict[str, Any] = {"full_name": full_name.strip(), "email": clean_email}
        if new_password:
            payload["password_hash"] = _hash_password(new_password)
        rows = getattr(client.table("admin_users").update(payload).eq("id", user_id).execute(), "data", []) or []
        if rows:
            return True, f"Account profile for {full_name} updated successfully."
    except Exception:
        pass
    return False, "Could not save profile. Check the database and email address."
