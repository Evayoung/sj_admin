"""Supabase-backed client feedback, testimonials, and complaints."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _client():
    return get_service_client() if has_supabase() else None


def create_feedback(data: dict[str, Any]) -> dict[str, Any] | None:
    """Create feedback only when Supabase confirms the insert."""
    client = _client()
    if not client:
        return None
    kind = str(data.get("kind", "review")).lower()
    is_review = kind == "review"
    entry: dict[str, Any] = {
        "kind": kind,
        "customer_name": str(data.get("customer_name") or "Valued Client").strip(),
        "customer_phone": str(data.get("customer_phone") or "").strip(),
        "customer_email": str(data.get("customer_email") or "").strip(),
        "rating": int(data.get("rating") or 5) if is_review else 0,
        "project_category": str(data.get("project_category") or "General Interior Furnishing").strip(),
        "location_tag": str(data.get("location_tag") or "Ilorin, Kwara State").strip(),
        "message": str(data.get("message") or "").strip(),
        "order_ref": str(data.get("order_ref") or "").strip(),
        "complaint_type": str(data.get("complaint_type") or ("Review" if is_review else "General Inquiry")).strip(),
        "urgency": str(data.get("urgency") or "normal").strip(),
        "status": "pending" if is_review else "open",
        "is_published": False,
        "assigned_to": str(data.get("assigned_to") or ""),
        "resolution_notes": "",
    }
    try:
        result = client.table("client_feedback").insert(entry).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def get_all_feedback(kind: str = "all", status: str = "all") -> list[dict[str, Any]]:
    """Retrieve persisted feedback filtered by kind and status."""
    client = _client()
    if not client:
        return []
    try:
        query = client.table("client_feedback").select("*").order("created_at", desc=True)
        if kind != "all":
            query = query.eq("kind", kind)
        if status != "all":
            query = query.eq("status", status)
        return getattr(query.execute(), "data", []) or []
    except Exception:
        return []


def get_feedback_by_id(fb_id: str) -> dict[str, Any] | None:
    """Find persisted feedback by ID."""
    client = _client()
    if not client:
        return None
    try:
        result = client.table("client_feedback").select("*").eq("id", fb_id).execute()
        rows = getattr(result, "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def _update_feedback(fb_id: str, updates: dict[str, Any], *, reviews_only: bool = False) -> dict[str, Any] | None:
    client = _client()
    if not client:
        return None
    try:
        query = client.table("client_feedback").update(updates).eq("id", fb_id)
        if reviews_only:
            query = query.eq("kind", "review")
        rows = getattr(query.execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def toggle_publish_testimonial(fb_id: str) -> dict[str, Any] | None:
    """Toggle publication for a persisted review."""
    current = get_feedback_by_id(fb_id)
    if not current or current.get("kind") != "review":
        return None
    published = not bool(current.get("is_published", False))
    return _update_feedback(fb_id, {
        "is_published": published,
        "status": "published" if published else "pending",
    }, reviews_only=True)


def update_complaint_status(
    fb_id: str,
    status: str,
    resolution_notes: str = "",
    assigned_to: str = "",
) -> dict[str, Any] | None:
    """Update a complaint and optional resolution/assignment fields."""
    updates: dict[str, Any] = {"status": status}
    updates["resolution_notes"] = resolution_notes
    updates["assigned_to"] = assigned_to
    if status == "resolved":
        updates["resolved_at"] = datetime.now(timezone.utc).isoformat()
    else:
        updates["resolved_at"] = None
    return _update_feedback(fb_id, updates)


def get_published_testimonials() -> list[dict[str, Any]]:
    """Return persisted published reviews formatted for the storefront."""
    client = _client()
    if not client:
        return []
    try:
        result = client.table("client_feedback").select("*").eq("kind", "review").eq(
            "is_published", True
        ).order("created_at", desc=True).execute()
        reviews = getattr(result, "data", []) or []
    except Exception:
        return []
    return [{
        "name": row.get("customer_name") or "Valued Client",
        "role": f"{row.get('location_tag', 'Kwara State')} · {row.get('project_category', 'Interior Styling')}",
        "text": row.get("message", ""),
        "rating": row.get("rating", 5),
    } for row in reviews]
