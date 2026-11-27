"""
Storage for documents users attach to chat messages.

These are legal papers (contracts, pleadings, affidavits), so they get the same
treatment as marketplace verification documents: no public URL, ever.

Where they land is decided by configuration, not code:

    CHAT_DOCUMENTS_S3_BUCKET set   -> a private S3-compatible bucket (production:
                                      AWS S3 or DigitalOcean Spaces)
    CHAT_DOCUMENTS_S3_BUCKET unset -> PRIVATE_MEDIA_ROOT on local disk (dev, tests)

So development needs no AWS account, and production switches over by adding
the bucket details to its .env — no code change.
"""

from django.conf import settings

from apps.marketplace.storage import private_media_storage


_s3_storage = None


def _build_s3_storage():
    # Imported lazily so environments without a bucket never need boto3.
    from storages.backends.s3 import S3Storage

    region = settings.CHAT_DOCUMENTS_S3_REGION or None
    # Set for S3-compatible providers such as DigitalOcean Spaces. For AWS,
    # use the regional endpoint: the global s3.amazonaws.com host redirects
    # for newer regions (eu-north-1 among them), and the redirect invalidates
    # a signed URL, so every download link came back 403.
    endpoint_url = settings.CHAT_DOCUMENTS_S3_ENDPOINT_URL or (
        f"https://s3.{region}.amazonaws.com" if region else None
    )

    return S3Storage(
        bucket_name=settings.CHAT_DOCUMENTS_S3_BUCKET,
        region_name=region,
        endpoint_url=endpoint_url,
        # Blank keys fall through to boto3's own credential chain, so an
        # instance IAM role works without putting secrets in .env.
        access_key=settings.CHAT_DOCUMENTS_S3_ACCESS_KEY_ID or None,
        secret_key=settings.CHAT_DOCUMENTS_S3_SECRET_ACCESS_KEY or None,
        # No ACL: the bucket's own policy (block all public access) decides.
        default_acl=None,
        # Any URL handed out is signed and short-lived, never a public link.
        querystring_auth=True,
        querystring_expire=300,
        # Without this, boto3 signs URLs for a custom endpoint with legacy
        # SigV2, which S3-compatible providers are dropping.
        signature_version="s3v4",
        file_overwrite=False,
    )


def get_chat_document_storage():
    """
    Storage callable for `ConversationDocument.file`.

    A callable, not an instance, so the migration records an import reference
    instead of freezing one environment's backend into every other.
    """
    global _s3_storage
    if settings.CHAT_DOCUMENTS_S3_BUCKET:
        if _s3_storage is None:
            _s3_storage = _build_s3_storage()
        return _s3_storage
    return private_media_storage
