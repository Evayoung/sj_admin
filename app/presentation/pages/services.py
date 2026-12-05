"""Services management page — two-panel workspace."""

from __future__ import annotations

from typing import Any

from fasthtml.common import A, Div, Form, H3, Img, Input, Label, P, Textarea, Span
from faststrap import Badge, Button, Card, Col, CollectionView, Icon, ListItem, Modal, Row

from app.presentation.page_helpers import empty_state


def services_page(services: list, selected_fragment: Any = None, list_page: int = 1) -> list:
    """Render services management page."""
    return [
        Div(
            Row(
                # List panel
                Col(
                    Card(
                        Div(
                            H3("Services", cls="admin-section-title mb-0"),
                            Button(
                                Icon("plus", cls="me-1"), "Add",
                                cls="btn btn-primary btn-sm",
                                hx_get="/services/editor",
                                hx_target="#service-editor",
                                hx_swap="innerHTML",
                                hx_indicator="#service-editor-loading",
                            ),
                            cls="d-flex align-items-center justify-content-between mb-3",
                        ),
                        _services_list(services, list_page),
                        cls="admin-record-list-card",
                    ),
                    lg=5, span=12, cls="mb-3",
                ),
                # Editor panel
                Col(
                    Div(
                        Div(Span("Loading service editor…", cls="ms-2"), id="service-editor-loading", cls="htmx-indicator admin-editor-loading", role="status", aria_live="polite"),
                        Div(selected_fragment or Card(
                            Div(
                                H3("Service Editor", cls="admin-section-title mb-0"),
                                cls="mb-3",
                            ),
                            Div(
                                P("Choose a service to see its details and edit it, or click Add to create one.", cls="text-muted"),
                                cls="p-4 text-center",
                            ),
                            cls="p-3",
                        ), id="service-editor", cls="admin-editor-panel"),
                    ),
                    lg=7, span=12, cls="mb-3",
                ),
                cls="g-3",
            ),
        ),
    ]


def _services_list(services: list, page: int = 1) -> Div:
    """Render services list."""
    if not services:
        return Div(
            empty_state("No services", "Create your first service to get started."),
            id="services-list",
            hx_get="/services/list",
            hx_trigger="refreshList from:body",
            hx_swap="outerHTML",
        )

    page_size = 5
    page_count = max(1, (len(services) + page_size - 1) // page_size)
    page = min(max(1, page), page_count)
    page_services = services[(page - 1) * page_size:page * page_size]
    items = []
    previews = []
    for svc in page_services:
        status_cls = "success" if svc.get("is_active", True) else "secondary"
        svc_id = str(svc.get("id", ""))
        preview_id = f"service-preview-{svc_id}"
        items.append(ListItem(
            title=Span(svc.get("title", "Untitled service"), cls="admin-record-title"),
            subtitle=Span(svc.get("summary", "") or "No summary added", cls="admin-record-subtitle"),
            leading=Icon(svc.get("icon") or "wrench", cls="text-primary"),
            trailing=Div(
                Badge("Active" if svc.get("is_active", True) else "Inactive", variant=status_cls),
                Div(
                Button(Icon("eye", aria_hidden="true"), Span("Preview", cls="visually-hidden"), cls="btn btn-sm btn-outline-secondary admin-record-action admin-record-action-preview", type="button", aria_label=f'Preview {svc.get("title", "service")}', title="Preview",
                       data_bs_toggle="modal", data_bs_target=f"#{preview_id}"),
                Button(Icon("pencil", aria_hidden="true"), Span("Edit", cls="visually-hidden admin-edit-label"), Span("Loading", cls="admin-edit-loading visually-hidden"), cls="btn btn-sm btn-primary admin-edit-request admin-record-action", type="button", aria_label=f'Edit {svc.get("title", "service")}', title="Edit",
                hx_get=f'/services/editor?service_id={svc.get("id", "")}',
                hx_target="#service-editor",
                hx_swap="innerHTML",
                hx_indicator="#service-editor-loading",
                ),
                cls="admin-record-actions",
                ),
                cls="admin-record-controls",
            ),
            density="comfortable",
            cls="service-admin-item border rounded-3 px-3 py-2 mb-2",
        ))
        previews.append(Modal(
            Div(
                Img(src=svc.get("image_url", ""), alt=svc.get("title", ""), cls="img-fluid rounded-3 mb-3") if svc.get("image_url") else Div(),
                P(svc.get("summary") or "No summary has been added yet.", cls="fw-semibold"),
                P(svc.get("description") or "No further details have been added yet.", cls="text-body-secondary"),
                Div(Badge("Active" if svc.get("is_active", True) else "Inactive", variant=status_cls),
                    Span(f'Sort order {svc.get("sort_order", 0)}', cls="small text-body-secondary ms-2")),
            ),
            modal_id=preview_id,
            title=svc.get("title", "Service preview"),
            centered=True,
            scrollable=True,
            size="md",
        ))
    pager = Div(
        Span(f"{(page - 1) * page_size + 1}–{min(page * page_size, len(services))} of {len(services)} services", cls="small text-body-secondary me-auto"),
        A("Previous", href=f"/services/list?page={page - 1}", cls="btn btn-sm btn-outline-secondary" if page > 1 else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/services/list?page={page - 1}", hx_target="#services-list", hx_swap="outerHTML"),
        A("Next", href=f"/services/list?page={page + 1}", cls="btn btn-sm btn-outline-secondary" if page < page_count else "btn btn-sm btn-outline-secondary disabled",
          hx_get=f"/services/list?page={page + 1}", hx_target="#services-list", hx_swap="outerHTML"),
        cls="d-flex align-items-center gap-2 pt-2",
    )
    return Div(
        CollectionView(*items, mode="list", list_density="comfortable", label="Services"),
        pager,
        *previews,
        id="services-list",
        hx_get="/services/list",
        hx_trigger="refreshList from:body",
        hx_swap="outerHTML",
        aria_live="polite",
    )


def service_editor_fragment(service: dict | None) -> Card:
    """Render service editor form fragment for HTMX."""
    is_new = service is None
    title = "New Service" if is_new else f'Edit: {service.get("title", "")}'

    svc_id = service.get("id", "") if service else ""
    svc_title = service.get("title", "") if service else ""
    slug = service.get("slug", "") if service else ""
    summary = service.get("summary", "") if service else ""
    description = service.get("description", "") if service else ""
    icon = service.get("icon", "wrench") if service else "wrench"
    image_url = service.get("image_url", "") if service else ""
    sort_order = service.get("sort_order", 0) if service else 0
    is_active = service.get("is_active", True) if service else True

    return Card(
        Div(
            H3(title, cls="admin-section-title mb-0"),
            Div(
                Button(
                    Span(Icon("trash", cls="me-1"), "Delete"),
                    cls="btn btn-outline-danger btn-sm",
                    hx_post="/services/delete",
                    hx_vals=f'{{"id": "{svc_id}"}}' if svc_id else "",
                    hx_confirm="Delete this service?",
                    hx_target="#service-editor",
                    hx_swap="innerHTML",
                    hx_disabled_elt="this",
                ) if not is_new else "",
                cls="d-flex gap-2",
            ),
            cls="d-flex align-items-center justify-content-between mb-3",
        ),
        Div(id="save-result"),
        Form(
            Input(type="hidden", name="id", value=svc_id),
            Div(
                Label("Service Title", fr="svc-title", cls="form-label fw-semibold small"),
                Input(type="text", name="title", id="svc-title", value=svc_title,
                      required=True, cls="form-control", placeholder="e.g. Full House Curtain Design"),
                cls="mb-3",
            ),
            Row(
                Div(
                    Label("Slug", fr="svc-slug", cls="form-label fw-semibold small"),
                    Input(type="text", name="slug", id="svc-slug", value=slug,
                          cls="form-control", placeholder="auto-generated-if-blank"),
                    cls="col-12 col-md-6 mb-3",
                ),
                Div(
                    Label("Icon", fr="svc-icon", cls="form-label fw-semibold small"),
                    Input(type="text", name="icon", id="svc-icon", value=icon,
                          cls="form-control", placeholder="Bootstrap icon name (e.g. wrench, stars)"),
                    cls="col-12 col-md-6 mb-3",
                ),
            ),
            Div(
                Label("Summary", fr="svc-summary", cls="form-label fw-semibold small"),
                Textarea(name="summary", id="svc-summary", rows="2",
                         cls="form-control", placeholder="Brief summary of this service")(summary),
                cls="mb-3",
            ),
            Div(
                Label("Full Description", fr="svc-description", cls="form-label fw-semibold small"),
                Textarea(name="description", id="svc-description", rows="4",
                         cls="form-control", placeholder="Detailed description of this service")(description),
                cls="mb-3",
            ),
            Row(
                Div(
                    Label("Image URL", fr="svc-image", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="text", name="image_url", id="svc-image", value=image_url,
                              cls="form-control", placeholder="https://..."),
                        Button(Icon("images"), type="button", cls="btn btn-outline-secondary",
                               title="Select from Media Library",
                               data_bs_toggle="modal", data_bs_target="#mediaPickerModal",
                               onclick="window.currentMediaTarget = 'svc-image';"),
                        cls="input-group",
                    ),
                    cls="col-12 col-md-6 mb-3",
                ),
                Div(
                    Label("Sort Order", fr="svc-sort", cls="form-label fw-semibold small"),
                    Input(type="number", name="sort_order", id="svc-sort", value=str(sort_order),
                          cls="form-control"),
                    cls="col-12 col-md-3 mb-3",
                ),
                Div(
                    Label("Status", cls="form-label fw-semibold small"),
                    Div(
                        Input(type="checkbox", name="is_active", id="svc-active",
                              cls="form-check-input", checked=is_active),
                        Label("Active", fr="svc-active", cls="form-check-label ms-1"),
                        cls="form-check form-switch pt-1",
                    ),
                    cls="col-12 col-md-3 mb-3",
                ),
            ),
            Button(
                Span(Icon("check2-circle", cls="me-1"), "Save Service"),
                type="submit", cls="btn btn-primary px-4",
                hx_post="/services/save",
                hx_include="closest form",
                hx_target="#service-editor",
                hx_swap="innerHTML",
                hx_disabled_elt="this",
            ),
            action="/services/save",
            method="post",
        ),
        cls="p-3 shadow-sm",
    )
