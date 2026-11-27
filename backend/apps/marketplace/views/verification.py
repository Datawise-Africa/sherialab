"""
Verification document download and removal (spec §21, §96).

Uploading is gone: documents are no longer collected at onboarding, which a
practising number now stands in for. Files filed before that change still
exist, so the authorisation-checked download path stays exactly as strict as
it was — `PrivateMediaStorage.url()` raises and PRIVATE_MEDIA_ROOT sits
outside MEDIA_ROOT, so this view is the only route to one.
"""

from django.http import FileResponse
from rest_framework import status
from rest_framework.exceptions import NotFound
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.marketplace.models import VerificationDocument

from .lawyer import require_editable

# One constant, used for "no such document" AND "not yours". The two cases must
# be indistinguishable: if the unauthorised case said anything different, the
# difference would confirm that a given document id exists.
DOCUMENT_NOT_FOUND = "Document not found."


class VerificationDocumentDetailView(APIView):
    """
    DELETE /api/marketplace/documents/<document_id>/

    Only the owner may remove a document, and only while the profile is
    editable — a document cannot be pulled out from under a reviewer.
    """

    permission_classes = [IsAuthenticated]

    def delete(self, request, document_id):
        document = self._get_document(request, document_id)
        require_editable(document.profile)
        document.file.delete(save=False)
        document.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    def _get_document(self, request, document_id):
        document = VerificationDocument.objects.filter(pk=document_id).first()
        if document is None or not document.is_accessible_by(request.user):
            raise NotFound(DOCUMENT_NOT_FOUND)
        return document


class VerificationDocumentDownloadView(APIView):
    """
    GET /api/marketplace/documents/<document_id>/download/

    Streams a private file after re-checking authorisation. Administrators may
    read any document; everyone else only their own (or their firm's, if they
    administer it).
    """

    permission_classes = [IsAuthenticated]

    def get(self, request, document_id):
        document = VerificationDocument.objects.filter(pk=document_id).first()
        if document is None or not document.is_accessible_by(request.user):
            raise NotFound(DOCUMENT_NOT_FOUND)

        try:
            handle = document.file.open('rb')
        except (FileNotFoundError, ValueError) as exc:
            raise NotFound("The stored file is no longer available.") from exc

        response = FileResponse(
            handle,
            as_attachment=True,
            filename=document.original_filename or document.file.name.rsplit('/', 1)[-1],
        )
        # Verification documents are personal data; keep them out of every cache
        # between here and the browser.
        response['Cache-Control'] = 'private, no-store'
        return response


__all__ = [
    'VerificationDocumentDetailView',
    'VerificationDocumentDownloadView',
]
