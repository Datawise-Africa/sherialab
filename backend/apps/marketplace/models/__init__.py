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
    ProfessionalStanding,
    missing_required_documents,
)
from .conversation import Conversation, ConversationQuerySet, Message, MessageQuerySet
from .enums import (
    ConversationStatus,
    EngagementStage,
    FirmMemberRole,
    InvitationStatus,
    NotificationKind,
    PaymentStatus,
    ProfessionalKind,
    ProfileStatus,
    RequestStatus,
    RequestUrgency,
    ReviewReportReason,
    ReviewStatus,
    VerificationStatus,
    VerificationSubject,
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
    ProfessionalVerificationCheck,
    VerificationDocument,
    VerificationDocumentType,
)

__all__ = [
    'administered_firm_ids',
    'ApplicantType',
    'ApplicationRosterEntry',
    'ApplicationStatus',
    'Conversation',
    'ConversationQuerySet',
    'ConversationStatus',
    'County',
    'EngagementStage',
    'FirmMember',
    'FirmMemberRole',
    'FirmOffice',
    'FirmProfile',
    'FirmRosterMember',
    'FirmRosterRequest',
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
    'MINIMUM_FIRM_ADVOCATES',
    'missing_required_documents',
    'ModeratedProfile',
    'ModeratedProfileQuerySet',
    'ModerationAction',
    'Notification',
    'NotificationKind',
    'NotificationQuerySet',
    'PaymentStatus',
    'PracticeArea',
    'ProfessionalKind',
    'ProfessionalPosition',
    'ProfessionalStanding',
    'ProfessionalVerificationCheck',
    'ProfileStatus',
    'recalculate_rating',
    'RequestStatus',
    'RequestUrgency',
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
    'VerificationStatus',
    'VerificationSubject',
]
