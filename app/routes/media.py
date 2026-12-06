"""Media library routes."""

from __future__ import annotations

import re
from typing import Any

from fasthtml.common import Div
from starlette.responses import JSONResponse

try:
    from ..infrastructure.media_repository import list_media_files, upload_media, delete_media
    from ..presentation.page_helpers import oob_alert, toast_fragment
    from ..presentation.shell import page_frame
    from ..presentation.pages.media import media_page, media_picker_modal_fragment
except ImportError:
    from app.infrastructure.media_repository import list_media_files, upload_media, delete_media
    from app.presentation.page_helpers import oob_alert, toast_fragment
    from app.presentation.shell import page_frame
    from app.presentation.pages.media import media_page, media_picker_modal_fragment


def register_media_routes(app: Any) -> None:

    @app.get("/media")
    def media_list():
        files = list_media_files()
        return page_frame(*media_page(files), current="/media", title="Media")

    @app.get("/media/picker-modal")
    def media_picker_modal():
        """HTMX: return media picker gallery for insertion into forms."""
        files = list_media_files()
        return media_picker_modal_fragment(files)

    @app.post("/media/upload")
    async def media_upload(req=None, session=None):
        """HTMX: upload one or more images and refresh the library in place."""
        form = await req.form()
        files = [item for item in form.getlist("files") if getattr(item, "filename", "")]
        if not files:
            return oob_alert("No file provided.", variant="danger", target="media-upload-result"), toast_fragment("No file provided.", variant="danger")

        uploaded: list[str] = []
        failures: list[str] = []
        from app.infrastructure.audit_repository import log_activity
        for file in files:
            try:
                content = await file.read(8 * 1024 * 1024 + 1)
                url = upload_media(file.filename, content, "")
                if not url:
                    raise RuntimeError("Storage upload failed")
                uploaded.append(file.filename)
                log_activity(req, session, "UPLOAD_MEDIA", "media", str(file.filename), f"Uploaded media file '{file.filename}'")
            except ValueError as e:
                failures.append(f"{file.filename}: {e}")
            except Exception:
                failures.append(f"{file.filename}: upload failed; check storage access and try again")

        if not uploaded:
            message = failures[0] if failures else "Upload failed. Check storage access and try again."
            return oob_alert(message, variant="danger", target="media-upload-result"), toast_fragment(message, variant="danger")

        count = len(uploaded)
        message = f"Uploaded {count} image{'s' if count != 1 else ''}."
        if failures:
            message += f" {len(failures)} could not be uploaded. {failures[0]}"
        files_now = list_media_files()
        library = media_page(files_now)[1]
        library.attrs["hx-swap-oob"] = "outerHTML"
        variant = "warning" if failures else "success"
        return oob_alert(message, variant=variant, target="media-upload-result"), library, toast_fragment(message, variant=variant)

    @app.post("/media/delete")
    def media_delete(req=None, session=None, file_name: str = ""):
        """HTMX: delete a media file — returns empty HTML so card is removed via outerHTML swap."""
        if not file_name:
            return JSONResponse({"error": "Missing file_name"}, status_code=400)
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,199}", file_name) or file_name in {".", ".."}:
            return JSONResponse({"error": "Invalid media filename"}, status_code=400)
        from app.infrastructure.audit_repository import log_activity
        success = delete_media(file_name)
        if success:
            log_activity(req, session, "DELETE_MEDIA", "media", str(file_name), f"Deleted media file '{file_name}'")
            # Empty Div replaces the card (outerHTML swap removes it); toast confirms action
            return Div(), toast_fragment(f"'{file_name}' deleted.", variant="success")
        return oob_alert("Failed to delete file.", variant="danger", target="media-upload-result"), toast_fragment("Failed to delete file.", variant="danger")
