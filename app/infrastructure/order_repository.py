"""Supabase-backed order operations."""

from __future__ import annotations

from datetime import datetime
import secrets
import uuid

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _client():
    return get_service_client() if has_supabase() else None


def generate_order_number() -> str:
    """Generate a low-collision display order number for public lookup."""
    now = datetime.now()
    rand_seq = f"{secrets.randbelow(90_000_000) + 10_000_000}"
    return f"SJ-{now.year}-{rand_seq}"


def get_all_orders(status: str = "") -> list[dict]:
    """Fetch persisted orders, optionally filtered by status."""
    client = _client()
    if not client:
        return []
    try:
        query = client.table("orders").select("*")
        if status and status != "all":
            query = query.eq("status", status)
        result = query.order("created_at", desc=True).execute()
        return getattr(result, "data", []) or []
    except Exception:
        return []


def get_order_by_id(order_id: str) -> dict | None:
    """Fetch a persisted order by ID."""
    client = _client()
    if not client:
        return None
    try:
        result = client.table("orders").select("*").eq("id", order_id).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def create_order(data: dict) -> dict | None:
    """Create an order in Supabase; return None if it was not persisted."""
    client = _client()
    if not client:
        return None
    payload = dict(data)
    payload["order_number"] = payload.get("order_number") or generate_order_number()
    raw_id = payload.get("id")
    if not raw_id or str(raw_id).startswith("ord-"):
        payload["id"] = str(uuid.uuid4())
    payload["created_at"] = payload.get("created_at") or datetime.now().isoformat()
    try:
        result = client.table("orders").insert(payload).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def update_order(order_id: str, data: dict) -> dict | None:
    """Update a persisted order and return the changed row."""
    client = _client()
    if not client:
        return None
    try:
        result = client.table("orders").update(data).eq("id", order_id).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def delete_order(order_id: str) -> bool:
    """Delete an order; return True only when a row was deleted."""
    client = _client()
    if not client:
        return False
    try:
        result = client.table("orders").delete().eq("id", order_id).execute()
        return bool(getattr(result, "data", []) or [])
    except Exception:
        return False


def update_order_status(order_id: str, status: str, notes: str = "") -> dict | None:
    """Update order status and notes, including clearing previously saved notes."""
    return update_order(order_id, {"status": status, "notes": notes})
