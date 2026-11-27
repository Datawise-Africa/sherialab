from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVectorField
from django.db import models
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.conf import settings

import logging
import uuid
from pathlib import Path
from .legal_domains import canonical_legal_domain
from .storage import get_chat_document_storage

import re

logger = logging.getLogger(__name__)

# The scraper took the citation out of Kenya Law's page along with the label of
# the "Copy" button sitting next to it, and with the non-breaking spaces that
# page uses for alignment. 4,288 of 5,565 rows read
# "[2025]\xa0KEHC\xa04253\xa0(KLR)               Copy" — which is what the
# search results then render (Y9). Cleaned on the way in so no writer, ingest
# or otherwise, can put it back.
_CITATION_TRAILING_COPY = re.compile(r"\s*\bCopy\s*$", re.IGNORECASE)


_CHAPTER_NUMERAL = re.compile(r"^(Chapter\s+)(\S+)", re.IGNORECASE)


def clean_chapter(value):
    """Normalise the numeral word in a chapter label.

    The imported constitution carries "Chapter ONE — …" and "Chapter TWELVE — …"
    beside "Chapter Two" and "Chapter Three" — the shout is an artefact of the
    source document, and it reads as two different labelling schemes on the
    chapter list (CN1). Only the numeral is touched; the chapter's own title is
    content and stays exactly as it was written.
    """
    if not value:
        return value
    return _CHAPTER_NUMERAL.sub(
        lambda m: f"{m.group(1).title()}{m.group(2).capitalize()}", value.strip()
    )


def clean_citation(value):
    """Strip the scraper's "Copy" affordance and normalise whitespace."""
    if not value:
        return value
    text = _CITATION_TRAILING_COPY.sub("", value.replace("\xa0", " "))
    return " ".join(text.split()) or None


class Case(models.Model):
    """
    Primary PostgreSQL model for legal cases
    This is the single source of truth for all case data
    Matches the Excel schema from 'Compiled Sheria Corpus.xlsx'
    """
    # Primary identifier (auto-generated since case_number is not unique)
    id = models.AutoField(primary_key=True)
    
    # Case identifiers from Excel
    case_number = models.CharField(
        max_length=255, 
        blank=True,
        null=True,
        db_index=True,
        help_text="Case reference number (e.g., 'Reference E001 of 2024')"
    )
    case_name = models.CharField(
        max_length=1000,
        blank=True,
        null=True,
        db_index=True,
        help_text="Full case name/title"
    )
    media_neutral_citation = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        db_index=True,
        help_text="Media neutral citation (e.g., '[2025] KESC 12 (KLR)')"
    )
    
    # Court information
    court_name = models.CharField(
        max_length=255, 
        blank=True,
        null=True,
        help_text="Full name of the court"
    )
    court_level = models.CharField(
        max_length=100, 
        blank=True,
        null=True,
        db_index=True,
        help_text="Level/type of court (e.g., 'High Court', 'Supreme Court')"
    )
    judges = models.TextField(
        blank=True,
        null=True,
        help_text="Names of presiding judge(s)"
    )
    decision_date = models.DateField(
        null=True,
        blank=True,
        db_index=True,
        help_text="Date of the court decision"
    )
    year = models.IntegerField(
        null=True, 
        blank=True,
        db_index=True,
        help_text="Year of the case"
    )
    filing_county = models.CharField(
        max_length=100, 
        blank=True,
        null=True,
        help_text="County where case was filed"
    )
    
    # Parties involved
    parties = models.TextField(
        blank=True,
        null=True,
        help_text="Parties involved in the case"
    )
    
    # Case content (for search and display)
    summary_text = models.TextField(
        blank=True,
        null=True,
        help_text="Summary of the case (optional)"
    )
    introduction_and_background = models.TextField(
        blank=True,
        null=True,
        help_text="Background and introduction of the case"
    )
    analysis_and_determination = models.TextField(
        blank=True,
        null=True,
        help_text="Court's analysis and determination"
    )
    outcome = models.TextField(
        blank=True,
        null=True,
        help_text="Final outcome/ruling"
    )
    
    # Categorization and metadata
    category = models.CharField(
        max_length=255, 
        blank=True,
        null=True,
        db_index=True,
        help_text="Case category/type (e.g., 'Advisory Opinion', 'Civil')"
    )
    legal_domain = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        db_index=True,
        # Not `choices`: the source data carries values outside our list and
        # dropping them would lose cases. `Case.save()` folds the known
        # variants; see `legal_domains.py` for why the rest are left alone.
        help_text="Area of law, canonicalised (e.g. 'Civil', 'Commercial and Tax')"
    )
    source_url = models.URLField(
        max_length=500,
        blank=True,
        null=True,
        help_text="URL to source document"
    )
    
    # Full-text search (see migration 00XX_case_search_vector)
    search_vector = SearchVectorField(
        null=True,
        editable=False,
        help_text=(
            "Weighted tsvector of the searchable columns, maintained by a "
            "database trigger. Weight A is identity (name, parties, citation, "
            "number), B is judges/summary/outcome, C is the introduction and D "
            "the judgment body — so a party named in the title outranks a "
            "passing mention in paragraph forty."
        ),
    )

    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-year', '-decision_date', '-created_at']
        verbose_name = 'Legal Case'
        verbose_name_plural = 'Legal Cases'
        indexes = [
            # The one index that matters for search: without it every query is
            # seven ILIKE scans over 53MB of judgment text.
            GinIndex(fields=['search_vector'], name='chatbot_case_search_gin'),
            # Trigram indexes for the "no exact matches — showing similar"
            # fallback. Without them `word_similarity()` is a sequential scan
            # over every name and party string: 5.4s for one misspelled query.
            GinIndex(
                fields=['case_name'],
                name='chatbot_case_name_trgm',
                opclasses=['gin_trgm_ops'],
            ),
            GinIndex(
                fields=['parties'],
                name='chatbot_case_parties_trgm',
                opclasses=['gin_trgm_ops'],
            ),
            # Search indexes
            models.Index(fields=['case_name']),
            models.Index(fields=['case_number']),
            models.Index(fields=['media_neutral_citation']),
            # Filter indexes
            models.Index(fields=['court_level', 'year']),
            models.Index(fields=['legal_domain', 'category']),
            models.Index(fields=['-decision_date']),
            models.Index(fields=['-year']),
        ]
    
    def save(self, *args, **kwargs):
        # The column is filtered on exactly and rendered as facets, so a stray
        # `Commercal and Tax` becomes its own category on the homepage. Folding
        # it here catches every writer, not just the ingest path.
        self.legal_domain = canonical_legal_domain(self.legal_domain) or None
        self.media_neutral_citation = clean_citation(self.media_neutral_citation)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.case_name[:100] if self.case_name else 'Unknown Case'} ({self.year or 'N/A'})"
    
    def get_full_text(self):
        """Combine all text fields for embedding generation"""
        parts = []
        
        # Basic info
        if self.case_name:
            parts.append(f"Case Name: {self.case_name}")
        if self.case_number:
            parts.append(f"Case Number: {self.case_number}")
        if self.media_neutral_citation:
            parts.append(f"Citation: {self.media_neutral_citation}")
        if self.court_name:
            parts.append(f"Court: {self.court_name}")
        if self.judges:
            parts.append(f"Judges: {self.judges}")
        if self.parties:
            parts.append(f"Parties: {self.parties}")
        if self.decision_date:
            parts.append(f"Decision Date: {self.decision_date}")
        
        # Content sections
        if self.summary_text:
            parts.append(f"\nSummary:\n{self.summary_text}")
        if self.introduction_and_background:
            parts.append(f"\nIntroduction and Background:\n{self.introduction_and_background}")
        if self.analysis_and_determination:
            parts.append(f"\nAnalysis and Determination:\n{self.analysis_and_determination}")
        if self.outcome:
            parts.append(f"\nOutcome:\n{self.outcome}")
        
        return "\n".join(filter(None, parts))
    
    def get_summary(self, max_length=200):
        """Get a short summary for display"""
        # Try summary_text first, then fallback to other fields
        text = (
            self.summary_text or 
            self.introduction_and_background or 
            self.analysis_and_determination or 
            self.outcome or 
            ""
        )
        if not text:
            return ""
        return text[:max_length] + ("..." if len(text) > max_length else "")


class ConstitutionProvision(models.Model):
    """A single Article of the Constitution of Kenya, 2010.

    Parsed from the Constitution PDF in ``data/`` by ``ingest_cases`` and
    embedded into the ``constitution`` ChromaDB collection by
    ``build_embeddings`` — the same two commands used for case law, so there
    is only ever one ingest command and one embedding command to remember.

    Article-level granularity is deliberate: it lets the chatbot cite a
    provision precisely ("Article 49 of the Constitution of Kenya, 2010")
    instead of paraphrasing a fuzzy chunk.
    """
    id = models.AutoField(primary_key=True)
    article_number = models.IntegerField(
        unique=True,
        db_index=True,
        help_text="Article number, e.g. 49",
    )
    title = models.CharField(
        max_length=500,
        blank=True,
        help_text="Marginal note / heading, e.g. 'Rights of arrested persons'",
    )
    chapter = models.CharField(
        max_length=255,
        blank=True,
        help_text="Chapter this Article sits in, e.g. 'Chapter Four — The Bill of Rights'",
    )
    text = models.TextField(help_text="Full text of the Article, including its clauses")
    source = models.CharField(
        max_length=255,
        default="Constitution of Kenya, 2010",
    )
    search_vector = SearchVectorField(
        null=True,
        editable=False,
        help_text="Weighted article search document maintained by PostgreSQL.",
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['article_number']
        verbose_name = 'Constitution Provision'
        verbose_name_plural = 'Constitution Provisions'
        indexes = [
            GinIndex(fields=['search_vector'], name='chatbot_const_search_gin'),
        ]

    def save(self, *args, **kwargs):
        # Same reasoning as `Case.save()`: fold at the writer, so the ingest
        # path and the admin cannot reintroduce "Chapter ONE".
        self.chapter = clean_chapter(self.chapter)
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Article {self.article_number} — {self.title}".strip(" —")

    @property
    def citation(self) -> str:
        return f"Article {self.article_number} of the Constitution of Kenya, 2010"

    def get_full_text(self) -> str:
        """Text used to build the embedding for this provision."""
        parts = [self.citation]
        if self.chapter:
            parts.append(self.chapter)
        if self.title:
            parts.append(self.title)
        parts.append(self.text or "")
        return "\n".join(filter(None, parts))


class LegalInstrument(models.Model):
    """A versioned Kenyan Act, code, rule-set or subsidiary instrument."""

    SOURCE_FAMILIES = [("legislation", "Legislation")]
    INSTRUMENT_TYPES = [
        ("act", "Act"),
        ("code", "Code"),
        ("rules", "Rules"),
        ("regulations", "Regulations"),
        ("legal_notice", "Legal notice"),
        ("order", "Order"),
        ("other", "Other"),
    ]
    STATUSES = [
        ("in_force", "In force"),
        ("partly_in_force", "Partly in force"),
        ("repealed", "Repealed"),
        ("unknown", "Unknown"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=500, db_index=True)
    citation = models.CharField(max_length=500, db_index=True)
    jurisdiction = models.CharField(max_length=10, default="KE", db_index=True)
    source_family = models.CharField(max_length=30, choices=SOURCE_FAMILIES, default="legislation")
    instrument_type = models.CharField(max_length=30, choices=INSTRUMENT_TYPES, db_index=True)
    work_uri = models.CharField(max_length=500, db_index=True)
    expression_uri = models.CharField(max_length=600, unique=True)
    expression_date = models.DateField(db_index=True)
    source_url = models.URLField(max_length=700)
    status = models.CharField(max_length=30, choices=STATUSES, default="unknown", db_index=True)
    is_current = models.BooleanField(default=True, db_index=True)
    aliases = models.JSONField(default=list, blank=True)
    source_sha256 = models.CharField(max_length=64)
    metadata = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title", "-expression_date"]
        constraints = [
            models.UniqueConstraint(
                fields=["work_uri", "expression_date"],
                name="unique_legal_instrument_expression",
            ),
        ]

    def __str__(self):
        return f"{self.citation} (as at {self.expression_date})"


class LegalProvision(models.Model):
    """An addressable section, Order/rule, regulation or schedule."""

    PROVISION_TYPES = [
        ("section", "Section"),
        ("rule", "Rule"),
        ("regulation", "Regulation"),
        ("schedule", "Schedule"),
        ("paragraph", "Paragraph"),
        ("other", "Other"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instrument = models.ForeignKey(
        LegalInstrument, on_delete=models.CASCADE, related_name="provisions"
    )
    provision_type = models.CharField(max_length=30, choices=PROVISION_TYPES, db_index=True)
    number = models.CharField(max_length=60, db_index=True)
    heading = models.CharField(max_length=1000, blank=True)
    path = models.CharField(max_length=255)
    parent_path = models.CharField(max_length=255, blank=True)
    part = models.CharField(max_length=500, blank=True)
    chapter = models.CharField(max_length=500, blank=True)
    text = models.TextField()
    ordinal = models.PositiveIntegerField(default=0)
    metadata = models.JSONField(default=dict, blank=True)
    search_vector = SearchVectorField(
        null=True,
        editable=False,
        help_text=(
            "Weighted provision, instrument and locator search document "
            "maintained by PostgreSQL."
        ),
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["instrument", "ordinal"]
        constraints = [
            models.UniqueConstraint(
                fields=["instrument", "path"], name="unique_instrument_provision_path"
            ),
        ]
        indexes = [
            models.Index(
                fields=["instrument", "provision_type", "number"],
                name="chatbot_leg_instrum_40e4aa_idx",
            ),
            models.Index(
                fields=["instrument", "ordinal"],
                name="chatbot_leg_instrum_a6e66d_idx",
            ),
            GinIndex(fields=['search_vector'], name='chatbot_legprov_search_gin'),
        ]

    def __str__(self):
        return self.citation

    @property
    def locator(self) -> str:
        if self.provision_type == "rule" and self.parent_path.startswith("order:"):
            order = self.parent_path.split(":", 1)[1].upper()
            return f"Order {order}, rule {self.number}"
        return f"{self.provision_type.title()} {self.number}"

    @property
    def citation(self) -> str:
        return f"{self.locator} of the {self.instrument.citation}"

    def get_full_text(self) -> str:
        hierarchy = " > ".join(filter(None, [self.part, self.chapter]))
        return "\n".join(filter(None, [
            self.citation,
            f"Legislation as at {self.instrument.expression_date}",
            hierarchy,
            self.heading,
            self.text,
            f"Official source: {self.instrument.source_url}",
        ]))


class Conversation(models.Model):
    """Store conversations between users and the chatbot"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='created_conversations')
    # SHA-256 of the browser's random X-Anon-Id. This binds signed-out chats
    # to their creator without storing the client identifier itself.
    anonymous_id_hash = models.CharField(max_length=64, blank=True, db_index=True)
    title = models.CharField(max_length=255, default='New Conversation')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
        indexes = [
            models.Index(fields=['user', '-updated_at']),
        ]
    
    def __str__(self):
        user_email = getattr(self.user, 'email', 'anonymous')
        return f"{self.title} ({user_email})"


class Message(models.Model):
    """Store individual messages in a conversation"""
    ROLE_CHOICES = [
        ('user', 'User'),
        ('assistant', 'Assistant'),
    ]
    
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation, 
        on_delete=models.CASCADE, 
        related_name='messages'
    )
    role = models.CharField(max_length=20, choices=ROLE_CHOICES)
    content = models.TextField()
    sources = models.JSONField(default=list, blank=True)
    metadata = models.JSONField(default=dict, blank=True, help_text="Intent analysis and other metadata")
    conversation_turn = models.IntegerField(default=0, help_text="Turn number in conversation")
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
        ]
    
    def __str__(self):
        return f"{self.role}: {self.content[:50]}..."


class ConversationMemory(models.Model):
    """Store summarized context for long conversations"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name='memory'
    )
    summary = models.TextField(blank=True, help_text="Summary of conversation so far")
    key_entities = models.JSONField(
        default=dict,
        help_text="Important entities: {'cases': [...], 'laws': [...], 'concepts': [...]}"
    )
    conversation_theme = models.CharField(
        max_length=255,
        blank=True,
        help_text="Main topic/theme of conversation"
    )
    message_count = models.IntegerField(default=0)
    last_summary_at = models.IntegerField(default=0, help_text="Message number when last summarized")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"Memory for {self.conversation.title}"


class ConversationContext(models.Model):
    """Store frequently-asked entities to avoid repetition"""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.OneToOneField(
        Conversation,
        on_delete=models.CASCADE,
        related_name='context'
    )
    
    # Cached entities
    mentioned_cases = models.JSONField(default=list)  # [{'name': 'X v Y', 'year': 2020, 'first_mention': 5}]
    mentioned_laws = models.JSONField(default=list)   # [{'name': 'Constitution', 'article': '19', 'first_mention': 3}]
    mentioned_concepts = models.JSONField(default=list)  # [{'name': 'Property Rights', 'first_mention': 2}]
    
    # What user has asked about already (avoid re-explaining)
    explained_concepts = models.JSONField(default=list)
    asked_questions = models.JSONField(default=list)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-updated_at']
    
    def __str__(self):
        return f"Context for {self.conversation.title}"


def conversation_document_upload_to(instance, filename):
    # The stored key never uses the user's file name: it can hold anything,
    # and `name` already keeps it for display.
    extension = Path(filename).suffix.lower()
    return f"chat_documents/{instance.conversation_id}/{uuid.uuid4().hex}{extension}"


class ConversationDocument(models.Model):
    """A document a user attached to a chat message.

    The extracted text is what the chatbot reads, and it stays with the
    conversation for every later turn, so follow-up questions can refer back
    to the document. The original file is kept in private storage (S3 in
    production, see apps/chatbot/storage.py) as the durable copy.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    conversation = models.ForeignKey(
        Conversation,
        on_delete=models.CASCADE,
        related_name='documents',
    )
    message = models.ForeignKey(
        Message,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='documents',
        help_text="The user message the document was attached to",
    )
    name = models.CharField(max_length=255, help_text="Original file name")
    # Blank when the upload to storage failed: the text is still usable, so a
    # storage outage must not cost the user their answer.
    file = models.FileField(
        upload_to=conversation_document_upload_to,
        storage=get_chat_document_storage,
        max_length=500,
        blank=True,
    )
    size = models.PositiveIntegerField(default=0, help_text="Original file size in bytes")
    extracted_text = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['conversation', 'created_at']),
        ]

    def __str__(self):
        return f"{self.name} ({self.conversation_id})"


@receiver(post_delete, sender=ConversationDocument)
def delete_conversation_document_file(sender, instance, **kwargs):
    # Covers conversation deletes too: the CASCADE sends this per row. Without
    # it, a deleted chat would leave its legal documents behind in storage.
    if not instance.file:
        return
    try:
        instance.file.delete(save=False)
    except Exception:
        # A storage outage must not block deleting the conversation; the
        # orphaned key is logged so it can be removed by hand.
        logger.exception("Could not delete stored chat document %s", instance.file.name)


class SavedCase(models.Model):
    """Persist user-saved cases for the search UI."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name='saved_cases')
    case_id = models.CharField(max_length=255, db_index=True)
    case_title = models.CharField(max_length=255, blank=True)
    case_citation = models.CharField(max_length=255, blank=True)
    saved_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(fields=["user", "case_id"], name="unique_saved_case"),
        ]

    def __str__(self):
        user_email = getattr(self.user, 'email', 'anonymous')
        return f"{self.case_title or self.case_id} ({user_email})"


class ResearchProject(models.Model):
    """A private, durable legal-research matter owned by one account."""

    STATUSES = [
        ("active", "Active"),
        ("archived", "Archived"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="research_projects",
    )
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True)
    research_question = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUSES, default="active", db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(
                fields=["user", "status", "-updated_at"],
                name="chatbot_res_user_id_97315a_idx",
            )
        ]

    def __str__(self):
        return self.title


class ResearchIssue(models.Model):
    """A question or issue that structures a research project."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        ResearchProject, on_delete=models.CASCADE, related_name="issues"
    )
    title = models.CharField(max_length=255)
    question = models.TextField(blank=True)
    position = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["position", "created_at"]
        indexes = [
            models.Index(
                fields=["project", "position"],
                name="chatbot_res_project_2a671f_idx",
            )
        ]


class ResearchItem(models.Model):
    """A source saved to a project, with a stable citation snapshot."""

    SOURCE_TYPES = [
        ("case", "Case law"),
        ("constitution", "Constitution"),
        ("legislation", "Legislation"),
    ]
    STANCES = [
        ("neutral", "Neutral"),
        ("supporting", "Supporting"),
        ("adverse", "Adverse"),
    ]

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        ResearchProject, on_delete=models.CASCADE, related_name="items"
    )
    issue = models.ForeignKey(
        ResearchIssue,
        on_delete=models.SET_NULL,
        related_name="items",
        null=True,
        blank=True,
    )
    source_type = models.CharField(max_length=30, choices=SOURCE_TYPES, db_index=True)
    source_id = models.CharField(max_length=64)
    title = models.CharField(max_length=1000)
    citation = models.CharField(max_length=1000, blank=True)
    locator = models.CharField(max_length=255, blank=True)
    source_url = models.URLField(max_length=700, blank=True)
    stance = models.CharField(max_length=20, choices=STANCES, default="neutral")
    note = models.TextField(blank=True)
    metadata = models.JSONField(default=dict, blank=True)
    saved_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-saved_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["project", "source_type", "source_id"],
                name="unique_research_project_source",
            )
        ]
        indexes = [
            models.Index(
                fields=["project", "source_type", "-saved_at"],
                name="chatbot_res_project_9cb842_idx",
            ),
        ]


class ResearchNote(models.Model):
    """A private project or source note."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        ResearchProject, on_delete=models.CASCADE, related_name="notes"
    )
    issue = models.ForeignKey(
        ResearchIssue,
        on_delete=models.SET_NULL,
        related_name="notes",
        null=True,
        blank=True,
    )
    item = models.ForeignKey(
        ResearchItem,
        on_delete=models.CASCADE,
        related_name="notes",
        null=True,
        blank=True,
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]
        indexes = [
            models.Index(
                fields=["project", "-updated_at"],
                name="chatbot_res_project_a312a9_idx",
            )
        ]


class SavedSearch(models.Model):
    """A reproducible search query and its source-aware filters."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="saved_searches"
    )
    project = models.ForeignKey(
        ResearchProject,
        on_delete=models.CASCADE,
        related_name="saved_searches",
        null=True,
        blank=True,
    )
    name = models.CharField(max_length=255)
    query = models.CharField(max_length=1000, blank=True)
    source_types = models.JSONField(default=list)
    filters = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["user", "-created_at"],
                name="chatbot_sav_user_id_1271fb_idx",
            )
        ]