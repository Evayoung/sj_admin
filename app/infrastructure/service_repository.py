"""Supabase-backed service CRUD."""
from __future__ import annotations

from datetime import datetime, timezone

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _client():
    return get_service_client() if has_supabase() else None


def get_all_services() -> list[dict]:
    client = _client()
    if not client:
        return []
    try:
        return getattr(client.table("services").select("*").order("sort_order").execute(), "data", []) or []
    except Exception:
        return []


def get_service_by_id(service_id: str) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("services").select("*").eq("id", service_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def create_service(data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("services").insert(dict(data)).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def update_service(service_id: str, data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("services").update({**data, "updated_at": datetime.now(timezone.utc).isoformat()}).eq("id", service_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def delete_service(service_id: str) -> bool:
    client = _client()
    if not client:
        return False
    try:
        return bool(getattr(client.table("services").delete().eq("id", service_id).execute(), "data", []) or [])
    except Exception:
        return False
