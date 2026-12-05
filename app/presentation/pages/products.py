"""Products management page — two-panel workspace."""

from __future__ import annotations

from typing import Any

from fasthtml.common import A, Div, Form, H3, Img, Input, Label, Option, P, Select, Textarea, Span
from faststrap import Badge, Button, Card, Col, CollectionView, Icon, ListItem, Modal, Row

from app.presentation.page_helpers import empty_state, filter_pill


def products_page(products: list, categories: list, active_category: str = "all", selected_fragment: Any = None, list_page: int = 1) -> list:
    """Render products management page."""
    return [
        Div(
            Row(
                # List panel
                Col(
                    Card(
                        Div(
                            H3("Products", cls="admin-section-title mb-0"),
                            Button(
                                Icon("plus", cls="me-1"), "Add",
                                cls="btn btn-primary btn-sm",
                                hx_get="/products/editor",
                                hx_target="#product-editor",
                                hx_swap="innerHTML",
                                hx_indicator="#product-editor-loading",
                            ),
                            cls="d-flex align-items-center justify-content-between mb-3",
                        ),
                        # Category filter
                        _category_filter(categories, active_category),
                        _products_list(products, active_category, list_page),
                        cls="admin-record-list-card",
                    ),
                    lg=5, span=12, cls="mb-3",
                ),
                # Editor panel
                Col(
                    Div(
                        Div(Span("Loading product editor…", cls="ms-2"), id="product-editor-loading", cls="htmx-indicator admin-editor-loading", role="status", aria_live="polite"),
                        Div(selected_fragment or Card(
                            Div(
                                H3("Product Editor", cls="admin-section-title mb-0"),
                                cls="mb-3",
                            ),
                            Div(
                                P("Choose a product to preview or edit it, or click Add to create one.", cls="text-muted"),
                                cls="p-4 text-center",
                            ),
                            cls="p-3",
                        ), id="product-editor", cls="admin-editor-panel"),
                    ),
                    lg=7, span=12, cls="mb-3",
                ),
                cls="g-3",
            ),
        ),
    ]


def _category_filter(categories: list, active: str) -> Div:
    """Category filter pills."""
    items = [filter_pill("All", "/products", active == "all")]
    for cat in categories:
        slug = cat.get("slug", "")
        label = cat.get("label", "")
        items.append(
            filter_pill(label, f"/products?category={slug}",
                       active == slug)
        )
    return Div(*items, cls="admin-filter-bar mb-3")


def _products_list(products: list, category: str = "all", page: int = 1) -> Div:
    """Render products list."""
    if not products:
        return Div(
            empty_state("No products", "Create your first product to get started."),
            id="products-list",
            hx_get=f"/products/list?category={category}",
            hx_trigger="refreshList from:body",
            hx_swap="outerHTML",
        )

    page_size = 5
    page_count = max(1, (len(products) + page_size - 1) // page_size)
    page = min(max(1, page), page_count)
    page_products = products[(page - 1) * page_size:page * page_size]
    items = []
    previews = []
    for prod in page_products:
        stock_cls = {"in_stock": "success", "made_to_order": "warning", "discontinued": "danger"}.get(
            prod.get("stock_status", ""), "secondary"
        )
        product_id = str(prod.get("id", ""))
        preview_id = f"product-preview-{product_id}"
        items.append(ListItem(
            title=Span(prod.get("name", "Untitled product"), cls="admin-record-title"),
            subtitle=Span(f'{prod.get("category_slug", "")} · {prod.get("price", "")}', cls="admin-record-subtitle"),
            leading=Img(src=prod.get("image_url", ""), alt="", cls="rounded-2", style="width:2.5rem;height:2.5rem;object-fit:cover;") if prod.get("image_url") else Icon("box-seam", cls="text-primary"),
            trailing=Div(
                Badge(prod.get("stock_status", "in_stock").replace("_", " ").title(), variant=stock_cls),
                Div(
                Badge("Featured", variant="warning") if prod.get("is_featured") else "",
                Div(
                Button(Icon("eye", aria_hidden="true"), Span("Preview", cls="visually-hidden"), cls="btn btn-sm btn-outline-secondary admin-record-action admin-record-action-preview", type="button", aria_label=f'Preview {prod.get("name", "product")}', title="Preview",
                       data_bs_toggle="modal", data_bs_target=f"#{preview_id}"),
                Button(Icon("pencil", aria_hidden="true"), Span("Edit", cls="visually-hidden admin-edit-label"), Span("Loading", cls="admin-edit-loading visually-hidden"), cls="btn btn-sm btn-primary admin-edit-request admin-record-action", type="button", aria_label=f'Edit {prod.get("name", "product")}', title="Edit",
                hx_get=f'/products/editor?product_id={prod.get("id", "")}',
                hx_target="#product-editor",
                hx_swap="innerHTML",
                hx_indicator="#product-editor-loading",
                ),
                cls="admin-record-actions",
                ),
                cls="admin-product-badges",
                ),
                cls="admin-record-controls",
            ),
            density="comfortable",
            cls="product-admin-item border rounded-3 px-3 py-2 mb-2",
        ))
        previews.append(Modal(
            Div(
                Img(src=prod.get("image_url", ""), alt=prod.get("name", ""), cls="img-fluid rounded-3 mb-3") if prod.get("image_url") else Div(),
                P(prod.get("price", ""), cls="h5 fw-bold"),
                P(prod.get("description") or "No description has been added yet.", cls="text-body-secondary"),
                P(prod.get("highlight", ""), cls="small text-body-secondary") if prod.get("highlight") else Div(),
                Div(Badge(prod.get("stock_status", "in_stock").replace("_", " ").title(), variant=stock_cls),
                    Badge("Featured", variant="warning", cls="ms-2") if prod.get("is_featured") else Div()),
            ),
            modal_id=preview_id,
            title=prod.get("name", "Product preview"),
            centered=True,
            scrollable=True,
            size="md",
        ))
    pager = Div(
        Span(f"{(page - 1) * page_size + 1}–{min(page * page_size, len(products))} of {len(products)} products", cls="small text-body-secondary me-auto"),
        A("Previous", href=f"/products?category={category}&list_page={page - 1}", cls="btn btn-sm btn-outline-secondary" if page > 1 else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/products/list?category={category}&page={page - 1}", hx_target="#products-list", hx_swap="outerHTML"),
        A("Next", href=f"/products?category={category}&list_page={page + 1}", cls="btn btn-sm btn-outline-secondary" if page < page_count else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/products/list?category={category}&page={page + 1}", hx_target="#products-list", hx_swap="outerHTML"),
        cls="d-flex align-items-center gap-2 pt-2",
    )
    return Div(
        CollectionView(*items, mode="list", list_density="comfortable", label="Products"),
        pager,
        *previews,
        id="products-list",
        hx_get=f"/products/list?category={category}",
        hx_trigger="refreshList from:body",
        hx_swap="outerHTML",
        aria_live="polite",
    )


def product_editor_fragment(product: dict | None, categories: list) -> Card:
    """Render product editor form fragment for HTMX."""
    is_new = product is None
    title = "New Product" if is_new else f'Edit: {product.get("name", "")}'

    prod_id = product.get("id", "") if product else ""
    name = product.get("name", "") if product else ""
    slug = product.get("slug", "") if product else ""
    category_slug = product.get("category_slug", "") if product else ""
    price_amount = product.get("price_amount", "") if product else ""
    currency = product.get("currency", "NGN") if product else "NGN"
    if product and not price_amount and product.get("price"):
        import re
        match = re.search(r"[0-9][0-9,]*(?:\.[0-9]+)?", str(product["price"]))
        price_amount = match.group(0).replace(",", "") if match else ""
    description = product.get("description", "") if product else ""
    highlight = product.get("highlight", "") if product else ""
    image_url = product.get("image_url", "") if product else ""
    stock_status = product.get("stock_status", "in_stock") if product else "in_stock"
    is_featured = product.get("is_featured", False) if product else False
    is_active = product.get("is_active", True) if product else True

    category_options = [Option("Select category", value="", selected=not category_slug)]
    for cat in categories:
        cat_slug = cat.get("slug", "")
        category_options.append(Option(cat.get("label", ""), value=cat_slug, selected=cat_slug == category_slug))

    stock_options = [
        Option("In Stock", value="in_stock", selected=stock_status == "in_stock"),
        Option("Made to Order", value="made_to_order", selected=stock_status == "made_to_order"),
        Option("Discontinued", value="discontinued", selected=stock_status == "discontinued"),
    ]

    return Card(
        Div(
            H3(title, cls="admin-section-title mb-0"),
            Div(
                Button(
                    Span(Icon("trash", cls="me-1"), "Delete"),
                    cls="btn btn-outline-danger btn-sm",
                    hx_post="/products/delete",
                    hx_vals=f'{{"id": "{prod_id}"}}' if prod_id else "",
                    hx_confirm="Are you sure you want to delete this product?",
                    hx_target="#product-editor",
                    hx_swap="innerHTML",
                    hx_disabled_elt="this",
                ) if not is_new else "",
                cls="d-flex gap-2",
            ),
            cls="d-flex align-items-center justify-content-between mb-3",
        ),
        Div(id="save-result"),
        Form(
            Input(type="hidden", name="id", value=prod_id),
            Div(
                Label("Product Name", fr="prod-name", cls="form-label fw-semibold small"),
                Input(type="text", name="name", id="prod-name", value=name,
                      required=True, cls="form-control", placeholder="e.g. Signature Stripe Bedsheet Set",
                      data_slug_source="true", data_slug_target="prod-slug"),
                cls="mb-3",
            ),
            Row(
                Div(
                    Label("Slug", fr="prod-slug", cls="form-label fw-semibold small"),
                    Input(type="text", name="slug", id="prod-slug", value=slug,
                          cls="form-control", placeholder="auto-generated-if-blank"),
                    cls="col-12 col-md-6 mb-3",
                ),
                Div(
                    Label("Category", fr="prod-category", cls="form-label fw-semibold small"),
                    Select(*category_options, name="category_slug", id="prod-category", cls="form-select"),
                    cls="col-12 col-md-6 mb-3",
                ),
            ),
            Row(
                Div(
                    Label("Price amount", fr="prod-price", cls="form-label fw-semibold small"),
                    Input(type="number", name="price_amount", id="prod-price", value=price_amount,
                          cls="form-control", placeholder="e.g. 24500", min="0", step="0.01"),
                    cls="col-12 col-md-4 mb-3",
                ),
                Div(
                    Label("Currency code", fr="prod-currency", cls="form-label fw-semibold small"),
                    Input(type="text", name="currency", id="prod-currency", value=currency, maxlength="3", pattern="[A-Za-z]{3}", required=True, cls="form-control", placeholder="NGN"),
                    cls="col-12 col-md-2 mb-3",
                ),
                Div(
                    Label("Highlight / Badge", fr="prod-highlight", cls="form-label fw-semibold small"),
                    Input(type="text", name="highlight", id="prod-highlight", value=highlight,
                          cls="form-control", placeholder="e.g. Best Seller, New Arrival, Wholesale ready"),
                    cls="col-12 col-md-6 mb-3",
                ),
            ),
            Div(
                Label("Description", fr="prod-description", cls="form-label fw-semibold small"),
                Textarea(name="description", id="prod-description", rows="3",
                         cls="form-control", placeholder="Product description, dimensions, fabric details...")(description),
                cls="mb-3",
            ),
            Div(
                Label("Primary Cover Image URL", fr="prod-image", cls="form-label fw-semibold small"),
                Div(
                    Input(type="text", name="image_url", id="prod-image", value=image_url,
                          cls="form-control", placeholder="https://..."),
                    Button(Icon("images"), type="button", cls="btn btn-outline-secondary",
                           title="Select from Media Library",
                           data_bs_toggle="modal", data_bs_target="#mediaPickerModal",
                           onclick="window.currentMediaTarget = 'prod-image';"),
                    cls="input-group",
                ),
                cls="mb-3",
            ),
            Div(
                Label("Additional Gallery Images (comma or newline separated URLs)", fr="prod-images", cls="form-label fw-semibold small"),
                Textarea(name="images_raw", id="prod-images", rows="2", cls="form-control",
                         placeholder="https://... image 2\nhttps://... image 3")(
                    "\n".join(product.get("images", [])) if (product and isinstance(product.get("images"), list)) else ""
                ),
                cls="mb-3",
            ),
            Row(
                Div(
                    Label("Stock Status", fr="prod-stock", cls="form-label fw-semibold small"),
                    Select(*stock_options, name="stock_status", id="prod-stock", cls="form-select"),
                    cls="col-12 col-md-4 mb-3",
                ),
                Div(
                    Label("Featured on Home", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="checkbox", name="is_featured", id="prod-featured",
                              cls="form-check-input", checked=is_featured),
                        Label("Show on Homepage", fr="prod-featured", cls="form-check-label ms-1"),
                        cls="form-check form-switch pt-1",
                    ),
                    cls="col-12 col-md-4 mb-3",
                ),
                Div(
                    Label("Visibility", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="checkbox", name="is_active", id="prod-active",
                              cls="form-check-input", checked=is_active),
                        Label("Published & Active", fr="prod-active", cls="form-check-label ms-1"),
                        cls="form-check form-switch pt-1",
                    ),
                    cls="col-12 col-md-4 mb-3",
                ),
            ),
            Button(
                Span(Icon("check2-circle", cls="me-1"), "Save Product"),
                type="submit", cls="btn btn-primary px-4",
                hx_post="/products/save",
                hx_include="closest form",
                hx_target="#product-editor",
                hx_swap="innerHTML",
                hx_disabled_elt="this",
            ),
            action="/products/save",
            method="post",
        ),
        cls="p-3 shadow-sm",
    )
