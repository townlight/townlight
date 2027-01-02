"""Native identity/transport adapter to the existing Meetings repositories.

Only explicitly integrated operations are exposed. No web-app mount with weaker authentication,
memory fallback, or parallel municipal implementation.
"""
import asyncio
import base64
import binascii
import hashlib
import os
import tempfile
from uuid import UUID
from typing import Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from pydantic import BaseModel, ConfigDict, Field, AwareDatetime
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from townlight_records.auth.native_identity import mapped_native_actor
from townlight_records.database import get_async_session
from townlight_meetings.agenda_lifecycle import AgendaItemRepository
from townlight_meetings.meeting_lifecycle import MeetingStore
from townlight_meetings.motion_vote import MotionVoteRepository
from townlight_meetings.minutes import MinutesDraftRepository, MinutesValidationError, MinutesSentence, SourceMaterial
from townlight_meetings.packet_notice import PacketStore
from townlight_meetings.packet_notice import evaluate_notice_compliance
from townlight_meetings.notice_checklist import NoticeChecklistRepository
from townlight_meetings.packet_assembly import PacketAssemblyRepository
from townlight_meetings.desktop_delivery import deliver_packet, deliver_notice, verify_source
from townlight_meetings.transcripts import TranscriptRepository
from townlight_meetings.public_archive import PublicArchiveRepository
from townlight_runtime.meeting_imports import (
    ImportInputError, MAX_INPUT_BYTES, preview_export, source_formats,
)
from townlight_runtime.meeting_import_fetch import fetch_meeting_document, fetch_public
from townlight_runtime import council_packet, meeting_import_links
from townlight_runtime.agent_context import current_agent
from pathlib import Path

router = APIRouter(prefix="/desktop/v1/meetings", tags=["native-meetings"])
public_router = APIRouter(prefix="/public/meetings",tags=["public-meetings"])


def database_url():
    from townlight_runtime.services import _sync_database_url
    url = os.environ.get("DATABASE_URL", "")
    if not url.startswith(("postgresql", "postgres://")):
        raise HTTPException(503, "Meetings requires the configured PostgreSQL database.")
    return _sync_database_url(url)


def readiness():
    engine = None
    try:
        engine = create_engine(database_url(), pool_pre_ping=True, connect_args={"connect_timeout": 5})
        with engine.connect() as connection:
            for table in ("meetings", "agenda_items"):
                if connection.scalar(text("SELECT to_regclass(:name)"), {"name": f"townlight_meetings.{table}"}) is None:
                    return False
            # Query the required columns, not merely table names.
            connection.execute(text("SELECT id, title, meeting_type, audit_entries FROM townlight_meetings.meetings LIMIT 0"))
            connection.execute(text("SELECT id, title, department_name, meeting_id, audit_entries FROM townlight_meetings.agenda_items LIMIT 0"))
            connection.execute(text("SELECT id, decision_history FROM townlight_meetings.minutes LIMIT 0"))
            connection.execute(text("SELECT id, snapshot_content, delivery_history, audit_entries FROM townlight_meetings.packet_assembly_records LIMIT 0"))
            connection.execute(text("SELECT id, audit_entries FROM townlight_meetings.notice_checklist_records LIMIT 0"))
            connection.execute(text("SELECT id, transcript_text, correction_of_id, audit_entries FROM townlight_meetings.transcripts LIMIT 0"))
            connection.execute(text("SELECT id, audit_entries FROM townlight_meetings.public_meeting_records LIMIT 0"))
            connection.execute(text("SELECT id FROM townlight_meetings.public_comments LIMIT 0"))
            connection.execute(text("SELECT id, immutable_hash FROM townlight_meetings.motions LIMIT 0"))
            connection.execute(text("SELECT id, immutable_hash FROM townlight_meetings.votes LIMIT 0"))
            connection.execute(text("SELECT id FROM townlight_meetings.action_items LIMIT 0"))
            connection.execute(text("SELECT id, snapshot_hash FROM townlight_meetings.packet_versions LIMIT 0"))
            connection.execute(text("SELECT source_key, meeting_id, payload FROM townlight_meetings.external_meeting_imports LIMIT 0"))
            connection.execute(text("SELECT destination, target_id, meeting_id FROM townlight_meetings.external_meeting_links LIMIT 0"))
        return True
    except (SQLAlchemyError, HTTPException):
        return False
    finally:
        if engine is not None:
            engine.dispose()


async def actor(request: Request, session: AsyncSession = Depends(get_async_session),
                proof: str | None = Header(default=None, alias="X-Townlight-Session")):
    user = await mapped_native_actor(request, session, proof, "townlight_meetings")
    if not readiness():
        raise HTTPException(503, "Meetings database/schema is not ready; no work accepted.")
    actor_id = str(user.id)
    await session.commit()  # Persist any validated native identity reconciliation first.
    return actor_id


class MeetingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=255)
    scheduled_start: AwareDatetime
    location: str = Field(min_length=1, max_length=255)
    meeting_type: Literal["regular","special","emergency","closed_session","executive"] = "regular"


class AgendaInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    title: str = Field(min_length=1, max_length=500)
    department_name: str = Field(min_length=1, max_length=255)


class ImportSourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    connector: str = Field(min_length=1, max_length=60)
    source_url: str = Field(min_length=1, max_length=2048)
    input_format: str = Field(min_length=1, max_length=60)


class ImportPreviewInput(ImportSourceInput):
    content_base64: str = Field(min_length=1, max_length=4 * ((MAX_INPUT_BYTES + 2) // 3))


@router.post("/imports/preview")
def preview_meeting_import(data: ImportPreviewInput, _actor_id: str = Depends(actor)):
    return _import_preview(data)


@router.get("/imports/sources")
def meeting_import_sources(_actor_id: str = Depends(actor)):
    return source_formats()


@router.post("/imports/fetch")
def fetch_meeting_import(data: ImportSourceInput, _actor_id: str = Depends(actor)):
    if not any(
        item["connector"] == data.connector and item["input_format"] == data.input_format
        for item in source_formats()
    ):
        raise HTTPException(422, "Select a supported meeting source format.")
    try:
        url, content, _ = fetch_public(data.source_url, byte_limit=MAX_INPUT_BYTES)
        preview = preview_export(data.connector, url, content, input_format=data.input_format)
    except ImportInputError as error:
        raise HTTPException(422, str(error)) from error
    return {
        "payload": {**data.model_dump(), "source_url": url, "content_base64": base64.b64encode(content).decode("ascii")},
        "preview": preview,
    }


def _import_preview(data: ImportPreviewInput):
    try:
        content = base64.b64decode(data.content_base64, validate=True)
        return preview_export(data.connector, data.source_url, content, input_format=data.input_format)
    except binascii.Error as error:
        raise HTTPException(422, "The selected export could not be read.") from error
    except ImportInputError as error:
        raise HTTPException(422, str(error)) from error


class ImportCommitInput(ImportPreviewInput):
    external_id: str = Field(min_length=1, max_length=2048)
    expected_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")


@router.post("/imports/commit")
def commit_meeting_import(data: ImportCommitInput, actor_id: str = Depends(actor)):
    from townlight_meetings.imported_meetings import commit_meeting_import as persist

    preview = _import_preview(data)
    source = preview["source"]
    if source["sha256"] != data.expected_sha256:
        raise HTTPException(409, "The source file changed. Preview it again before saving.")
    matches = [meeting for meeting in preview["meetings"] if meeting["external_id"] == data.external_id]
    if len(matches) != 1:
        raise HTTPException(422, "Select one meeting from the current source preview.")
    engine = create_engine(database_url(), pool_pre_ping=True)
    try:
        return persist(engine, actor=actor_id, source=source, meeting=matches[0])
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    except SQLAlchemyError:
        raise HTTPException(503, "Could not confirm the import. Retry the same source to check its outcome.") from None
    finally:
        engine.dispose()


@router.get("/imports/{meeting_id}")
def get_meeting_import(meeting_id: UUID, _actor_id: str = Depends(actor)):
    from townlight_meetings.imported_meetings import read_meeting_import

    engine = create_engine(database_url(), pool_pre_ping=True)
    try:
        record = read_meeting_import(engine, str(meeting_id))
        if record is None:
            raise HTTPException(404, "No import receipt for this meeting.")
        return record
    except SQLAlchemyError:
        raise HTTPException(503, "The meeting import receipt is unavailable.") from None
    finally:
        engine.dispose()


class RecordsImportDocument(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID
    document_index: int = Field(ge=0, strict=True)


class ImportLinkInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meeting_id: UUID

class ImportLinkSearch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    target_query: str = Field(default="", max_length=255)
    meeting_query: str = Field(default="", max_length=255)


@router.post("/imports/links/{destination}")
async def import_link_choices(
    destination: meeting_import_links.Destination, data: ImportLinkSearch, request: Request,
    session: AsyncSession = Depends(get_async_session), _actor_id: str = Depends(actor),
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
):
    await meeting_import_links.authorize_destination(request, session, proof, destination)
    return await meeting_import_links.choices(session, destination, data.target_query, data.meeting_query)


@router.get("/imports/links/{destination}/{target_id}")
async def list_import_links(
    destination: meeting_import_links.Destination, target_id: UUID, request: Request,
    session: AsyncSession = Depends(get_async_session), _actor_id: str = Depends(actor),
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
):
    await meeting_import_links.authorize_destination(request, session, proof, destination, target_id)
    return await meeting_import_links.list_links(session, destination, target_id)


@router.post("/imports/links/{destination}/{target_id}")
async def create_import_link(
    destination: meeting_import_links.Destination, target_id: UUID, data: ImportLinkInput,
    request: Request, session: AsyncSession = Depends(get_async_session), actor_id: str = Depends(actor),
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
):
    await meeting_import_links.authorize_destination(request, session, proof, destination, target_id)
    return await meeting_import_links.link_meeting(session, destination, target_id, data.meeting_id, actor_id)


def _stage_import_pdf(root: Path, content: bytes, storage_key: str) -> Path:
    directory = root / "meeting-imports" / storage_key
    path = directory / "source.pdf"
    if not path.resolve().is_relative_to(root):
        raise ValueError("Meeting evidence path is outside the managed Records store.")
    directory.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        with tempfile.NamedTemporaryFile(dir=directory, delete=False) as output:
            staged = Path(output.name)
            try:
                output.write(content)
                output.flush()
                os.fsync(output.fileno())
                output.close()
                try:
                    os.link(staged, path)
                except FileExistsError:
                    pass
            finally:
                output.close()
                staged.unlink(missing_ok=True)
    return path


@router.post("/imports/{meeting_id}/records")
async def attach_import_document(
    meeting_id: UUID, data: RecordsImportDocument, request: Request,
    session: AsyncSession = Depends(get_async_session), _actor_id: str = Depends(actor),
    proof: str | None = Header(default=None, alias="X-Townlight-Session"),
):
    from townlight_records.desktop_bridge.router import native_records_user
    from townlight_records.desktop_bridge.schemas import AttachDocument, ManagedFileReceipt
    from townlight_records.models.request import RecordsRequest
    from townlight_records.requests import files, workflow

    records_actor = await native_records_user(request, session, proof)
    receipt = await asyncio.to_thread(get_meeting_import, meeting_id, _actor_id)
    documents = receipt["payload"].get("documents", [])
    if data.document_index >= len(documents):
        raise HTTPException(404, "The selected document is absent from the saved meeting import.")
    document = documents[data.document_index]
    original_url = document["url"]
    try:
        _, content, mime = await asyncio.to_thread(fetch_meeting_document, original_url, byte_limit=64 * 1024 * 1024)
        if mime not in {"application/pdf", "application/octet-stream"} or not content.startswith(b"%PDF-"):
            raise ImportInputError("Select a source that serves a PDF document.")
        digest = hashlib.sha256(content).hexdigest()
        req = await session.get(RecordsRequest, data.request_id, with_for_update=True)
        if req is None:
            raise HTTPException(404, "Records request not found.")
        workflow.ensure_active(req)
        profile_root = request.app.state.desktop_profile_root
        storage_key = hashlib.sha256(f"{meeting_id}:{data.document_index}:{digest}".encode("ascii")).hexdigest()
        path = await asyncio.to_thread(_stage_import_pdf, files.managed_records_root(profile_root), content, storage_key)
        title = (document.get("title") or f"{receipt['payload']['title']} — {document['kind']}")[:500]
        attachment = AttachDocument(
            title=title,
            citation=f"External meeting import {meeting_id}; source {original_url}; SHA256 {digest}",
            file=ManagedFileReceipt(original_path=original_url, stored_path=str(path),
                                    file_name=path.name, sha256=digest, size_bytes=len(content)),
        )
        message = await files.attach_document(
            session, req, workflow.RecordsActor(records_actor, request.state.native_role), attachment, profile_root,
        )
        await session.commit()
    except ImportInputError as error:
        raise HTTPException(422, str(error)) from error
    except (ValueError, OSError) as error:
        await session.rollback()
        raise HTTPException(422, "Records attachment could not be confirmed. Refresh Records before retrying.") from error
    return {"message": message, "request_id": str(data.request_id), "sha256": digest, "size_bytes": len(content)}


class MeetingStageInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to_status: Literal["SCHEDULED","NOTICED","PACKET_POSTED","IN_PROGRESS","RECESSED",
                       "ADJOURNED","TRANSCRIPT_READY","MINUTES_DRAFTED","MINUTES_POSTED",
                       "MINUTES_ADOPTED","MINUTES_SIGNED","ARCHIVED","CANCELLED"]
    statutory_basis: str | None = None


@router.post("/meetings/{meeting_id}/stages")
def record_meeting_stage(meeting_id: UUID, data: MeetingStageInput, actor_id: str = Depends(actor)):
    return operate("meeting",lambda store: store.record_human_stage(
        meeting_id=str(meeting_id),to_status=data.to_status,actor=actor_id,statutory_basis=data.statutory_basis))


def operate(kind, operation):
    # A SQL failure never retries a mutation or changes authority to memory.
    store = None
    try:
        store = (MeetingStore if kind == "meeting" else AgendaItemRepository)(db_url=database_url())
        result = operation(store)
        if result is None:
            raise HTTPException(404, "Meeting or agenda item not found.")
        return {**result.public_dict(), "audit_entries": result.audit_entries}
    except SQLAlchemyError:
        raise HTTPException(503, "Meetings operation unavailable; read back before retrying a write.") from None
    finally:
        if store is not None:
            store.engine.dispose()


@router.post("/meetings", status_code=201)
def create_meeting(data: MeetingInput, actor_id: str = Depends(actor)):
    return operate("meeting", lambda store: store.create(
        title=data.title, meeting_type=data.meeting_type, scheduled_start=data.scheduled_start,
        location=data.location, actor=actor_id,
    ))


@router.get("/meetings/{meeting_id}")
def get_meeting(meeting_id: UUID, actor_id: str = Depends(actor)):
    return operate("meeting", lambda store: store.get(str(meeting_id)))


@router.post("/agenda-items", status_code=201)
def create_agenda_item(data: AgendaInput, actor_id: str = Depends(actor)):
    return operate("agenda", lambda store: store.create(
        title=data.title, department_name=data.department_name, actor=actor_id,
    ))


@router.get("/agenda-items/{item_id}")
def get_agenda_item(item_id: UUID, actor_id: str = Depends(actor)):
    return operate("agenda", lambda store: store.get(str(item_id)))


class AgendaReviewInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    to_status: Literal["DRAFTED","SUBMITTED","DEPT_APPROVED","LEGAL_REVIEWED","CLERK_ACCEPTED",
                       "ON_AGENDA","IN_PACKET","POSTED","HEARD","DISPOSED","ARCHIVED"]


class AgendaAssignment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    meeting_id: UUID


@router.post("/agenda-items/{item_id}/reviews")
def record_agenda_review(item_id: UUID, data: AgendaReviewInput, actor_id: str = Depends(actor)):
    return operate("agenda", lambda store: store.record_human_stage(
        item_id=str(item_id), to_status=data.to_status, actor=actor_id))


@router.post("/agenda-items/{item_id}/meeting")
def assign_agenda(item_id: UUID, data: AgendaAssignment, actor_id: str = Depends(actor)):
    try:
        return operate("agenda", lambda store: store.assign_meeting(
            item_id=str(item_id), meeting_id=str(data.meeting_id), actor=actor_id))
    except ValueError as error:
        raise HTTPException(409, str(error)) from None


class MotionInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1)
    seconded_by: str | None = Field(default=None, min_length=1)
    agenda_item_id: UUID | None = None


class MotionCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class VoteInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    voter_name: str = Field(min_length=1)
    vote: str = Field(min_length=1)


class VoteCorrection(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    vote: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class SourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    text: str = Field(min_length=1)


class SentenceInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    text: str = Field(min_length=1)
    citations: list[str] = Field(default_factory=list)


class DraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_materials: list[SourceInput] = Field(default_factory=list)
    sentences: list[SentenceInput] = Field(min_length=1)


class MinutesDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: Literal["post", "adopt", "sign"]
    note: str = ""


class NoticeInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    notice_type: Literal["regular","special","emergency","closed_session","executive"]
    posted_at: AwareDatetime
    minimum_notice_hours: int = Field(ge=0)
    statutory_basis: str | None = None
    approved_by: str | None = None


class NoticeProofInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    location: str = Field(min_length=1)
    note: str = ""
    document_delivery_id: str | None = None


class NoticeDocumentInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    text: str = Field(min_length=1)


@router.get("/notices/{notice_id}/template")
def notice_template(notice_id: UUID, actor_id: str = Depends(actor)):
    from townlight_notice.notice_templates import build_notice_template
    from datetime import datetime
    record=legal_record(NoticeChecklistRepository,lambda store:store.get(str(notice_id)))
    meeting=operate("meeting",lambda store:store.get(record["meeting_id"]))
    template=build_notice_template(notice_type="special meeting" if record["notice_type"] in {"special","emergency"} else "general notice",
        matter_title=meeting["title"],event_date=datetime.fromisoformat(meeting["scheduled_start"]).date(),
        location=meeting.get("location") or "",contact="",source_module="townlight_meetings",
        statutory_basis=record["statutory_basis"] or "")
    return {"id":str(notice_id),"text":"\n".join(template.template_lines)+
            "\nMeeting start: "+meeting["scheduled_start"],
            "warnings":list(template.placeholders_remaining),"disclaimer":template.disclaimer}


@router.post("/notices/{notice_id}/document")
def notice_document(notice_id: UUID,data: NoticeDocumentInput,actor_id: str = Depends(actor)):
    try:
        result=deliver_notice(db_url=database_url(),profile=profile_root(),notice_id=str(notice_id),
            text=data.text,actor=actor_id)
        if result is None:
            raise HTTPException(404,"Notice not found.")
        return result
    except (ValueError,OSError):
        raise HTTPException(422,"Notice delivery not confirmed; existing documents were retained.") from None
    except SQLAlchemyError:
        raise HTTPException(503,"Notice history write not confirmed; read saved work before retrying.") from None


@router.post("/meetings/{meeting_id}/notice-checks",status_code=201)
def check_notice(meeting_id: UUID, data: NoticeInput, actor_id: str = Depends(actor)):
    from datetime import datetime
    meeting = operate("meeting",lambda store:store.get(str(meeting_id)))
    if not meeting.get("scheduled_start"):
        raise HTTPException(422,"A scheduled start is needed to calculate a notice deadline.")
    result = evaluate_notice_compliance(meeting_id=str(meeting_id),notice_type=data.notice_type,
        scheduled_start=datetime.fromisoformat(meeting["scheduled_start"]),posted_at=data.posted_at,
        minimum_notice_hours=data.minimum_notice_hours,statutory_basis=data.statutory_basis,
        approved_by=data.approved_by)
    return legal_record(NoticeChecklistRepository,lambda store:store.record_check(
        meeting_id=str(meeting_id),notice_type=data.notice_type,compliant=result.compliant,
        http_status=result.http_status,warnings=result.warnings,deadline_at=result.deadline_at,
        posted_at=result.posted_at,minimum_notice_hours=data.minimum_notice_hours,
        statutory_basis=data.statutory_basis,approved_by=data.approved_by,actor=actor_id))


@router.post("/notices/{notice_id}/proof")
def record_notice_proof(notice_id: UUID, data: NoticeProofInput, actor_id: str = Depends(actor)):
    try:
        return legal_record(NoticeChecklistRepository,lambda store:store.attach_posting_proof(
            record_id=str(notice_id),actor=actor_id,posting_proof=data.model_dump()))
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


class UploadedCouncilSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    upload_id: UUID
    packet_access: Literal["staff_only", "public_candidate"] = "staff_only"


class PacketInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    agenda_item_ids: list[UUID] = Field(min_length=1, max_length=500)
    public_agenda_ids: list[UUID] = Field(default_factory=list, max_length=500)
    source_files: list["ManagedSource"] = Field(default_factory=list, max_length=100)
    uploaded_sources: list[UploadedCouncilSource] = Field(default_factory=list, max_length=100)
    prior_packet_id: UUID | None = None
    retained_source_indexes: list[int] = Field(default_factory=list, max_length=100)


class TranscriptInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_label: str = Field(min_length=1)
    transcript_text: str = Field(min_length=1)
    correction_of_id: UUID | None = None


class ActionItemInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    description: str = Field(min_length=1)
    assigned_to: str | None = None
    source_motion_id: UUID | None = None


class ArchiveInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    visibility: Literal["public","closed_session"]
    packet_id: UUID | None = None
    minutes_id: UUID | None = None
    plain_language_summary: str = ""


@router.post("/meetings/{meeting_id}/transcripts",status_code=201)
def capture_transcript(meeting_id: UUID,data: TranscriptInput,actor_id: str = Depends(actor)):
    meeting=operate("meeting",lambda store:store.get(str(meeting_id)))
    try:
        return legal_record(TranscriptRepository,lambda store:store.capture(
            meeting_id=str(meeting_id),source_label=data.source_label,transcript_text=data.transcript_text,
            actor=actor_id,closed_session=meeting["meeting_type"] in {"closed_session","executive"},
            correction_of_id=str(data.correction_of_id) if data.correction_of_id else None))
    except ValueError as error:
        raise HTTPException(422,str(error)) from None


@router.post("/meetings/{meeting_id}/action-items",status_code=201)
def capture_action_item(meeting_id: UUID,data: ActionItemInput,actor_id: str = Depends(actor)):
    operate("meeting",lambda store:store.get(str(meeting_id)))
    if data.source_motion_id:
        motion=legal_record(MotionVoteRepository,lambda store:store.get_motion(str(data.source_motion_id)))
        if motion["meeting_id"] != str(meeting_id):
            raise HTTPException(422,"Motion belongs to another meeting.")
    return legal_record(MotionVoteRepository,lambda store:store.create_action_item(
        meeting_id=str(meeting_id),description=data.description,assigned_to=data.assigned_to,
        source_motion_id=str(data.source_motion_id) if data.source_motion_id else None,actor=actor_id))


@router.post("/meetings/{meeting_id}/archive",status_code=201)
def archive_meeting(meeting_id: UUID,data: ArchiveInput,actor_id: str = Depends(actor)):
    meeting=operate("meeting",lambda store:store.get(str(meeting_id)))
    if data.visibility == "public" and meeting["meeting_type"] in {"closed_session", "executive"}:
        raise HTTPException(422, "A closed or executive meeting cannot be archived publicly.")
    agenda_text=packet_text=minutes_text=""
    adopted_at=signed_by=None
    if data.packet_id:
        packet=legal_record(PacketAssemblyRepository,lambda store:store.get(str(data.packet_id)))
        if packet["meeting_id"] != str(meeting_id):
            raise HTTPException(422,"Packet belongs to another meeting.")
        if data.visibility == "public":
            try:
                manifest, _ = legal_record(PacketAssemblyRepository, lambda store: council_packet.approved_public_packet(
                    profile_root(), store.get(str(data.packet_id))))
                agenda_text = manifest["agenda"]
                packet_text = f"{manifest['title']} — Approved public packet version {manifest['packet_version']}\n\n{agenda_text}"
            except (OSError, ValueError) as error:
                raise HTTPException(422, str(error)) from None
        else:
            agenda_text="\n".join(f"{i+1}. {item['title']}" for i,item in enumerate(packet["snapshot_content"]))
            packet_text=f"{packet['title']} — Packet version {packet['packet_version']}\n\n{agenda_text}"
    if data.minutes_id:
        minutes=legal_record(MinutesDraftRepository,lambda store:store.get_draft(str(data.minutes_id)))
        if minutes["meeting_id"] != str(meeting_id):
            raise HTTPException(422,"Minutes belong to another meeting.")
        minutes_text=minutes["publication_label"]+"\n\n"+"\n".join(
            s["text"]+(" ["+", ".join(s["citations"])+"]" if s["citations"] else "")
            for s in minutes["sentences"])
        if minutes["source_materials"]:
            minutes_text+="\n\nSource references:\n"+"\n".join(
                f"{source['source_id']}: {source['label']}" for source in minutes["source_materials"])
        signed_by=minutes["signed_by"]
        if minutes["adopted"]:
            adopted_at=next((entry["timestamp"] for entry in minutes["decision_history"]
                if entry["action"]=="minutes.human_adopt"),None)
    def save(store):
        record=store.publish(meeting_id=str(meeting_id),title=meeting["title"],visibility=data.visibility,
            posted_agenda=agenda_text,posted_packet=packet_text,approved_minutes=minutes_text,
            plain_language_summary=data.plain_language_summary,minutes_adopted_at=adopted_at,
            minutes_signed_by=signed_by,actor=actor_id,
            source_references={"packet_id":str(data.packet_id) if data.packet_id else None,
                               "minutes_id":str(data.minutes_id) if data.minutes_id else None})
        return record.public_dict(include_closed=True) if record else None
    return legal_record(PublicArchiveRepository,save)


def public_active(request: Request):
    if not getattr(request.app.state,"desktop_domain_enabled",False):
        raise HTTPException(503,"Meetings archive inactive.")
    if not readiness():
        raise HTTPException(503,"Meetings archive schema unavailable.")


@public_router.get("/data/index", dependencies=[Depends(public_active)])
def public_archive_data(q: str = ""):
    return {"records": legal_record(PublicArchiveRepository,
        lambda store: [r.public_dict() for r in store.search(query=q)])}


@public_router.get("/data/{record_id}", dependencies=[Depends(public_active)])
def public_archive_record_data(record_id: UUID):
    return legal_record(PublicArchiveRepository, lambda store: store.public_detail(str(record_id)))


@public_router.get("",response_class=HTMLResponse,dependencies=[Depends(public_active)])
def public_archive_index(q: str = ""):
    import html
    records=legal_record(PublicArchiveRepository,lambda store:[r.public_dict() for r in store.search(query=q)])
    links="".join(f'<li><a href="/public/meetings/{r["id"]}">{html.escape(r["title"])}</a></li>' for r in records)
    return '<!doctype html><html lang="en"><meta charset="utf-8"><title>Townlight Meetings archive</title><main><h1>Meetings archive</h1><form><label>Search <input name="q"></label><button>Search</button></form><ul>'+links+'</ul></main></html>'


@public_router.get("/{record_id}",response_class=HTMLResponse,dependencies=[Depends(public_active)])
def public_archive_detail(record_id: UUID):
    import html
    record=legal_record(PublicArchiveRepository,lambda store:store.public_detail(str(record_id)))
    links="".join(f'<li><a href="/public/meetings/{record_id}/{kind}.txt">Download {kind}</a></li>' for kind in ("agenda","packet","minutes"))
    return ('<!doctype html><html lang="en"><meta charset="utf-8"><title>'+html.escape(record["title"])+'</title><main><h1>'+
        html.escape(record["title"])+'</h1><p>'+html.escape(record["plain_language_summary"] or "")+
        '</p><ul>'+links+'</ul><h2>Minutes</h2><pre>'+html.escape(record["approved_minutes"])+'</pre></main></html>')


@public_router.get("/{record_id}/{kind}.txt",dependencies=[Depends(public_active)])
def public_archive_download(record_id: UUID,kind: Literal["agenda","packet","minutes"]):
    record=legal_record(PublicArchiveRepository,lambda store:store.public_detail(str(record_id)))
    key={"agenda":"posted_agenda","packet":"posted_packet","minutes":"approved_minutes"}[kind]
    return Response(record[key],media_type="text/plain; charset=utf-8",
        headers={"Content-Disposition":f'attachment; filename="{record_id}-{kind}.txt"'})


class ManagedSource(BaseModel):
    model_config = ConfigDict(extra="forbid")
    original_path: str
    stored_path: str
    file_name: str
    sha256: str = Field(pattern="^[0-9a-f]{64}$")
    size_bytes: int = Field(ge=0)
    packet_access: Literal["staff_only", "public_candidate"] = "staff_only"


def profile_root() -> Path:
    root = os.environ.get("TOWNLIGHT_PROFILE_ROOT")
    if not root:
        raise HTTPException(503,"Profile location unavailable.")
    return Path(root).resolve()


MAX_COUNCIL_UPLOAD = 8 * 1024 * 1024


class CouncilSourceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_name: str = Field(min_length=1, max_length=230)
    content_base64: str = Field(min_length=1, max_length=4 * ((MAX_COUNCIL_UPLOAD + 2) // 3))


@router.post("/meetings/{meeting_id}/council-source", status_code=201)
def upload_council_source(meeting_id: UUID, data: CouncilSourceInput, actor_id: str = Depends(actor)):
    operate("meeting", lambda store: store.get(str(meeting_id)))
    try:
        content = base64.b64decode(data.content_base64, validate=True)
        return council_packet.upload_source(profile_root(), str(meeting_id), actor_id, data.file_name, content, MAX_COUNCIL_UPLOAD)
    except (OSError, ValueError) as error:
        raise HTTPException(422, str(error)) from None


@router.post("/meetings/{meeting_id}/packet-snapshots", status_code=201)
def capture_packet(meeting_id: UUID, data: PacketInput, actor_id: str = Depends(actor)):
    meeting = operate("meeting", lambda store: store.get(str(meeting_id)))
    if len(set(data.agenda_item_ids)) != len(data.agenda_item_ids) or not set(data.public_agenda_ids) <= set(data.agenda_item_ids):
        raise HTTPException(422, "Public agenda choices must be unique items from this saved packet.")
    if data.public_agenda_ids and meeting["meeting_type"] in {"closed_session", "executive"}:
        raise HTTPException(422, "A closed or executive meeting cannot designate public packet items.")
    agenda = []
    for item_id in data.agenda_item_ids:
        item = operate("agenda", lambda store: store.get(str(item_id)))
        if str(item.get("meeting_id")) != str(meeting_id):
            raise HTTPException(422, "Assign each agenda item to this meeting before saving the packet.")
        agenda.append({**item, "packet_access": "public_candidate" if item_id in data.public_agenda_ids else "staff_only"})
    files = []
    try:
        if data.retained_source_indexes:
            if data.prior_packet_id is None:
                raise ValueError("Select a saved packet revision before keeping its attachments.")
            prior = legal_record(PacketAssemblyRepository, lambda store: store.get(str(data.prior_packet_id)))
            if str(prior["meeting_id"]) != str(meeting_id) or len(set(data.retained_source_indexes)) != len(data.retained_source_indexes) or any(
                index < 0 or index >= len(prior["source_references"]) for index in data.retained_source_indexes
            ):
                raise ValueError("Keep only attachments from a saved packet for this meeting.")
            files.extend(prior["source_references"][index] for index in sorted(data.retained_source_indexes))
        files.extend(file.model_dump() for file in data.source_files)
        for source in data.uploaded_sources:
            files.append(council_packet.read_upload(profile_root(), str(meeting_id), actor_id,
                                                   str(source.upload_id), source.packet_access))
        for file in files:
            verify_source(profile_root(),file)
        if len(files) > 100 or (meeting["meeting_type"] in {"closed_session", "executive"} and
                                any(file.get("packet_access") == "public_candidate" for file in files)):
            raise ValueError("A packet allows 100 attachments. A closed meeting cannot designate public copies.")
    except (OSError,ValueError) as error:
        raise HTTPException(422,str(error)) from None
    snapshot = legal_record(PacketStore,lambda store: store.create_snapshot(
        meeting_id=str(meeting_id),agenda_item_ids=[str(i) for i in data.agenda_item_ids],actor=actor_id))
    assembly = legal_record(PacketAssemblyRepository,lambda store:store.create_draft(
        meeting_id=str(meeting_id),packet_snapshot_id=snapshot["id"],packet_version=snapshot["version"],
        title=meeting["title"],actor=actor_id,agenda_item_ids=[str(i) for i in data.agenda_item_ids],
        source_references=files,citations=[],snapshot_content=agenda))
    return {**snapshot,"packet_id":assembly["id"]}


@router.post("/packets/{packet_id}/deliver")
def export_packet(packet_id: UUID, actor_id: str = Depends(actor)):
    try:
        result = deliver_packet(db_url=database_url(),profile=profile_root(),packet_id=str(packet_id),actor=actor_id)
        if result is None:
            raise HTTPException(404,"Packet not found.")
        return result
    except (OSError,ValueError) as error:
        raise HTTPException(422,str(error)) from None
    except SQLAlchemyError:
        raise HTTPException(503,"Packet delivery not confirmed. Inspect saved work before retrying.") from None


class CouncilPreview(BaseModel):
    model_config = ConfigDict(extra="forbid")
    audience: Literal["staff", "public"]
    agenda_item_ids: list[UUID] = Field(default_factory=list, max_length=500)
    source_indexes: list[int] = Field(default_factory=list, max_length=100)


class CouncilApproval(BaseModel):
    model_config = ConfigDict(extra="forbid")
    preview_id: UUID
    manifest_sha256: str = Field(pattern="^[0-9a-f]{64}$")
    public_confirmed: bool = False


def with_council_packet(packet_id, callback):
    store = PacketAssemblyRepository(db_url=database_url())
    try:
        packet = store.get(str(packet_id))
        if packet is None:
            raise HTTPException(404, "Packet not found.")
        meeting = operate("meeting", lambda meetings: meetings.get(str(packet.meeting_id)))
        return callback(store, packet, meeting)
    except (OSError, ValueError) as error:
        raise HTTPException(422, str(error)) from None
    except SQLAlchemyError:
        raise HTTPException(503, "Packet operation not confirmed. Reopen the saved packet before retrying.") from None
    finally:
        store.engine.dispose()


@router.post("/packets/{packet_id}/council-preview", status_code=201)
def council_preview(packet_id: UUID, data: CouncilPreview, actor_id: str = Depends(actor)):
    return with_council_packet(packet_id, lambda _, packet, meeting: council_packet.preview(
        profile_root(), packet, meeting, actor_id, data.audience,
        [str(item_id) for item_id in data.agenda_item_ids], data.source_indexes))


@router.post("/packets/{packet_id}/council-approval", status_code=201)
def council_approval(packet_id: UUID, data: CouncilApproval, actor_id: str = Depends(actor)):
    return with_council_packet(packet_id, lambda store, packet, meeting: council_packet.approve(
        store, profile_root(), packet, meeting, actor_id, str(data.preview_id), data.manifest_sha256,
        data.public_confirmed))


@router.get("/packets/{packet_id}/council-file/{artifact_id}/{filename}")
def council_file(packet_id: UUID, artifact_id: UUID, filename: Literal["agenda.html", "packet.pdf"],
                 manifest_sha256: str = Query(pattern="^[0-9a-f]{64}$"), offset: int = Query(ge=0),
                 approved: bool = False, actor_id: str = Depends(actor)):
    return with_council_packet(packet_id, lambda _, packet, __: council_packet.download_chunk(
        profile_root(), packet, actor_id, str(artifact_id), manifest_sha256, filename, offset, approved))


@router.post("/minutes/{draft_id}/decisions")
def decide_minutes(draft_id: UUID, data: MinutesDecision, actor_id: str = Depends(actor)):
    return legal_record(MinutesDraftRepository, lambda store: store.record_decision(
        draft_id=str(draft_id), action=data.action, actor=actor_id, note=data.note))


def legal_record(repository, operation):
    store = None
    try:
        store = repository(db_url=database_url())
        result = operation(store)
        if result is None:
            raise HTTPException(404, "Referenced legal record not found.")
        if isinstance(result, MinutesValidationError):
            raise HTTPException(422, {"message": result.message, "fix": result.fix})
        return result.public_dict() if hasattr(result, "public_dict") else result
    except SQLAlchemyError:
        raise HTTPException(503, "Meetings operation unavailable; read back before retrying a write.") from None
    finally:
        if store is not None:
            store.engine.dispose()


@router.post("/meetings/{meeting_id}/motions", status_code=201)
def capture_motion(meeting_id: UUID, data: MotionInput, actor_id: str = Depends(actor)):
    operate("meeting", lambda store: store.get(str(meeting_id)))
    if data.agenda_item_id is not None:
        item = operate("agenda", lambda store: store.get(str(data.agenda_item_id)))
        if str(item.get("meeting_id")) != str(meeting_id):
            raise HTTPException(422, "Assign the agenda item to this meeting before capturing the motion.")
    return legal_record(MotionVoteRepository, lambda store: store.capture_motion(
        meeting_id=str(meeting_id), text=data.text, seconded_by=data.seconded_by, actor=actor_id,
        agenda_item_id=str(data.agenda_item_id) if data.agenda_item_id else None))


@router.post("/motions/{motion_id}/corrections", status_code=201)
def correct_motion(motion_id: UUID, data: MotionCorrection, actor_id: str = Depends(actor)):
    return legal_record(MotionVoteRepository, lambda store: store.correct_motion(
        original_motion_id=str(motion_id), text=data.text, reason=data.reason, actor=actor_id))


@router.post("/motions/{motion_id}/votes", status_code=201)
def capture_vote(motion_id: UUID, data: VoteInput, actor_id: str = Depends(actor)):
    return legal_record(MotionVoteRepository, lambda store: store.capture_vote(
        motion_id=str(motion_id), voter_name=data.voter_name, vote=data.vote, actor=actor_id))


@router.post("/votes/{vote_id}/corrections", status_code=201)
def correct_vote(vote_id: UUID, data: VoteCorrection, actor_id: str = Depends(actor)):
    return legal_record(MotionVoteRepository, lambda store: store.correct_vote(
        original_vote_id=str(vote_id), vote=data.vote, reason=data.reason, actor=actor_id))


@router.post("/meetings/{meeting_id}/minutes/drafts", status_code=201)
def create_minutes(meeting_id: UUID, data: DraftInput, actor_id: str = Depends(actor)):
    operate("meeting", lambda store: store.get(str(meeting_id)))
    # The saved record must not say that a person wrote an agent's draft.
    agent = current_agent()
    return legal_record(MinutesDraftRepository, lambda store: store.create_draft(
        meeting_id=str(meeting_id), model=f"agent: {agent}" if agent else "manual",
        prompt_version="minutes_draft@0.1.0",
        human_approver=f"Waiting for a person (draft by agent {actor_id})" if agent else actor_id,
        human_authored=agent is None, source_materials=[SourceMaterial(**item.model_dump()) for item in data.source_materials],
        sentences=[MinutesSentence(**item.model_dump()) for item in data.sentences]))


@router.get("/meetings/{meeting_id}/proceedings")
def proceedings(meeting_id: UUID, actor_id: str = Depends(actor)):
    meeting = operate("meeting", lambda store: store.get(str(meeting_id)))
    def captured(store):
        motions = store.list_motions(str(meeting_id))
        return {"motions": [m.public_dict() for m in motions],
                "action_items":[item.public_dict() for item in store.list_action_items(str(meeting_id))],
                "votes": [v.public_dict() for m in motions for v in store.list_votes(m.id)]}
    return {"meeting": meeting, **legal_record(MotionVoteRepository, captured),
            "packet_snapshots":legal_record(PacketStore,lambda store:[p.public_dict() for p in store.list_snapshots(str(meeting_id))]),
            "packets":legal_record(PacketAssemblyRepository,lambda store:[p.public_dict() for p in store.list_for_meeting(str(meeting_id))]),
            "notices":legal_record(NoticeChecklistRepository,lambda store:[p.public_dict() for p in store.list_for_meeting(str(meeting_id))]),
            "transcripts":legal_record(TranscriptRepository,lambda store:store.list_for_meeting(str(meeting_id))),
            "archive_records":legal_record(PublicArchiveRepository,lambda store:[r.public_dict(include_closed=True)
                for r in store.search(query="",include_closed=True) if r.meeting_id==str(meeting_id)]),
            "minutes": legal_record(MinutesDraftRepository,
                lambda store: [d.public_dict() for d in store.list_drafts(str(meeting_id))])}


# SPDX-License-Identifier: Apache-2.0
@router.get("/station/catalog")
def station_catalog(actor_id: str = Depends(actor)):
    """Authorized name-based operator selection from canonical Meetings data."""
    engine = create_engine(database_url(), pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            meetings = [dict(r) for r in conn.execute(text(
                "SELECT m.id,m.title,m.scheduled_start,i.payload->>'meeting_date' AS source_date "
                "FROM townlight_meetings.meetings m "
                "LEFT JOIN townlight_meetings.external_meeting_imports i ON i.meeting_id = m.id "
                "ORDER BY COALESCE(i.imported_at,m.scheduled_start) DESC NULLS LAST,m.id LIMIT 100"
            )).mappings()]
            agenda = [dict(r) for r in conn.execute(text(
                "SELECT id,title,meeting_id FROM townlight_meetings.agenda_items "
                "WHERE meeting_id = ANY(:meeting_ids) ORDER BY title LIMIT 1000"
            ), {"meeting_ids": [meeting["id"] for meeting in meetings]}).mappings()]
        return {'meetings': meetings, 'agenda': agenda}
    finally:
        engine.dispose()


class ClerkCatalogInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(default="", max_length=255)
    meeting_id: UUID | None = None


@router.post("/clerk/catalog")
def clerk_catalog(payload: ClerkCatalogInput, actor_id: str = Depends(actor)):
    engine = create_engine(database_url(), pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            meetings = [dict(r) for r in conn.execute(text(
                "SELECT m.id,m.title,m.scheduled_start "
                "FROM townlight_meetings.meetings m "
                "WHERE strpos(lower(m.title),lower(:query)) > 0 "
                "OR strpos(lower(COALESCE(CAST(m.scheduled_start AS text),'')),lower(:query)) > 0 "
                "OR m.id = CAST(:meeting_id AS uuid) "
                "ORDER BY (m.id = CAST(:meeting_id AS uuid)) DESC NULLS LAST, m.scheduled_start DESC NULLS LAST,m.id LIMIT 100"
            ), {"query": payload.query, "meeting_id": str(payload.meeting_id) if payload.meeting_id else None}).mappings()]
            agenda = [dict(r) for r in conn.execute(text(
                "SELECT id,title,meeting_id FROM townlight_meetings.agenda_items "
                "WHERE meeting_id IS NULL "
                "OR meeting_id = CAST(:meeting_id AS uuid) "
                "ORDER BY meeting_id NULLS LAST,title,id LIMIT 500"
            ), {"meeting_id": str(payload.meeting_id) if payload.meeting_id else None}).mappings()]
        return {'meetings': meetings, 'agenda': agenda}
    finally:
        engine.dispose()
