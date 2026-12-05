"""Document repository — CRUD and calculations for proposals, quotations, invoices, and receipts."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any
import uuid
import secrets

from app.infrastructure.supabase_client import get_service_client, has_supabase


def _atomic_document_result(response: Any) -> dict | None:
    """Normalize the JSON returned by the atomic document database functions."""
    data = getattr(response, "data", None)
    if isinstance(data, list):
        data = data[0] if data else None
    if isinstance(data, str):
        import json
        try:
            data = json.loads(data)
        except (TypeError, ValueError):
            return None
    if not isinstance(data, dict):
        return None
    if "document" not in data:
        nested = data.get("create_document_with_items") or data.get("update_document_with_items")
        data = nested if isinstance(nested, dict) else data
    document = data.get("document")
    if not isinstance(document, dict):
        return None
    document["document_items"] = data.get("document_items", []) or []
    # jsonb_populate_record can explicitly assign NULL over SQL column defaults.
    # Keep older rows and RPC responses safe for the editor and portal.
    document["amount_paid"] = document.get("amount_paid") or 0
    document["balance_due"] = document.get("balance_due") or 0
    document["currency"] = document.get("currency") or "NGN"
    document["payment_claimed"] = bool(document.get("payment_claimed"))
    document["view_count"] = document.get("view_count") or 0
    document["comments"] = document.get("comments") or []
    return document


def generate_document_number(kind: str = "proposal") -> str:
    """Generate a low-collision document reference, e.g. QTN-2026-12345678."""
    prefix_map = {
        "proposal": "PRO",
        "quotation": "QTN",
        "invoice": "INV",
        "receipt": "REC",
    }
    prefix = prefix_map.get(kind.lower(), "DOC")
    year = datetime.now().year
    rand_seq = f"{secrets.randbelow(90_000_000) + 10_000_000}"
    return f"{prefix}-{year}-{rand_seq}"


def get_all_documents(kind: str = "", status: str = "") -> list[dict]:
    """Fetch all documents, optionally filtered by kind and status."""
    if not has_supabase():
        return []
    client = get_service_client()
    if not client:
        return []
    try:
        query = client.table("documents").select("*, document_items(*)")
        if kind and kind != "all":
            query = query.eq("kind", kind)
        if status and status != "all":
            query = query.eq("status", status)
        result = query.order("created_at", desc=True).execute()
        return getattr(result, "data", []) or []
    except Exception:
        return []


def get_document_by_id(doc_id: str) -> dict | None:
    """Fetch a single document with its items by ID."""
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    try:
        result = client.table("documents").select("*, document_items(*)").eq("id", doc_id).execute()
        rows = getattr(result, "data", [])
        if rows:
            return rows[0]
    except Exception:
        return None
    return None


def get_document_by_token(token: str) -> dict | None:
    """Fetch document for client portal by access token."""
    if not token or not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    try:
        result = client.table("documents").select("*, document_items(*)").eq("access_token", token).execute()
        rows = getattr(result, "data", [])
        if not rows:
            return None
        row = rows[0]
        expires_at = row.get("access_token_expires_at")
        if row.get("access_token_revoked_at") or not expires_at:
            return None
        try:
            expiry = datetime.fromisoformat(str(expires_at).replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                expiry = expiry.replace(tzinfo=timezone.utc)
            if expiry <= datetime.now(timezone.utc):
                return None
        except (TypeError, ValueError):
            return None
        return row
    except Exception:
        return None


def revoke_document_access(doc_id: str) -> dict | None:
    """Revoke a customer portal token without deleting the document."""
    return _update_persisted_document(doc_id, {
        "access_token_revoked_at": datetime.now(timezone.utc).isoformat(),
    })


def regenerate_document_access_token(doc_id: str, valid_days: int = 30) -> dict | None:
    """Rotate portal access after verifying the target document exists."""
    if not get_document_by_id(doc_id):
        return None
    return _update_persisted_document(doc_id, {
        "access_token": secrets.token_urlsafe(32),
        "access_token_expires_at": (
            datetime.now(timezone.utc) + timedelta(days=max(1, min(valid_days, 365)))
        ).isoformat(),
        "access_token_revoked_at": None,
    })


def _update_persisted_document(doc_id: str, updates: dict[str, Any]) -> dict | None:
    """Return the updated database row; never present an in-memory write as saved."""
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    try:
        result = client.table("documents").update(updates).eq("id", doc_id).execute()
        rows = getattr(result, "data", [])
        if rows:
            row = rows[0]
            items = client.table("document_items").select("*").eq("document_id", doc_id).order("sort_order").execute()
            row["document_items"] = getattr(items, "data", []) or []
            return row
    except Exception:
        return None
    return None



def record_document_view(token: str) -> dict | None:
    """Track client visits to document portal."""
    doc = get_document_by_token(token)
    if not doc:
        return None

    views = int(doc.get("view_count") or 0) + 1
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    updates = {"view_count": views, "viewed_at": now_str}
    if doc.get("status") in ["draft", "sent"]:
        updates["status"] = "viewed"
    return _update_persisted_document(str(doc["id"]), updates)


def record_client_decision(token: str, decision: str, notes: str = "") -> dict | None:
    """Record client acceptance, rejection, or revision request."""
    doc = get_document_by_token(token)
    if not doc:
        return None

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    norm_decision = decision.lower().strip()
    if norm_decision in {"accepted", "approved"}:
        new_status = "accepted"
    elif norm_decision in {"declined", "rejected"}:
        new_status = "declined"
    else:
        new_status = "revision_requested"

    if norm_decision not in {"accepted", "approved", "declined", "rejected", "revision_requested", "revision"}:
        return None
    return _update_persisted_document(str(doc["id"]), {
        "client_decision": norm_decision,
        "client_decision_at": now_str,
        "client_notes": notes,
        "status": new_status,
    })


def add_document_comment(token: str, author_name: str, message: str) -> dict | None:
    """Add a question or comment to the document thread."""
    doc = get_document_by_token(token)
    if not doc:
        return None

    comments = doc.get("comments") or []
    if isinstance(comments, str):
        import json
        try: comments = json.loads(comments)
        except Exception: comments = []

    new_entry = {
        "id": str(uuid.uuid4())[:8],
        "author": author_name.strip() or "Client",
        "message": message.strip(),
        "created_at": datetime.now().strftime("%b %d, %Y %I:%M %p"),
    }
    comments.append(new_entry)
    return _update_persisted_document(str(doc["id"]), {"comments": comments})


def record_client_payment_claim(token: str, payment_method: str = "Bank Transfer", payment_reference: str = "", notes: str = "") -> dict | None:
    """Record that client submitted a payment confirmation claim on their invoice."""
    doc = get_document_by_token(token)
    if not doc:
        return None

    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if doc.get("kind") != "invoice":
        return None
    client_notes = f"Payment confirmation claimed on {now_str}. Ref: {payment_reference}. Notes: {notes}"
    return _update_persisted_document(str(doc["id"]), {
        "payment_claimed": True,
        "payment_method": payment_method,
        "payment_reference": payment_reference,
        "client_notes": client_notes,
        "status": "payment_pending",
    })


def convert_invoice_to_receipt(invoice_id: str, amount_paid: float | None = None, payment_method: str = "Bank Transfer", payment_reference: str = "") -> dict | None:
    """Record a payment receipt and update the invoice's paid or partial status."""
    invoice = get_document_by_id(invoice_id)
    if not invoice:
        return None

    tot = float(invoice.get("total_amount") or 0)
    paid = float(amount_paid) if amount_paid is not None else tot
    previous_paid = float(invoice.get("amount_paid") or 0)
    if paid <= 0 or paid > max(0.0, tot - previous_paid):
        return None
    invoice_balance = max(0.0, tot - previous_paid - paid)
    now_str = datetime.now().strftime("%b %d, %Y")

    receipt_data = {
        "kind": "receipt",
        "document_number": generate_document_number("receipt"),
        "customer_name": invoice.get("customer_name", "Valued Client"),
        "customer_phone": invoice.get("customer_phone", ""),
        "customer_email": invoice.get("customer_email", ""),
        "title": f"Payment Receipt for {invoice.get('title', 'Interior Furnishing')}",
        "terms": "Thank you for your payment! Goods supplied and services rendered remain the high standard of SJ Interior Deco & Beddings.",
        "notes": f"Payment received via {payment_method}. Reference: {payment_reference or 'N/A'}. Date: {now_str}.",
        "status": "paid",
        "total_amount": paid,
        "amount_paid": paid,
        "balance_due": 0,
        "payment_method": payment_method,
        "payment_reference": payment_reference,
        "payment_date": now_str,
        "related_invoice_id": invoice_id,
        "currency": invoice.get("currency", "NGN"),
    }

    # Extract invoice items
    items = invoice.get("document_items", []) or []
    receipt_items = [
        {
            "category_group": it.get("category_group", ""),
            "description": it.get("description", "Item"),
            "specification": it.get("specification", ""),
            "quantity": float(it.get("quantity", 1)),
            "unit_price": float(it.get("unit_price", 0)),
            "unit_label": it.get("unit_label", ""),
        }
        for it in items
    ]

    receipt = create_document(receipt_data, items=receipt_items)

    # Receipts record this payment; the invoice tracks cumulative payments.
    update_document(invoice_id, {
        "amount_paid": previous_paid + paid,
        "balance_due": invoice_balance,
        "status": "paid" if invoice_balance == 0 else "partially_paid",
    })
    return receipt


def create_document(doc_data: dict, items: list[dict] | None = None) -> dict | None:
    """Create a document and associated line items."""
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None

    if not doc_data.get("document_number"):
        doc_data["document_number"] = generate_document_number(doc_data.get("kind", "proposal"))
    if not doc_data.get("access_token"):
        doc_data["access_token"] = secrets.token_urlsafe(32)
    doc_data["access_token_expires_at"] = (
        datetime.now(timezone.utc) + timedelta(days=30)
    ).isoformat()
    doc_data["access_token_revoked_at"] = None

    items = items or []
    total_amount = sum(float(it.get("quantity", 1)) * float(it.get("unit_price", 0)) for it in items)
    doc_data["total_amount"] = total_amount
    amount_paid = doc_data.get("amount_paid")
    amount_paid = float(amount_paid) if amount_paid is not None else 0.0
    doc_data["amount_paid"] = amount_paid
    doc_data["balance_due"] = (
        float(doc_data["balance_due"])
        if doc_data.get("balance_due") is not None
        else max(0.0, total_amount - amount_paid)
    )
    doc_data["currency"] = doc_data.get("currency") or "NGN"
    if doc_data.get("payment_claimed") is None:
        doc_data["payment_claimed"] = False
    if doc_data.get("view_count") is None:
        doc_data["view_count"] = 0
    if doc_data.get("comments") is None:
        doc_data["comments"] = []

    raw_id = doc_data.get("id")
    if not raw_id or raw_id.startswith("doc-"):
        doc_id = str(uuid.uuid4())
    else:
        doc_id = raw_id
    doc_data["id"] = doc_id
    doc_data["created_at"] = doc_data.get("created_at") or datetime.now().isoformat()
    doc_data["document_items"] = items
    doc_data.setdefault("view_count", 0)
    doc_data.setdefault("comments", [])

    try:
        db_data = {k: v for k, v in doc_data.items() if k != "document_items"}
        response = client.rpc("create_document_with_items", {
            "p_document": db_data,
            "p_items": items,
        }).execute()
        return _atomic_document_result(response)
    except Exception:
        return None


def update_document(doc_id: str, doc_data: dict, items: list[dict] | None = None) -> dict | None:
    """Update document header and replace line items if provided."""
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    existing = get_document_by_id(doc_id)
    if not existing:
        return create_document(doc_data, items=items)

    if items is not None:
        total_amount = sum(float(it.get("quantity", 1)) * float(it.get("unit_price", 0)) for it in items)
        doc_data["total_amount"] = total_amount
    try:
        db_data = {k: v for k, v in doc_data.items() if k != "document_items"}
        if items is not None:
            amount_paid = db_data.get("amount_paid", existing.get("amount_paid")) or 0
            total_amount = db_data.get("total_amount", existing.get("total_amount")) or 0
            db_data["amount_paid"] = amount_paid
            db_data["balance_due"] = (
                db_data.get("balance_due", existing.get("balance_due"))
                if db_data.get("balance_due", existing.get("balance_due")) is not None
                else max(0.0, float(total_amount) - float(amount_paid))
            )
            db_data["currency"] = db_data.get("currency") or existing.get("currency") or "NGN"
            db_data["payment_claimed"] = bool(
                db_data.get("payment_claimed", existing.get("payment_claimed"))
            )
            db_data["view_count"] = db_data.get("view_count", existing.get("view_count")) or 0
            db_data["comments"] = db_data.get("comments", existing.get("comments")) or []
            response = client.rpc("update_document_with_items", {
                "p_document_id": doc_id,
                "p_document": db_data,
                "p_items": items,
            }).execute()
            return _atomic_document_result(response)

        response = client.table("documents").update(db_data).eq("id", doc_id).execute()
        rows = getattr(response, "data", [])
        if not rows:
            return None
        rows[0]["document_items"] = existing.get("document_items", [])
        return rows[0]
    except Exception:
        return None


def delete_document(doc_id: str) -> bool:
    """Delete a document and its cascade items."""
    if not has_supabase():
        return False
    client = get_service_client()
    if not client:
        return False
    try:
        result = client.table("documents").delete().eq("id", doc_id).execute()
        return bool(getattr(result, "data", []))
    except Exception:
        return False


def update_document_status(doc_id: str, status: str) -> dict | None:
    """Quick update of document status."""
    return _update_persisted_document(doc_id, {"status": status})


def get_official_sample_items() -> list[dict]:
    """Return default template line items matching the official SJ Interiors 6-category quotation sample."""
    return [

        # Division 1: SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Yards of Curtain", "specification": "18 Yards total @ ₦5,000 per yard", "quantity": 18, "unit_price": 5000, "unit_label": "₦5,000.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Yards of Tape", "specification": "Curtain Pleating Tape (18 Yards @ ₦300/yd)", "quantity": 18, "unit_price": 300, "unit_label": "₦300.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Yards of Inner Sheer", "specification": "Inner Sheer Fabric (9 Yards @ ₦2,100/yd)", "quantity": 9, "unit_price": 2100, "unit_label": "₦2,100.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Bronze Pole", "specification": "Heavy Duty Bronze Rods (2 Units @ ₦13,500/unit)", "quantity": 2, "unit_price": 13500, "unit_label": "₦13,500.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Extra Accessories", "specification": "Finials, Brackets & Wall Hardware (4 Sets @ ₦6,500/set)", "quantity": 4, "unit_price": 6500, "unit_label": "₦6,500.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Pairs of Tie Back", "specification": "Decorative Holdbacks (3 Pairs @ ₦10,000/pair)", "quantity": 3, "unit_price": 10000, "unit_label": "₦10,000.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Black Pole", "specification": "Secondary Black Curtain Pole (1.5 Rods @ ₦3,000/rod)", "quantity": 1.5, "unit_price": 3000, "unit_label": "₦3,000.00"},
        {"category_group": "1. SITTING ROOM CURTAINS (3 WINDOWS ESTIMATION)", "description": "Sewing & Tailoring", "specification": "Custom Stitching & Finishing Workmanship", "quantity": 1, "unit_price": 14000, "unit_label": "₦14,000.00"},

        # Division 2: BEDROOM CURTAINS
        {"category_group": "2. BEDROOM CURTAINS", "description": "Yards of Curtain", "specification": "Bedroom Curtain Fabric (24 Yards @ ₦3,500/yd)", "quantity": 24, "unit_price": 3500, "unit_label": "₦3,500.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Yards of Tape", "specification": "Bedroom Curtain Tape (24 Yards @ ₦300/yd)", "quantity": 24, "unit_price": 300, "unit_label": "₦300.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Curtain Rings", "specification": "Eyelet / Pole Rings (144 Pieces @ ₦130/pc)", "quantity": 144, "unit_price": 130, "unit_label": "₦130.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Inner Sheer Fabric", "specification": "Inner Lining Sheer (10 Yards @ ₦2,100/yd)", "quantity": 10, "unit_price": 2100, "unit_label": "₦2,100.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Black Pole", "specification": "Curtain Rods for Bedrooms (4 Units @ ₦3,000/unit)", "quantity": 4, "unit_price": 3000, "unit_label": "₦3,000.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Tie Backs", "specification": "Curtain Tie Backs (4 Pairs @ ₦10,000/pair)", "quantity": 4, "unit_price": 10000, "unit_label": "₦10,000.00"},
        {"category_group": "2. BEDROOM CURTAINS", "description": "Sewing & Tailoring", "specification": "Custom Bedroom Sewing Workmanship", "quantity": 1, "unit_price": 7000, "unit_label": "₦7,000.00"},

        # Division 3: INTERIOR DECOR & BLINDS
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Kitchen Window Blind", "specification": "Window Blind Fitting for Kitchen (1 Window)", "quantity": 1, "unit_price": 26000, "unit_label": "₦26,000.00"},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Wall Frames", "specification": "Decorative Wall Art Framing Set", "quantity": 1, "unit_price": 50000, "unit_label": "₦50,000.00"},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Chandeliers (2 Units)", "specification": "Living Room (₦40,000) + Dining Room (₦52,000)", "quantity": 2, "unit_price": 46000, "unit_label": "Var."},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Indoor Decorative Plants", "specification": "Potted Plants (₦65,000 + ₦60,000 + ₦69,000)", "quantity": 3, "unit_price": 64666.67, "unit_label": "Var."},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Decorative Wall Mirrors", "specification": "Wall Mirrors (₦25,000 + ₦35,000)", "quantity": 2, "unit_price": 30000, "unit_label": "Var."},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Welcome Doormat", "specification": "Main Entrance Floor Mat", "quantity": 1, "unit_price": 15000, "unit_label": "₦15,000.00"},
        {"category_group": "3. INTERIOR DECOR & BLINDS", "description": "Room Mat", "specification": "Bedroom Accent Floor Mat", "quantity": 1, "unit_price": 14000, "unit_label": "₦14,000.00"},

        # Division 4: BEDROOM & BEDDING
        {"category_group": "4. BEDROOM & BEDDING", "description": "Mattress (6x6 Bed Size)", "specification": "King Size High-Density Mattress", "quantity": 1, "unit_price": 155000, "unit_label": "₦155,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Mattress (4x6 Bed Size)", "specification": "Double Size High-Density Mattress", "quantity": 1, "unit_price": 95000, "unit_label": "₦95,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Bedsheets (6x6 Bed Size)", "specification": "2 Sets @ ₦8,500 each", "quantity": 2, "unit_price": 8500, "unit_label": "₦8,500.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Bedsheets (4x6 Bed Size)", "specification": "2 Sets @ ₦7,000 each", "quantity": 2, "unit_price": 7000, "unit_label": "₦7,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "White Duvet Set (6x6)", "specification": "6x6 King Size Luxury White Duvet Set", "quantity": 1, "unit_price": 35000, "unit_label": "₦35,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "White Duvet Set (4x6)", "specification": "4x6 Double Size Luxury White Duvet Set", "quantity": 1, "unit_price": 30000, "unit_label": "₦30,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Duvet Set (6x6)", "specification": "6x6 King Size Patterned Duvet Set", "quantity": 1, "unit_price": 25000, "unit_label": "₦25,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Duvet Set (4x6)", "specification": "4x6 Double Size Patterned Duvet Set", "quantity": 1, "unit_price": 21000, "unit_label": "₦21,000.00"},
        {"category_group": "4. BEDROOM & BEDDING", "description": "Pillows", "specification": "Standard Comfort Pillows (4 Units @ ₦4,000/pillow)", "quantity": 4, "unit_price": 4000, "unit_label": "₦4,000.00"},

        # Division 5: KITCHENWARE & UTENSILS
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Non-Stick Pot Set", "specification": "Premium Non-Stick Cookware Set", "quantity": 1, "unit_price": 160000, "unit_label": "₦160,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Burner Stove", "specification": "Kitchen Burner Appliance", "quantity": 1, "unit_price": 160000, "unit_label": "₦160,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Silver Spoon Set", "specification": "Complete Cutlery Set", "quantity": 1, "unit_price": 43000, "unit_label": "₦43,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Serving Tray", "specification": "Kitchen Serving Tray", "quantity": 1, "unit_price": 9000, "unit_label": "₦9,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Trash Can", "specification": "Kitchen Waste Bin", "quantity": 1, "unit_price": 60000, "unit_label": "₦60,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Wine Glass Set (A)", "specification": "Glassware Set 1", "quantity": 1, "unit_price": 25000, "unit_label": "₦25,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Water Glass Set", "specification": "Drinking Glassware Set", "quantity": 1, "unit_price": 23000, "unit_label": "₦23,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Wine Glass Set (B)", "specification": "Glassware Set 2", "quantity": 1, "unit_price": 18000, "unit_label": "₦18,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Set of Plates", "specification": "Complete Dinnerware Plate Set", "quantity": 1, "unit_price": 47000, "unit_label": "₦47,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Kitchen Spoon & Knife Set", "specification": "Chef Utensil Set", "quantity": 1, "unit_price": 35000, "unit_label": "₦35,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Water Dispenser", "specification": "Freestanding Water Dispenser", "quantity": 1, "unit_price": 160000, "unit_label": "₦160,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Water Heater", "specification": "Kitchen Water Heater Unit", "quantity": 1, "unit_price": 40000, "unit_label": "₦40,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Plate Rack", "specification": "Dish Drying & Storage Rack", "quantity": 1, "unit_price": 55000, "unit_label": "₦55,000.00"},
        {"category_group": "5. KITCHENWARE & UTENSILS", "description": "Kitchen Floor Mat", "specification": "Anti-Slip Mat", "quantity": 1, "unit_price": 12000, "unit_label": "₦12,000.00"},

        # Division 6: LOGISTICS & WORKMANSHIP
        {"category_group": "6. LOGISTICS & WORKMANSHIP", "description": "Logistics & Delivery", "specification": "Transportation & Delivery Fee", "quantity": 1, "unit_price": 20000, "unit_label": "₦20,000.00"},
        {"category_group": "6. LOGISTICS & WORKMANSHIP", "description": "Workmanship & Installation", "specification": "Assembly, Fitting & Installation Labor", "quantity": 1, "unit_price": 20000, "unit_label": "₦20,000.00"},
    ]

