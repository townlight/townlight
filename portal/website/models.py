import uuid
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from django.utils.translation import get_language_info
from wagtail import blocks
from wagtail.admin.panels import FieldPanel
from wagtail.fields import StreamField
from wagtail.models import Page


# Languages of captions that Django has no name for.
OTHER_LANGUAGES = {"am": "አማርኛ", "hmn": "Hmoob", "ht": "Kreyòl ayisyen", "so": "Soomaali", "tl": "Tagalog"}


class HomePage(Page):
    intro = models.TextField(blank=True)
    brand_name = models.CharField(max_length=120, blank=True, help_text="City name in the shared header and footer; falls back to the page title.")
    brand_prefix = models.CharField(max_length=40, blank=True, default="City of")
    hero_title = models.CharField(max_length=160, blank=True, default="Your city,\nat your service.")
    contact_address = models.TextField(blank=True)
    contact_hours = models.TextField(blank=True)
    synthetic_demo = models.BooleanField(default=False, help_text="Show a persistent synthetic demonstration notice.")
    logo = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    hero_image = models.ForeignKey("wagtailimages.Image", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    content_panels = Page.content_panels + [FieldPanel(name) for name in (
        "brand_name", "brand_prefix", "logo", "hero_image", "hero_title", "intro", "contact_address", "contact_hours", "synthetic_demo")]
    subpage_types = ["website.ServicePage"]  # noqa: RUF012
    parent_page_types = ["wagtailcore.Page"]  # noqa: RUF012

    def get_context(self, request, *args, **kwargs):
        context = super().get_context(request, *args, **kwargs)
        context["featured_meeting"] = Meeting.objects.filter(
            published=True, cancelled=False, release_media_type="video/mp4"
        ).exclude(release_path="").order_by("-scheduled_start", "-pk").first()
        return context

class ServicePage(Page):
    body = models.TextField(blank=True)
    kind = models.CharField(max_length=20, blank=True, choices=[(value, label) for value, label in (
        ("general", "General information"), ("records", "Public records"), ("permits", "Permits and inspections"),
        ("code", "City code"), ("planning", "Planning and zoning"), ("contact", "Contact"),
        ("government", "Government"), ("privacy", "Privacy"), ("accessibility", "Accessibility"))])
    summary = models.CharField(max_length=300, blank=True)
    heading = models.CharField(max_length=180, blank=True)
    steps = models.TextField(blank=True, help_text="One next step per line.")
    destination_url = models.URLField(blank=True, help_text="HTTPS address of the city's designated service. No new service or account is created here.")
    destination_label = models.CharField(max_length=120, blank=True)
    department = models.CharField(max_length=120, blank=True)
    contact_details = models.TextField(blank=True)
    questions = StreamField([("question", blocks.StructBlock([
        ("question", blocks.CharBlock()), ("answer", blocks.TextBlock())
    ]))], blank=True, use_json_field=True)
    content_panels = Page.content_panels + [FieldPanel(name) for name in (
        "kind", "summary", "heading", "body", "steps", "destination_label", "destination_url", "department", "contact_details", "questions")]
    parent_page_types = ["website.HomePage"]  # noqa: RUF012
    subpage_types = []  # noqa: RUF012

    def clean(self):
        super().clean()
        if self.destination_url:
            value = urlsplit(self.destination_url)
            if value.scheme != "https" or not value.hostname or value.username or value.password or any(ord(c) < 33 for c in self.destination_url):
                raise ValidationError({"destination_url": "Use an HTTPS city-service address without credentials."})

    @property
    def next_steps(self):
        return [line.strip() for line in self.steps.splitlines() if line.strip()]

    @property
    def destination_host(self):
        return urlsplit(self.destination_url).netloc if self.destination_url else ""

    @property
    def icon(self):
        return {"records": "file", "permits": "home", "code": "building", "planning": "map", "contact": "message"}.get(self.kind, "file")

class Meeting(models.Model):
    vendor = models.CharField(max_length=30)
    tenant = models.CharField(max_length=63)
    external_id = models.CharField(max_length=120)
    title = models.CharField(max_length=400)
    scheduled_start = models.DateTimeField()
    display_timezone = models.CharField(max_length=80)
    cancelled = models.BooleanField(default=False)
    published = models.BooleanField(default=True)
    agenda = models.JSONField(default=list)
    documents = models.JSONField(default=list)
    recording_url = models.URLField(blank=True)
    source_url = models.URLField()
    source_body = models.TextField()
    source_digest = models.CharField(max_length=64)
    revision = models.CharField(max_length=120)
    imported_at = models.DateTimeField(auto_now=True)
    release_path = models.CharField(max_length=80, blank=True, editable=False)
    release_media_type = models.CharField(max_length=80, blank=True)
    packet_path = models.CharField(max_length=80, blank=True, editable=False)
    captions_path = models.CharField(max_length=80, blank=True, default="", editable=False)
    # The SHA-256 of the one recording that these captions belong to.
    captions_release_sha256 = models.CharField(max_length=64, blank=True, default="", editable=False)
    # Empty for captions that came before staff could say the language.
    captions_language = models.CharField(max_length=16, blank=True, default="", editable=False)
    # A second approved copy of that recording, with a voice that tells what is on the picture.
    described_path = models.CharField(max_length=80, blank=True, default="", editable=False)
    described_release_sha256 = models.CharField(max_length=64, blank=True, default="", editable=False)

    @property
    def local_start(self):
        return self.scheduled_start.astimezone(ZoneInfo(self.display_timezone))

    @property
    def has_video(self):
        return not self.cancelled and self.vendor == "townlight" and bool(self.release_path) and self.release_media_type == "video/mp4"

    @property
    def has_captions(self):
        return self.has_video and bool(self.captions_path) and self.captions_release_sha256 == self.revision

    @property
    def has_described(self):
        return self.has_video and bool(self.described_path) and self.described_release_sha256 == self.revision

    @property
    def captions_label(self):
        """The name of the language in that language, for the menu of the player."""
        if not self.captions_language:
            return "Captions"
        try:
            return get_language_info(self.captions_language)["name_local"]
        except KeyError:
            return OTHER_LANGUAGES.get(self.captions_language, f"Captions ({self.captions_language})")

    @property
    def status_label(self):
        if self.cancelled:
            return "Cancelled"
        if self.has_video:
            return "Recording available"
        return "Upcoming meeting" if self.scheduled_start >= timezone.now() else "Meeting documents"

    @property
    def status_class(self):
        return "cancelled" if self.cancelled else "upcoming" if self.scheduled_start >= timezone.now() and not self.has_video else ""
    class Meta:
        constraints = [models.UniqueConstraint(fields=["vendor", "tenant", "external_id"], name="unique_vendor_tenant_meeting")]  # noqa: RUF012
        ordering = ["scheduled_start", "pk"]  # noqa: RUF012


class PublicationCursor(models.Model):
    meeting_id = models.UUIDField()
    kind = models.CharField(max_length=9)
    sequence = models.PositiveBigIntegerField()
    digest = models.CharField(max_length=64)
    # The job's correlation id from the host; empty for revisions accepted
    # before the host sent one.
    correlation_id = models.CharField(max_length=200, blank=True, default="")
    # Stable receipt for this stream's accepted revision; the portal sets it
    # once on first acceptance and repeats it on an exact retry.
    receipt_id = models.UUIDField(null=True, blank=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=("meeting_id", "kind"), name="unique_publication_stream")]  # noqa: RUF012


class DatasetPublication(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=400)
    sequence = models.PositiveBigIntegerField(default=0)
    digest = models.CharField(max_length=64)
    artifact_sha256 = models.CharField(max_length=64, blank=True)

    class Meta:
        ordering = ("title", "id")


class ResidentCommand(models.Model):
    """An encrypted, owner-scoped unit of work for the resident 311 inbox."""
    OPERATIONS = (
        ("create_request", "Create request"),
        ("read_request", "Read request"),
        ("comment", "Comment"),
        ("reopen", "Reopen"),
        ("upload_attachment", "Upload attachment"),
        ("begin_recovery", "Begin recovery"),
        ("complete_recovery", "Complete recovery"),
        ("download_attachment", "Download attachment"),
        ("comms_subscribe", "Subscribe to communications"),
        ("comms_confirm", "Confirm communications subscription"),
        ("comms_preferences", "Update communications preferences"),
        ("parks_create_household", "Create parks household"),
        ("parks_read_household", "Read parks household"),
        ("parks_add_participant", "Add parks participant"),
        ("parks_update_participant", "Update parks participant"),
        ("parks_create_booking", "Create parks booking"),
        ("parks_cancel_booking", "Cancel parks booking"),
        ("parks_reschedule_booking", "Reschedule parks booking"),
        ("parks_register", "Register for parks program"),
        ("parks_cancel_registration", "Cancel parks registration"),
        ("parks_availability", "Check parks availability"),
        ("parks_prepare_checkout", "Prepare parks checkout"),
        ("parks_read_checkout", "Read parks checkout"),
        ("records_create", "Send a records request"),
        ("records_read", "Read a records request"),
        ("records_reply", "Answer a records question"),
        ("records_file_part", "Get a part of a released file"),
    )
    STATES = (
        ("queued", "Queued"),
        ("claimed", "Claimed"),
        ("completed", "Completed"),
        ("failed", "Failed"),
    )

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    owner_session_digest64 = models.CharField(max_length=64)
    operation = models.CharField(max_length=32, choices=OPERATIONS)
    encrypted_payload = models.TextField()
    payload_sha256 = models.CharField(max_length=64)
    state = models.CharField(max_length=9, choices=STATES, default="queued")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    lease_id = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    encrypted_result = models.TextField(blank=True, default="")

    class Meta:
        ordering = ("created_at", "id")
        indexes = [  # noqa: RUF012
            models.Index(fields=("owner_session_digest64", "state", "created_at"),
                         name="resident_owner_state_idx"),
            models.Index(fields=("operation", "state", "created_at"),
                         name="resident_operation_state_idx"),
        ]


class RecordsIntakeState(models.Model):
    """One row: does the city take records requests here, and who can help."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    open = models.BooleanField(default=False)
    contact = models.CharField(max_length=500, blank=True, default="")
    digest = models.CharField(max_length=64, blank=True, default="")
    # The last time that the city's computer sent this state.
    updated_at = models.DateTimeField()


class RecordsLink(models.Model):
    """The last status under one private link. The link itself is not stored."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    token_sha256 = models.CharField(max_length=64, unique=True)
    # Number, status key and date only: no name, text, message or file name.
    # The form that made this link, so that the same form sent twice is one request.
    form_sha256 = models.CharField(max_length=64, unique=True, null=True, blank=True)
    encrypted_last_status = models.TextField(blank=True, default="")
    as_of = models.DateTimeField()
    received_at = models.DateTimeField(null=True, blank=True)
    expires_at = models.DateTimeField(db_index=True)
    # The city replaced this link. The row stays for a while without a status,
    # so that the link stays closed after the city's computer was restored.
    closed = models.BooleanField(default=False)


class RecordsFileJob(models.Model):
    """The one file that is being prepared for one private link."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    token_sha256 = models.CharField(max_length=64, unique=True)
    encrypted_file = models.TextField()
    parts = models.PositiveSmallIntegerField()
    arrived = models.PositiveSmallIntegerField(default=0)
    started_at = models.DateTimeField()
    last_part_at = models.DateTimeField(null=True, blank=True)
    problem = models.CharField(max_length=16, blank=True, default="")


class ServiceRequestCatalog(models.Model):
    """Singleton cache of the publisher-approved public 311 categories."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=311, editable=False)
    categories = models.JSONField(default=list)
    digest = models.CharField(max_length=64)
    updated_at = models.DateTimeField()

    class Meta:
        verbose_name = "service request catalog"
        verbose_name_plural = "service request catalog"


class ParksCatalog(models.Model):
    """Singleton cache of the publisher-approved parks catalog."""
    id = models.PositiveSmallIntegerField(primary_key=True, default=1, editable=False)
    catalog = models.JSONField(default=dict)
    sha256 = models.CharField(max_length=64)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "parks catalog"
        verbose_name_plural = "parks catalog"


class ArticlePublication(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=512)
    language = models.CharField(max_length=16)
    sequence = models.PositiveBigIntegerField()
    digest = models.CharField(max_length=64)
    artifact_sha256 = models.CharField(max_length=64, blank=True)
    withdrawn = models.BooleanField(default=False)
    updated_at = models.DateTimeField(auto_now=True)


class ArticlePublicationRevision(models.Model):
    article = models.ForeignKey(
        ArticlePublication,
        on_delete=models.CASCADE,
        related_name="publication_history",
    )
    sequence = models.PositiveBigIntegerField()
    digest = models.CharField(max_length=64)
    artifact_sha256 = models.CharField(max_length=64, blank=True)
    action = models.CharField(max_length=16)
    title = models.CharField(max_length=512)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [  # noqa: RUF012
            models.UniqueConstraint(
                fields=("article", "sequence"),
                name="unique_article_publication_revision",
            ),
        ]
