"""Private upload validation, malicious payload scanning, and tenant-scoped file store."""

import hashlib
import re
import uuid
from dataclasses import dataclass
from pathlib import Path

from apps.api.enquiries.errors import DomainValidationError

_ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".txt", ".csv"})
_ALLOWED_IMAGE_EXTENSIONS: frozenset[str] = frozenset({".png", ".jpg", ".jpeg", ".webp"})
_ALLOWED_AUDIO_EXTENSIONS: frozenset[str] = frozenset({".wav", ".mp3", ".m4a", ".ogg", ".webm"})
_ALLOWED_MIME_BY_EXT: dict[str, set[str]] = {
    ".pdf": {"application/pdf", "application/x-pdf", "application/octet-stream"},
    ".txt": {"text/plain", "text/markdown", "application/octet-stream"},
    ".csv": {
        "text/csv",
        "application/csv",
        "application/vnd.ms-excel",
        "text/plain",
        "application/octet-stream",
    },
    ".png": {"image/png", "application/octet-stream"},
    ".jpg": {"image/jpeg", "image/jpg", "application/octet-stream"},
    ".jpeg": {"image/jpeg", "image/jpg", "application/octet-stream"},
    ".webp": {"image/webp", "application/octet-stream"},
    ".wav": {"audio/wav", "audio/x-wav", "audio/wave", "application/octet-stream"},
    ".mp3": {"audio/mpeg", "audio/mp3", "application/octet-stream"},
    ".m4a": {"audio/mp4", "audio/x-m4a", "audio/aac", "application/octet-stream"},
    ".ogg": {"audio/ogg", "application/ogg", "application/octet-stream"},
    ".webm": {"audio/webm", "video/webm", "application/octet-stream"},
}

_EXECUTABLE_MAGICS: tuple[bytes, ...] = (b"MZ", b"\x7fELF", b"\xca\xfe\xba\xbe", b"#!/")
_SAFE_NAME_RE = re.compile(r"[^a-zA-Z0-9._-]+")


@dataclass(frozen=True, slots=True)
class StoredObjectResult:
    """Result of validating, scanning, and storing an uploaded document privately."""

    filename: str
    extension: str
    content_type: str
    byte_size: int
    sha256: str
    storage_key: str


def sanitize_filename(filename: str) -> str:
    """Normalize an untrusted upload filename and strip directory traversal."""
    base = Path(filename).name.strip()
    cleaned = _SAFE_NAME_RE.sub("_", base)
    if not cleaned or cleaned in {".", ".."}:
        raise DomainValidationError("Invalid upload filename.")
    return cleaned[:200]


def validate_and_scan_upload(
    *,
    filename: str,
    content_type: str | None,
    raw_bytes: bytes,
    max_bytes: int,
) -> tuple[str, str, str, str]:
    """Enforce extension/MIME allowlist, byte cap, and basic safety scan."""
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise DomainValidationError(
            f"Unsupported file extension '{ext or 'none'}'. Allowed types: PDF, txt, csv."
        )

    mime = (content_type or "application/octet-stream").split(";")[0].strip().lower()
    allowed_mimes = _ALLOWED_MIME_BY_EXT[ext]
    if mime not in allowed_mimes:
        raise DomainValidationError(f"Content type '{mime}' is not valid for '{ext}' uploads.")

    if not raw_bytes:
        raise DomainValidationError("Uploaded file cannot be empty.")
    if len(raw_bytes) > max_bytes:
        raise DomainValidationError(
            f"File exceeds maximum allowed upload size of {max_bytes // (1024 * 1024)} MB."
        )

    for magic in _EXECUTABLE_MAGICS:
        if raw_bytes.startswith(magic):
            raise DomainValidationError("Upload blocked by security scan: executable signature.")

    if ext == ".pdf":
        if not raw_bytes.lstrip().startswith(b"%PDF-"):
            raise DomainValidationError("Invalid PDF file header.")
    else:
        if b"\x00" in raw_bytes:
            raise DomainValidationError("Binary null bytes detected inside text/CSV upload.")
        try:
            decoded = raw_bytes.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise DomainValidationError("Text and CSV uploads must be valid UTF-8.") from exc
        if "<script" in decoded.lower():
            raise DomainValidationError(
                "Upload blocked by security scan: disallowed script tag detected."
            )

    digest = hashlib.sha256(raw_bytes).hexdigest()
    return clean_name, ext, mime, digest


def validate_and_scan_attachment(
    *,
    filename: str,
    content_type: str | None,
    raw_bytes: bytes,
    max_bytes: int,
    is_fabric_sample: bool = False,
) -> tuple[str, str, str, str, str]:
    """Validate multimodal attachments (image, audio, or document) against allowlists."""
    clean_name = sanitize_filename(filename)
    ext = Path(clean_name).suffix.lower()
    if ext in _ALLOWED_EXTENSIONS:
        clean_name, ext, mime, digest = validate_and_scan_upload(
            filename=clean_name,
            content_type=content_type,
            raw_bytes=raw_bytes,
            max_bytes=max_bytes,
        )
        return clean_name, ext, mime, digest, "document"

    if ext not in _ALLOWED_IMAGE_EXTENSIONS and ext not in _ALLOWED_AUDIO_EXTENSIONS:
        raise DomainValidationError(
            f"Unsupported attachment type '{ext or 'none'}'. "
            "Allowed: png, jpg, jpeg, webp, wav, mp3, m4a, ogg, webm, pdf, txt, csv."
        )

    mime = (content_type or "application/octet-stream").split(";")[0].strip().lower()
    if mime not in _ALLOWED_MIME_BY_EXT[ext]:
        raise DomainValidationError(f"Content type '{mime}' is not valid for '{ext}' attachments.")

    if not raw_bytes:
        raise DomainValidationError("Uploaded attachment cannot be empty.")
    if len(raw_bytes) > max_bytes:
        raise DomainValidationError(
            f"Attachment exceeds maximum allowed upload size of {max_bytes // (1024 * 1024)} MB."
        )

    for magic in _EXECUTABLE_MAGICS:
        if raw_bytes.startswith(magic):
            raise DomainValidationError(
                "Attachment blocked by security scan: executable signature."
            )

    media_type: str
    if ext in _ALLOWED_IMAGE_EXTENSIONS:
        if ext == ".png" and not raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            raise DomainValidationError("Invalid PNG file header.")
        if ext in {".jpg", ".jpeg"} and not raw_bytes.startswith(b"\xff\xd8\xff"):
            raise DomainValidationError("Invalid JPEG file header.")
        if ext == ".webp" and not (raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WEBP"):
            raise DomainValidationError("Invalid WEBP file header.")
        media_type = "fabric_sample" if is_fabric_sample else "image"
    else:
        if ext == ".wav" and not (raw_bytes.startswith(b"RIFF") and raw_bytes[8:12] == b"WAVE"):
            raise DomainValidationError("Invalid WAV file header.")
        if ext == ".ogg" and not raw_bytes.startswith(b"OggS"):
            raise DomainValidationError("Invalid OGG file header.")
        media_type = "audio"

    digest = hashlib.sha256(raw_bytes).hexdigest()
    return clean_name, ext, mime, digest, media_type


class PrivateObjectStore:
    """Tenant-isolated local/S3-compatible private object storage abstraction."""

    def __init__(self, root_dir: Path, bucket_name: str = "enquiryos-private") -> None:
        self._root = root_dir.resolve()
        self._bucket = bucket_name

    def save_document_bytes(
        self,
        *,
        organisation_id: uuid.UUID,
        document_id: uuid.UUID,
        version_id: uuid.UUID,
        filename: str,
        raw_bytes: bytes,
    ) -> str:
        """Persist raw bytes strictly beneath the tenant prefix without public exposure."""
        rel_key = f"org/{organisation_id}/docs/{document_id}/{version_id}/{filename}"
        target = (self._root / rel_key).resolve()
        if not target.is_relative_to(self._root):
            raise DomainValidationError("Resolved object path escaped storage root.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
        return f"s3://{self._bucket}/{rel_key}"

    def save_quote_pdf_bytes(
        self,
        *,
        organisation_id: uuid.UUID,
        quote_id: uuid.UUID,
        quote_revision: int,
        pdf_bytes: bytes,
    ) -> str:
        """Persist a versioned quote PDF beneath the verified tenant prefix."""
        rel_key = f"org/{organisation_id}/quotes/{quote_id}/quote-v{quote_revision}.pdf"
        target = (self._root / rel_key).resolve()
        if not target.is_relative_to(self._root):
            raise DomainValidationError("Resolved PDF path escaped storage root.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(pdf_bytes)
        return f"s3://{self._bucket}/{rel_key}"

    def save_attachment_bytes(
        self,
        *,
        organisation_id: uuid.UUID,
        attachment_id: uuid.UUID,
        filename: str,
        raw_bytes: bytes,
    ) -> str:
        """Persist multimodal attachment bytes strictly under the verified tenant prefix."""
        rel_key = f"org/{organisation_id}/attachments/{attachment_id}/{filename}"
        target = (self._root / rel_key).resolve()
        if not target.is_relative_to(self._root):
            raise DomainValidationError("Resolved attachment path escaped storage root.")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw_bytes)
        return f"s3://{self._bucket}/{rel_key}"

    def read_tenant_object(self, *, organisation_id: uuid.UUID, storage_key: str) -> bytes | None:
        """Read private object bytes only if key sits under the caller's tenant prefix."""
        prefix = f"s3://{self._bucket}/org/{organisation_id}/"
        if not storage_key.startswith(prefix):
            return None
        rel_key = storage_key[len(f"s3://{self._bucket}/") :]
        target = (self._root / rel_key).resolve()
        if not target.is_relative_to(self._root) or not target.exists():
            return None
        return target.read_bytes()

    def delete_tenant_object(self, *, organisation_id: uuid.UUID, storage_key: str) -> bool:
        """Delete a tenant-owned object strictly under the verified organisation prefix."""
        prefix = f"s3://{self._bucket}/org/{organisation_id}/"
        if not storage_key.startswith(prefix):
            return False
        rel_key = storage_key[len(f"s3://{self._bucket}/") :]
        target = (self._root / rel_key).resolve()
        if not target.is_relative_to(self._root) or not target.exists():
            return False
        target.unlink()
        return True
