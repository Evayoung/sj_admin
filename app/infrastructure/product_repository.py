"""Supabase-backed product CRUD."""
from __future__ import annotations

import logging
from datetime import datetime, timezone

from app.infrastructure.supabase_client import get_service_client, has_supabase

logger = logging.getLogger(__name__)


def _client():
    return get_service_client() if has_supabase() else None


def get_all_products(category_slug: str = "") -> list[dict]:
    client = _client()
    if not client:
        return []
    try:
        query = client.table("products").select("*")
        if category_slug and category_slug != "all":
            query = query.eq("category_slug", category_slug)
        return getattr(query.order("is_featured", desc=True).order("name").execute(), "data", []) or []
    except Exception:
        logger.exception("Could not list products from Supabase")
        return []


def products_for_category_lookup(category_slug: str) -> list[dict] | None:
    """Return matching products, or None when the lookup could not be trusted."""
    client = _client()
    if not client:
        return None
    try:
        result = client.table("products").select("id,category_slug").eq("category_slug", category_slug).execute()
        rows = getattr(result, "data", None)
        return rows if isinstance(rows, list) else None
    except Exception:
        return None


def get_product_by_id(product_id: str) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("products").select("*").eq("id", product_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def create_product(data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("products").insert(dict(data)).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def update_product(product_id: str, data: dict) -> dict | None:
    client = _client()
    if not client:
        return None
    try:
        rows = getattr(client.table("products").update({**data, "updated_at": datetime.now(timezone.utc).isoformat()}).eq("id", product_id).execute(), "data", []) or []
        return rows[0] if rows else None
    except Exception:
        return None


def delete_product(product_id: str) -> bool:
    client = _client()
    if not client:
        return False
    try:
        return bool(getattr(client.table("products").delete().eq("id", product_id).execute(), "data", []) or [])
    except Exception:
        return False
