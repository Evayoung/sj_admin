"""Supabase-backed category CRUD."""
from __future__ import annotations

from datetime import datetime, timezone

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _client():
    return get_service_client() if has_supabase() else None


def get_all_categories() -> list[dict]:
    client = _client()
    if not client:
        return []
    try:
        return getattr(client.table("categories").select("*").order("sort_order").execute(), "data", []) or []
    except Exception:
        return []


def get_category_by_id(category_id: str) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("categories").select("*").eq("id", category_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def create_category(data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("categories").insert(dict(data)).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def update_category(category_id: str, data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("categories").update({**data, "updated_at": datetime.now(timezone.utc).isoformat()}).eq("id", category_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def delete_category(category_id: str) -> bool:
    client = _client()
    if not client:
        return False
    try:
        return bool(getattr(client.table("categories").delete().eq("id", category_id).execute(), "data", []) or [])
    except Exception:
        return False
