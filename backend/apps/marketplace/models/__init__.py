"""
Marketplace models.

Split by entity rather than kept in one file so the module stays navigable as
requests, conversations and reviews land in later phases. Everything is
re-exported here, so `from apps.marketplace.models import LawyerProfile` works
regardless of which module a model lives in.
"""

from .application import (
    ApplicantType,
    ApplicationRosterEntry,
    ApplicationStatus,
    MarketplaceApplication,
)
from .common import (
    ModeratedProfile,
    ModeratedProfileQuerySet,
    missing_required_documents,
)
from .conversation import Conversation, ConversationQuerySet, Message, MessageQuerySet
from .enums import (
    ConversationStatus,
    FirmMemberRole,
    InvitationStatus,
    NotificationKind,
    PaymentStatus,
    ProfileStatus,
    RequestStatus,
    ReviewReportReason,
    ReviewStatus,
)
from .firm import (
    MINIMUM_FIRM_ADVOCATES,
    FirmMember,
    FirmOffice,
    FirmProfile,
    FirmRosterMember,
)
from .invitation import ReviewInvitation, ReviewInvitationQuerySet
from .lawyer import LawyerEducation, LawyerExperience, LawyerProfile
from .notification import Notification, NotificationQuerySet
from .request import LegalRequest, LegalRequestQuerySet, administered_firm_ids
from .roster_request import FirmRosterRequest
from .review import Review, ReviewQuerySet, ReviewReport, recalculate_rating
from .taxonomy import (
    County,
    Language,
    PracticeArea,
    ProfessionalPosition,
    Specialization,
)
from .verification import (
    MarketplaceAuditLog,
    ModerationAction,
    VerificationDocument,
    VerificationDocumentType,
)

__all__ = [
    'ApplicantType',
    'ApplicationRosterEntry',
    'ApplicationStatus',
    'Conversation',
    'ConversationQuerySet',
    'ConversationStatus',
    'County',
    'FirmMember',
    'FirmMemberRole',
    'FirmOffice',
    'FirmProfile',
    'FirmRosterMember',
    'FirmRosterRequest',
    'MINIMUM_FIRM_ADVOCATES',
    'InvitationStatus',
    'Language',
    'LawyerEducation',
    'LawyerExperience',
    'LawyerProfile',
    'LegalRequest',
    'LegalRequestQuerySet',
    'MarketplaceApplication',
    'MarketplaceAuditLog',
    'Message',
    'MessageQuerySet',
    'ModeratedProfile',
    'ModeratedProfileQuerySet',
    'ModerationAction',
    'Notification',
    'NotificationKind',
    'NotificationQuerySet',
    'PaymentStatus',
    'PracticeArea',
    'ProfessionalPosition',
    'ProfileStatus',
    'RequestStatus',
    'Review',
    'ReviewInvitation',
    'ReviewInvitationQuerySet',
    'ReviewQuerySet',
    'ReviewReport',
    'ReviewReportReason',
    'ReviewStatus',
    'Specialization',
    'VerificationDocument',
    'VerificationDocumentType',
    'administered_firm_ids',
    'missing_required_documents',
    'recalculate_rating',
]
