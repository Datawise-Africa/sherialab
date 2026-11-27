"""Regression coverage for validators referenced by marketplace migration 0016."""
from io import BytesIO

import pytest
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.migrations.loader import MigrationLoader
from PIL import Image

from apps.marketplace.validators import (
    MAX_PUBLIC_IMAGE_BYTES,
    validate_public_image_extension,
    validate_public_image_size,
    validate_safe_file_signature,
)


def _uploaded_image(fmt='PNG', name='profile.png'):
    content = BytesIO()
    Image.new('RGB', (8, 8), color='blue').save(content, format=fmt)
    return SimpleUploadedFile(name, content.getvalue(), content_type='image/png')


@pytest.mark.parametrize('fmt,name', [
    ('PNG', 'profile.png'), ('JPEG', 'profile.jpg'), ('WEBP', 'profile.webp'),
])
def test_public_image_accepts_supported_formats(fmt, name):
    uploaded = _uploaded_image(fmt, name)
    validate_public_image_extension(uploaded)
    validate_public_image_size(uploaded)
    uploaded.seek(3)
    validate_safe_file_signature(uploaded)
    assert uploaded.tell() == 3


def test_public_image_rejects_renamed_non_image():
    uploaded = SimpleUploadedFile('profile.jpg', b'<script>not an image</script>')
    with pytest.raises(ValidationError):
        validate_safe_file_signature(uploaded)


def test_public_image_rejects_format_extension_mismatch():
    with pytest.raises(ValidationError):
        validate_safe_file_signature(_uploaded_image('PNG', 'profile.jpg'))


def test_public_image_rejects_oversized_upload():
    image = _uploaded_image()
    image.size = MAX_PUBLIC_IMAGE_BYTES + 1
    with pytest.raises(ValidationError):
        validate_public_image_size(image)


def test_historic_marketplace_migration_can_be_imported():
    # Django must import ALL migrations before executing any database operations.
    loader = MigrationLoader(None)
    assert ('marketplace', '0016_marketplace_maturity') in loader.disk_migrations
