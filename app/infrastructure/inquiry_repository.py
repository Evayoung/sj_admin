"""Supabase-backed inquiry operations."""

from __future__ import annotations

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _client():
    return get_service_client() if has_supabase() else None


def get_all_inquiries(status: str = "") -> list[dict]:
    """Fetch persisted inquiries, optionally filtered by status."""
    client = _client()
    if not client:
        return []
    try:
        query = client.table("inquiries").select("*")
        if status and status != "all":
            query = query.eq("status", status)
        result = query.order("created_at", desc=True).execute()
        return getattr(result, "data", []) or []
    except Exception:
        return []


def get_inquiry_by_id(inquiry_id: str) -> dict | None:
    """Fetch a persisted inquiry by ID."""
    client = _client()
    if not client:
        return None
    try:
        result = client.table("inquiries").select("*").eq("id", inquiry_id).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def update_inquiry_status(inquiry_id: str, status: str, notes: str = "") -> dict | None:
    """Update inquiry status and notes only when persistence succeeds."""
    client = _client()
    if not client:
        return None
    try:
        data = {"status": status}
        data["notes"] = notes
        result = client.table("inquiries").update(data).eq("id", inquiry_id).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None
