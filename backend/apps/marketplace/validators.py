"""
Upload validation for marketplace files (spec §93).

Verification documents are attacker-reachable input: any registered user can
upload one. Both the extension and the size are checked, and the checks live on
the model field so they apply to the admin and any future ingestion path, not
only to the DRF serializer.
"""

import warnings
from pathlib import Path

from PIL import Image, UnidentifiedImageError
from django.core.exceptions import ValidationError
from django.core.validators import FileExtensionValidator

# Scanned certificates and photographed IDs, nothing executable or archived.
VERIFICATION_DOCUMENT_EXTENSIONS = ['pdf', 'png', 'jpg', 'jpeg', 'webp']

MAX_VERIFICATION_DOCUMENT_BYTES = 10 * 1024 * 1024  # 10 MB

validate_document_extension = FileExtensionValidator(
    allowed_extensions=VERIFICATION_DOCUMENT_EXTENSIONS,
    message="Unsupported file type. Upload a PDF or an image (%(allowed_extensions)s).",
)


def validate_document_size(value):
    """Reject oversized uploads with a message that states the actual limit."""
    size = getattr(value, 'size', None)
    if size is not None and size > MAX_VERIFICATION_DOCUMENT_BYTES:
        limit_mb = MAX_VERIFICATION_DOCUMENT_BYTES // (1024 * 1024)
        raise ValidationError(
            f"File is too large ({size / (1024 * 1024):.1f} MB). The limit is {limit_mb} MB."
        )


VERIFICATION_DOCUMENT_VALIDATORS = [validate_document_extension, validate_document_size]


# --- Message attachments (spec §50) -----------------------------------------
#
# Same allowlist as verification documents, and for the same reason: a client
# sending evidence photographs a charge sheet or a contract. Kept as its own
# constant rather than an alias so the two limits can diverge — a conversation
# attachment and a practising certificate are not the same kind of file — without
# one change silently loosening the other.

MESSAGE_ATTACHMENT_EXTENSIONS = list(VERIFICATION_DOCUMENT_EXTENSIONS)

MAX_MESSAGE_ATTACHMENT_BYTES = MAX_VERIFICATION_DOCUMENT_BYTES

validate_attachment_extension = FileExtensionValidator(
    allowed_extensions=MESSAGE_ATTACHMENT_EXTENSIONS,
    message="Unsupported file type. Attach a PDF or an image (%(allowed_extensions)s).",
)


def validate_attachment_size(value):
    size = getattr(value, 'size', None)
    if size is not None and size > MAX_MESSAGE_ATTACHMENT_BYTES:
        limit_mb = MAX_MESSAGE_ATTACHMENT_BYTES // (1024 * 1024)
        raise ValidationError(
            f"Attachment is too large ({size / (1024 * 1024):.1f} MB). The limit is {limit_mb} MB."
        )


MESSAGE_ATTACHMENT_VALIDATORS = [validate_attachment_extension, validate_attachment_size]


# --- Public profile images (referenced by migration 0016_marketplace_maturity)
# Keep these module-level names stable: historic Django migrations import them.
PUBLIC_IMAGE_EXTENSIONS = ['jpg', 'jpeg', 'png', 'webp']
MAX_PUBLIC_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MiB

validate_public_image_extension = FileExtensionValidator(
    allowed_extensions=PUBLIC_IMAGE_EXTENSIONS,
    message="Unsupported image type. Use JPG, PNG or WebP (%(allowed_extensions)s).",
)


def validate_public_image_size(value):
    """Limit public-facing profile and firm images to 5 MiB."""
    size = getattr(value, 'size', None)
    if size is not None and size > MAX_PUBLIC_IMAGE_BYTES:
        raise ValidationError('Image is too large. The maximum is 5 MB.')


def validate_safe_file_signature(value):
    """Reject renamed/non-image files and damaged JPG/PNG/WebP uploads.

    Validate the detected format against the filename extension. Restore the
    stream position so Django's storage backend can save the same upload.
    This checks image structure, not whether the image is free of malware.
    """
    filename = getattr(value, 'name', '') or ''
    extension = Path(filename).suffix.lower().lstrip('.')
    expected_formats = {
        'jpg': 'JPEG', 'jpeg': 'JPEG', 'png': 'PNG', 'webp': 'WEBP',
    }
    expected = expected_formats.get(extension)
    if expected is None:
        raise ValidationError('Unsupported public image extension.')

    try:
        original_position = value.tell()
    except (AttributeError, OSError, ValueError):
        original_position = None

    try:
        value.seek(0)
        with warnings.catch_warnings():
            warnings.simplefilter('error', Image.DecompressionBombWarning)
            with Image.open(value) as image:
                if image.format != expected:
                    raise ValidationError(
                        'Image content does not match its file extension.'
                    )
                image.verify()
    except (OSError, ValueError, SyntaxError, UnidentifiedImageError,
            Image.DecompressionBombWarning, Image.DecompressionBombError,
            AttributeError) as exc:
        raise ValidationError('Invalid or corrupted image file.') from exc
    finally:
        try:
            value.seek(original_position if original_position is not None else 0)
        except (AttributeError, OSError, ValueError):
            pass


PUBLIC_IMAGE_VALIDATORS = [
    validate_public_image_extension,
    validate_public_image_size,
    validate_safe_file_signature,
]
