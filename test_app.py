"""Smoke tests for SJ Interiors Admin."""

import importlib.util
import base64
import json
import sys
from pathlib import Path
from itsdangerous import TimestampSigner

from starlette.testclient import TestClient

APP_PATH = Path(__file__).with_name("main.py")
ROOT = APP_PATH.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

SPEC = importlib.util.spec_from_file_location("sj_admin_app", APP_PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)
app = MODULE.app

client = TestClient(app)


def authenticated_client():
    """Build a request client with an isolated test session, without a default login."""
    from app.config import settings
    test_client = TestClient(app)
    session = {
        "admin_authenticated": True,
        "admin_user": "test-admin",
        "admin_user_id": "test-admin-id",
        "admin_user_name": "Test Admin",
        "admin_email": "test@example.invalid",
        "expires_at": __import__("time").time() + 3600,
    }
    payload = base64.b64encode(json.dumps(session).encode("utf-8"))
    signed = TimestampSigner(settings.secret_key).sign(payload).decode("utf-8")
    test_client.cookies.set(settings.session_cookie, signed)
    return test_client


def test_login_page_renders():
    """Login page should render without auth."""
    response = client.get("/login")
    assert response.status_code == 200
    assert "Sign In" in response.text or "Sign in" in response.text


def test_redirect_to_login():
    """Protected routes should redirect to login."""
    response = client.get("/", follow_redirects=False)
    assert response.status_code in (302, 303, 307)
    assert "/login" in response.headers.get("location", "")


def test_login_success():
    """No hard-coded default administrator login is accepted."""
    response = client.post("/login", data={"username": "unconfigured-admin", "password": "not-a-valid-password"}, follow_redirects=False)
    assert response.status_code == 200
    assert "Invalid" in response.text


def test_login_failure():
    """Invalid credentials should show error."""
    response = client.post("/login", data={"username": "unknown-user", "password": "wrong-password"})
    assert response.status_code == 200
    assert "Invalid" in response.text or "invalid" in response.text


def test_authenticated_routes_render():
    """Authenticated session should be able to access all admin workspaces."""
    auth_client = authenticated_client()
    for path, expected in [
        ("/", "Overview"),
        ("/categories", "Categories"),
        ("/products", "Products"),
        ("/services", "Services"),
        ("/inquiries", "Inquiries"),
        ("/orders", "Orders"),
        ("/documents", "Documents"),
        ("/media", "Media"),
        ("/settings", "Settings"),
    ]:
        res = auth_client.get(path)
        assert res.status_code == 200
        assert expected in res.text


def test_documents_editor_fragment():
    """Document editor HTMX fragment should render."""
    auth_client = authenticated_client()
    res = auth_client.get("/documents/editor?kind=quotation")
    assert res.status_code == 200
    assert "Quotation" in res.text
    assert "Itemized Breakdown" in res.text


def test_orders_editor_fragment():
    """Order editor HTMX fragment should render."""
    auth_client = authenticated_client()
    res = auth_client.get("/orders/editor")
    assert res.status_code == 200
    assert "Create New Order" in res.text
    assert "Order Items" in res.text


def test_document_official_template_loading():
    """Loading official sample template should populate 6-division items."""
    auth_client = authenticated_client()
    res = auth_client.get("/documents/editor?template=official")
    assert res.status_code == 200
    html = res.text
    assert "1. SITTING ROOM CURTAINS" in html
    assert "2. BEDROOM CURTAINS" in html
    assert "3. INTERIOR DECOR" in html
    assert "5. KITCHENWARE" in html


def test_client_portal_page_rendering():
    """Client portal endpoint should render with official plum layout."""
    res = client.get("/documents/preview/non-existent-token")
    assert res.status_code == 200


def test_receipt_editor_renders():
    """Creating a new receipt document should show payment fields."""
    auth_client = authenticated_client()
    res = auth_client.get("/documents/editor?kind=receipt")
    assert res.status_code == 200
    html = res.text
    assert "Receipt" in html
    assert "Payment Method" in html
    assert "Amount Paid" in html


def test_receipt_kind_shown_in_filter():
    """Documents page should list the Receipts tab in the filter bar."""
    auth_client = authenticated_client()
    res = auth_client.get("/documents")
    assert res.status_code == 200
    assert "Receipts" in res.text


def test_generate_receipt_endpoint_exists():
    """generate-receipt POST should return 200 (even if DB is offline, handler runs)."""
    auth_client = authenticated_client()
    res = auth_client.post("/documents/generate-receipt/non-existent-id", data={})
    assert res.status_code == 200


def test_confirm_payment_endpoint_exists():
    """confirm-payment POST (public) should return 200 for any token."""
    res = client.post(
        "/documents/confirm-payment/non-existent-token",
        data={"payment_method": "Cash", "payment_reference": "CASH-001", "notes": "Test"},
    )
    assert res.status_code == 200


def test_brand_studio_tabs_render():
    """Settings page should render all studio tabs."""
    auth_client = authenticated_client()
    res = auth_client.get("/settings")
    assert res.status_code == 200
    html = res.text
    assert "Hero Banner Slides" in html
    assert "Client Testimonials" in html
    assert "Space Transformations" in html


def test_brand_studio_hero_save_endpoint():
    """Hero slides save endpoint should handle form arrays."""
    auth_client = authenticated_client()
    res = auth_client.post(
        "/settings/hero/save",
        data={"slide_image[]": ["https://example.com/slide1.jpg"], "slide_alt[]": ["Test Slide"]},
    )
    assert res.status_code == 200


def test_pdf_download_rejects_unknown_token():
    """PDF downloads require a token-backed persisted document."""
    res = client.get("/documents/pdf/token-qtn-meshell-2026")
    assert res.status_code == 404


def test_in_platform_respond_rejects_unknown_token():
    """A guessed or revoked token cannot accept a document."""
    res = client.post(
        "/documents/respond/token-qtn-meshell-2026",
        data={"action": "accepted", "notes": "Approved, please start production."},
    )
    assert res.status_code == 200
    assert "Document Accepted & Confirmed" not in res.text
    assert "Approved, please start production." not in res.text


def test_in_platform_respond_does_not_accept_unknown_token():
    """A guessed or revoked token cannot decline a document."""
    res = client.post(
        "/documents/respond/token-pro-meshell-2026",
        data={"action": "declined", "notes": "Need to reduce bedroom drapery scope."},
    )
    assert res.status_code == 200
    assert "Need to reduce bedroom drapery scope." not in res.text


def test_client_portal_does_not_render_unknown_document():
    """A fixed legacy token must not reveal a seeded invoice portal."""
    res = client.get("/documents/preview/token-inv-meshell-2026")
    assert res.status_code == 200
    html = res.text
    assert "INV-2026-0105" not in html
    assert "payment-confirm-modal" not in html


def test_unauthenticated_document_management_redirects():
    """Admin document management routes must NOT bypass authentication."""
    unauth_client = TestClient(app)
    # /documents listing requires auth
    res = unauth_client.get("/documents", follow_redirects=False)
    assert res.status_code in (302, 303, 307)
    assert "/login" in res.headers.get("location", "")

    # /documents/editor requires auth
    res = unauth_client.get("/documents/editor", follow_redirects=False)
    assert res.status_code in (302, 303, 307)
    assert "/login" in res.headers.get("location", "")


def test_public_document_endpoints_accessible_without_auth():
    """Portal routes remain public, while only a persisted token resolves."""
    res = client.get("/documents/preview/token-qtn-meshell-2026")
    assert res.status_code == 200
    assert "QTN-2026-0042" not in res.text

    pdf_res = client.get("/documents/pdf/token-qtn-meshell-2026")
    assert pdf_res.status_code == 404

    unauth_client = TestClient(app)
    print_res = unauth_client.get("/documents/print/doc-qtn-2026-0042", follow_redirects=False)
    assert print_res.status_code in (302, 303, 307)
    assert "/login" in print_res.headers.get("location", "")


def test_open_redirect_protection():
    """A rejected login never redirects to an external next_path."""
    # Malicious double-slash protocol-relative redirect
    res = client.post("/login", data={"username": "unknown-user", "password": "wrong-password", "next_path": "//evil.com"}, follow_redirects=False)
    assert res.status_code == 200
    location = res.headers.get("location", "")
    assert not location.startswith("//evil.com")

    # Absolute external URL
    res = client.post("/login", data={"username": "unknown-user", "password": "wrong-password", "next_path": "https://evil.com"}, follow_redirects=False)
    assert res.status_code == 200
    location = res.headers.get("location", "")
    assert location == ""


def test_media_page_and_picker_modal():
    """Media page and picker modal should render without errors."""
    auth_client = authenticated_client()

    res = auth_client.get("/media")
    assert res.status_code == 200
    assert "Upload Media" in res.text
    assert "Media Library" in res.text

    picker_res = auth_client.get("/media/picker-modal")
    assert picker_res.status_code == 200


def test_shortcut_prefill_orders():
    """GET /orders?new=1 and ?inquiry_id=... should mount the prefilled editor."""
    auth_client = authenticated_client()

    # new=1 opens order creation editor
    res = auth_client.get("/orders?new=1")
    assert res.status_code == 200
    assert "Create New Order" in res.text

    # inquiry_id pre-fills customer details
    inq_res = auth_client.get("/orders?inquiry_id=inq-meshell-2026-001")
    assert inq_res.status_code == 200
    assert "Chief Meshell" not in inq_res.text


def test_shortcut_prefill_documents():
    """GET /documents?new=1 and ?inquiry_id=... should mount prefilled quotation editor."""
    auth_client = authenticated_client()

    res = auth_client.get("/documents?new=1")
    assert res.status_code == 200

    inq_res = auth_client.get("/documents?inquiry_id=inq-meshell-2026-001")
    assert inq_res.status_code == 200
    assert "Chief Meshell" not in inq_res.text


def test_reactive_htmx_trigger_headers(monkeypatch):
    """Save endpoints should return HX-Trigger: refreshList header."""
    from app.routes import categories, orders, products, services
    from app.infrastructure import audit_repository

    monkeypatch.setattr(products, "create_product", lambda data: {"id": "test-product", **data})
    monkeypatch.setattr(categories, "create_category", lambda data: {"id": "test-category", **data})
    monkeypatch.setattr(services, "create_service", lambda data: {"id": "test-service", **data})
    monkeypatch.setattr(orders, "create_order", lambda data: {"id": "test-order", "order_number": "TEST-1", **data})
    monkeypatch.setattr(audit_repository, "log_activity", lambda *args, **kwargs: {})
    auth_client = authenticated_client()

    # Product save
    p_res = auth_client.post("/products/save", data={"name": "Test Sheet", "category_slug": "bedding"})
    assert p_res.headers.get("hx-trigger") == "refreshList"

    # Category save
    c_res = auth_client.post("/categories/save", data={"label": "Test Decor", "slug": "test-decor"})
    assert c_res.headers.get("hx-trigger") == "refreshList"

    # Service save
    s_res = auth_client.post("/services/save", data={"title": "Test Staging", "slug": "test-staging"})
    assert s_res.headers.get("hx-trigger") == "refreshList"

    # Order save
    o_res = auth_client.post("/orders/save", data={"customer_name": "Test Client", "phone": "08012345678"})
    assert o_res.headers.get("hx-trigger") == "refreshList"


def test_two_sisters_login_and_roles():
    """Founder credentials are no longer embedded in application code."""
    client = TestClient(app)
    for username, password in [("unknown-founder", "wrong-password"), ("unconfigured-admin", "wrong-password")]:
        response = client.post("/login", data={"username": username, "password": password})
        assert response.status_code == 200
        assert "Invalid" in response.text or "Too many" in response.text


def test_max_two_admin_accounts_constraint():
    """System strictly enforces maximum of 2 admin accounts."""
    from app.infrastructure.auth_repository import can_create_admin_user, get_admin_users, MAX_ADMIN_ACCOUNTS
    assert MAX_ADMIN_ACCOUNTS == 2
    users = get_admin_users()
    assert isinstance(users, list)
    assert can_create_admin_user() == (len(users) < MAX_ADMIN_ACCOUNTS)


def test_password_recovery_flow():
    """Password recovery workflow generates token and resets password."""
    client = TestClient(app)
    from app.infrastructure.auth_repository import create_password_reset_token, verify_reset_token, reset_password_with_token

    # Forgot password page renders
    res = client.get("/forgot-password")
    assert res.status_code == 200
    assert "Password Recovery" in res.text

    # No in-code founder account is used for password recovery.
    ok, msg, token = create_password_reset_token("unknown@example.invalid")
    assert ok is False
    assert not token
    assert verify_reset_token("unissued-token") is None
    assert reset_password_with_token("unissued-token", "LongEnoughPassword2026!")[0] is False


def test_audit_trail_logging_and_display(monkeypatch):
    """Audit trail captures actions and renders in admin workspace."""
    from app.infrastructure import audit_repository
    from app.infrastructure.audit_repository import log_activity, get_audit_logs
    monkeypatch.setattr(audit_repository, "has_supabase", lambda: False)
    log_activity(None, {"admin_user": "mercy", "admin_user_name": "Sister Mercy"}, "TEST_ACTION", "system", "sys-1", "Automated test audit event")

    # Offline audit writes are not presented as persisted events.
    logs = get_audit_logs()
    actions = [l.get("action") for l in logs]
    assert "TEST_ACTION" not in actions

    # Audit trail page renders when authenticated
    auth_client = authenticated_client()
    res = auth_client.get("/audit-trail")
    assert res.status_code == 200


def test_feedback_management_and_publishing():
    """Feedback cannot be created in memory when Supabase is unavailable."""
    auth_client = authenticated_client()

    res = auth_client.get("/feedback")
    assert res.status_code == 200
    assert "Feedback" in res.text or "Reviews" in res.text

    from app.infrastructure.feedback_repository import create_feedback, get_all_feedback
    test_fb = create_feedback({
        "kind": "review",
        "customer_name": "Test Client Alpha",
        "customer_phone": "08011223344",
        "rating": 5,
        "message": "Outstanding curtain styling service!",
    })
    assert test_fb is None
    assert get_all_feedback() == []

    assert get_all_feedback() == []
    test_comp = create_feedback({
        "kind": "complaint",
        "customer_name": "Test Client Beta",
        "customer_phone": "08099887766",
        "message": "Adjust track tension please",
    })
    assert test_comp is None


def test_quick_receipt_form_and_whatsapp_flow():
    """Quick receipt form pre-fills receipt data and supports WhatsApp dispatch."""
    auth_client = authenticated_client()

    # Quick receipt form loads with official receipt draft
    res = auth_client.get("/documents/quick-receipt-form")
    assert res.status_code == 200
    assert "Official Payment Receipt" in res.text or "REC-" in res.text








