/**
 * Marketplace shared types.
 *
 * Mirrors the backend contract documented in datawise_gpt
 * `my_docs/MARKETPLACE_API.md`. Two conventions carried from the API and worth
 * knowing before editing:
 *
 * 1. **Taxonomy is addressed by slug, never by id.** Send `"criminal-law"`,
 *    not `7`. Slugs are stable and are what the search filters speak.
 * 2. **`average_rating` is a string**, not a number — DRF serialises decimals
 *    that way. Parse it at the display boundary; never assume arithmetic works.
 */

// ── Reference data ──────────────────────────────────────────────────────────

export interface TaxonomyTerm {
  id: number;
  name: string;
  slug: string;
  description?: string;
}

export interface Specialization extends TaxonomyTerm {
  practice_area?: string;
}

export interface PracticeArea extends TaxonomyTerm {
  specializations?: Specialization[];
}

export interface County extends TaxonomyTerm {
  code?: string;
  country?: string;
}

export interface VerificationDocumentType extends TaxonomyTerm {
  applies_to: 'lawyer' | 'firm' | 'both';
  is_required: boolean;
}

// ── Discovery ───────────────────────────────────────────────────────────────

/** Discriminator present on every search row so one list renders both kinds. */
export type ProfessionalType = 'lawyer' | 'firm';

export type MarketplaceSearchType = 'all' | 'lawyers' | 'firms';

export type MarketplaceSort =
  | 'relevance'
  | 'rating'
  | 'reviews'
  | 'experience'
  | 'newest';

interface ProfessionalCardBase {
  id: string;
  name: string;
  practice_areas: TaxonomyTerm[];
  specializations: TaxonomyTerm[];
  location: string;
  is_verified: boolean;
  average_rating: string;
  review_count: number;
}

export interface LawyerCard extends ProfessionalCardBase {
  type: 'lawyer';
  professional_title?: string;
  /** One-line headline the professional writes themselves. */
  tagline?: string;
  profile_photo?: string | null;
  years_of_experience: number;
  remote_consultation_available: boolean;
}

export interface FirmCard extends ProfessionalCardBase {
  type: 'firm';
  /** One-line headline the firm writes itself. */
  tagline?: string;
  logo?: string | null;
  number_of_advocates: number;
  year_established?: number | null;
}

export type ProfessionalCard = LawyerCard | FirmCard;

export interface LawyerExperience {
  organization: string;
  position: string;
  start_date: string;
  end_date?: string | null;
  is_current: boolean;
  description?: string;
}

export interface LawyerEducation {
  institution: string;
  qualification: string;
  field_of_study?: string;
  start_year?: number | null;
  end_year?: number | null;
  description?: string;
}

export interface FirmMembership {
  id: string;
  name: string;
  role: string;
}

export interface LawyerProfile extends LawyerCard {
  biography?: string;
  position?: string | null;
  languages: TaxonomyTerm[];
  office_area?: string;
  experiences: LawyerExperience[];
  education: LawyerEducation[];
  firms: FirmMembership[];
  recent_reviews: Review[];
}

export interface FirmOffice {
  label?: string;
  building?: string;
  office_area?: string;
  physical_address?: string;
  city?: string;
  county?: string | null;
  country?: string;
  is_primary: boolean;
}

export interface FirmTeamMember {
  name: string;
  role: string;
  title?: string;
  profile_id?: string | null;
}

export interface FirmProfile extends FirmCard {
  about?: string;
  biography?: string;
  email?: string;
  phone_number?: string;
  website?: string;
  languages: TaxonomyTerm[];
  offices: FirmOffice[];
  team: FirmTeamMember[];
  recent_reviews: Review[];
}

// ── Reviews ─────────────────────────────────────────────────────────────────

/**
 * `author` is deliberately not an identity — the backend returns a first name
 * and last initial, or "Verified client". There is no link back to the client
 * or the matter, by design (spec §94).
 */
export interface Review {
  id: string;
  author: string;
  rating: number;
  comment: string;
  is_mine: boolean;
  /**
   * True when this came from a past-client invitation rather than an
   * engagement the platform witnessed. Surface it — an invited review was
   * solicited by the professional being rated, and a reader weighing the
   * rating is entitled to know which kind it is.
   */
  is_invited: boolean;
  created_at: string;
  updated_at: string;
}

export interface ReviewListResponse extends Paginated<Review> {
  average_rating: string;
  review_count: number;
}

export type ReviewStatus =
  | 'published'
  | 'reported'
  | 'hidden'
  | 'removed'
  | 'pending';

export interface ReviewProfessional {
  id: string;
  type: ProfessionalType;
  name: string;
}

/**
 * The author's own view, which carries more than the public one.
 *
 * `status` matters here: a review that was hidden or removed by moderation is
 * still returned to its author with that status rather than silently vanishing,
 * so the UI must show the state instead of assuming everything listed is live.
 */
export interface MyReview extends Review {
  professional: ReviewProfessional;
  status: ReviewStatus;
  status_display: string;
  legal_request: string;
}

/**
 * An engagement the client may review. Eligibility is *accepted request +
 * conversation exists* — not completion (nothing sets `completed`), and not a
 * reply from the professional either: someone who accepts and then goes silent
 * stays reviewable, which is exactly the review a client most needs to leave.
 */
export interface EligibleEngagement {
  id: string;
  professional: ReviewProfessional;
  title: string;
  practice_area: string;
  conversation_id: string;
  responded_at: string;
}

/**
 * The moderator's view of a review — `GET /marketplace/admin/reviews/`.
 *
 * Carries what the public and author views deliberately do not: who wrote it,
 * whether the professional solicited it by invitation, and every report filed
 * against it. Deciding a defamation complaint turns on exactly that provenance.
 */
export interface AdminReviewReport {
  reason: string;
  reason_display: string;
  details: string;
  reported_by: string | null;
  resolved: boolean;
  created_at: string;
}

export interface AdminReview {
  id: string;
  client_email: string | null;
  author: string;
  professional: ReviewProfessional;
  rating: number;
  comment: string;
  status: ReviewStatus;
  is_invited: boolean;
  invitation: string | null;
  invited_by_email: string | null;
  invited_contact: { name: string; email: string; phone: string } | null;
  legal_request: string | null;
  conversation: string | null;
  reports: AdminReviewReport[];
  open_report_count: number;
  moderated_by: string | null;
  moderated_at: string | null;
  moderation_notes: string;
  created_at: string;
  updated_at: string;
}

/** The three states moderation moves between; `pending` is deliberately absent. */
export type ReviewModerationAction = 'publish' | 'hide' | 'remove';

export interface ReviewModerationPayload {
  action: ReviewModerationAction;
  notes: string;
  resolve_reports?: boolean;
}

export interface CreateReviewPayload {
  legal_request: string;
  rating: number;
  comment: string;
}

/**
 * One row of `GET /firms/mine/` — the firm plus the role you hold in it.
 * Call it after login to decide whether to show firm management at all; an
 * empty array means the user administers no firm.
 */
export interface FirmMembershipEntry {
  firm: MyFirm;
  role: FirmMemberRole;
  is_firm_admin: boolean;
}

// ── Notifications ───────────────────────────────────────────────────────────

export type NotificationKind =
  | 'request_received'
  | 'request_accepted'
  | 'request_declined'
  | 'message_received'
  | 'review_received'
  | 'profile_approved'
  | 'profile_rejected'
  | 'profile_info_requested'
  | 'profile_suspended'
  | 'badge_activated';

/**
 * `link` is a **frontend path**, not an API route — a notification exists to
 * take someone to a screen, so it can be navigated to directly.
 *
 * `email_sent` records whether the courtesy copy actually went out. There is
 * no retry behind it, so a silent failure that nobody can see would be worse
 * than a visible one.
 */
export interface AppNotification {
  id: string;
  kind: NotificationKind;
  kind_display: string;
  title: string;
  body: string;
  link: string;
  is_read: boolean;
  read_at: string | null;
  email_sent: boolean;
  created_at: string;
}

export interface NotificationListResponse extends Paginated<AppNotification> {
  /** Badge count across everything, ignoring any `?unread=` filter. */
  unread_count: number;
}

// ── Past-client review invitations ──────────────────────────────────────────

export type InvitationStatus = 'pending' | 'accepted' | 'revoked' | 'expired';

/**
 * The professional's own view of an invitation they issued.
 *
 * `invite_url` is the delivery mechanism, not a convenience: nothing in the
 * backend sends email or SMS, so the professional shares this link themselves.
 * It is null once the invitation is spent or expired.
 */
export interface ReviewInvitation {
  id: string;
  client_name: string;
  email: string;
  phone: string;
  status: InvitationStatus;
  status_display: string;
  is_redeemable: boolean;
  has_review: boolean;
  invite_url: string | null;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
}

export interface CreateInvitationPayload {
  client_name: string;
  email?: string;
  phone?: string;
  /** Present only when inviting as a firm; requires firm-admin rights. */
  firm?: string;
}

/**
 * What the invitee sees on the public link — who is asking, and nothing else.
 * A leaked token must not become a data source.
 */
export interface PublicInvitation {
  client_name: string;
  professional: ReviewProfessional;
  expires_at: string;
}

export type ReviewReportReason =
  | 'not_a_client'
  | 'abusive'
  | 'false_claim'
  | 'confidential'
  | 'spam'
  | 'other';

// ── Legal requests ──────────────────────────────────────────────────────────

export type RequestStatus =
  | 'pending'
  | 'accepted'
  | 'declined'
  | 'cancelled'
  | 'completed'
  | 'expired';

/**
 * `completed` and `expired` are valid statuses with nothing behind them yet —
 * no endpoint sets either. They are here so the union matches the backend enum,
 * not because any UI should wait on them.
 */
export interface RequestTarget {
  id: string;
  type: ProfessionalType;
  name: string;
  is_verified: boolean;
}

interface LegalRequestBase {
  id: string;
  title: string;
  description: string;
  practice_area: string;
  practice_area_slug: string;
  specialization: string | null;
  county: string | null;
  city: string;
  remote_requested: boolean;
  status: RequestStatus;
  status_display: string;
  response_note: string;
  responded_at: string | null;
  payment_required: boolean;
  payment_status: string;
  amount: string | null;
  currency: string;
  conversation_id?: string | null;
  created_at: string;
  updated_at: string;
}

/** What the client who sent the request sees. */
export interface ClientLegalRequest extends LegalRequestBase {
  target: RequestTarget;
  contact_name: string;
  contact_phone: string;
  can_cancel: boolean;
}

/**
 * What the professional on the receiving end sees.
 *
 * `contact_phone` comes back `""` until the request is accepted — the backend
 * withholds it so a professional cannot harvest numbers by never responding.
 * Render that as locked-until-accepted, not as a blank field that looks broken.
 */
export interface InboxLegalRequest extends LegalRequestBase {
  target_type: ProfessionalType;
  client_email: string;
  client_name: string;
  contact_phone: string;
  can_respond: boolean;
}

export type LegalRequest = ClientLegalRequest | InboxLegalRequest;

/** Only the inbox carries the badge count; it ignores any `?status=` filter. */
export interface RequestInboxResponse extends Paginated<InboxLegalRequest> {
  pending_count: number;
}

/** Exactly one of `lawyer` / `firm` is sent, never both. */
export interface CreateLegalRequestPayload {
  lawyer?: string;
  firm?: string;
  practice_area: string;
  specialization?: string;
  title: string;
  description: string;
  county?: string;
  city?: string;
  remote_requested: boolean;
  contact_name?: string;
  contact_phone?: string;
}

// ── Onboarding (the owner's own profile) ────────────────────────────────────

export type ProfileStatus =
  | 'draft'
  | 'submitted'
  | 'under_review'
  | 'approved'
  | 'rejected'
  | 'suspended';

export interface LawyerExperienceEntry extends LawyerExperience {
  id: number;
}

export interface LawyerEducationEntry extends LawyerEducation {
  id: number;
}

export interface VerificationDocument {
  id: number;
  /** Slug; `document_type_name` carries the display label. */
  document_type: string;
  document_type_name: string;
  original_filename: string;
  size_bytes: number;
  notes: string;
  /**
   * Authorised download route, not a media path — these live on private
   * storage and re-check permission on every fetch, so it needs the auth
   * header like any other endpoint.
   */
  download_url: string;
  uploaded_at: string;
}

/**
 * The owner's view of their own profile — the single resource the whole wizard
 * PATCHes against.
 *
 * **Taxonomy here is slugs, not objects.** The public profile expands
 * `practice_areas` into `{id, name, slug}` records; this endpoint returns bare
 * slug strings in both directions, and `position` and `county` are single slugs
 * rather than nested objects. Resolve them against the taxonomy queries when a
 * display name is needed.
 *
 * `submission_errors` is a **live checklist**: it recomputes on every GET and
 * PATCH. Render it as the progress panel and gate Submit on it being empty.
 * Never reimplement those rules client-side — they will drift from the server's.
 */
export interface MyLawyerProfile {
  id: string;
  email: string;
  status: ProfileStatus;

  first_name: string;
  middle_name: string;
  last_name: string;
  display_name: string;
  full_name: string;
  public_name: string;
  profile_photo: string | null;
  phone_number: string;
  /** Set at approval, admin-maintained. Read-only to the advocate. */
  practising_number: string | null;

  professional_title: string;
  tagline: string;
  /** Slug, e.g. `"partner"` — not an id and not an object. */
  position: string | null;
  years_of_experience: number;
  biography: string;

  practice_areas: string[];
  specializations: string[];
  languages: string[];

  country: string;
  /** Slug, e.g. `"kisumu"`. */
  county: string | null;
  city: string;
  office_area: string;
  physical_address: string;
  remote_consultation_available: boolean;

  experiences: LawyerExperienceEntry[];
  education: LawyerEducationEntry[];
  verification_documents: VerificationDocument[];

  average_rating: string;
  review_count: number;

  /** Wizard chrome comes from these three — don't recompute them. */
  is_editable: boolean;
  is_submittable: boolean;
  is_public: boolean;
  submission_errors: string[];

  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

/** Every field the wizard can PATCH. Taxonomy goes by slug, never by id. */
export interface LawyerProfilePatch {
  first_name?: string;
  middle_name?: string;
  last_name?: string;
  display_name?: string;
  phone_number?: string;
  professional_title?: string;
  tagline?: string;
  /** Slug, not an id — sending a number returns 400. */
  position?: string | null;
  years_of_experience?: number;
  biography?: string;
  practice_areas?: string[];
  specializations?: string[];
  languages?: string[];
  county?: string | null;
  city?: string;
  office_area?: string;
  physical_address?: string;
  remote_consultation_available?: boolean;
}

// ── Firm onboarding ─────────────────────────────────────────────────────────

export type FirmMemberRole =
  | 'firm_admin'
  | 'partner'
  | 'senior_associate'
  | 'associate'
  | 'advocate'
  | 'staff';

export interface FirmOfficeEntry {
  id: number;
  label: string;
  country: string;
  /** Slug, like everywhere else on the management endpoints. */
  county: string | null;
  city: string;
  building: string;
  office_area: string;
  physical_address: string;
  is_primary: boolean;
}

/**
 * `lawyer_profile_id` is null unless that member's own profile is public — a
 * teammate's draft profile must not be reachable through the firm page.
 */
export interface FirmMemberEntry {
  id: number;
  user_email: string;
  name: string;
  role: FirmMemberRole;
  title: string;
  is_active: boolean;
  lawyer_profile_id: string | null;
  joined_at: string;
}

/**
 * A firm as its administrators manage it.
 *
 * Addressed by **firm id, not `me`** — one person can administer several firms,
 * and authority comes from membership rather than from the account. Taxonomy is
 * slugs here, same as the lawyer management endpoint.
 */
export interface FirmRosterEntry {
  id: number;
  full_name: string;
  practising_number: string;
  practice_areas: string[];
  focus: string;
}

/**
 * A firm asking for an advocate to be added to its roster after approval.
 *
 * The roster is verified and the firm's practice areas are derived from it, so
 * a firm cannot append to it directly: it asks, an administrator checks the
 * practising number, and approval is what puts the advocate on the firm's page.
 */
export interface FirmRosterRequest {
  id: number;
  full_name: string;
  practising_number: string;
  /** Practice-area slugs, as everywhere else in firm management. */
  practice_areas: string[];
  focus: string;
  status: ApplicationStatus;
  status_display: string;
  requested_at: string;
  requested_by_email: string | null;
  reviewed_at: string | null;
  review_notes: string;
}

export interface FirmRosterRequestPayload {
  full_name: string;
  practising_number: string;
  practice_areas: string[];
  focus?: string;
}

/** The admin queue row: the same request, plus who asked and what it clashes with. */
export interface RosterRequestQueueEntry {
  id: number;
  firm_id: string;
  firm_name: string;
  full_name: string;
  practising_number: string;
  /** Names, not slugs — this row is read, not edited. */
  practice_areas: string[];
  focus: string;
  status: ApplicationStatus;
  requested_at: string;
  requested_by_email: string | null;
  credential_conflicts: string[];
  reviewed_at: string | null;
  review_notes: string;
}

export interface MyFirm {
  id: string;
  status: ProfileStatus;
  name: string;
  trading_name: string;
  public_name: string;
  logo: string | null;
  /** Set at approval, admin-maintained. Read-only to the firm. */
  kra_pin: string | null;
  email: string;
  phone_number: string;
  website: string;
  tagline: string;
  about: string;
  biography: string;
  year_established: number | null;
  number_of_advocates: number;

  /** Read-only: the union of what the firm's roster and member advocates practise. */
  practice_areas: string[];
  specializations: string[];
  languages: string[];

  offices: FirmOfficeEntry[];
  members: FirmMemberEntry[];
  /** Advocates the firm vouched for who hold no platform account. */
  roster: FirmRosterEntry[];
  verification_documents: VerificationDocument[];

  average_rating: string;
  review_count: number;

  is_editable: boolean;
  is_submittable: boolean;
  is_public: boolean;
  submission_errors: string[];

  submitted_at: string | null;
  reviewed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface FirmPatch {
  name?: string;
  trading_name?: string;
  email?: string;
  phone_number?: string;
  website?: string;
  tagline?: string;
  about?: string;
  biography?: string;
  year_established?: number | null;
  number_of_advocates?: number;
  // No practice_areas: they are derived from the firm's advocates and the
  // server never accepts them here.
  specializations?: string[];
  languages?: string[];
}

export interface FirmOfficePayload {
  label?: string;
  county?: string | null;
  city?: string;
  building?: string;
  office_area?: string;
  physical_address?: string;
  is_primary?: boolean;
}

// ── Admin moderation ────────────────────────────────────────────────────────

/**
 * Decisions an administrator can record (spec §89–§92).
 *
 * `rejected` and `info_requested` **require notes** — that text is what the
 * professional is shown, so the server refuses without it. `info_requested`
 * returns the profile to `draft` so they can edit and resubmit; it is the
 * gentler option and worth offering before rejection.
 */
export type ModerationAction =
  | 'approved'
  | 'rejected'
  | 'info_requested'
  | 'suspended'
  | 'reactivated';

export interface ModerationAuditEntry {
  id: number;
  action: string;
  action_display: string;
  actor_email: string;
  previous_status: ProfileStatus | null;
  new_status: ProfileStatus | null;
  notes: string;
  created_at: string;
}

export interface ModerationQueueRow {
  id: string;
  status: ProfileStatus;
  submitted_at: string | null;
  created_at: string;
  document_count: number;
  /** Lawyers carry names; firms carry `name`. */
  name?: string;
  public_name?: string;
  full_name?: string;
}

export interface ModerationStatsBlock {
  total: number;
  pending: number;
  approved: number;
  rejected: number;
  suspended: number;
  draft: number;
}

export interface MarketplaceAdminStats {
  lawyers: ModerationStatsBlock;
  firms: ModerationStatsBlock;
}

/**
 * The queue detail — the professional's own management payload plus the
 * moderation-only fields. `review_notes` and `reviewed_by_email` are never in
 * the professional's own response.
 */
export interface ModerationDetail {
  id: string;
  status: ProfileStatus;
  public_name: string;
  name?: string;
  review_notes: string;
  reviewed_by_email: string | null;
  reviewed_at: string | null;
  submitted_at: string | null;
  created_at: string;
  updated_at: string;
  submission_errors: string[];
  is_public: boolean;
  verification_documents: VerificationDocument[];
  audit_entries: ModerationAuditEntry[];
  /**
   * What the moderator is actually checking against the LSK roll. The API has
   * always sent these; the panel simply never rendered them, so the screen
   * asked for a decision without showing the grounds for it (PS3).
   */
  practising_number?: string;
  kra_pin?: string;
  email?: string;
  phone_number?: string;
  roster?: {
    id: string;
    full_name: string;
    practising_number: string;
    practice_areas: string[];
    focus: string;
  }[];
  [key: string]: unknown;
}

// ── Conversations and messaging ─────────────────────────────────────────────

export type ConversationStatus = 'active' | 'closed';

/**
 * `participant` is always the *other* party — the client sees the professional,
 * the professional sees the client. One user can be a client in one thread and
 * a professional in another, which is why `type` includes `'client'`. Build one
 * list component, not two.
 */
export interface ConversationParticipant {
  id: string;
  type: ProfessionalType | 'client';
  name: string;
  is_verified?: boolean;
}

export interface ConversationPreview {
  preview: string;
  sender_name: string;
  is_mine: boolean;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  participant: ConversationParticipant;
  legal_request_id: string;
  subject: string;
  practice_area: string;
  status: ConversationStatus;
  unread_count: number;
  last_message: ConversationPreview | null;
  last_message_at: string | null;
  created_at: string;
}

export interface ConversationListResponse extends Paginated<ConversationSummary> {
  /** Header badge across every thread, not just this page. */
  total_unread: number;
}

/**
 * `is_read` means "seen by the other side" — one boolean per message, not a
 * per-person receipt. For a firm, two administrators share one read state.
 *
 * `sender_name` is deliberately not stable across viewers: a client sees the
 * firm's name on every professional-side message, while firm-side viewers see
 * the actual colleague. Don't cache it as an identity.
 */
export interface Message {
  id: string;
  sender_name: string;
  is_mine: boolean;
  is_from_client: boolean;
  content: string;
  /** Points at the authorised download route, not a public media path. */
  attachment_url: string | null;
  attachment_filename: string;
  /** Bytes. Null when the file is gone or there is no attachment. */
  attachment_size: number | null;
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

/** The thread is not paginated — it is a cursor feed, oldest-first. */
export interface MessageThreadResponse {
  results: Message[];
  cursor: string | null;
  unread_count: number;
}

// ── Envelopes ───────────────────────────────────────────────────────────────

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export interface MarketplaceSearchResponse extends Paginated<ProfessionalCard> {
  type: MarketplaceSearchType;
  filters_applied: Record<string, unknown>;
}

// ── Search filters ──────────────────────────────────────────────────────────

/**
 * The filter set, shaped to mirror the query string 1:1 so a filtered search is
 * shareable. Repeatable params are arrays; `remote` and `verified` are
 * tri-state — `undefined` means "no opinion", which is not the same as `false`.
 */
export interface MarketplaceFilters {
  q: string;
  type: MarketplaceSearchType;
  practice_area: string[];
  specialization: string[];
  county: string[];
  language: string[];
  city: string;
  remote?: boolean;
  verified?: boolean;
  min_rating?: number;
  sort: MarketplaceSort;
  page: number;
}

// ── Join applications ───────────────────────────────────────────────────────
// The front door for professionals: applying needs no account, and approval
// is what mints one. Only two applicant types exist — a practising number is
// the only credential the platform can check, so someone without one is never
// invited to apply.

export type ApplicantType = 'advocate' | 'firm';

export type ApplicationStatus =
  | 'submitted'
  | 'under_review'
  | 'approved'
  | 'rejected';

/** One advocate a firm lists. They hold no account; the firm vouches for them. */
export interface ApplicationRosterEntry {
  id: number;
  full_name: string;
  practising_number: string;
  practice_areas: string[];
  focus: string;
}

/** What the applicant gets back — deliberately no internal review notes. */
export interface ApplicationReceipt {
  id: string;
  applicant_type: ApplicantType;
  applicant_type_display: string;
  display_name: string;
  contact_email: string;
  status: ApplicationStatus;
  submitted_at: string;
}

/** A row in the administrator's queue. */
export interface ApplicationQueueEntry {
  id: string;
  applicant_type: ApplicantType;
  display_name: string;
  credential: string;
  contact_email: string;
  contact_phone: string;
  status: ApplicationStatus;
  submitted_at: string;
  roster_size: number;
}

/** The full submission, as the reviewer sees it. */
export interface ApplicationDetail {
  id: string;
  applicant_type: ApplicantType;
  status: ApplicationStatus;
  contact_email: string;
  contact_phone: string;
  first_name: string;
  middle_name: string;
  last_name: string;
  full_name: string;
  practising_number: string;
  firm_name: string;
  kra_pin: string;
  practice_areas: string[];
  county: string | null;
  city: string;
  roster: ApplicationRosterEntry[];
  /**
   * Credentials on this application that already exist elsewhere on the
   * platform. Reported, never enforced — an advocate may legitimately hold
   * their own listing *and* appear on their firm's roster.
   */
  credential_conflicts: string[];
  submitted_at: string;
  reviewed_at: string | null;
  reviewed_by_email: string | null;
  review_notes: string;
  created_user: string | null;
  lawyer_profile: string | null;
  firm_profile: string | null;
}

export interface ApplicationRosterPayload {
  full_name: string;
  practising_number: string;
  practice_areas: number[];
  focus: string;
}

export interface ApplicationPayload {
  applicant_type: ApplicantType;
  contact_email: string;
  contact_phone: string;
  first_name?: string;
  middle_name?: string;
  last_name?: string;
  practising_number?: string;
  firm_name?: string;
  kra_pin?: string;
  /**
   * An advocate's own areas. Absent on a firm application: a firm is listed
   * under what the advocates on its roster practise, so each roster entry
   * carries them and the firm states none.
   */
  practice_areas?: number[];
  county?: number | null;
  city?: string;
  roster?: ApplicationRosterPayload[];
  /** The applicant confirming they have read the privacy policy. Required. */
  accept_privacy: boolean;
  /** Honeypot — always empty from a real submission. */
  website?: string;
}

export interface ApplicationDecisionPayload {
  action: 'approve' | 'reject';
  notes?: string;
}
