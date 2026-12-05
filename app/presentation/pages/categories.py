"""Categories management page — two-panel workspace."""

from __future__ import annotations

from typing import Any

from fasthtml.common import A, Div, Form, H3, Img, Input, Label, P, Select, Textarea, Span
from faststrap import Badge, Button, Card, Col, CollectionView, Icon, ListItem, Modal, Row

from app.presentation.page_helpers import empty_state, filter_pill


def categories_page(categories: list, selected_fragment: Any = None, list_page: int = 1) -> list:
    """Render categories management page."""
    return [
        Div(
            Row(
                # List panel
                Col(
                    Card(
                        Div(
                            H3("Categories", cls="admin-section-title mb-0"),
                            Button(
                                Icon("plus", cls="me-1"), "Add",
                                cls="btn btn-primary btn-sm",
                                hx_get="/categories/editor",
                                hx_target="#category-editor",
                                hx_swap="innerHTML",
                                hx_indicator="#category-editor-loading",
                            ),
                            cls="d-flex align-items-center justify-content-between mb-3",
                        ),
                        _categories_list(categories, list_page),
                        cls="admin-record-list-card",
                    ),
                    lg=5, span=12, cls="mb-3",
                ),
                # Editor panel
                Col(
                    Div(
                        Div(Span("Loading category editor…", cls="ms-2"), id="category-editor-loading", cls="htmx-indicator admin-editor-loading", role="status", aria_live="polite"),
                        Div(selected_fragment or Card(
                            Div(
                                H3("Category Editor", cls="admin-section-title mb-0"),
                                cls="mb-3",
                            ),
                            Div(
                                P("Choose a category to see its details and edit it, or click Add to create one.", cls="text-muted"),
                                cls="p-4 text-center",
                            ),
                            cls="p-3",
                        ), id="category-editor", cls="admin-editor-panel"),
                    ),
                    lg=7, span=12, cls="mb-3",
                ),
                cls="g-3",
            ),
        ),
    ]


def _categories_list(categories: list, page: int = 1) -> Div:
    """Render categories list."""
    if not categories:
        return Div(
            empty_state("No categories", "Create your first category to get started."),
            id="categories-list",
            hx_get="/categories/list",
            hx_trigger="refreshList from:body",
            hx_swap="outerHTML",
        )

    page_size = 5
    page_count = max(1, (len(categories) + page_size - 1) // page_size)
    page = min(max(1, page), page_count)
    page_categories = categories[(page - 1) * page_size:page * page_size]
    items = []
    previews = []
    for cat in page_categories:
        status_cls = "success" if cat.get("is_active", True) else "secondary"
        cat_id = str(cat.get("id", ""))
        preview_id = f"category-preview-{cat_id}"
        items.append(ListItem(
            title=Span(cat.get("label", "Untitled category"), cls="admin-record-title"),
            subtitle=Span(f'/{cat.get("slug", "")}', cls="admin-record-subtitle"),
            leading=Icon(cat.get("icon") or "tag", cls="text-primary"),
            trailing=Div(
                Badge("Active" if cat.get("is_active", True) else "Inactive", variant=status_cls),
                Div(
                Button(Icon("eye", aria_hidden="true"), Span("Preview", cls="visually-hidden"), cls="btn btn-sm btn-outline-secondary admin-record-action admin-record-action-preview", type="button", aria_label=f'Preview {cat.get("label", "category")}', title="Preview",
                       data_bs_toggle="modal", data_bs_target=f"#{preview_id}"),
                Button(Icon("pencil", aria_hidden="true"), Span("Edit", cls="visually-hidden admin-edit-label"), Span("Loading", cls="admin-edit-loading visually-hidden"), cls="btn btn-sm btn-primary admin-edit-request admin-record-action", type="button", aria_label=f'Edit {cat.get("label", "category")}', title="Edit",
                hx_get=f'/categories/editor?category_id={cat.get("id", "")}',
                hx_target="#category-editor",
                hx_swap="innerHTML",
                hx_indicator="#category-editor-loading",
                ),
                cls="admin-record-actions",
                ),
                cls="admin-record-controls",
            ),
            density="comfortable",
            cls="category-admin-item border rounded-3 px-3 py-2 mb-2",
        ))
        previews.append(Modal(
            Div(
                Img(src=cat.get("image_url", ""), alt=cat.get("label", ""), cls="img-fluid rounded-3 mb-3") if cat.get("image_url") else Div(),
                P(cat.get("description") or "No description has been added yet.", cls="text-body-secondary"),
                Div(Badge("Active" if cat.get("is_active", True) else "Inactive", variant=status_cls),
                    Span(f'Sort order {cat.get("sort_order", 0)}', cls="small text-body-secondary ms-2")),
            ),
            modal_id=preview_id,
            title=cat.get("label", "Category preview"),
            centered=True,
            scrollable=True,
            size="md",
        ))
    pager = Div(
        Span(f"{(page - 1) * page_size + 1}–{min(page * page_size, len(categories))} of {len(categories)} categories", cls="small text-body-secondary me-auto"),
        A("Previous", href=f"/categories/list?page={page - 1}", cls="btn btn-sm btn-outline-secondary" if page > 1 else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/categories/list?page={page - 1}", hx_target="#categories-list", hx_swap="outerHTML"),
        A("Next", href=f"/categories/list?page={page + 1}", cls="btn btn-sm btn-outline-secondary" if page < page_count else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/categories/list?page={page + 1}", hx_target="#categories-list", hx_swap="outerHTML"),
        cls="d-flex align-items-center gap-2 pt-2",
    )
    return Div(
        CollectionView(*items, mode="list", list_density="comfortable", label="Categories"),
        pager,
        *previews,
        id="categories-list",
        hx_get="/categories/list",
        hx_trigger="refreshList from:body",
        hx_swap="outerHTML",
        aria_live="polite",
    )


def category_editor_fragment(category: dict | None = None) -> Card:
    """Render category editor form fragment for HTMX."""
    is_new = category is None
    title = "New Category" if is_new else f'Edit: {category.get("label", "")}'

    cat_id = category.get("id", "") if category else ""
    label = category.get("label", "") if category else ""
    slug = category.get("slug", "") if category else ""
    description = category.get("description", "") if category else ""
    icon = category.get("icon", "tag") if category else "tag"
    image_url = category.get("image_url", "") if category else ""
    sort_order = category.get("sort_order", 0) if category else 0
    is_active = category.get("is_active", True) if category else True

    return Card(
        Div(
            H3(title, cls="admin-section-title mb-0"),
            Div(
                Button(
                    Span(Icon("trash", cls="me-1"), "Delete"),
                    cls="btn btn-outline-danger btn-sm",
                    hx_post="/categories/delete",
                    hx_vals=f'{{"id": "{cat_id}"}}' if cat_id else "",
                    hx_confirm="Are you sure you want to delete this category?",
                    hx_target="#category-editor",
                    hx_swap="innerHTML",
                    hx_disabled_elt="this",
                ) if not is_new else "",
                cls="d-flex gap-2",
            ),
            cls="d-flex align-items-center justify-content-between mb-3",
        ),
        Div(id="save-result"),
        Form(
            Input(type="hidden", name="id", value=cat_id),
            Div(
                Label("Label", fr="cat-label", cls="form-label fw-semibold small"),
                Input(type="text", name="label", id="cat-label", value=label,
                      required=True, cls="form-control", placeholder="e.g. Bedsheets",
                      data_slug_source="true", data_slug_target="cat-slug"),
                cls="mb-3",
            ),
            Div(
                Label("Slug", fr="cat-slug", cls="form-label fw-semibold small"),
                Input(type="text", name="slug", id="cat-slug", value=slug,
                      cls="form-control", placeholder="auto-generated-if-blank"),
                cls="mb-3",
            ),
            Div(
                Label("Description", fr="cat-description", cls="form-label fw-semibold small"),
                Textarea(name="description", id="cat-description", rows="2",
                         cls="form-control", placeholder="Brief description of this category")(description),
                cls="mb-3",
            ),
            Row(
                Div(
                    Label("Icon (Bootstrap icon name)", fr="cat-icon", cls="form-label fw-semibold small"),
                    Input(type="text", name="icon", id="cat-icon", value=icon,
                          cls="form-control", placeholder="e.g. stars, moon-stars, tag"),
                    cls="col-12 col-md-6 mb-3",
                ),
                Div(
                    Label("Image URL", fr="cat-image", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="text", name="image_url", id="cat-image", value=image_url,
                              cls="form-control", placeholder="https://..."),
                        Button(Icon("images"), type="button", cls="btn btn-outline-secondary",
                               title="Select from Media Library",
                               data_bs_toggle="modal", data_bs_target="#mediaPickerModal",
                               onclick="window.currentMediaTarget = 'cat-image';"),
                        cls="input-group",
                    ),
                    cls="col-12 col-md-6 mb-3",
                ),
            ),
            Row(
                Div(
                    Label("Sort Order", fr="cat-sort", cls="form-label fw-semibold small"),
                    Input(type="number", name="sort_order", id="cat-sort", value=str(sort_order),
                          cls="form-control"),
                    cls="col-12 col-md-6 mb-3",
                ),
                Div(
                    Label("Status", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="checkbox", name="is_active", id="cat-active",
                              cls="form-check-input", checked=is_active),
                        Label("Active", fr="cat-active", cls="form-check-label ms-1"),
                        cls="form-check form-switch pt-1",
                    ),
                    cls="col-12 col-md-6 mb-3",
                ),
            ),
            Button(
                Span(Icon("check2-circle", cls="me-1"), "Save Category"),
                type="submit", cls="btn btn-primary px-4",
                hx_post="/categories/save",
                hx_include="closest form",
                hx_target="#category-editor",
                hx_swap="innerHTML",
                hx_disabled_elt="this",
            ),
            action="/categories/save",
            method="post",
        ),
        cls="p-3 shadow-sm",
    )
