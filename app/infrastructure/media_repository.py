"""Media repository — Supabase Storage operations."""

from __future__ import annotations

import os
import uuid
from typing import Any

from app.infrastructure.supabase_client import get_service_client, has_supabase


BUCKET_NAME = "admin-media"
MAX_IMAGE_BYTES = 8 * 1024 * 1024


def _image_format(file_content: bytes) -> tuple[str, str]:
    """Validate image signatures and return a generated safe extension and MIME."""
    if not file_content:
        raise ValueError("The selected file is empty.")
    if len(file_content) > MAX_IMAGE_BYTES:
        raise ValueError("Images must be 8 MB or smaller.")
    if file_content.startswith(b"\xff\xd8\xff"):
        return ".jpg", "image/jpeg"
    if file_content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png", "image/png"
    if file_content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif", "image/gif"
    if len(file_content) >= 12 and file_content[:4] == b"RIFF" and file_content[8:12] == b"WEBP":
        return ".webp", "image/webp"
    raise ValueError("Use a valid JPEG, PNG, GIF, or WebP image. SVG files are not accepted.")


def list_media_files() -> list[dict]:
    """List all files in the admin-media bucket."""
    if not has_supabase():
        return []
    client = get_service_client()
    if not client:
        return []
    try:
        result = client.storage.from_(BUCKET_NAME).list()
        files = []
        for item in (result or []):
            metadata = item.get("metadata") or {} if isinstance(item, dict) else {}
            # Supabase represents folders as entries without ids or metadata.
            # They must not abort the whole listing or appear as image assets.
            if isinstance(item, dict) and item.get("name") and item.get("id"):
                files.append({
                    "name": item["name"],
                    "id": item.get("id", ""),
                    "size": metadata.get("size", 0),
                    "created_at": item.get("created_at", ""),
                })
        return files
    except Exception:
        return []


def upload_media(file_name: str, file_content: bytes, content_type: str = "image/jpeg") -> str | None:
    """Upload a file to the admin-media bucket. Returns public URL."""
    extension, verified_content_type = _image_format(file_content)
    object_name = f"{uuid.uuid4().hex}{extension}"
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    try:
        result = client.storage.from_(BUCKET_NAME).upload(
            path=object_name,
            file=file_content,
            file_options={"content-type": verified_content_type, "upsert": "false"},
        )
        if result:
            # Get public URL
            public_url = client.storage.from_(BUCKET_NAME).get_public_url(object_name)
            return public_url
    except Exception as e:
        print(f"Error uploading media: {e}")
    return None


def delete_media(file_name: str) -> bool:
    """Delete a file from the admin-media bucket."""
    if not has_supabase():
        return False
    client = get_service_client()
    if not client:
        return False
    try:
        client.storage.from_(BUCKET_NAME).remove([file_name])
        return True
    except Exception as e:
        print(f"Error deleting media: {e}")
        return False


def get_media_url(file_name: str) -> str | None:
    """Get the public URL for a media file."""
    if not has_supabase():
        return None
    client = get_service_client()
    if not client:
        return None
    try:
        return client.storage.from_(BUCKET_NAME).get_public_url(file_name)
    except Exception:
        return None
