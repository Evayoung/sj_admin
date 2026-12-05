"""Product management routes — full CRUD."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from typing import Any

from fasthtml.common import Div, HttpHeader
from starlette.responses import JSONResponse

try:
    from ..infrastructure.product_repository import (
        get_all_products, get_product_by_id, create_product, update_product, delete_product,
    )
    from ..infrastructure.category_repository import get_all_categories
    from ..presentation.page_helpers import oob_alert, toast_fragment
    from ..presentation.shell import page_frame
    from ..presentation.pages.products import products_page, product_editor_fragment, _products_list
except ImportError:
    from app.infrastructure.product_repository import (
        get_all_products, get_product_by_id, create_product, update_product, delete_product,
    )
    from app.infrastructure.category_repository import get_all_categories
    from app.presentation.page_helpers import oob_alert, toast_fragment
    from app.presentation.shell import page_frame
    from app.presentation.pages.products import products_page, product_editor_fragment, _products_list


def register_product_routes(app: Any) -> None:

    @app.get("/products")
    def products_list(category: str = "all", new: int = 0):
        products = get_all_products(category)
        categories = get_all_categories()
        editor = product_editor_fragment(None, categories) if new else None
        return page_frame(*products_page(products, categories, category, selected_fragment=editor), current="/products", title="Products")

    @app.get("/products/list")
    def products_list_fragment(category: str = "all"):
        """HTMX: return updated products list fragment."""
        products = get_all_products(category)
        return _products_list(products, category)

    @app.get("/products/editor")
    def product_editor(product_id: str = ""):
        """HTMX: return product editor form."""
        product = None
        if product_id:
            product = get_product_by_id(product_id)
        categories = get_all_categories()
        return product_editor_fragment(product, categories)

    @app.post("/products/save")
    def product_save(
        req=None,
        session=None,
        id: str = "",
        name: str = "",
        slug: str = "",
        category_slug: str = "",
        price: str = "",
        price_amount: str = "",
        currency: str = "NGN",
        description: str = "",
        highlight: str = "",
        image_url: str = "",
        images_raw: str = "",
        stock_status: str = "in_stock",
        is_featured: bool = False,
        is_active: bool = False,
        sort_order: int = 0,
    ):
        """HTMX: save product (create or update)."""
        # Parse images list
        gallery_images = []
        if images_raw:
            for item in images_raw.replace(",", "\n").splitlines():
                clean_url = item.strip()
                if clean_url:
                    gallery_images.append(clean_url)

        currency = currency.strip().upper()
        if not re.fullmatch(r"[A-Z]{3}", currency):
            return oob_alert("Currency must be a three-letter code such as NGN.", variant="danger", target="save-result"), toast_fragment("Check the currency code.", variant="danger")
        raw_amount = price_amount.strip()
        if not raw_amount and price.strip():
            legacy_match = re.search(r"[0-9][0-9,]*(?:\.[0-9]+)?", price)
            raw_amount = legacy_match.group(0).replace(",", "") if legacy_match else ""
            currency_match = re.match(r"\s*([A-Za-z]{3})\b", price)
            if currency_match:
                currency = currency_match.group(1).upper()
        try:
            amount = Decimal(raw_amount) if raw_amount else None
            if amount is not None and (not amount.is_finite() or amount < 0 or amount > Decimal("9999999999.99")):
                raise InvalidOperation
        except InvalidOperation:
            return oob_alert("Enter a valid non-negative product price.", variant="danger", target="save-result"), toast_fragment("Check the product price.", variant="danger")
        display_price = ""
        if amount is not None:
            formatted_amount = f"{amount:,.2f}".rstrip("0").rstrip(".")
            display_price = f"{currency} {formatted_amount}"

        data = {
            "name": name,
            "slug": slug or name.lower().replace(" ", "-").replace("&", "and"),
            "category_slug": category_slug,
            "price": display_price,
            "price_amount": str(amount) if amount is not None else None,
            "currency": currency,
            "description": description,
            "highlight": highlight,
            "image_url": image_url,
            "images": gallery_images,
            "stock_status": stock_status,
            "sort_order": max(0, int(sort_order or 0)),
            "is_featured": bool(is_featured),
            "is_active": bool(is_active),
        }

        from app.infrastructure.audit_repository import log_activity

        if id:
            result = update_product(id, data)
            if result:
                log_activity(req, session, "UPDATE_PRODUCT", "product", str(id), f"Updated product '{name}' (Price: {display_price})")
        else:
            result = create_product(data)
            if result:
                log_activity(req, session, "CREATE_PRODUCT", "product", str(result.get("id", name)), f"Created product '{name}' (Price: {display_price})")

        if result:
            categories = get_all_categories()
            return product_editor_fragment(result, categories), toast_fragment("Product saved successfully.", variant="success"), HttpHeader("HX-Trigger", "refreshList")

        return oob_alert("Failed to save product.", variant="danger", target="save-result"), toast_fragment("Failed to save product.", variant="danger")

    @app.post("/products/delete")
    def product_delete(req=None, session=None, id: str = ""):
        """HTMX: delete product."""
        if not id:
            return JSONResponse({"error": "Missing id"}, status_code=400)
        from app.infrastructure.audit_repository import log_activity
        success = delete_product(id)
        if success:
            log_activity(req, session, "DELETE_PRODUCT", "product", str(id), f"Deleted product with ID '{id}'")
            categories = get_all_categories()
            return product_editor_fragment(None, categories), toast_fragment("Product deleted successfully.", variant="success"), HttpHeader("HX-Trigger", "refreshList")
        return oob_alert("Failed to delete product.", variant="danger", target="save-result"), toast_fragment("Failed to delete product.", variant="danger")
