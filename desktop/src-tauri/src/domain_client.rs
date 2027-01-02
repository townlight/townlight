//! Local transport only: no municipal rules, retries, JSON-state fallback,
//! caller-selected URL, or session proof exposed to the webview.
use reqwest::{Client, Method, StatusCode};
use serde::{Deserialize, Serialize};
use serde_json::Value;
use std::collections::{HashMap, HashSet};
use std::future::Future;
use std::io::Write;
use std::path::PathBuf;
use std::sync::{LazyLock, Mutex};
use std::time::Duration;
use uuid::Uuid;

#[path = "council_packet_client.rs"]
mod council_packet_client;

const DOMAIN_ORIGIN: &str = "http://127.0.0.1:15480";

#[cfg(not(test))]
fn domain_origin() -> String {
    DOMAIN_ORIGIN.to_string()
}

/// A test can put a made-up service in the place of the real one, for its own thread only.
#[cfg(test)]
fn domain_origin() -> String {
    tests::FAKE_ORIGIN
        .with_borrow(Clone::clone)
        .unwrap_or_else(|| DOMAIN_ORIGIN.to_string())
}

const MAX_RESPONSE_BYTES: usize = 16 * 1024 * 1024;
static SHARED_WRITES_PENDING: LazyLock<Mutex<HashMap<String, Uuid>>> =
    LazyLock::new(|| Mutex::new(HashMap::new()));

fn allocation_route(path: &str) -> bool {
    let parts: Vec<_> = path.split('/').collect();
    matches!(
        parts.as_slice(),
        ["", "desktop", "v1", "meetings", "meetings" | "agenda-items"]
            | [
                "",
                "desktop",
                "v1",
                "meetings",
                "meetings",
                _,
                "packet-snapshots" | "council-source"
            ]
            | [
                "",
                "desktop",
                "v1",
                "meetings",
                "agenda-items",
                _,
                "reviews"
            ]
            | [
                "",
                "desktop",
                "v1",
                "meetings",
                "packets",
                _,
                "council-preview" | "council-approval"
            ]
            | ["", "desktop", "v1", "requests"]
            | ["", "desktop", "v1", "requests", _, "actions"]
            | ["", "desktop", "v1", "communications", "articles"]
            | [
                "",
                "desktop",
                "v1",
                "communications",
                "articles",
                _,
                "revisions" | "attachments" | "records"
            ]
            | [
                "",
                "desktop",
                "v1",
                "library" | "elections" | "safety",
                "items"
            ]
            | [
                "",
                "desktop",
                "v1",
                "library" | "elections" | "safety",
                "items",
                _,
                "revisions"
            ]
            | [
                "",
                "desktop",
                "v1",
                "parks",
                "catalog",
                "resource" | "program"
            ]
            | [
                "",
                "desktop",
                "v1",
                "parks",
                "households"
                    | "participants"
                    | "bookings"
                    | "sessions"
                    | "registrations"
                    | "refunds"
            ]
            | [
                "",
                "desktop",
                "v1",
                "parks",
                "resources",
                _,
                "closures" | "maintenance"
            ]
            | [
                "",
                "desktop",
                "v1",
                "parks",
                "attachments",
                "resource" | "program" | "booking" | "registration",
                _
            ]
            | ["", "desktop", "v1", "parks", "archives", _, _, "records"]
            | [
                "",
                "desktop",
                "v1",
                "municipal-staff",
                "data",
                "parks",
                "preview"
            ]
    )
}

fn shared_operation(path: &str, body: Option<&Value>) -> Result<(String, Uuid), DomainError> {
    use sha2::{Digest, Sha256};

    let mut hash = Sha256::new();
    hash.update(path.as_bytes());
    hash.update([0]);
    if let Some(body) = body {
        hash.update(serde_json::to_vec(body).map_err(|_| DomainError::transport(false))?);
    }
    let fingerprint = format!("{:x}", hash.finalize());
    let mut pending = SHARED_WRITES_PENDING
        .lock()
        .map_err(|_| DomainError::transport(false))?;
    if !pending.contains_key(&fingerprint) && pending.len() >= 256 {
        return Err(DomainError::new(
            "operation-outcome-unknown",
            "Resolve the previous city-host writes before submitting more.",
            false,
        ));
    }
    let id = *pending
        .entry(fingerprint.clone())
        .or_insert_with(Uuid::new_v4);
    Ok((fingerprint, id))
}

fn clear_shared_operation(operation: Option<&(String, Uuid)>) {
    if let (Some((fingerprint, id)), Ok(mut pending)) = (operation, SHARED_WRITES_PENDING.lock()) {
        if pending.get(fingerprint) == Some(id) {
            pending.remove(fingerprint);
        }
    }
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum MeetingsRequest {
    CodeConnections {},
    CodeConnection {
        id: String,
    },
    RecordCodeDecision {
        id: String,
        payload: Value,
    },
    RecordMeetingStage {
        id: Uuid,
        payload: MeetingStage,
    },
    ClerkCatalog {
        payload: MeetingCatalogInput,
    },
    CapturePacket {
        id: Uuid,
        payload: PacketInput,
    },
    DeliverPacket {
        id: Uuid,
    },
    PreviewCouncilPacket {
        id: Uuid,
        payload: CouncilPreview,
    },
    ApproveCouncilPacket {
        id: Uuid,
        payload: CouncilApproval,
    },
    SaveCouncilFiles {
        id: Uuid,
        payload: council_packet_client::CouncilDownload,
    },
    GetNoticeTemplate {
        id: Uuid,
    },
    DeliverNotice {
        id: Uuid,
        payload: NoticeDocument,
    },
    CaptureTranscript {
        id: Uuid,
        payload: TranscriptInput,
    },
    CaptureActionItem {
        id: Uuid,
        payload: ActionItemInput,
    },
    ArchiveMeeting {
        id: Uuid,
        payload: ArchiveInput,
    },
    PublisherStatus {
        id: Uuid,
    },
    PublisherRecordingChoices {
        request_id: Uuid,
    },
    PublisherPacket {
        payload: Value,
    },
    PublisherRecording {
        payload: Value,
    },
    PublisherCaptions {
        payload: Value,
    },
    /// A second approved copy of the recording, with audio description.
    PublisherDescribed {
        payload: Value,
    },
    PublisherWithdrawal {
        id: Uuid,
        kind: PublicationKind,
    },
    CheckNotice {
        id: Uuid,
        payload: NoticeInput,
    },
    RecordNoticeProof {
        id: Uuid,
        payload: NoticeProof,
    },
    RecordMinutesDecision {
        id: Uuid,
        payload: MinutesDecision,
    },
    RecordAgendaReview {
        id: Uuid,
        payload: AgendaReview,
    },
    AssignAgendaMeeting {
        id: Uuid,
        payload: AgendaAssignment,
    },
    ImportSources {},
    FetchImport {
        payload: MeetingImportSource,
    },
    PreviewImport {
        payload: MeetingImportPreview,
    },
    CommitImport {
        payload: MeetingImportCommit,
    },
    GetImport {
        id: Uuid,
    },
    ImportLinkChoices {
        destination: ImportDestination,
        payload: ImportLinkSearch,
    },
    ImportLinks {
        destination: ImportDestination,
        target_id: Uuid,
    },
    LinkImport {
        destination: ImportDestination,
        target_id: Uuid,
        payload: ImportLink,
    },
    AttachImportDocument {
        id: Uuid,
        payload: MeetingImportRecords,
    },
    CreateMeeting {
        payload: MeetingIntake,
    },
    GetMeeting {
        id: Uuid,
    },
    CreateAgendaItem {
        payload: AgendaIntake,
    },
    GetAgendaItem {
        id: Uuid,
    },
    CaptureMotion {
        id: Uuid,
        payload: MotionInput,
    },
    CorrectMotion {
        id: Uuid,
        payload: MotionCorrection,
    },
    CaptureVote {
        id: Uuid,
        payload: VoteInput,
    },
    CorrectVote {
        id: Uuid,
        payload: VoteCorrection,
    },
    CreateMinutesDraft {
        id: Uuid,
        payload: MinutesInput,
    },
    GetProceedings {
        id: Uuid,
    },
}

#[derive(Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum PublicationKind {
    Packet,
    Recording,
    Captions,
    Described,
}

impl PublicationKind {
    fn path(&self) -> &'static str {
        match self {
            Self::Packet => "packet",
            Self::Recording => "recording",
            Self::Captions => "captions",
            Self::Described => "described",
        }
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MinutesDecision {
    action: String,
    note: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PacketInput {
    agenda_item_ids: Vec<Uuid>,
    #[serde(default)]
    public_agenda_ids: Vec<Uuid>,
    #[serde(default)]
    prior_packet_id: Option<Uuid>,
    #[serde(default)]
    retained_source_indexes: Vec<usize>,
    #[serde(default)]
    source_paths: Vec<String>,
    #[serde(default)]
    council_sources: Vec<council_packet_client::SelectedSource>,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PacketAudience {
    Staff,
    Public,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CouncilPreview {
    audience: PacketAudience,
    agenda_item_ids: Vec<Uuid>,
    source_indexes: Vec<usize>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct CouncilApproval {
    preview_id: Uuid,
    manifest_sha256: String,
    public_confirmed: bool,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingStage {
    to_status: String,
    statutory_basis: Option<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NoticeInput {
    notice_type: String,
    posted_at: String,
    minimum_notice_hours: u32,
    statutory_basis: Option<String>,
    approved_by: Option<String>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NoticeProof {
    location: String,
    note: String,
    document_delivery_id: Option<String>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct NoticeDocument {
    text: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AgendaReview {
    to_status: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AgendaAssignment {
    meeting_id: Uuid,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MotionInput {
    text: String,
    seconded_by: Option<String>,
    #[serde(default, skip_serializing_if = "Option::is_none")]
    agenda_item_id: Option<Uuid>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MotionCorrection {
    text: String,
    reason: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct VoteInput {
    voter_name: String,
    vote: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct VoteCorrection {
    vote: String,
    reason: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MinutesSource {
    source_id: String,
    label: String,
    text: String,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MinutesSentence {
    text: String,
    citations: Vec<String>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MinutesInput {
    source_materials: Vec<MinutesSource>,
    sentences: Vec<MinutesSentence>,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingIntake {
    title: String,
    scheduled_start: String,
    location: String,
    #[serde(default = "regular_meeting_type")]
    meeting_type: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingImportSource {
    connector: String,
    source_url: String,
    input_format: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingImportRecords {
    request_id: Uuid,
    document_index: u32,
}

#[derive(Deserialize)]
#[serde(rename_all = "kebab-case")]
pub enum ImportDestination {
    Boards,
    Contracts,
    Procurement,
    Zoning,
    Planning,
    Permitting,
    Inspections,
}

impl ImportDestination {
    fn path(&self) -> String {
        let name = match self {
            Self::Boards => "boards",
            Self::Contracts => "contracts",
            Self::Procurement => "procurement",
            Self::Zoning => "zoning",
            Self::Planning => "planning",
            Self::Permitting => "permitting",
            Self::Inspections => "inspections",
        };
        format!("/desktop/v1/meetings/imports/links/{name}")
    }
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ImportLink {
    meeting_id: Uuid,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ImportLinkSearch {
    target_query: String,
    meeting_query: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingImportPreview {
    connector: String,
    source_url: String,
    input_format: String,
    content_base64: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingImportCommit {
    connector: String,
    source_url: String,
    input_format: String,
    content_base64: String,
    external_id: String,
    expected_sha256: String,
}
fn regular_meeting_type() -> String {
    "regular".into()
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct TranscriptInput {
    source_label: String,
    transcript_text: String,
    correction_of_id: Option<Uuid>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ActionItemInput {
    description: String,
    assigned_to: Option<String>,
    source_motion_id: Option<Uuid>,
}
#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct ArchiveInput {
    visibility: String,
    packet_id: Option<Uuid>,
    minutes_id: Option<Uuid>,
    plain_language_summary: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AgendaIntake {
    title: String,
    department_name: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct MeetingCatalogInput {
    #[serde(default)]
    query: String,
    meeting_id: Option<Uuid>,
}

pub async fn execute_meetings(
    request: MeetingsRequest,
    proof: String,
) -> Result<Value, DomainError> {
    let (method, path, body) = match request {
        MeetingsRequest::CodeConnections {} => (
            Method::GET,
            "/desktop/v1/meetings/code-connections".to_string(),
            None,
        ),
        MeetingsRequest::CodeConnection { id } => (
            Method::GET,
            format!(
                "/desktop/v1/meetings/code-connections/{}",
                crate::code_client::encode_segment(&id)?
            ),
            None,
        ),
        MeetingsRequest::ClerkCatalog { payload } => (
            Method::POST,
            "/desktop/v1/meetings/clerk/catalog".to_string(),
            Some(serde_json::json!({"query": payload.query, "meeting_id": payload.meeting_id})),
        ),
        MeetingsRequest::RecordCodeDecision { id, payload } => (
            Method::POST,
            format!(
                "/desktop/v1/meetings/code-connections/{}/decisions",
                crate::code_client::encode_segment(&id)?
            ),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::GetNoticeTemplate { id } => (
            Method::GET,
            format!("/desktop/v1/meetings/notices/{id}/template"),
            None,
        ),
        MeetingsRequest::DeliverNotice { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/notices/{id}/document"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CaptureTranscript { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/transcripts"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CaptureActionItem { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/action-items"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::ArchiveMeeting { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/archive"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::PublisherStatus { id } => (
            Method::GET,
            format!("/desktop/v1/portal/publications/{id}"),
            None,
        ),
        MeetingsRequest::PublisherRecordingChoices { request_id } => (
            Method::GET,
            format!("/desktop/v1/portal/selections?request_id={request_id}"),
            None,
        ),
        MeetingsRequest::PublisherPacket { payload } => (
            Method::POST,
            "/desktop/v1/portal/publications/packet".to_string(),
            Some(payload),
        ),
        MeetingsRequest::PublisherRecording { payload } => (
            Method::POST,
            "/desktop/v1/portal/publications/recording".to_string(),
            Some(payload),
        ),
        MeetingsRequest::PublisherCaptions { payload } => (
            Method::POST,
            "/desktop/v1/portal/publications/captions".to_string(),
            Some(payload),
        ),
        MeetingsRequest::PublisherDescribed { payload } => (
            Method::POST,
            "/desktop/v1/portal/publications/described".to_string(),
            Some(payload),
        ),
        MeetingsRequest::PublisherWithdrawal { id, kind } => (
            Method::POST,
            format!(
                "/desktop/v1/portal/publications/{id}/{}/withdraw",
                kind.path()
            ),
            Some(serde_json::json!({"confirm": true})),
        ),
        MeetingsRequest::CheckNotice { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/notice-checks"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::RecordNoticeProof { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/notices/{id}/proof"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::RecordMeetingStage { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/stages"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CapturePacket { id, payload } => {
            let body = council_packet_client::snapshot_payload(id, payload, &proof).await?;
            (
                Method::POST,
                format!("/desktop/v1/meetings/meetings/{id}/packet-snapshots"),
                Some(body),
            )
        }
        MeetingsRequest::DeliverPacket { id } => (
            Method::POST,
            format!("/desktop/v1/meetings/packets/{id}/deliver"),
            None,
        ),
        MeetingsRequest::PreviewCouncilPacket { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/packets/{id}/council-preview"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::ApproveCouncilPacket { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/packets/{id}/council-approval"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::SaveCouncilFiles { id, payload } => {
            return council_packet_client::save_files(id, payload, &proof).await;
        }
        MeetingsRequest::RecordMinutesDecision { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/minutes/{id}/decisions"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::RecordAgendaReview { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/agenda-items/{id}/reviews"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::AssignAgendaMeeting { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/agenda-items/{id}/meeting"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CaptureMotion { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/motions"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CorrectMotion { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/motions/{id}/corrections"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CaptureVote { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/motions/{id}/votes"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CorrectVote { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/votes/{id}/corrections"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CreateMinutesDraft { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/meetings/{id}/minutes/drafts"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::GetProceedings { id } => (
            Method::GET,
            format!("/desktop/v1/meetings/meetings/{id}/proceedings"),
            None,
        ),
        MeetingsRequest::ImportSources {} => (
            Method::GET,
            "/desktop/v1/meetings/imports/sources".into(),
            None,
        ),
        MeetingsRequest::PreviewImport { payload } => (
            Method::POST,
            "/desktop/v1/meetings/imports/preview".into(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::FetchImport { payload } => (
            Method::POST,
            "/desktop/v1/meetings/imports/fetch".into(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CommitImport { payload } => (
            Method::POST,
            "/desktop/v1/meetings/imports/commit".into(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::GetImport { id } => (
            Method::GET,
            format!("/desktop/v1/meetings/imports/{id}"),
            None,
        ),
        MeetingsRequest::ImportLinkChoices {
            destination,
            payload,
        } => (
            Method::POST,
            destination.path(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::ImportLinks {
            destination,
            target_id,
        } => (
            Method::GET,
            format!("{}/{target_id}", destination.path()),
            None,
        ),
        MeetingsRequest::LinkImport {
            destination,
            target_id,
            payload,
        } => (
            Method::POST,
            format!("{}/{target_id}", destination.path()),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::AttachImportDocument { id, payload } => (
            Method::POST,
            format!("/desktop/v1/meetings/imports/{id}/records"),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::CreateMeeting { payload } => (
            Method::POST,
            "/desktop/v1/meetings/meetings".into(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::GetMeeting { id } => (
            Method::GET,
            format!("/desktop/v1/meetings/meetings/{id}"),
            None,
        ),
        MeetingsRequest::CreateAgendaItem { payload } => (
            Method::POST,
            "/desktop/v1/meetings/agenda-items".into(),
            Some(serde_json::json!(payload)),
        ),
        MeetingsRequest::GetAgendaItem { id } => (
            Method::GET,
            format!("/desktop/v1/meetings/agenda-items/{id}"),
            None,
        ),
    };
    send(method, path, body, &proof).await
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum SuiteRequest {
    State {},
    Search { query: String },
}

pub async fn execute_suite(request: SuiteRequest, proof: String) -> Result<Value, DomainError> {
    let (method, path, body) = match request {
        SuiteRequest::State {} => (Method::GET, "/desktop/v1/suite/state", None),
        SuiteRequest::Search { query } => (
            Method::POST,
            "/desktop/v1/suite/search",
            Some(serde_json::json!({"query":query})),
        ),
    };
    send(method, path.into(), body, &proof).await
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum AccessRequest {
    State {},
    Review { payload: AccessReview },
    DeleteReview { review_id: Uuid },
    ExportReview { review_id: Uuid },
    ExportDraft { draft_id: Uuid },
    Tool { payload: AccessTool },
    Rewrite { payload: AccessRewrite },
}

#[derive(Deserialize, Serialize)]
#[serde(
    tag = "action",
    rename_all = "kebab-case",
    rename_all_fields = "camelCase",
    deny_unknown_fields
)]
pub enum AccessTool {
    FormPlan {
        form_name: String,
        fields: Vec<String>,
    },
    PublishingWorkflow {
        title: String,
        has_review: bool,
        has_plain_language: bool,
        has_translation_review: bool,
    },
    AdaTitleIi {
        service_area: String,
        has_coordinator_review: bool,
    },
    TaggedPdf {
        heading_levels: Vec<u32>,
    },
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum RewriteAction {
    PlainLanguage,
    LanguageVariant,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct AccessRewrite {
    action: RewriteAction,
    text: String,
    #[serde(default)]
    language: String,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct AccessReview {
    #[serde(default)]
    title: String,
    #[serde(default)]
    body: String,
    #[serde(default)]
    has_alt_text: bool,
    #[serde(default)]
    language: String,
}

pub async fn execute_access(request: AccessRequest, proof: String) -> Result<Value, DomainError> {
    let export_path = match &request {
        AccessRequest::ExportReview { review_id } => {
            Some(format!("/desktop/v1/access/reviews/{review_id}/export"))
        }
        AccessRequest::ExportDraft { draft_id } => {
            Some(format!("/desktop/v1/access/drafts/{draft_id}/export"))
        }
        _ => None,
    };
    if let Some(path) = export_path {
        return execute_access_export(path, proof).await;
    }
    match request {
        AccessRequest::ExportReview { .. } | AccessRequest::ExportDraft { .. } => {
            Err(DomainError::transport(false))
        }
        AccessRequest::Tool { payload } => {
            send(
                Method::POST,
                "/desktop/v1/access/tools".into(),
                Some(serde_json::json!(payload)),
                &proof,
            )
            .await
        }
        AccessRequest::Rewrite { payload } => {
            let context = send(
                Method::POST,
                "/desktop/v1/access/rewrite-context".into(),
                Some(serde_json::json!(&payload)),
                &proof,
            )
            .await?;
            let prompt = context
                .get("prompt")
                .and_then(Value::as_str)
                .ok_or_else(|| DomainError::transport(false))?
                .to_owned();
            let generated = tauri::async_runtime::spawn_blocking(move || {
                if crate::model::local_generation_available()? {
                    crate::model::generate_local_text(&prompt).map(Some)
                } else { Ok(None) }
            }).await.map_err(|_| DomainError::transport(false))?
                .map_err(|_| DomainError::new("model-unavailable", "Local AI generation failed. No rewrite was recorded; no sample was substituted.", false))?;
            let mut body = serde_json::json!(payload);
            if let Some((model, text)) = generated {
                body["outcome"] = "generated".into();
                body["generated"] = text.into();
                body["model"] = model.into();
            } else {
                body["outcome"] = "unavailable".into();
            }
            send(
                Method::POST,
                "/desktop/v1/access/rewrite-result".into(),
                Some(body),
                &proof,
            )
            .await
        }
        AccessRequest::State {} => {
            send(Method::GET, "/desktop/v1/access/state".into(), None, &proof).await
        }
        AccessRequest::DeleteReview { review_id } => {
            send(
                Method::POST,
                format!("/desktop/v1/access/reviews/{review_id}/delete"),
                None,
                &proof,
            )
            .await
        }
        AccessRequest::Review { payload } => {
            let context = send(
                Method::POST,
                "/desktop/v1/access/review-context".into(),
                Some(serde_json::json!(&payload)),
                &proof,
            )
            .await?;
            let prompt = context
                .get("prompt")
                .and_then(Value::as_str)
                .ok_or_else(|| DomainError::transport(false))?
                .to_owned();
            // Runtime availability and generation only; findings/prompt and
            // persistence belong to Access. Failed AI must not lose a review.
            let generated = tauri::async_runtime::spawn_blocking(move || {
                if crate::model::local_generation_available().unwrap_or(false) {
                    Some(crate::model::generate_local_text(&prompt))
                } else {
                    None
                }
            })
            .await;
            let mut body = serde_json::json!(&payload);
            match generated {
                Ok(Some(Ok((model, text)))) => {
                    body["ai_outcome"] = "generated".into();
                    body["ai_analysis"] = text.into();
                    body["ai_analysis_model"] = model.into();
                }
                Ok(None) => body["ai_outcome"] = "unavailable".into(),
                _ => body["ai_outcome"] = "failed".into(),
            }
            send(
                Method::POST,
                "/desktop/v1/access/reviews".into(),
                Some(body),
                &proof,
            )
            .await
        }
    }
}

async fn execute_access_export(path: String, proof: String) -> Result<Value, DomainError> {
    let plan = send(Method::POST, path, None, &proof).await?;
    let plan: crate::domain_files::ArtifactPlan =
        serde_json::from_value(plan).map_err(|_| DomainError::transport(true))?;
    let artifact_id = plan.artifact_id;
    let path = tauri::async_runtime::spawn_blocking(move || {
        crate::domain_files::write_access_export(plan)
    })
    .await
    .map_err(|_| DomainError::transport(true))?
    .map_err(|_| {
        DomainError::new(
            "export-incomplete",
            "Access export was not finalized. Prepared evidence is retained.",
            true,
        )
    })?;
    send(
        Method::POST,
        format!("/desktop/v1/access/exports/{artifact_id}/complete"),
        Some(serde_json::json!({"export_path":path})),
        &proof,
    )
    .await
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum PublicRecordsRequest {
    State {},
    Submit { payload: PublicIntake },
    Lookup { payload: PublicLookup },
    Message { payload: PublicMessage },
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PublicIntake {
    requester: String,
    requester_contact: String,
    summary: String,
    #[serde(default)]
    deadline: String,
}
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PublicLookup {
    tracking_number: String,
    requester_contact: String,
}
#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct PublicMessage {
    tracking_number: String,
    requester_contact: String,
    public_request_message: String,
}

pub async fn execute_public(
    request: PublicRecordsRequest,
    proof: String,
) -> Result<Value, DomainError> {
    let (method, path, body) = match request {
        PublicRecordsRequest::State {} => (Method::GET, "records-state", None),
        PublicRecordsRequest::Submit { payload } => {
            (Method::POST, "requests", Some(serde_json::json!(payload)))
        }
        PublicRecordsRequest::Lookup { payload } => {
            (Method::POST, "lookup", Some(serde_json::json!(payload)))
        }
        PublicRecordsRequest::Message { payload } => {
            (Method::POST, "messages", Some(serde_json::json!(payload)))
        }
    };
    send_with_header(
        method,
        format!("/desktop/v1/public/{path}"),
        body,
        &proof,
        "X-Townlight-Public",
    )
    .await
}

#[derive(Deserialize)]
#[serde(tag = "operation", rename_all = "kebab-case", deny_unknown_fields)]
pub enum RecordsRequest {
    SearchPlanning {
        query: String,
    },
    AttachPlanningSource {
        request_id: Uuid,
        source_id: String,
        expected_sha256: String,
    },
    SearchZoning {
        query: String,
    },
    AttachZoningSource {
        request_id: Uuid,
        source_id: String,
        expected_sha256: String,
    },
    SearchCode {
        query: String,
        as_of: Option<String>,
    },
    AttachCodeSource {
        request_id: Uuid,
        source_id: String,
        expected_sha256: String,
        as_of: Option<String>,
    },
    SearchMeetings {
        query: String,
    },
    AttachMeetingsSource {
        request_id: Uuid,
        source_id: String,
        expected_sha256: String,
    },
    State {},
    MarkNotification {
        notification_id: Uuid,
    },
    Suggest {
        request_id: Uuid,
    },
    Export {
        request_id: Uuid,
        kind: ArtifactKind,
    },
    AttachDocument {
        request_id: Uuid,
        title: String,
        source_path: String,
        #[serde(default)]
        citation: String,
    },
    AttachReleaseCopy {
        request_id: Uuid,
        attachment_id: Uuid,
        source_path: String,
        status: ReleaseCopyStatus,
        #[serde(default)]
        note: String,
        #[serde(default)]
        added_by: String,
    },
    AttachStationRecording {
        request_id: Uuid,
        recording_id: Uuid,
        expected_sha256: String,
    },
    Create {
        payload: Intake,
    },
    View {
        request_id: Uuid,
    },
    RequestsPage {
        #[serde(default = "default_records_page_limit")]
        limit: u32,
        #[serde(default)]
        cursor: Option<String>,
        #[serde(default)]
        q: Option<String>,
    },
    RequestView {
        request_id: Uuid,
    },
    NotificationsPage {
        #[serde(default = "default_records_page_limit")]
        limit: u32,
        #[serde(default)]
        cursor: Option<String>,
        #[serde(default)]
        q: Option<String>,
    },
    PublicationsPage {
        #[serde(default = "default_records_page_limit")]
        limit: u32,
        #[serde(default)]
        cursor: Option<String>,
        #[serde(default)]
        q: Option<String>,
    },
    AuditPage {
        #[serde(default = "default_records_page_limit")]
        limit: u32,
        #[serde(default)]
        cursor: Option<String>,
        #[serde(default)]
        q: Option<String>,
    },
    SearchRecords {
        q: String,
        #[serde(default = "default_records_page_limit")]
        limit: u32,
        #[serde(default)]
        cursor: Option<String>,
    },
    Apply {
        request_id: Uuid,
        action: RecordsAction,
        payload: Value,
    },
    GetPileSettings {},
    SavePileSettings {
        #[serde(default)]
        rule_id: Option<String>,
        #[serde(default)]
        after_hours_cutoff: Option<String>,
        count_only_open_weekdays: bool,
        open_weekdays: Vec<u8>,
        closed_dates: Vec<String>,
        not_kept: Vec<PileNotKept>,
        version: u64,
    },
    SavePileMailbox {
        host: String,
        port: u16,
        username: String,
        folder: String,
        password: Option<String>,
    },
    ForgetPileMailbox {},
    GetPileLocalAi {},
    SetPileLocalAi {
        enabled: bool,
    },
    CreatePileImport {
        files: Vec<PileImportFile>,
        #[serde(default)]
        mapping: Option<Value>,
    },
    CreatePileMailboxImport {},
    StartPileMailboxSignIn {
        kind: String,
        client_id: String,
        #[serde(default)]
        tenant_id: Option<String>,
        #[serde(default)]
        client_secret: Option<String>,
        address: String,
        #[serde(default)]
        shared: bool,
        #[serde(default = "default_mail_folder")]
        folder: String,
        #[serde(default)]
        read_from: Option<String>,
    },
    GetPileMailboxSignIn {
        id: Uuid,
    },
    UsePileMailboxSignIn {
        id: Uuid,
        version: u64,
    },
    CancelPileMailboxSignIn {
        id: Uuid,
    },
    GetPileImport {
        id: Uuid,
        #[serde(default)]
        offset: u32,
        #[serde(default = "default_pile_limit")]
        limit: u32,
    },
    AddPileImport {
        id: Uuid,
        #[serde(default)]
        leave_out: Vec<String>,
    },
    DiscardPileImport {
        id: Uuid,
    },
    ListPileRequests {
        #[serde(default = "default_pile_view")]
        view: String,
        #[serde(default)]
        search: String,
        #[serde(default)]
        offset: u32,
        #[serde(default = "default_pile_limit")]
        limit: u32,
    },
    GetPileRequest {
        id: Uuid,
    },
    GetPileRequestOriginal {
        id: Uuid,
    },
    SetPileDueDate {
        #[serde(default)]
        due_on: Option<String>,
        id: Uuid,
        version: u64,
    },
    SetPileReceivedDate {
        #[serde(default)]
        received_on: Option<String>,
        id: Uuid,
        version: u64,
    },
    GetPile {
        id: Uuid,
    },
    DecidePile {
        decision: PileDecision,
        id: Uuid,
        #[serde(default)]
        remove: Vec<Uuid>,
        version: u64,
    },
    DecidePileMark {
        decision: PileDecision,
        id: Uuid,
    },
    GetAnswerTexts {},
    SaveAnswerText {
        kind: AnswerKind,
        /// No text means the built-in text.
        body: Option<String>,
        version: u64,
    },
    GetRequestAnswer {
        id: Uuid,
        #[serde(default)]
        kind: Option<AnswerKind>,
        #[serde(default)]
        pile_id: Option<Uuid>,
        #[serde(default)]
        standard: bool,
    },
    SaveRequestAnswer {
        id: Uuid,
        kind: AnswerKind,
        text: String,
        #[serde(default)]
        pile_id: Option<Uuid>,
        #[serde(deserialize_with = "sha256_text")]
        expected_response_sha256: String,
        basis_sha256: String,
        /// The request words that were on the screen, as the details gave them.
        #[serde(deserialize_with = "sha256_text")]
        words_sha256: String,
        /// The clerk read the whole request. Without it the service refuses a "not kept" letter.
        #[serde(default)]
        asks_nothing_else: bool,
    },
    SavePileAnswer {
        id: Uuid,
        kind: PileAnswerKind,
        body: String,
        version: u64,
        pile_version: u64,
    },
    ListPileAnswers {
        id: Uuid,
        #[serde(default)]
        offset: u32,
        #[serde(default = "default_pile_limit")]
        limit: u32,
    },
    /// Export, package, fulfil and close one approved answer.
    FinishRecordsRequest {
        id: Uuid,
        approved_response_sha256: String,
    },
    /// The copies of one request, and who may have each one.
    GetRequestCopies {
        id: Uuid,
    },
    /// One answer of a person for one copy: who may have it.
    SaveCopyAudience {
        id: Uuid,
        copy_id: Uuid,
        audience: CopyAudience,
        reason: String,
        /// The person ticked that the copy is not about a private person.
        checked: bool,
        version: u64,
    },
    /// Copies of earlier answers that fit this request. It changes nothing.
    GetReleasedBefore {
        id: Uuid,
    },
    /// Attaches one copy of an earlier answer. It approves and closes nothing.
    AttachReleasedCopy {
        id: Uuid,
        copy_id: Uuid,
        #[serde(deserialize_with = "sha256_text")]
        sha256: String,
        version: u64,
        reason: String,
        /// A new title for this request. Empty: the title of the earlier answer.
        title: String,
    },
    /// Is this PC connected to the town website? The answer never holds the key.
    GetRecordsWebsiteConnection {},
    /// A person checked the data after a restore. The website may connect again.
    ResumeRecordsWebsite {},
    SaveRecordsWebsite {
        on: bool,
        contact: String,
        /// The version of the website settings. It is not the version of the pile settings.
        version: u64,
    },
    /// Puts the ticked files and the answer on the private page of one requester.
    PutOnPrivatePage {
        id: Uuid,
        version: u64,
        answer: bool,
        copy_ids: Vec<Uuid>,
        days: u8,
    },
    TakeBackFromPrivatePage {
        id: Uuid,
        release_id: Uuid,
        reason: String,
    },
    MakeNewPrivateLink {
        id: Uuid,
        version: u64,
    },
    /// Writes one released copy to a new file on this computer.
    SaveReleaseCopy {
        copy_id: Uuid,
        file_name: String,
        #[serde(deserialize_with = "sha256_text")]
        sha256: String,
        size_bytes: u64,
    },
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum CopyAudience {
    Anyone,
    RequesterOnly,
    Withdrawn,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PileNotKept {
    label: String,
    phrases: Vec<String>,
    kept_by: String,
}

#[derive(Deserialize, Serialize)]
#[serde(deny_unknown_fields)]
pub struct PileImportFile {
    file_name: String,
    sha256: String,
    content_base64: String,
}

/// The service gives a hash for every saved text, also for an empty one. So an empty value is a mistake.
fn sha256_text<'de, D: serde::Deserializer<'de>>(input: D) -> Result<String, D::Error> {
    let text = String::deserialize(input)?;
    if text.len() == 64 && text.bytes().all(|b| matches!(b, b'0'..=b'9' | b'a'..=b'f')) {
        Ok(text)
    } else {
        Err(serde::de::Error::custom("a SHA-256 hash is required"))
    }
}

/// The kinds that one text for a whole pile can have. An acknowledgement is always for one request.
#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum PileAnswerKind {
    Copies,
    NotKept,
    Question,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum AnswerKind {
    Copies,
    NotKept,
    Question,
    Acknowledgement,
}

impl AnswerKind {
    fn key(self) -> &'static str {
        match self {
            Self::Copies => "copies",
            Self::NotKept => "not_kept",
            Self::Question => "question",
            Self::Acknowledgement => "acknowledgement",
        }
    }
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum PileDecision {
    Confirm,
    Dismiss,
}

fn default_mail_folder() -> String {
    "Inbox".to_string()
}

fn default_pile_limit() -> u32 {
    50
}

fn default_records_page_limit() -> u32 {
    50
}

fn default_pile_view() -> String {
    "due".into()
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Intake {
    requester: String,
    #[serde(default)]
    requester_contact: String,
    summary: String,
    deadline: String,
    #[serde(default)]
    deadline_basis: String,
}

#[derive(Deserialize, Serialize)]
pub enum ReleaseCopyStatus {
    #[serde(rename = "release-ready copy")]
    Ready,
    #[serde(rename = "redacted copy")]
    Redacted,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum ArtifactKind {
    Response,
    ReleasePackage,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum RecordsAction {
    AssignRecordsRequest,
    SetRecordsDeadline,
    CalculateRecordsDeadline,
    RequestRecordsClarification,
    AddRecordsMessage,
    RecordRecordsSearch,
    RecordRecordsSearchSession,
    AddRecordsExemptionReview,
    AddRecordsExemptionDecision,
    EstimateRecordsFee,
    AddRecordsFeeLine,
    WaiveRecordsFee,
    DraftRecordsResponse,
    ApproveRecordsResponse,
    FulfillRecordsRequest,
    CloseRecordsRequest,
}

#[derive(Debug, Serialize)]
pub struct DomainError {
    pub code: &'static str,
    pub message: String,
    pub outcome_unknown: bool,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_revision: Option<u64>,
    #[serde(skip_serializing_if = "Option::is_none")]
    pub current_response_sha256: Option<String>,
    /// The exact name of the document a refusal says the clerk must type as the
    /// source of a decision. Plain text, not filtered like the sentence.
    #[serde(skip_serializing_if = "Option::is_none")]
    pub document: Option<String>,
}

impl DomainError {
    pub fn maintenance() -> Self {
        Self::new("profile-maintenance", "Profile maintenance is in progress. No Records operation was started; retry after maintenance finishes.", false)
    }
    pub(crate) fn new(
        code: &'static str,
        message: impl Into<String>,
        outcome_unknown: bool,
    ) -> Self {
        Self {
            code,
            message: message.into(),
            outcome_unknown,
            current_revision: None,
            current_response_sha256: None,
            document: None,
        }
    }

    pub fn denied() -> Self {
        Self::new(
            "access-denied",
            "Sign in with an authorized Records account and enable Records in this profile.",
            false,
        )
    }

    fn transport(writing: bool) -> Self {
        Self::new("service-unavailable", "Records could not confirm the result. Restore service availability and refresh before repeating a change.", writing)
    }
}

/// Builds one bounded page or search query for the paged Records reads.
/// The cursor is an opaque urlsafe base64 token and search words keep their
/// spaces and punctuation, percent-encoded by the URL builder.
fn records_page_path(
    base: &str,
    limit: u32,
    cursor: Option<String>,
    q: Option<String>,
) -> Result<String, DomainError> {
    if !(1..=100).contains(&limit) {
        return Err(DomainError::new(
            "invalid-input",
            "The Records page size is not valid.",
            false,
        ));
    }
    let mut url =
        reqwest::Url::parse("http://localhost").map_err(|_| DomainError::transport(false))?;
    {
        let mut pairs = url.query_pairs_mut();
        pairs.append_pair("limit", &limit.to_string());
        if let Some(cursor) = cursor.as_deref().map(str::trim).filter(|v| !v.is_empty()) {
            if cursor.len() > 1000
                || !cursor
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || b == b'_' || b == b'-')
            {
                return Err(DomainError::new(
                    "invalid-input",
                    "The Records page cursor is not valid.",
                    false,
                ));
            }
            pairs.append_pair("cursor", cursor);
        }
        if let Some(q) = q.as_deref().map(str::trim).filter(|v| !v.is_empty()) {
            if q.chars().count() > 200 {
                return Err(DomainError::new(
                    "invalid-input",
                    "The Records search words can be at most 200 characters.",
                    false,
                ));
            }
            pairs.append_pair("q", q);
        }
    }
    Ok(format!("{base}?{}", url.query().unwrap_or_default()))
}

impl RecordsRequest {
    fn wire(self) -> Result<(Method, String, Option<Value>), DomainError> {
        let stage = |source: &str, title: &str, note: &str| {
            crate::domain_files::stage(source, title, note).map_err(|_| {
                DomainError::new(
                    "file-unavailable",
                    "The Records file could not be staged; no domain change was submitted.",
                    false,
                )
            })
        };
        Ok(match self {
            Self::SearchPlanning { query } => (
                Method::POST,
                "/desktop/v1/planning-sources/search".into(),
                Some(serde_json::json!({"query":query})),
            ),
            Self::AttachPlanningSource {
                request_id,
                source_id,
                expected_sha256,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/planning-sources"),
                Some(serde_json::json!({"source_id":source_id,"expected_sha256":expected_sha256})),
            ),
            Self::SearchZoning { query } => (
                Method::POST,
                "/desktop/v1/zoning-sources/search".into(),
                Some(serde_json::json!({ "query": query })),
            ),
            Self::AttachZoningSource {
                request_id,
                source_id,
                expected_sha256,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/zoning-sources"),
                Some(
                    serde_json::json!({ "source_id": source_id, "expected_sha256": expected_sha256 }),
                ),
            ),
            Self::SearchCode { query, as_of } => (
                Method::POST,
                "/desktop/v1/code-sources/search".into(),
                Some(serde_json::json!({"query":query,"as_of":as_of})),
            ),
            Self::AttachCodeSource {
                request_id,
                source_id,
                expected_sha256,
                as_of,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/code-sources"),
                Some(
                    serde_json::json!({"source_id":source_id,"expected_sha256":expected_sha256,"as_of":as_of}),
                ),
            ),
            Self::SearchMeetings { query } => (
                Method::POST,
                "/desktop/v1/meetings-sources/search".into(),
                Some(serde_json::json!({"query":query})),
            ),
            Self::AttachMeetingsSource {
                request_id,
                source_id,
                expected_sha256,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/meetings-sources"),
                Some(serde_json::json!({"source_id":source_id,"expected_sha256":expected_sha256})),
            ),
            Self::Export { .. }
            | Self::Suggest { .. }
            | Self::FinishRecordsRequest { .. }
            | Self::SaveReleaseCopy { .. } => return Err(DomainError::transport(false)),
            Self::State {} => (Method::GET, "/desktop/v1/records-state".into(), None),
            Self::MarkNotification { notification_id } => (
                Method::POST,
                format!("/desktop/v1/notifications/{notification_id}/sent"),
                None,
            ),
            Self::AttachDocument {
                request_id,
                title,
                source_path,
                citation,
            } => {
                let body = if crate::shared_staff::configured() {
                    serde_json::json!({"title":title, "citation":citation, "upload":records_upload(&source_path)?})
                } else {
                    let file = stage(&source_path, &title, &citation)?;
                    serde_json::json!({"title":title, "citation":citation, "file":file})
                };
                (
                    Method::POST,
                    format!("/desktop/v1/requests/{request_id}/documents"),
                    Some(body),
                )
            }
            Self::AttachReleaseCopy {
                request_id,
                attachment_id,
                source_path,
                status,
                note,
                added_by,
            } => {
                let body = if crate::shared_staff::configured() {
                    serde_json::json!({"status":status, "note":note, "upload":records_upload(&source_path)?})
                } else {
                    let file = stage(&source_path, "Records release copy", &note)?;
                    serde_json::json!({"status":status, "note":note, "added_by":added_by, "file":file})
                };
                (
                    Method::POST,
                    format!(
                        "/desktop/v1/requests/{request_id}/documents/{attachment_id}/release-copy"
                    ),
                    Some(body),
                )
            }
            Self::View { request_id } => (
                Method::GET,
                format!("/desktop/v1/requests/{request_id}/view"),
                None,
            ),
            Self::RequestsPage { limit, cursor, q } => (
                Method::GET,
                records_page_path("/desktop/v1/records-requests", limit, cursor, q)?,
                None,
            ),
            Self::RequestView { request_id } => (
                Method::GET,
                format!("/desktop/v1/records-requests/{request_id}/view"),
                None,
            ),
            Self::NotificationsPage { limit, cursor, q } => (
                Method::GET,
                records_page_path("/desktop/v1/records-notifications", limit, cursor, q)?,
                None,
            ),
            Self::PublicationsPage { limit, cursor, q } => (
                Method::GET,
                records_page_path("/desktop/v1/records-publications", limit, cursor, q)?,
                None,
            ),
            Self::AuditPage { limit, cursor, q } => (
                Method::GET,
                records_page_path("/desktop/v1/records-audit", limit, cursor, q)?,
                None,
            ),
            Self::SearchRecords { q, limit, cursor } => {
                let q = q.trim();
                if q.is_empty() {
                    return Err(DomainError::new(
                        "invalid-input",
                        "Enter words to search for.",
                        false,
                    ));
                }
                (
                    Method::GET,
                    records_page_path(
                        "/desktop/v1/records-search",
                        limit,
                        cursor,
                        Some(q.to_string()),
                    )?,
                    None,
                )
            }
            Self::AttachStationRecording {
                request_id,
                recording_id,
                expected_sha256,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/station-recordings"),
                Some(
                    serde_json::json!({"recording_id":recording_id,"expected_sha256":expected_sha256}),
                ),
            ),
            Self::Create { payload } => (
                Method::POST,
                "/desktop/v1/requests".into(),
                Some(serde_json::json!(payload)),
            ),
            Self::Apply {
                request_id,
                action,
                payload,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{request_id}/actions"),
                Some(serde_json::json!({"action": action, "payload": payload})),
            ),
            Self::GetPileSettings {} => (
                Method::GET,
                "/desktop/v1/request-pile/settings".into(),
                None,
            ),
            Self::SavePileSettings {
                rule_id,
                after_hours_cutoff,
                count_only_open_weekdays,
                open_weekdays,
                closed_dates,
                not_kept,
                version,
            } => (
                Method::PUT,
                "/desktop/v1/request-pile/settings".into(),
                Some(serde_json::json!({
                    "rule_id": rule_id,
                    "after_hours_cutoff": after_hours_cutoff,
                    "count_only_open_weekdays": count_only_open_weekdays,
                    "open_weekdays": open_weekdays,
                    "closed_dates": closed_dates,
                    "not_kept": not_kept,
                    "version": version,
                })),
            ),
            Self::SavePileMailbox {
                host,
                port,
                username,
                folder,
                password,
            } => (
                Method::PUT,
                "/desktop/v1/request-pile/mailbox".into(),
                Some(serde_json::json!({
                    "host": host,
                    "port": port,
                    "username": username,
                    "folder": folder,
                    "password": password,
                })),
            ),
            Self::ForgetPileMailbox {} => (
                Method::DELETE,
                "/desktop/v1/request-pile/mailbox".into(),
                None,
            ),
            Self::GetPileLocalAi {} => (
                Method::GET,
                "/desktop/v1/request-pile/local-ai".into(),
                None,
            ),
            Self::SetPileLocalAi { enabled } => (
                Method::PUT,
                "/desktop/v1/request-pile/local-ai".into(),
                Some(serde_json::json!({"enabled": enabled})),
            ),
            Self::CreatePileImport { files, mapping } => (
                Method::POST,
                "/desktop/v1/request-pile/imports".into(),
                Some(serde_json::json!({"files": files, "mapping": mapping})),
            ),
            Self::CreatePileMailboxImport {} => (
                Method::POST,
                "/desktop/v1/request-pile/imports/mailbox".into(),
                Some(serde_json::json!({})),
            ),
            Self::StartPileMailboxSignIn {
                kind,
                client_id,
                tenant_id,
                client_secret,
                address,
                shared,
                folder,
                read_from,
            } => (
                Method::POST,
                "/desktop/v1/request-pile/mailbox/sign-in".into(),
                Some(serde_json::json!({
                    "kind": kind,
                    "client_id": client_id,
                    "tenant_id": tenant_id,
                    "client_secret": client_secret,
                    "address": address,
                    "shared": shared,
                    "folder": folder,
                    "read_from": read_from,
                })),
            ),
            Self::GetPileMailboxSignIn { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}"),
                None,
            ),
            Self::UsePileMailboxSignIn { id, version } => (
                Method::POST,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}/use"),
                Some(serde_json::json!({"version": version})),
            ),
            Self::CancelPileMailboxSignIn { id } => (
                Method::DELETE,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}"),
                None,
            ),
            Self::GetPileImport { id, offset, limit } => (
                Method::GET,
                format!("/desktop/v1/request-pile/imports/{id}?offset={offset}&limit={limit}"),
                None,
            ),
            Self::AddPileImport { id, leave_out } => (
                Method::POST,
                format!("/desktop/v1/request-pile/imports/{id}/add"),
                Some(serde_json::json!({"leave_out": leave_out})),
            ),
            Self::DiscardPileImport { id } => (
                Method::POST,
                format!("/desktop/v1/request-pile/imports/{id}/discard"),
                None,
            ),
            Self::ListPileRequests {
                view,
                search,
                offset,
                limit,
            } => {
                let view = if view.trim().is_empty() {
                    "due".to_string()
                } else {
                    view
                };
                if !matches!(
                    view.as_str(),
                    "due"
                        | "due_this_week"
                        | "overdue"
                        | "needs_look"
                        | "too_vague"
                        | "not_kept"
                        | "repeats"
                        | "answered"
                        | "answered_you"
                ) {
                    return Err(DomainError::new(
                        "invalid-input",
                        "The request pile filter is not valid.",
                        false,
                    ));
                }
                let mut url = reqwest::Url::parse("http://localhost")
                    .map_err(|_| DomainError::transport(false))?;
                {
                    let mut pairs = url.query_pairs_mut();
                    pairs.append_pair("view", &view);
                    if !search.is_empty() {
                        pairs.append_pair("search", &search);
                    }
                    pairs.append_pair("offset", &offset.to_string());
                    pairs.append_pair("limit", &limit.min(100).to_string());
                }
                let query = url.query().unwrap_or("").to_string();
                (
                    Method::GET,
                    format!("/desktop/v1/request-pile/requests?{query}"),
                    None,
                )
            }
            Self::GetPileRequest { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}"),
                None,
            ),
            Self::GetPileRequestOriginal { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/original"),
                None,
            ),
            Self::SetPileDueDate {
                id,
                due_on,
                version,
            } => (
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/due-date"),
                Some(serde_json::json!({"due_on": due_on, "version": version})),
            ),
            Self::SetPileReceivedDate {
                id,
                received_on,
                version,
            } => (
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/received-date"),
                Some(serde_json::json!({"received_on": received_on, "version": version})),
            ),
            Self::GetPile { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/piles/{id}"),
                None,
            ),
            Self::DecidePile {
                id,
                decision,
                remove,
                version,
            } => (
                Method::POST,
                format!("/desktop/v1/request-pile/piles/{id}/decide"),
                Some(serde_json::json!({
                    "decision": decision,
                    "remove": remove,
                    "version": version,
                })),
            ),
            Self::DecidePileMark { id, decision } => (
                Method::POST,
                format!("/desktop/v1/request-pile/marks/{id}/decide"),
                Some(serde_json::json!({"decision": decision})),
            ),
            Self::GetAnswerTexts {} => (
                Method::GET,
                "/desktop/v1/request-pile/answer-texts".into(),
                None,
            ),
            Self::SaveAnswerText {
                kind,
                body,
                version,
            } => (
                Method::PUT,
                format!("/desktop/v1/request-pile/answer-texts/{}", kind.key()),
                Some(serde_json::json!({"body": body, "version": version})),
            ),
            Self::GetRequestAnswer {
                id,
                kind,
                pile_id,
                standard,
            } => {
                let mut query = Vec::new();
                if let Some(kind) = kind {
                    query.push(format!("kind={}", kind.key()));
                }
                if let Some(pile_id) = pile_id {
                    query.push(format!("pile_id={pile_id}"));
                }
                if standard {
                    query.push("standard=true".into());
                }
                let mut path = request_answer_path(id);
                if !query.is_empty() {
                    path = format!("{path}?{}", query.join("&"));
                }
                (Method::GET, path, None)
            }
            Self::SaveRequestAnswer {
                id,
                kind,
                text,
                pile_id,
                expected_response_sha256,
                basis_sha256,
                words_sha256,
                asks_nothing_else,
            } => (
                Method::POST,
                request_answer_path(id),
                Some(serde_json::json!({
                    "kind": kind,
                    "text": text,
                    "pile_id": pile_id,
                    "expected_response_sha256": expected_response_sha256,
                    "basis_sha256": basis_sha256,
                    "words_sha256": words_sha256,
                    "asks_nothing_else": asks_nothing_else,
                })),
            ),
            Self::SavePileAnswer {
                id,
                kind,
                body,
                version,
                pile_version,
            } => (
                Method::PUT,
                format!("/desktop/v1/request-pile/piles/{id}/answer"),
                Some(serde_json::json!({
                    "kind": kind,
                    "body": body,
                    "version": version,
                    "pile_version": pile_version,
                })),
            ),
            Self::ListPileAnswers { id, offset, limit } => (
                Method::GET,
                format!(
                    "/desktop/v1/request-pile/piles/{id}/answers?offset={offset}&limit={}",
                    limit.min(50)
                ),
                None,
            ),
            Self::GetRequestCopies { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/copies"),
                None,
            ),
            Self::SaveCopyAudience {
                id,
                copy_id,
                audience,
                reason,
                checked,
                version,
            } => (
                Method::PUT,
                format!("/desktop/v1/request-pile/requests/{id}/copies/{copy_id}/reuse"),
                Some(serde_json::json!({
                    "audience": audience,
                    "reason": reason,
                    "checked": checked,
                    "version": version,
                })),
            ),
            Self::GetReleasedBefore { id } => (
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/released-before"),
                None,
            ),
            Self::AttachReleasedCopy {
                id,
                copy_id,
                sha256,
                version,
                reason,
                title,
            } => (
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/released-before/{copy_id}"),
                Some(serde_json::json!({
                    "sha256": sha256,
                    "version": version,
                    "reason": reason,
                    "title": title,
                })),
            ),
            Self::GetRecordsWebsiteConnection {} => (
                Method::GET,
                "/desktop/v1/request-pile/website/connection".into(),
                None,
            ),
            Self::ResumeRecordsWebsite {} => (
                Method::POST,
                "/desktop/v1/request-pile/website/resume".into(),
                Some(serde_json::json!({"checked": true})),
            ),
            Self::SaveRecordsWebsite {
                on,
                contact,
                version,
            } => (
                Method::PUT,
                "/desktop/v1/request-pile/website".into(),
                Some(serde_json::json!({"on": on, "contact": contact, "version": version})),
            ),
            Self::PutOnPrivatePage {
                id,
                version,
                answer,
                copy_ids,
                days,
            } => {
                let mut once = copy_ids.clone();
                once.sort();
                once.dedup();
                if once.len() != copy_ids.len()
                    || copy_ids.len() > 50
                    || (!answer && copy_ids.is_empty())
                    || !(1..=90).contains(&days)
                {
                    return Err(DomainError::new(
                        "invalid-input",
                        "Tick the answer or 1 to 50 files, and choose 1 to 90 days.",
                        false,
                    ));
                }
                (
                    Method::POST,
                    format!("/desktop/v1/requests/{id}/website/release"),
                    Some(serde_json::json!({
                        "version": version,
                        "answer": answer,
                        "copy_ids": copy_ids,
                        "days": days,
                    })),
                )
            }
            Self::TakeBackFromPrivatePage {
                id,
                release_id,
                reason,
            } => (
                Method::POST,
                format!("/desktop/v1/requests/{id}/website/releases/{release_id}/withdraw"),
                Some(serde_json::json!({"reason": reason})),
            ),
            Self::MakeNewPrivateLink { id, version } => (
                Method::POST,
                format!("/desktop/v1/requests/{id}/website/new-link"),
                Some(serde_json::json!({"version": version})),
            ),
        })
    }
}

fn request_answer_path(id: Uuid) -> String {
    format!("/desktop/v1/request-pile/requests/{id}/answer")
}

/// One step of "Mark answered and close". The service names the next one.
#[derive(Clone, Copy, Debug, PartialEq)]
enum FinishStep {
    Export,
    Package,
    Fulfil,
    Close,
}

/// Four steps, and room for doing them again when a copy changes on the way.
const MAX_FINISH_STEPS: usize = 8;

/// Runs only the steps that the service still names, one after another. It
/// never approves and stops at the first error. It does a step again only when
/// the service names it again after another step. A second press starts here
/// again and goes on from the step that is missing.
async fn finish_steps<Read, Reading, Run, Running>(
    approved: &str,
    mut read: Read,
    mut run: Run,
) -> Result<Value, DomainError>
where
    Read: FnMut() -> Reading,
    Reading: Future<Output = Result<Value, DomainError>>,
    Run: FnMut(FinishStep) -> Running,
    Running: Future<Output = Result<(), DomainError>>,
{
    let mut last = None;
    let mut count = 0;
    loop {
        let answer = read().await?;
        if answer.get("next_step").and_then(Value::as_str) == Some("approve") {
            return Err(DomainError::new(
                "conflict",
                "This answer is not approved now. Read and approve the letter again.",
                false,
            ));
        }
        if answer
            .get("approved_response_sha256")
            .and_then(Value::as_str)
            != Some(approved)
        {
            return Err(DomainError::new(
                "conflict",
                "Someone else changed the answer of this request. Reload and read it again.",
                false,
            ));
        }
        let step = match answer.get("next_step").and_then(Value::as_str) {
            Some("done") => return Ok(answer),
            Some("export") => FinishStep::Export,
            Some("package") => FinishStep::Package,
            Some("fulfil") => FinishStep::Fulfil,
            Some("close") => FinishStep::Close,
            _ => return Err(DomainError::transport(false)),
        };
        // A step can come again after a changed copy. The same step twice in a row means no progress.
        if last == Some(step) || count >= MAX_FINISH_STEPS {
            return Err(DomainError::new(
                "not-finished",
                "Townlight did a step, but the request does not show it. Reload the request and look at it before you go on.",
                false,
            ));
        }
        run(step).await?;
        last = Some(step);
        count += 1;
    }
}

static FINISHING: LazyLock<Mutex<HashSet<Uuid>>> = LazyLock::new(|| Mutex::new(HashSet::new()));

/// One finish at a time for one request, also when the screen was left meanwhile.
struct FinishGuard(Uuid);

impl FinishGuard {
    fn take(id: Uuid) -> Result<Self, DomainError> {
        let mut busy = FINISHING
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        if !busy.insert(id) {
            return Err(DomainError::new(
                "conflict",
                "Townlight is still finishing this request. Wait a moment, then reload it.",
                false,
            ));
        }
        Ok(Self(id))
    }
}

impl Drop for FinishGuard {
    fn drop(&mut self) {
        FINISHING
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner())
            .remove(&self.0);
    }
}

async fn finish_request(id: Uuid, approved: &str, proof: &str) -> Result<Value, DomainError> {
    let _guard = FinishGuard::take(id)?;
    let action = |name: &'static str| {
        send(
            Method::POST,
            format!("/desktop/v1/requests/{id}/actions"),
            Some(serde_json::json!({"action": name, "payload": {}})),
            proof,
        )
    };
    finish_steps(
        approved,
        || send(Method::GET, request_answer_path(id), None, proof),
        |step| async move {
            match step {
                FinishStep::Export => export_artifact(id, ArtifactKind::Response, proof).await,
                FinishStep::Package => {
                    export_artifact(id, ArtifactKind::ReleasePackage, proof).await
                }
                FinishStep::Fulfil => action("fulfill-records-request").await,
                FinishStep::Close => action("close-records-request").await,
            }
            .map(|_| ())
        },
    )
    .await
}

/// The service prepares the text, this app writes the file, the service checks it.
async fn export_artifact(
    request_id: Uuid,
    kind: ArtifactKind,
    proof: &str,
) -> Result<Value, DomainError> {
    let plan = send(
        Method::POST,
        format!("/desktop/v1/requests/{request_id}/artifacts"),
        Some(serde_json::json!({"kind":kind})),
        proof,
    )
    .await?;
    let plan: crate::domain_files::ArtifactPlan =
        serde_json::from_value(plan).map_err(|_| DomainError::transport(true))?;
    let artifact_id = plan.artifact_id;
    let path =
        tauri::async_runtime::spawn_blocking(move || crate::domain_files::write_export(plan))
            .await
            .map_err(|_| DomainError::transport(true))?
            .map_err(|why| {
                DomainError::new(
                    "export-incomplete",
                    format!("The export file was not written. {why} Correct this, then try again."),
                    true,
                )
            })?;
    send(
        Method::POST,
        format!("/desktop/v1/requests/{request_id}/artifacts/{artifact_id}/complete"),
        Some(serde_json::json!({"export_path":path})),
        proof,
    )
    .await
}

fn status_error(status: StatusCode, writing: bool) -> DomainError {
    match status.as_u16() {
        401 | 403 => DomainError::denied(),
        400 | 422 => DomainError::new("invalid-input", "Records rejected the input. Review the required fields; no change was accepted.", false),
        404 => DomainError::new("not-found", "The Records request or operation was not found. Refresh before continuing.", false),
        409 => DomainError::new("conflict", "Records reported a conflict. Refresh before continuing.", false),
        413 => DomainError::new("too-large", "That file or request is too large. Choose a smaller file or fewer files at once.", false),
        503 => DomainError::new("not-ready", "Records is not ready or migration is not activated. Refresh after service readiness is restored.", writing),
        _ => DomainError::transport(writing),
    }
}

const DEPARTMENT_STORE_ERROR_LIMIT: usize = 4096;

/// Some sentences of the service end with the title of a document.
const MAX_SHOWN_DETAIL: usize = 1000;

/// A plain error sentence from the Records service, shown to a clerk only when
/// it is short and safe. Anything else keeps the general sentence.
fn safe_service_detail(body: &[u8]) -> Option<String> {
    if body.is_empty() || body.len() > DEPARTMENT_STORE_ERROR_LIMIT {
        return None;
    }
    let value: Value = serde_json::from_slice(body).ok()?;
    let detail = value.get("detail")?.as_str()?.trim();
    if detail.is_empty() || detail.len() > MAX_SHOWN_DETAIL {
        return None;
    }
    if !detail.chars().any(|c| c.is_alphabetic()) {
        return None;
    }
    if detail
        .chars()
        .any(|c| c.is_control() || matches!(c, '<' | '>' | '{' | '}' | '`' | '\\'))
    {
        return None;
    }
    let lower = detail.to_ascii_lowercase();
    if [
        "traceback",
        "exception",
        "file \"",
        "sqlalchemy",
        "http://",
        "https://",
    ]
    .iter()
    .any(|word| lower.contains(word))
    {
        return None;
    }
    Some(detail.to_string())
}

/// Longer names are not shown. A document name is usually a title of at most
/// 200 characters, or "Attached document 2", or a long id in a rare case.
const MAX_SHOWN_DOCUMENT: usize = 1000;

/// The exact document name that a refusal sends beside its sentence. The
/// service does not clean it: it can hold `<`, a backslash, a web address or a
/// line break. It is passed on unchanged and shown as plain text on its own
/// line, never through the filter for error sentences.
fn service_document(body: &[u8]) -> Option<String> {
    if body.is_empty() || body.len() > DEPARTMENT_STORE_ERROR_LIMIT {
        return None;
    }
    let value: Value = serde_json::from_slice(body).ok()?;
    value.get("detail")?.as_str()?;
    let document = value.get("document")?.as_str()?;
    if document.is_empty() || document.len() > MAX_SHOWN_DOCUMENT {
        return None;
    }
    Some(document.to_string())
}

/// Shows the service's own refusal sentence when it is safe, and with it the
/// exact document name if the refusal carries one.
fn apply_service_refusal(error: &mut DomainError, body: &[u8]) {
    if let Some(detail) = safe_service_detail(body) {
        error.message = detail;
        if let Some(document) = service_document(body) {
            error.document = Some(document);
        }
    }
}

fn department_store_error(body: &[u8]) -> Option<DomainError> {
    if body.len() > DEPARTMENT_STORE_ERROR_LIMIT {
        return None;
    }
    let value: Value = serde_json::from_slice(body).ok()?;
    if value.get("code").and_then(Value::as_str) != Some("department-store-unavailable") {
        return None;
    }
    let message = match value.get("department").and_then(Value::as_str)? {
        "utilities" => "Utilities is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.",
        "library" => "Library is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.",
        "elections" => "Elections is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.",
        "safety" => "Safety is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services.",
        _ => return None,
    };
    Some(DomainError::new(
        "department-store-unavailable",
        message,
        false,
    ))
}

fn records_upload(source: &str) -> Result<Value, DomainError> {
    use base64::Engine;
    use sha2::{Digest, Sha256};
    use std::io::Read;
    use std::path::Path;

    const MAX_FILE: u64 = 16 * 1024 * 1024;
    let unavailable = || {
        DomainError::new(
            "file-unavailable",
            "Choose a readable Records file up to 16 MiB.",
            false,
        )
    };
    let path = Path::new(source);
    let file_name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(unavailable)?;
    let file = std::fs::File::open(path).map_err(|_| unavailable())?;
    let mut bytes = Vec::new();
    file.take(MAX_FILE + 1)
        .read_to_end(&mut bytes)
        .map_err(|_| unavailable())?;
    if bytes.is_empty() || bytes.len() as u64 > MAX_FILE {
        return Err(unavailable());
    }
    Ok(
        serde_json::json!({"file_name":file_name,"sha256":format!("{:x}",Sha256::digest(&bytes)),
        "content_base64":base64::engine::general_purpose::STANDARD.encode(bytes)}),
    )
}

/// The browser comes back to the listener on the PC where the sign-in starts, so a staff
/// workstation must not start or drive one on the city host.
pub(crate) fn mail_sign_in_needs_city_host(request: &RecordsRequest) -> bool {
    matches!(
        request,
        RecordsRequest::StartPileMailboxSignIn { .. }
            | RecordsRequest::GetPileMailboxSignIn { .. }
            | RecordsRequest::UsePileMailboxSignIn { .. }
            | RecordsRequest::CancelPileMailboxSignIn { .. }
    )
}

pub async fn execute(request: RecordsRequest, proof: String) -> Result<Value, DomainError> {
    if crate::shared_staff::configured() && mail_sign_in_needs_city_host(&request) {
        return Err(DomainError::new(
            "host-only",
            "Do the mailbox sign-in on the city host PC.",
            false,
        ));
    }
    if crate::shared_staff::configured()
        && matches!(
            request,
            RecordsRequest::Suggest { .. }
                | RecordsRequest::Export { .. }
                | RecordsRequest::FinishRecordsRequest { .. }
                | RecordsRequest::SaveReleaseCopy { .. }
        )
    {
        return Err(DomainError::new(
            "host-only",
            "Use the city host for this Records operation.",
            false,
        ));
    }
    let request = match request {
        RecordsRequest::Suggest { request_id } => {
            #[derive(Deserialize)]
            #[serde(deny_unknown_fields)]
            struct DraftContext {
                prompt: String,
                previous_response_sha256: String,
            }
            let context = send(
                Method::GET,
                format!("/desktop/v1/requests/{request_id}/draft-context"),
                None,
                &proof,
            )
            .await?;
            let context: DraftContext =
                serde_json::from_value(context).map_err(|_| DomainError::transport(false))?;
            let generated = tauri::async_runtime::spawn_blocking(move || crate::model::generate_local_text(&context.prompt))
                .await.map_err(|_| DomainError::transport(false))?
                .map_err(|_| DomainError::new("model-unavailable", "Local AI could not generate a draft. The existing text and approval were not changed.", false))?;
            return send(Method::POST, format!("/desktop/v1/requests/{request_id}/generated-draft"),
                        Some(serde_json::json!({"text":generated.1, "model":generated.0, "previous_response_sha256":context.previous_response_sha256})), &proof).await;
        }
        RecordsRequest::Export { request_id, kind } => {
            return export_artifact(request_id, kind, &proof).await;
        }
        RecordsRequest::FinishRecordsRequest {
            id,
            approved_response_sha256,
        } => return finish_request(id, &approved_response_sha256, &proof).await,
        RecordsRequest::SaveReleaseCopy {
            copy_id,
            file_name,
            sha256,
            size_bytes,
        } => return save_release_copy(copy_id, &file_name, &sha256, size_bytes, &proof).await,
        other => other,
    };
    let (method, path, body) = tauri::async_runtime::spawn_blocking(move || request.wire())
        .await
        .map_err(|_| DomainError::transport(false))??;
    send(method, path, body, &proof).await
}

/// How long the service may take to read a whole released file.
const RELEASE_COPY_TIMEOUT: u64 = 300;

/// Reads one released copy as a stream and writes a new file in the exports folder. The bytes must
/// be the copy that the screen showed. It never gives the original and never replaces a file.
async fn save_release_copy(
    copy_id: Uuid,
    file_name: &str,
    expected_hash: &str,
    expected_size: u64,
    proof: &str,
) -> Result<Value, DomainError> {
    let failed = |why: String| {
        DomainError::new(
            "file-not-saved",
            format!("The copy was not saved. {why}"),
            false,
        )
    };
    let changed = || failed("The file is not the copy on the screen. Reload the request.".into());
    let client = Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .connect_timeout(Duration::from_secs(3))
        .timeout(Duration::from_secs(RELEASE_COPY_TIMEOUT))
        .build()
        .map_err(|_| DomainError::transport(false))?;
    let mut response = client
        .get(format!(
            "{}/desktop/v1/request-pile/copies/{copy_id}/file",
            domain_origin()
        ))
        .header("X-Townlight-Session", proof)
        .send()
        .await
        .map_err(|_| DomainError::transport(false))?;
    if !response.status().is_success() {
        let mut error = status_error(response.status(), false);
        if matches!(response.status().as_u16(), 400 | 404 | 409 | 422) {
            let mut body = Vec::new();
            while let Ok(Some(chunk)) = response.chunk().await {
                body.extend_from_slice(&chunk);
                if body.len() > DEPARTMENT_STORE_ERROR_LIMIT {
                    break;
                }
            }
            apply_service_refusal(&mut error, &body);
        }
        return Err(error);
    }
    let header_hash = response
        .headers()
        .get("X-Content-SHA256")
        .and_then(|value| value.to_str().ok());
    if header_hash != Some(expected_hash) || response.content_length() != Some(expected_size) {
        return Err(changed());
    }
    let mut file = crate::domain_files::NewExport::start().map_err(failed)?;
    while let Some(chunk) = response
        .chunk()
        .await
        .map_err(|_| DomainError::transport(false))?
    {
        file.write(&chunk).map_err(failed)?;
        if file.size() > expected_size {
            return Err(changed());
        }
    }
    if file.size() != expected_size || file.sha256() != expected_hash {
        return Err(changed());
    }
    let path = file.finish(file_name).map_err(failed)?;
    Ok(serde_json::json!({
        "path": path.to_string_lossy(),
        "file_name": path.file_name().map(|name| name.to_string_lossy()),
        "size_bytes": expected_size,
        "sha256": expected_hash,
    }))
}

pub async fn download_records_attachment(
    request_id: Uuid,
    attachment_id: Uuid,
    proof: String,
    target: String,
) -> Result<Value, DomainError> {
    use sha2::{Digest, Sha256};
    let view = execute(RecordsRequest::View { request_id }, proof.clone()).await?;
    let attachment_text = attachment_id.to_string();
    let document = view
        .get("documents")
        .and_then(Value::as_array)
        .and_then(|docs| {
            docs.iter().find(|doc| {
                doc.get("attachment_id").and_then(Value::as_str) == Some(attachment_text.as_str())
            })
        })
        .ok_or_else(|| {
            DomainError::new(
                "attachment-unavailable",
                "This Records attachment is not available on the selected request.",
                false,
            )
        })?;
    let expected_size = document
        .get("size_bytes")
        .and_then(Value::as_u64)
        .ok_or_else(|| {
            DomainError::new(
                "attachment-unavailable",
                "The Records attachment has no valid size metadata.",
                false,
            )
        })?;
    let expected_hash = document
        .get("sha256")
        .and_then(Value::as_str)
        .filter(|s| s.len() == 64 && s.bytes().all(|b| b.is_ascii_hexdigit()))
        .ok_or_else(|| {
            DomainError::new(
                "attachment-unavailable",
                "The Records attachment has no valid hash metadata.",
                false,
            )
        })?
        .to_ascii_lowercase();
    let target = PathBuf::from(target);
    if target.exists() {
        return Err(DomainError::new(
            "save-target-exists",
            "Choose a new file name; Townlight will not replace an existing file.",
            false,
        ));
    }
    let name = target
        .file_name()
        .and_then(|n| n.to_str())
        .filter(|n| !n.is_empty())
        .ok_or_else(|| {
            DomainError::new(
                "save-target-invalid",
                "Choose a valid destination file name.",
                false,
            )
        })?;
    let temp = target.with_file_name(format!(".{name}.{}.part", Uuid::new_v4()));
    let result = async {
        let destination = if crate::shared_staff::configured() {
            crate::shared_staff::url(&format!("/staff/v1/api/desktop/v1/requests/{request_id}/documents/{attachment_id}/content"))
                .map_err(|_| DomainError::transport(false))?
        } else { return Err(DomainError::denied()); };
        let client = Client::builder().no_proxy().redirect(reqwest::redirect::Policy::none()).retry(reqwest::retry::never())
            .connect_timeout(Duration::from_secs(3)).timeout(Duration::from_secs(7200)).build().map_err(|_| DomainError::transport(false))?;
        let mut response = client.get(destination).header("X-Townlight-Session", &proof).send().await.map_err(|_| DomainError::transport(false))?;
        if !response.status().is_success() { return Err(DomainError::new("download-rejected", "The city host did not authorize this attachment download.", false)); }
        if response.headers().get(reqwest::header::CONTENT_TYPE).and_then(|h| h.to_str().ok()) != Some("application/octet-stream")
            || response.headers().get(reqwest::header::CONTENT_DISPOSITION).and_then(|h| h.to_str().ok()).is_none() {
            return Err(DomainError::new("download-header-mismatch", "The city host returned an invalid attachment response.", false));
        }
        if response.content_length() != Some(expected_size)
            || response.headers().get("X-Content-SHA256").and_then(|h| h.to_str().ok()).map(str::to_ascii_lowercase).as_deref() != Some(expected_hash.as_str()) {
            return Err(DomainError::new("download-metadata-mismatch", "The attachment response did not match the current Records metadata.", false));
        }
        let mut file = std::fs::OpenOptions::new().write(true).create_new(true).open(&temp).map_err(|_| DomainError::transport(false))?;
        let mut hasher = Sha256::new(); let mut count = 0u64;
        while let Some(chunk) = response.chunk().await.map_err(|_| DomainError::transport(false))? {
            count = count.checked_add(chunk.len() as u64).ok_or_else(|| DomainError::transport(false))?;
            if count > expected_size { return Err(DomainError::new("download-size-mismatch", "The attachment exceeded its verified size; the incomplete file was removed.", false)); }
            file.write_all(&chunk).map_err(|_| DomainError::transport(false))?; hasher.update(&chunk);
        }
        file.sync_all().map_err(|_| DomainError::transport(false))?;
        let actual = format!("{:x}", hasher.finalize());
        if count != expected_size || actual != expected_hash { return Err(DomainError::new("download-integrity-failed", "The downloaded attachment failed its size or SHA-256 check; the incomplete file was removed.", false)); }
        drop(file);
        // A same-directory hard link publishes the verified bytes atomically
        // and fails if another process created the chosen target meanwhile.
        std::fs::hard_link(&temp, &target).map_err(|_| DomainError::new("save-target-unavailable", "The destination could not be created without replacing an existing file.", false))?;
        let _ = std::fs::remove_file(&temp);
        Ok(serde_json::json!({"path":target.display().to_string(),"size_bytes":count,"sha256":actual}))
    }.await;
    if result.is_err() {
        let _ = std::fs::remove_file(&temp);
    }
    result
}

/// How long one Records HTTP call may take. Most calls stay at 60 seconds.
/// A pile import can add thousands of rows, and a mailbox read can take
/// several minutes, so those two get longer limits.
fn request_timeout_for(path: &str) -> u64 {
    if path == "/desktop/v1/portal/publications/recording"
        || path == "/desktop/v1/portal/publications/captions"
        || path == "/desktop/v1/portal/publications/described"
    {
        // The host verifies and seals the already-approved managed recording
        // before acknowledging that it is safe to retry after a restart. For
        // captions it verifies the same recording again.
        300
    } else if path.starts_with("/desktop/v1/request-pile/imports/mailbox") {
        900
    } else if path.starts_with("/desktop/v1/request-pile/imports")
        // The service reads the whole released file before it attaches it.
        || (path.starts_with("/desktop/v1/request-pile/requests/")
            && path.contains("/released-before/"))
        // The service reads each ticked file before it puts it on the private page.
        || (path.starts_with("/desktop/v1/requests/") && path.ends_with("/website/release"))
    {
        300
    } else {
        60
    }
}

pub(crate) async fn send(
    method: Method,
    path: String,
    body: Option<Value>,
    proof: &str,
) -> Result<Value, DomainError> {
    send_with_header(method, path, body, proof, "X-Townlight-Session").await
}

async fn send_with_header(
    method: Method,
    path: String,
    body: Option<Value>,
    proof: &str,
    proof_header: &'static str,
) -> Result<Value, DomainError> {
    let writing = method == Method::POST || method == Method::PUT || method == Method::DELETE;
    // Import fetch includes the bounded 16 MiB source encoded as base64.
    let response_limit = if path == "/desktop/v1/meetings/imports/fetch" {
        32 * 1024 * 1024
    } else {
        MAX_RESPONSE_BYTES
    };
    let request_timeout = request_timeout_for(&path);
    // Do not forward the proof through a system proxy or a server redirect.
    let client = Client::builder()
        .no_proxy()
        .redirect(reqwest::redirect::Policy::none())
        .retry(reqwest::retry::never())
        .connect_timeout(Duration::from_secs(3))
        .timeout(Duration::from_secs(request_timeout))
        .build()
        .map_err(|_| DomainError::transport(false))?;
    let shared = crate::shared_staff::configured();
    let operation = if shared && writing && allocation_route(&path) {
        Some(shared_operation(&path, body.as_ref())?)
    } else {
        None
    };
    let destination = if shared {
        if proof_header != "X-Townlight-Session" {
            return Err(DomainError::denied());
        }
        crate::shared_staff::url(&format!("/staff/v1/api{path}"))
            .map_err(|_| DomainError::transport(false))?
    } else {
        reqwest::Url::parse(&format!("{}{path}", domain_origin()))
            .map_err(|_| DomainError::transport(false))?
    };
    let mut outgoing = client
        .request(method, destination)
        .header(proof_header, proof);
    if let Some((_, id)) = &operation {
        outgoing = outgoing.header("X-Townlight-Operation", id.to_string());
    }
    if let Some(body) = body {
        outgoing = outgoing.json(&body);
    }
    let mut response = outgoing
        .send()
        .await
        .map_err(|_| DomainError::transport(writing))?;
    if !response.status().is_success() {
        let status = response.status();
        let mut error = status_error(status, writing);
        let mut body: Vec<u8> = Vec::new();
        if status.is_client_error() || status == StatusCode::SERVICE_UNAVAILABLE {
            loop {
                match response.chunk().await {
                    Ok(Some(chunk)) => {
                        if body.len().saturating_add(chunk.len()) > DEPARTMENT_STORE_ERROR_LIMIT {
                            body.clear();
                            break;
                        }
                        body.extend_from_slice(&chunk);
                    }
                    Ok(None) | Err(_) => break,
                }
            }
        }
        if status == StatusCode::CONFLICT && shared && !body.is_empty() {
            if let Ok(value) = serde_json::from_slice::<Value>(&body) {
                if value.get("code").and_then(Value::as_str) == Some("operation-outcome-unknown") {
                    return Err(DomainError::new("operation-outcome-unknown", "The city host did not confirm the previous write. Check the authoritative records before submitting again.", true));
                }
                error.current_revision = value.get("current_revision").and_then(Value::as_u64);
                error.current_response_sha256 = value
                    .get("current_response_sha256")
                    .and_then(Value::as_str)
                    .map(str::to_string);
            }
        }
        if status == StatusCode::SERVICE_UNAVAILABLE {
            if let Some(department_error) = department_store_error(&body) {
                // The server refused before any work ran, so the pending
                // shared operation is safe to clear and retry fresh.
                clear_shared_operation(operation.as_ref());
                return Err(department_error);
            }
        }
        if matches!(status.as_u16(), 400 | 404 | 409 | 413 | 422) {
            apply_service_refusal(&mut error, &body);
        }
        if status.is_client_error()
            && status != StatusCode::UNAUTHORIZED
            && status != StatusCode::TOO_MANY_REQUESTS
        {
            clear_shared_operation(operation.as_ref());
        }
        return Err(error);
    }
    // Error bodies are deliberately not echoed: framework errors can contain
    // internal details. Successful responses must be bounded JSON.
    let mut bytes = Vec::new();
    while let Some(chunk) = response
        .chunk()
        .await
        .map_err(|_| DomainError::transport(writing))?
    {
        if bytes.len().saturating_add(chunk.len()) > response_limit {
            return Err(DomainError::new("response-too-large", "Records returned more data than this client can safely load. No partial state was applied.", writing));
        }
        bytes.extend_from_slice(&chunk);
    }
    let result = serde_json::from_slice(&bytes).map_err(|_| {
        DomainError::new(
            "invalid-response",
            "Records returned an unreadable result. Refresh before repeating a change.",
            writing,
        )
    })?;
    clear_shared_operation(operation.as_ref());
    Ok(result)
}

#[cfg(test)]
mod tests {
    use super::*;

    thread_local! {
        pub(super) static FAKE_ORIGIN: std::cell::RefCell<Option<String>> =
            const { std::cell::RefCell::new(None) };
    }

    #[test]
    #[ignore = "requires the paired disposable Python runtime on fixed loopback port 15480"]
    fn native_records_roundtrip_with_real_runtime() {
        let proof = std::env::var("TOWNLIGHT_TEST_SESSION_PROOF")
            .expect("synthetic proof supplied by paired test");
        let source = std::env::var("TOWNLIGHT_TEST_SOURCE_FILE")
            .expect("synthetic source supplied by paired test");
        tauri::async_runtime::block_on(async {
            let denied = execute(RecordsRequest::State {}, "0".repeat(64)).await;
            assert!(denied.is_err(), "invalid proof must fail");
            let create: RecordsRequest = serde_json::from_value(serde_json::json!({
                "operation":"create", "payload":{"requester":"Native transport fixture", "summary":"Synthetic transport acceptance", "deadline":"2026-10-15"}
            })).unwrap();
            let created = execute(create, proof.clone())
                .await
                .expect("real native create");
            let id = created["id"].as_str().expect("canonical id");
            let attach: RecordsRequest = serde_json::from_value(serde_json::json!({
                "operation":"attach-document", "request_id":id, "title":"Synthetic document", "source_path":source, "citation":"Synthetic transport citation"
            })).unwrap();
            let attached = execute(attach, proof.clone())
                .await
                .expect("native copy and SQL attachment");
            let stored = attached["request"]["documents"][0]["stored_path"]
                .as_str()
                .unwrap();
            assert_eq!(
                std::fs::read_to_string(stored).unwrap(),
                "Synthetic source bytes"
            );
            for (action, payload) in [
                (
                    "draft-records-response",
                    serde_json::json!({"responseDraft":"Synthetic native response", "citation":"Synthetic transport citation"}),
                ),
                (
                    "approve-records-response",
                    serde_json::json!({"approvalNote":"Synthetic human review"}),
                ),
            ] {
                let command = serde_json::from_value(serde_json::json!({"operation":"apply", "request_id":id, "action":action, "payload":payload})).unwrap();
                execute(command, proof.clone())
                    .await
                    .expect("native lifecycle action");
            }
            let export = serde_json::from_value(
                serde_json::json!({"operation":"export", "request_id":id, "kind":"response"}),
            )
            .unwrap();
            let exported = execute(export, proof.clone())
                .await
                .expect("prepare/native write/finalize");
            let path = exported["request"]["exports"][0].as_str().unwrap();
            assert!(std::fs::read_to_string(path)
                .unwrap()
                .contains("Synthetic native response"));
            assert!(std::path::Path::new(&format!("{path}.manifest.json")).is_file());
            let view = execute(
                RecordsRequest::View {
                    request_id: Uuid::parse_str(id).unwrap(),
                },
                proof,
            )
            .await
            .expect("canonical native readback");
            assert_eq!(view["exports"][0], path);
            assert_eq!(view["documents"][0]["stored_path"], stored);
        });
    }

    #[test]
    fn routes_are_fixed_and_ids_are_not_paths() {
        let request: RecordsRequest = serde_json::from_value(serde_json::json!({
            "operation": "view", "request_id": "a7abf8da-7c0b-47a5-b4ab-4fc1b33aab78"
        }))
        .unwrap();
        let (method, path, body) = request.wire().unwrap();
        assert_eq!(method, Method::GET);
        assert_eq!(
            path,
            "/desktop/v1/requests/a7abf8da-7c0b-47a5-b4ab-4fc1b33aab78/view"
        );
        assert!(body.is_none());
        for bad in [
            serde_json::json!({"operation":"view", "request_id":"../admin"}),
            serde_json::json!({"operation":"state", "url":"https://example.invalid"}),
            serde_json::json!({"operation":"create", "payload":{"requester":"x", "summary":"x", "deadline":"2026-10-15", "actor":"admin"}}),
            serde_json::json!({"operation":"apply", "request_id":"a7abf8da-7c0b-47a5-b4ab-4fc1b33aab78", "action":"create-meeting", "payload":{}}),
        ] {
            assert!(serde_json::from_value::<RecordsRequest>(bad).is_err());
        }
    }

    #[test]
    fn paged_records_routes_are_fixed_and_queries_are_bounded() {
        for (wire, expected) in [
            (
                serde_json::json!({"operation": "requests-page"}),
                "/desktop/v1/records-requests?limit=50",
            ),
            (
                serde_json::json!({"operation": "notifications-page", "limit": 25, "cursor": "abc_DEF-123"}),
                "/desktop/v1/records-notifications?limit=25&cursor=abc_DEF-123",
            ),
            (
                serde_json::json!({"operation": "publications-page", "q": "  trail & park  "}),
                "/desktop/v1/records-publications?limit=50&q=trail+%26+park",
            ),
            (
                serde_json::json!({"operation": "audit-page", "limit": 100}),
                "/desktop/v1/records-audit?limit=100",
            ),
            (
                serde_json::json!({"operation": "search-records", "q": "trail & park"}),
                "/desktop/v1/records-search?limit=50&q=trail+%26+park",
            ),
            (
                serde_json::json!({"operation": "request-view", "request_id": "a7abf8da-7c0b-47a5-b4ab-4fc1b33aab78"}),
                "/desktop/v1/records-requests/a7abf8da-7c0b-47a5-b4ab-4fc1b33aab78/view",
            ),
        ] {
            let request: RecordsRequest = serde_json::from_value(wire).unwrap();
            let (method, path, body) = request.wire().unwrap();
            assert_eq!(method, Method::GET);
            assert_eq!(path, expected);
            assert!(body.is_none());
        }
        let long_q = "a".repeat(201);
        let long_cursor = "a".repeat(1001);
        for bad in [
            serde_json::json!({"operation": "requests-page", "limit": 0}),
            serde_json::json!({"operation": "requests-page", "limit": 101}),
            serde_json::json!({"operation": "requests-page", "cursor": "../admin"}),
            serde_json::json!({"operation": "requests-page", "cursor": long_cursor}),
            serde_json::json!({"operation": "requests-page", "q": long_q}),
            serde_json::json!({"operation": "requests-page", "extra": true}),
            serde_json::json!({"operation": "search-records", "q": "   "}),
            serde_json::json!({"operation": "search-records", "q": long_q}),
            serde_json::json!({"operation": "request-view", "request_id": "../admin"}),
        ] {
            let refused = match serde_json::from_value::<RecordsRequest>(bad.clone()) {
                Ok(request) => request.wire().is_err(),
                Err(_) => true,
            };
            assert!(refused, "expected refusal for {bad}");
        }
        let blank_list: RecordsRequest = serde_json::from_value(
            serde_json::json!({"operation": "requests-page", "cursor": " ", "q": ""}),
        )
        .unwrap();
        assert_eq!(
            blank_list.wire().unwrap().1,
            "/desktop/v1/records-requests?limit=50"
        );
    }

    #[test]
    fn failures_do_not_encourage_duplicate_mutations() {
        assert!(DomainError::transport(true).outcome_unknown);
        assert!(!DomainError::transport(false).outcome_unknown);
        assert!(status_error(StatusCode::INTERNAL_SERVER_ERROR, true).outcome_unknown);
        assert!(!status_error(StatusCode::UNAUTHORIZED, true).outcome_unknown);
        assert!(!status_error(StatusCode::UNPROCESSABLE_ENTITY, true).outcome_unknown);
    }

    fn department_body(code: &str, department: &str) -> Vec<u8> {
        serde_json::json!({
            "detail": "internal server detail",
            "code": code,
            "department": department,
        })
        .to_string()
        .into_bytes()
    }

    #[test]
    fn department_store_503_maps_each_department() {
        for (department, label) in [
            ("utilities", "Utilities"),
            ("library", "Library"),
            ("elections", "Elections"),
            ("safety", "Safety"),
        ] {
            let error = department_store_error(&department_body(
                "department-store-unavailable",
                department,
            ))
            .expect("department 503 must map");
            assert_eq!(error.code, "department-store-unavailable");
            assert!(!error.outcome_unknown);
            assert_eq!(
                error.message,
                format!(
                    "{label} is stopped because its database cannot be opened. Your records were not changed. Ask your administrator to read the City workflow services log on the city computer, fix the problem, and restart the services."
                )
                .as_str()
            );
        }
    }

    #[test]
    fn department_store_503_ignores_unknown_department_or_code() {
        assert!(
            department_store_error(&department_body("department-store-unavailable", "parks"))
                .is_none()
        );
        assert!(department_store_error(&department_body("not-ready", "utilities")).is_none());
    }

    #[test]
    fn department_store_503_ignores_invalid_or_missing_fields() {
        assert!(department_store_error(b"not json").is_none());
        assert!(department_store_error(b"").is_none());
        assert!(department_store_error(b"{\"code\":\"department-store-unavailable\"}").is_none());
        assert!(department_store_error(b"{\"department\":\"utilities\"}").is_none());
        assert!(department_store_error(b"{}").is_none());
        assert!(department_store_error(b"{\"code\":5,\"department\":\"utilities\"}").is_none());
    }

    #[test]
    fn department_store_503_ignores_oversize_body() {
        let mut body =
            String::from_utf8(department_body("department-store-unavailable", "utilities"))
                .expect("json is utf-8");
        while body.len() <= DEPARTMENT_STORE_ERROR_LIMIT {
            body.push(' ');
        }
        assert!(body.len() > DEPARTMENT_STORE_ERROR_LIMIT);
        assert!(department_store_error(body.as_bytes()).is_none());
    }

    #[test]
    fn request_pile_operations_use_contract_methods_and_paths() {
        let id = "11111111-1111-4111-8111-111111111111";
        let row = "22222222-2222-4222-8222-222222222222";
        let cases: Vec<(Value, Method, String, Option<Value>)> = vec![
            (
                serde_json::json!({"operation": "get-pile-settings"}),
                Method::GET,
                "/desktop/v1/request-pile/settings".into(),
                None,
            ),
            (
                serde_json::json!({
                    "operation": "save-pile-settings",
                    "rule_id": "co_cora",
                    "after_hours_cutoff": "17:00",
                    "count_only_open_weekdays": true,
                    "open_weekdays": [1, 2, 3, 4, 5],
                    "closed_dates": ["2027-12-24"],
                    "not_kept": [{"label": "Police reports", "phrases": ["police report"], "kept_by": "Police Records"}],
                    "version": 3
                }),
                Method::PUT,
                "/desktop/v1/request-pile/settings".into(),
                Some(serde_json::json!({
                    "rule_id": "co_cora",
                    "after_hours_cutoff": "17:00",
                    "count_only_open_weekdays": true,
                    "open_weekdays": [1, 2, 3, 4, 5],
                    "closed_dates": ["2027-12-24"],
                    "not_kept": [{"label": "Police reports", "phrases": ["police report"], "kept_by": "Police Records"}],
                    "version": 3
                })),
            ),
            (
                serde_json::json!({
                    "operation": "save-pile-mailbox",
                    "host": "mail.example.invalid",
                    "port": 993,
                    "username": "clerk@example.invalid",
                    "folder": "INBOX",
                    "password": null
                }),
                Method::PUT,
                "/desktop/v1/request-pile/mailbox".into(),
                Some(serde_json::json!({
                    "host": "mail.example.invalid",
                    "port": 993,
                    "username": "clerk@example.invalid",
                    "folder": "INBOX",
                    "password": null
                })),
            ),
            (
                serde_json::json!({"operation": "forget-pile-mailbox"}),
                Method::DELETE,
                "/desktop/v1/request-pile/mailbox".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "get-pile-local-ai"}),
                Method::GET,
                "/desktop/v1/request-pile/local-ai".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "set-pile-local-ai", "enabled": true}),
                Method::PUT,
                "/desktop/v1/request-pile/local-ai".into(),
                Some(serde_json::json!({"enabled": true})),
            ),
            (
                serde_json::json!({
                    "operation": "create-pile-import",
                    "files": [{"file_name": "request.eml", "sha256": "a".repeat(64), "content_base64": "U3ludGhldGlj"}],
                    "mapping": null
                }),
                Method::POST,
                "/desktop/v1/request-pile/imports".into(),
                Some(serde_json::json!({
                    "files": [{"file_name": "request.eml", "sha256": "a".repeat(64), "content_base64": "U3ludGhldGlj"}],
                    "mapping": null
                })),
            ),
            (
                serde_json::json!({"operation": "create-pile-mailbox-import"}),
                Method::POST,
                "/desktop/v1/request-pile/imports/mailbox".into(),
                Some(serde_json::json!({})),
            ),
            (
                serde_json::json!({
                    "operation": "start-pile-mailbox-sign-in",
                    "kind": "microsoft",
                    "client_id": "11111111-2222-3333-4444-555555555555",
                    "tenant_id": "town.example.invalid",
                    "client_secret": null,
                    "address": "records@town.example.invalid",
                    "shared": false,
                    "folder": "Inbox",
                    "read_from": "2026-11-25"
                }),
                Method::POST,
                "/desktop/v1/request-pile/mailbox/sign-in".into(),
                Some(serde_json::json!({
                    "kind": "microsoft",
                    "client_id": "11111111-2222-3333-4444-555555555555",
                    "tenant_id": "town.example.invalid",
                    "client_secret": null,
                    "address": "records@town.example.invalid",
                    "shared": false,
                    "folder": "Inbox",
                    "read_from": "2026-11-25"
                })),
            ),
            (
                serde_json::json!({"operation": "get-pile-mailbox-sign-in", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}"),
                None,
            ),
            (
                serde_json::json!({"operation": "use-pile-mailbox-sign-in", "id": id, "version": 4}),
                Method::POST,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}/use"),
                Some(serde_json::json!({"version": 4})),
            ),
            (
                serde_json::json!({"operation": "cancel-pile-mailbox-sign-in", "id": id}),
                Method::DELETE,
                format!("/desktop/v1/request-pile/mailbox/sign-in/{id}"),
                None,
            ),
            (
                serde_json::json!({"operation": "get-pile-import", "id": id, "offset": 50, "limit": 50}),
                Method::GET,
                format!("/desktop/v1/request-pile/imports/{id}?offset=50&limit=50"),
                None,
            ),
            (
                serde_json::json!({"operation": "add-pile-import", "id": id, "leave_out": [row]}),
                Method::POST,
                format!("/desktop/v1/request-pile/imports/{id}/add"),
                Some(serde_json::json!({"leave_out": [row]})),
            ),
            (
                serde_json::json!({"operation": "discard-pile-import", "id": id}),
                Method::POST,
                format!("/desktop/v1/request-pile/imports/{id}/discard"),
                None,
            ),
            (
                serde_json::json!({
                    "operation": "list-pile-requests",
                    "view": "overdue",
                    "search": "trail & park",
                    "offset": 50,
                    "limit": 50
                }),
                Method::GET,
                "/desktop/v1/request-pile/requests?view=overdue&search=trail+%26+park&offset=50&limit=50".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "list-pile-requests", "view": "due_this_week"}),
                Method::GET,
                "/desktop/v1/request-pile/requests?view=due_this_week&offset=0&limit=50".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "list-pile-requests"}),
                Method::GET,
                "/desktop/v1/request-pile/requests?view=due&offset=0&limit=50".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "get-pile-request", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}"),
                None,
            ),
            (
                serde_json::json!({"operation": "get-pile-request-original", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/original"),
                None,
            ),
            (
                serde_json::json!({"operation": "set-pile-received-date", "id": id, "received_on": null, "version": 4}),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/received-date"),
                Some(serde_json::json!({"received_on": null, "version": 4})),
            ),
            (
                serde_json::json!({"operation": "set-pile-received-date", "id": id, "received_on": "2027-08-30", "version": 4}),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/received-date"),
                Some(serde_json::json!({"received_on": "2027-08-30", "version": 4})),
            ),
            (
                serde_json::json!({"operation": "set-pile-due-date", "id": id, "due_on": null, "version": 4}),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/due-date"),
                Some(serde_json::json!({"due_on": null, "version": 4})),
            ),
            (
                serde_json::json!({"operation": "set-pile-due-date", "id": id, "due_on": "2027-09-03", "version": 4}),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/due-date"),
                Some(serde_json::json!({"due_on": "2027-09-03", "version": 4})),
            ),
            (
                serde_json::json!({"operation": "get-pile", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/piles/{id}"),
                None,
            ),
            (
                serde_json::json!({
                    "operation": "decide-pile",
                    "id": id,
                    "decision": "confirm",
                    "remove": [row],
                    "version": 2
                }),
                Method::POST,
                format!("/desktop/v1/request-pile/piles/{id}/decide"),
                Some(serde_json::json!({"decision": "confirm", "remove": [row], "version": 2})),
            ),
            (
                serde_json::json!({
                    "operation": "decide-pile",
                    "id": id,
                    "decision": "dismiss",
                    "remove": [],
                    "version": 2
                }),
                Method::POST,
                format!("/desktop/v1/request-pile/piles/{id}/decide"),
                Some(serde_json::json!({"decision": "dismiss", "remove": [], "version": 2})),
            ),
            (
                serde_json::json!({"operation": "decide-pile-mark", "id": id, "decision": "confirm"}),
                Method::POST,
                format!("/desktop/v1/request-pile/marks/{id}/decide"),
                Some(serde_json::json!({"decision": "confirm"})),
            ),
            (
                serde_json::json!({"operation": "get-answer-texts"}),
                Method::GET,
                "/desktop/v1/request-pile/answer-texts".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "save-answer-text", "kind": "not_kept", "body": "We do not keep {records}.", "version": 0}),
                Method::PUT,
                "/desktop/v1/request-pile/answer-texts/not_kept".into(),
                Some(serde_json::json!({"body": "We do not keep {records}.", "version": 0})),
            ),
            (
                serde_json::json!({"operation": "save-answer-text", "kind": "acknowledgement", "body": null, "version": 2}),
                Method::PUT,
                "/desktop/v1/request-pile/answer-texts/acknowledgement".into(),
                Some(serde_json::json!({"body": null, "version": 2})),
            ),
            (
                serde_json::json!({"operation": "get-request-answer", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/answer"),
                None,
            ),
            (
                serde_json::json!({"operation": "get-request-answer", "id": id, "kind": "copies", "pile_id": row, "standard": true}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/answer?kind=copies&pile_id={row}&standard=true"),
                None,
            ),
            (
                serde_json::json!({
                    "operation": "save-request-answer",
                    "id": id,
                    "kind": "question",
                    "text": "Please tell us the year.\n",
                    "pile_id": null,
                    "expected_response_sha256": "a".repeat(64),
                    "basis_sha256": "b".repeat(64),
                    "words_sha256": "c".repeat(64)
                }),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/answer"),
                Some(serde_json::json!({
                    "kind": "question",
                    "text": "Please tell us the year.\n",
                    "pile_id": null,
                    "expected_response_sha256": "a".repeat(64),
                    "basis_sha256": "b".repeat(64),
                    "words_sha256": "c".repeat(64),
                    "asks_nothing_else": false
                })),
            ),
            (
                serde_json::json!({
                    "operation": "save-request-answer",
                    "id": id,
                    "kind": "not_kept",
                    "text": "We do not keep it.",
                    "expected_response_sha256": "a".repeat(64),
                    "basis_sha256": "b",
                    "words_sha256": "c".repeat(64),
                    "asks_nothing_else": true
                }),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/answer"),
                Some(serde_json::json!({
                    "kind": "not_kept",
                    "text": "We do not keep it.",
                    "pile_id": null,
                    "expected_response_sha256": "a".repeat(64),
                    "basis_sha256": "b",
                    "words_sha256": "c".repeat(64),
                    "asks_nothing_else": true
                })),
            ),
            (
                serde_json::json!({"operation": "save-pile-answer", "id": id, "kind": "not_kept", "body": "Dear {name},", "version": 0, "pile_version": 4}),
                Method::PUT,
                format!("/desktop/v1/request-pile/piles/{id}/answer"),
                Some(serde_json::json!({"kind": "not_kept", "body": "Dear {name},", "version": 0, "pile_version": 4})),
            ),
            (
                serde_json::json!({"operation": "list-pile-answers", "id": id, "offset": 50, "limit": 500}),
                Method::GET,
                format!("/desktop/v1/request-pile/piles/{id}/answers?offset=50&limit=50"),
                None,
            ),
            (
                serde_json::json!({"operation": "list-pile-requests", "view": "answered"}),
                Method::GET,
                "/desktop/v1/request-pile/requests?view=answered&offset=0&limit=50".into(),
                None,
            ),
            (
                serde_json::json!({"operation": "get-request-copies", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/copies"),
                None,
            ),
            (
                serde_json::json!({"operation": "save-copy-audience", "id": id, "copy_id": row, "audience": "requester_only", "reason": "", "checked": false, "version": 0}),
                Method::PUT,
                format!("/desktop/v1/request-pile/requests/{id}/copies/{row}/reuse"),
                Some(serde_json::json!({"audience": "requester_only", "reason": "", "checked": false, "version": 0})),
            ),
            (
                serde_json::json!({"operation": "get-released-before", "id": id}),
                Method::GET,
                format!("/desktop/v1/request-pile/requests/{id}/released-before"),
                None,
            ),
            (
                serde_json::json!({"operation": "attach-released-copy", "id": id, "copy_id": row, "sha256": "a".repeat(64), "version": 2, "reason": "My own reason", "title": "Road plan"}),
                Method::POST,
                format!("/desktop/v1/request-pile/requests/{id}/released-before/{row}"),
                Some(serde_json::json!({"sha256": "a".repeat(64), "version": 2, "reason": "My own reason", "title": "Road plan"})),
            ),
        ];
        for (value, method, path, body) in cases {
            let request: RecordsRequest = serde_json::from_value(value.clone())
                .unwrap_or_else(|error| panic!("{value}: {error}"));
            let (actual_method, actual_path, actual_body) = request.wire().unwrap();
            assert_eq!(actual_method, method, "{value}");
            assert_eq!(actual_path, path, "{value}");
            assert_eq!(actual_body, body, "{value}");
        }
    }

    #[test]
    fn service_error_detail_shows_only_safe_plain_sentences() {
        let plain =
            serde_json::json!({"detail": "Enter the due date as YYYY-MM-DD, or leave it empty."});
        assert_eq!(
            safe_service_detail(plain.to_string().as_bytes()).as_deref(),
            Some("Enter the due date as YYYY-MM-DD, or leave it empty.")
        );
        // Every sentence that the draft answers of the service can send with an error.
        for sentence in [
            "This request was not found.",
            "This pile was not found.",
            "Someone else changed the answer of this request. Reload and read it again.",
            "The facts behind this letter changed. Reload and read the letter again.",
            "Someone else changed this text. Reload and try again.",
            "This pile was changed by someone else. Reload and try again.",
            "This request is already answered or closed.",
            "Townlight is adding requests at this moment. Try again in a minute.",
            "Only part of this request is about records you do not keep. Answer the other part too.",
            "Not every document has a release copy yet. Attach the missing copies first.",
            "This pile is not confirmed as the same request.",
            "The text has a field that Townlight does not know. Use only the fields in the list.",
            "The text needs the field for the records.",
            "The text needs the field for the copies.",
            "The text needs the field for what is missing.",
            "The text is empty. Write a text first.",
            "The letter is empty. Write the letter first.",
            "The text is longer than 20,000 characters. Make it shorter.",
            "The text has a character that Townlight cannot save.",
            "Townlight did not find a record from your list in this request.",
            "Your list no longer has this record. Add it in Settings, then open the request again.",
            "No document is attached to this request.",
            "Nobody confirmed that this request is too vague.",
            "Townlight no longer finds what is missing in this request.",
            "Work on this request already started, so it needs no acknowledgement.",
            "An acknowledgement was saved before.",
            "The copies changed after the letter was approved. Read and approve the letter again.",
            "The copies changed after this file was prepared. Prepare it again.",
            "The words of the request changed after this file was prepared. Prepare it again.",
            "The words of the request changed. Reload the request and read it again.",
            "The received date changed after the letter was approved. Read and approve the letter again.",
            "The request was changed by someone else. Reload and try again.",
            "Enter the received date as YYYY-MM-DD, or leave it empty to confirm the date.",
            "The received date cannot be in the future.",
            "This mark was already decided.",
            "Read the whole request. Then tick: It asks for nothing else.",
            "The request may ask for more than the records on your list. Read the whole request, then choose the letter.",
            "The letter still has the old received date, August 31, 2027. The received date is now August 30, 2027. Correct the letter.",
            "The received date is a guess, and nobody has checked it. Confirm or correct the received date first.",
            "The due date was counted from a guessed received date. Check the received date, or set the due date yourself.",
            "A file of this request has no text that Townlight can read. Open the file, read it, and press: I read the file.",
            // And every sentence about released copies.
            "This copy was not found.",
            "Someone else changed this choice. Reload and try again.",
            "Write why this copy must not be offered any more.",
            "Check first that this copy is not about a private person.",
            "The reason is longer than 2,000 characters. Make it shorter.",
            "The reason has a character that Townlight cannot save.",
            "This copy is no longer offered to others. Reload the page.",
            "This released file is missing or was changed. Townlight did not attach it.",
            "This copy is already attached to this request.",
            "This request changed. Reload and read it again.",
            "Write your own reason for the blacked-out parts.",
            "This released file is missing or was changed. Townlight did not save it.",
            "A copy in this answer is no longer offered to others. Attach another copy or start a new request.",
            "This request may be about the person who asked. Townlight offers no copies of earlier answers for it.",
            "This request has the mark: too vague. Townlight offers no copies of earlier answers for it.",
            "This request has no text that Townlight can read.",
            "Answer this request first. After that you can say who may have this copy.",
            "This copy was released before, for an earlier request. Who may have it is answered there.",
            "This answer came from an older Townlight file. Its copies cannot be offered to others.",
            "The document of this copy belongs to one department. Townlight does not offer it to others.",
            "This is a note about a file, not the file itself. Townlight does not offer it to others.",
            "A newer copy took the place of this copy.",
            "Townlight finds no valid approval for this answer. Its copies cannot be offered to others.",
            "This copy is not in the release package of this answer. Townlight does not offer it to others.",
            "The source of this document changed or is not public any more. Townlight does not offer it to others.",
            "For another answer with the same file, a person said no. This copy is offered only after that choice is changed to anyone too.",
            "A copy in this answer is the same file as a copy that was withdrawn in another answer. Attach another copy, or change that choice first.",
            "Townlight cannot tell which decision belongs to this copy. Open the earlier request to read them.",
            "The title of this copy may name the earlier request or the person who asked. Write a new title for it.",
            "This title may also name the earlier request or the person who asked. Write another title.",
            "The title is longer than 300 characters. Make it shorter.",
            "The title has a character that Townlight cannot save.",
            "Someone else changed this request. Look at it again.",
            "Townlight is adding requests at this moment. Try again in a minute.",
            "Write first who helps people: the name of the office, a phone number or an email.",
            "Answer this request first. After that you can put the answer on the private page.",
            "The answer, a copy or the words of the request changed after the approval. Townlight puts nothing on the private page. Answer the requester another way.",
            "Tick the answer or at least one file.",
            "This is already on the private page. Take it back first.",
            "A private page can hold 50 files. Give the other files to the requester another way.",
            "This file is over 100 MB. Give it to the requester another way.",
            "The file of a copy is missing or was changed. Townlight did not put it on the page.",
            "A person said that this file must not be given out any more.",
            "Write why you take this back.",
            "This request did not come from the town website. It has no private page.",
            "One of these copies was not found in this request.",
            "This was not found on the private page of this request.",
        ] {
            let body = serde_json::json!({ "detail": sentence }).to_string();
            assert_eq!(
                safe_service_detail(body.as_bytes()).as_deref(),
                Some(sentence)
            );
        }
        for bad in [
            serde_json::json!({"detail": "<script>alert(1)</script>"}),
            serde_json::json!({"detail": "Traceback (most recent call last): File \"x.py\""}),
            serde_json::json!({"detail": "See https://example.invalid/secret"}),
            serde_json::json!({"detail": "first line\nsecond line"}),
            serde_json::json!({"detail": ""}),
            serde_json::json!({"detail": 42}),
            serde_json::json!({"other": "plain sentence"}),
            serde_json::json!({"detail": "x".repeat(1001)}),
            serde_json::json!("plain string"),
        ] {
            assert!(
                safe_service_detail(bad.to_string().as_bytes()).is_none(),
                "{bad}"
            );
        }
        assert!(safe_service_detail(b"not json").is_none());
        assert!(safe_service_detail(b"").is_none());
    }

    #[test]
    fn service_error_detail_shows_a_long_sentence() {
        let long = format!("{}Document: Road plan 2020", "Made-up words. ".repeat(40));
        assert!(long.len() > 600);
        let body = serde_json::json!({ "detail": long }).to_string();
        assert_eq!(safe_service_detail(body.as_bytes()), Some(long));
    }

    #[test]
    fn service_refusal_keeps_the_document_name_plain() {
        // Made-up refusal: the sentence is safe, the document name is not cleaned.
        let name = "<Plan> \\ 2020\nhttps://example.invalid/plan";
        let body = serde_json::json!({
            "detail": "A decision to black out parts can be about one document, and a copy in this answer is the whole file. Save a new decision with exactly the name of this document as the source.",
            "document": name,
        })
        .to_string();
        let mut error = status_error(StatusCode::UNPROCESSABLE_ENTITY, false);
        apply_service_refusal(&mut error, body.as_bytes());
        assert_eq!(error.document.as_deref(), Some(name));
        assert!(error
            .message
            .starts_with("A decision to black out parts can be about one document"));
        let sent = serde_json::to_value(&error).unwrap();
        assert_eq!(sent.get("document").and_then(Value::as_str), Some(name));
        // A sentence without the field leaves document out.
        let plain = serde_json::json!({ "detail": "This request was not found." }).to_string();
        let mut error = status_error(StatusCode::NOT_FOUND, false);
        apply_service_refusal(&mut error, plain.as_bytes());
        assert_eq!(error.document, None);
        assert_eq!(error.message, "This request was not found.");
        assert!(serde_json::to_value(&error)
            .unwrap()
            .get("document")
            .is_none());
        // A rejected sentence keeps the general sentence and shows no name.
        let bad = serde_json::json!({
            "detail": "Traceback (most recent call last): <x>",
            "document": "Plan",
        })
        .to_string();
        let mut error = status_error(StatusCode::UNPROCESSABLE_ENTITY, false);
        apply_service_refusal(&mut error, bad.as_bytes());
        assert_eq!(error.document, None);
        assert_eq!(
            error.message,
            "Records rejected the input. Review the required fields; no change was accepted."
        );
        // A name on its own, an empty name, a number or a very long name is not shown.
        assert_eq!(service_document(b"{\"document\":\"Plan\"}"), None);
        assert_eq!(
            service_document(b"{\"detail\":\"ok\",\"document\":\"\"}"),
            None
        );
        assert_eq!(
            service_document(b"{\"detail\":\"ok\",\"document\":42}"),
            None
        );
        let too_long = serde_json::json!({"document": "x".repeat(1001)}).to_string();
        assert_eq!(service_document(too_long.as_bytes()), None);
    }

    #[test]
    fn request_pile_rejects_bad_ids_filters_and_fields() {
        for bad in [
            serde_json::json!({"operation": "get-pile-request", "id": "../settings"}),
            serde_json::json!({"operation": "get-pile-import", "id": "../admin"}),
            serde_json::json!({"operation": "get-pile", "id": "not-a-uuid"}),
            serde_json::json!({"operation": "list-pile-requests", "view": "everything"}),
            serde_json::json!({"operation": "get-pile-settings", "url": "https://example.invalid"}),
            serde_json::json!({"operation": "save-pile-mailbox", "host": "x", "port": 1, "username": "x", "folder": "INBOX", "saved_password": "leak"}),
            serde_json::json!({"operation": "create-pile-import", "files": [{"file_name": "x", "sha256": "a", "content_base64": "eA==", "path": "C:/secret"}]}),
            serde_json::json!({"operation": "decide-pile-mark", "id": "11111111-1111-4111-8111-111111111111", "decision": "maybe"}),
            serde_json::json!({"operation": "set-pile-due-date", "id": "11111111-1111-4111-8111-111111111111", "due_on": null}),
            serde_json::json!({"operation": "set-pile-received-date", "id": "11111111-1111-4111-8111-111111111111", "received_on": null}),
            serde_json::json!({"operation": "set-pile-received-date", "id": "11111111-1111-4111-8111-111111111111", "received_on": null, "version": 1, "due_on": null}),
            serde_json::json!({"operation": "set-pile-received-date", "id": "../settings", "received_on": null, "version": 1}),
            serde_json::json!({"operation": "save-answer-text", "kind": "../settings", "body": "x", "version": 0}),
            serde_json::json!({"operation": "get-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "denial"}),
            serde_json::json!({"operation": "save-request-answer", "id": ["11111111-1111-4111-8111-111111111111", "22222222-2222-4222-8222-222222222222"], "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b", "words_sha256": "c".repeat(64)}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b", "words_sha256": "c".repeat(64), "asks_nothing_else": "yes"}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": null, "basis_sha256": "b", "words_sha256": "c".repeat(64)}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": "", "basis_sha256": "b", "words_sha256": "c".repeat(64)}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "basis_sha256": "b", "words_sha256": "c".repeat(64)}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b"}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b", "words_sha256": null}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b", "words_sha256": ""}),
            serde_json::json!({"operation": "save-pile-answer", "id": "11111111-1111-4111-8111-111111111111", "kind": "acknowledgement", "body": "x", "version": 0, "pile_version": 1}),
            serde_json::json!({"operation": "save-request-answer", "id": "11111111-1111-4111-8111-111111111111", "ids": [], "kind": "not_kept", "text": "x", "expected_response_sha256": "a".repeat(64), "basis_sha256": "b", "words_sha256": "c".repeat(64)}),
            serde_json::json!({"operation": "finish-records-request", "id": "11111111-1111-4111-8111-111111111111"}),
            serde_json::json!({"operation": "save-copy-audience", "id": "11111111-1111-4111-8111-111111111111", "copy_id": "22222222-2222-4222-8222-222222222222", "audience": "everyone", "reason": "", "checked": true, "version": 0}),
            serde_json::json!({"operation": "save-copy-audience", "id": "11111111-1111-4111-8111-111111111111", "copy_id": "22222222-2222-4222-8222-222222222222", "audience": "anyone", "reason": "", "version": 0}),
            serde_json::json!({"operation": "save-copy-audience", "id": "11111111-1111-4111-8111-111111111111", "copy_id": ["22222222-2222-4222-8222-222222222222"], "audience": "anyone", "reason": "", "checked": true, "version": 0}),
            serde_json::json!({"operation": "attach-released-copy", "id": "11111111-1111-4111-8111-111111111111", "copy_id": "../file", "sha256": "a".repeat(64), "version": 1, "reason": "", "title": ""}),
            serde_json::json!({"operation": "attach-released-copy", "id": "11111111-1111-4111-8111-111111111111", "copy_id": "22222222-2222-4222-8222-222222222222", "sha256": "", "version": 1, "reason": "", "title": ""}),
            serde_json::json!({"operation": "save-release-copy", "copy_id": "../original", "file_name": "a.txt", "sha256": "a".repeat(64), "size_bytes": 1}),
            serde_json::json!({"operation": "save-release-copy", "copy_id": "22222222-2222-4222-8222-222222222222", "file_name": "a.txt", "sha256": "A".repeat(64), "size_bytes": 1}),
            serde_json::json!({"operation": "save-release-copy", "copy_id": "22222222-2222-4222-8222-222222222222", "file_name": "a.txt", "sha256": "a".repeat(64), "size_bytes": 1, "target": "C:/x"}),
        ] {
            let parsed = serde_json::from_value::<RecordsRequest>(bad.clone());
            if let Ok(request) = parsed {
                assert!(request.wire().is_err(), "{bad} must be rejected");
            }
        }
        // list view validation happens in wire(), so bad view must error there.
        let bad_view: RecordsRequest = serde_json::from_value(
            serde_json::json!({"operation": "list-pile-requests", "view": "everything"}),
        )
        .unwrap();
        assert!(bad_view.wire().is_err());
    }

    #[test]
    fn town_website_operations_are_fixed_and_check_their_fields() {
        let id = "11111111-1111-4111-8111-111111111111";
        let row = "22222222-2222-4222-8222-222222222222";
        let wire = |value: Value| {
            serde_json::from_value::<RecordsRequest>(value)
                .map_err(|error| error.to_string())
                .and_then(|request| request.wire().map_err(|error| error.message))
        };
        for (request, method, path, body) in [
            (
                serde_json::json!({"operation": "get-records-website-connection"}),
                Method::GET,
                "/desktop/v1/request-pile/website/connection".to_string(),
                None,
            ),
            (
                serde_json::json!({"operation": "resume-records-website"}),
                Method::POST,
                "/desktop/v1/request-pile/website/resume".into(),
                Some(serde_json::json!({"checked": true})),
            ),
            (
                serde_json::json!({"operation": "save-records-website", "on": true,
                    "contact": "Records office\n555-0100", "version": 2}),
                Method::PUT,
                "/desktop/v1/request-pile/website".into(),
                Some(
                    serde_json::json!({"on": true, "contact": "Records office\n555-0100", "version": 2}),
                ),
            ),
            (
                serde_json::json!({"operation": "put-on-private-page", "id": id, "version": 7,
                    "answer": true, "copy_ids": [row], "days": 30}),
                Method::POST,
                format!("/desktop/v1/requests/{id}/website/release"),
                Some(
                    serde_json::json!({"version": 7, "answer": true, "copy_ids": [row], "days": 30}),
                ),
            ),
            (
                serde_json::json!({"operation": "take-back-from-private-page", "id": id,
                    "release_id": row, "reason": "Wrong map"}),
                Method::POST,
                format!("/desktop/v1/requests/{id}/website/releases/{row}/withdraw"),
                Some(serde_json::json!({"reason": "Wrong map"})),
            ),
            (
                serde_json::json!({"operation": "make-new-private-link", "id": id, "version": 7}),
                Method::POST,
                format!("/desktop/v1/requests/{id}/website/new-link"),
                Some(serde_json::json!({"version": 7})),
            ),
            (
                serde_json::json!({"operation": "list-pile-requests", "view": "answered_you"}),
                Method::GET,
                "/desktop/v1/request-pile/requests?view=answered_you&offset=0&limit=50".into(),
                None,
            ),
        ] {
            assert_eq!(wire(request).unwrap(), (method, path, body));
        }
        let put = |change: Value| {
            let mut request = serde_json::json!({"operation": "put-on-private-page", "id": id,
                "version": 7, "answer": true, "copy_ids": [row], "days": 30});
            for (key, value) in change.as_object().unwrap() {
                request[key] = value.clone();
            }
            request
        };
        assert!(wire(put(serde_json::json!({}))).is_ok());
        for bad in [
            put(serde_json::json!({"id": "../settings"})),
            put(serde_json::json!({"copy_ids": ["../original"]})),
            put(serde_json::json!({"copy_ids": row})),
            put(serde_json::json!({"copy_ids": [row, row]})),
            put(serde_json::json!({"copy_ids": vec![row; 51]})),
            put(serde_json::json!({"answer": false, "copy_ids": []})),
            put(serde_json::json!({"answer": "yes"})),
            put(serde_json::json!({"answer": null})),
            put(serde_json::json!({"days": 0})),
            put(serde_json::json!({"days": 91})),
            put(serde_json::json!({"version": null})),
            put(serde_json::json!({"all": true})),
            serde_json::json!({"operation": "put-on-private-page", "id": id, "version": 7, "answer": true, "copy_ids": []}),
            serde_json::json!({"operation": "take-back-from-private-page", "id": id, "release_id": "x/../y", "reason": "r"}),
            serde_json::json!({"operation": "take-back-from-private-page", "id": id, "release_id": row}),
            serde_json::json!({"operation": "make-new-private-link", "id": id}),
            serde_json::json!({"operation": "make-new-private-link", "id": id, "version": 1, "token": "x"}),
            serde_json::json!({"operation": "save-records-website", "on": true, "version": 2}),
            serde_json::json!({"operation": "save-records-website", "on": true, "contact": "x", "version": 2, "origin": "https://example.invalid"}),
            serde_json::json!({"operation": "get-records-website-connection", "url": "x"}),
        ] {
            assert!(wire(bad.clone()).is_err(), "{bad} must be rejected");
        }
        let request = format!("/desktop/v1/requests/{id}");
        assert_eq!(
            request_timeout_for(&format!("{request}/website/release")),
            300
        );
        assert_eq!(
            request_timeout_for(&format!("{request}/website/new-link")),
            60
        );
        assert_eq!(request_timeout_for(&format!("{request}/actions")), 60);
    }

    #[test]
    fn request_pile_import_and_mailbox_calls_get_longer_timeouts() {
        assert_eq!(request_timeout_for("/desktop/v1/request-pile/requests"), 60);
        assert!(request_timeout_for("/desktop/v1/request-pile/imports") > 60);
        assert!(request_timeout_for("/desktop/v1/request-pile/imports/mailbox") > 60);
        assert!(
            request_timeout_for("/desktop/v1/request-pile/imports/mailbox")
                > request_timeout_for("/desktop/v1/request-pile/imports")
        );
        let request = "/desktop/v1/request-pile/requests/11111111-1111-4111-8111-111111111111";
        assert_eq!(
            request_timeout_for(&format!("{request}/released-before")),
            60
        );
        assert_eq!(
            request_timeout_for(&format!(
                "{request}/released-before/22222222-2222-4222-8222-222222222222"
            )),
            300
        );
    }

    /// Runs `save-release-copy` against a made-up service that gives each answer once.
    /// It gives the results, the first lines of the calls, and the files of the exports folder.
    fn save_copies(
        answers: Vec<String>,
        file_name: &str,
        hash: &str,
    ) -> (
        Vec<Result<Value, DomainError>>,
        Vec<String>,
        Vec<(String, String)>,
    ) {
        use std::io::{BufRead, BufReader};
        let _lock = crate::first_run::test_env_lock()
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        let root = std::env::temp_dir().join(format!("townlight-copy-test-{}", Uuid::new_v4()));
        std::fs::create_dir_all(root.join("config")).unwrap();
        std::fs::write(
            root.join("config").join("locations.json"),
            serde_json::json!({"install_root": root, "data_root": root, "backup_root": root})
                .to_string(),
        )
        .unwrap();
        let before = std::env::var_os("TOWNLIGHT_DESKTOP_STATE_DIR");
        std::env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        FAKE_ORIGIN.set(Some(format!("http://{}", listener.local_addr().unwrap())));
        let count = answers.len();
        let service = std::thread::spawn(move || {
            let mut calls = Vec::new();
            for answer in answers {
                let (stream, _) = listener.accept().unwrap();
                let mut reader = BufReader::new(stream);
                let mut lines = Vec::new();
                loop {
                    let mut line = String::new();
                    reader.read_line(&mut line).unwrap();
                    if line.trim().is_empty() {
                        break;
                    }
                    lines.push(line.trim().to_string());
                }
                calls.push(lines[0].clone());
                assert!(lines.iter().any(|line| line
                    .to_ascii_lowercase()
                    .starts_with("x-townlight-session: proof")));
                reader.get_mut().write_all(answer.as_bytes()).unwrap();
            }
            calls
        });
        let mut results = Vec::new();
        for _ in 0..count {
            let request: RecordsRequest = serde_json::from_value(serde_json::json!({
                "operation": "save-release-copy",
                "copy_id": "22222222-2222-4222-8222-222222222222",
                "file_name": file_name,
                "sha256": hash,
                "size_bytes": 12
            }))
            .unwrap();
            results.push(tauri::async_runtime::block_on(execute(
                request,
                "proof".into(),
            )));
        }
        FAKE_ORIGIN.set(None);
        match before {
            Some(value) => std::env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", value),
            None => std::env::remove_var("TOWNLIGHT_DESKTOP_STATE_DIR"),
        }
        let mut files: Vec<(String, String)> = std::fs::read_dir(root.join("exports/records"))
            .map(|entries| {
                entries
                    .map(|entry| entry.unwrap())
                    .map(|entry| {
                        (
                            entry.file_name().to_string_lossy().into_owned(),
                            std::fs::read_to_string(entry.path()).unwrap(),
                        )
                    })
                    .collect()
            })
            .unwrap_or_default();
        files.sort();
        let _ = std::fs::remove_dir_all(&root);
        (results, service.join().unwrap(), files)
    }

    fn copy_answer(body: &str, hash: &str) -> String {
        format!(
            "HTTP/1.1 200 OK\r\ncontent-type: application/octet-stream\r\nx-content-sha256: {hash}\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{body}",
            body.len()
        )
    }

    fn hash_of(text: &str) -> String {
        use sha2::{Digest, Sha256};
        format!("{:x}", Sha256::digest(text))
    }

    #[test]
    fn a_released_copy_is_saved_as_a_new_file_and_replaces_nothing() {
        let hash = hash_of("Made-up copy");
        let good = copy_answer("Made-up copy", &hash);
        let (results, calls, files) =
            save_copies(vec![good.clone(), good], "..\\C:road plan.txt", &hash);
        let route =
            "GET /desktop/v1/request-pile/copies/22222222-2222-4222-8222-222222222222/file HTTP/1.1";
        assert_eq!(calls, [route, route]);
        let names: Vec<String> = results
            .into_iter()
            .map(|result| result.unwrap()["file_name"].as_str().unwrap().to_string())
            .collect();
        assert_eq!(names, ["C_road plan.txt", "C_road plan (2).txt"]);
        // No part file stays, and the first file is still whole.
        let made_up = || "Made-up copy".to_string();
        assert_eq!(
            files,
            [
                ("C_road plan (2).txt".to_string(), made_up()),
                ("C_road plan.txt".to_string(), made_up())
            ]
        );
    }

    #[test]
    fn a_wrong_or_stopped_copy_leaves_no_file() {
        let hash = hash_of("Made-up copy");
        let refused = serde_json::json!({"detail": "This copy was not found."}).to_string();
        let (results, _, files) = save_copies(
            vec![
                // Other bytes under the right header.
                copy_answer("Made-up c0py", &hash),
                // The header names another file.
                copy_answer("Made-up copy", &hash_of("original")),
                // Another size.
                copy_answer("Made-up copy and more", &hash),
                format!(
                    "HTTP/1.1 404 Not Found\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{refused}",
                    refused.len()
                ),
                // The connection stops in the middle.
                copy_answer("Made-up copy", &hash).replace("Made-up copy", "Made"),
            ],
            "plan.txt",
            &hash,
        );
        let errors: Vec<DomainError> = results.into_iter().map(|r| r.unwrap_err()).collect();
        for error in &errors[..3] {
            assert_eq!(
                error.message,
                "The copy was not saved. The file is not the copy on the screen. Reload the request."
            );
        }
        assert_eq!(errors[3].code, "not-found");
        assert_eq!(errors[3].message, "This copy was not found.");
        assert_eq!(errors[4].code, "service-unavailable");
        assert!(files.is_empty(), "{files:?}");
    }

    #[test]
    fn captions_have_their_own_operation_address_and_recording_timeout() {
        let id = "11111111-1111-4111-8111-111111111111";
        for request in [
            serde_json::json!({"operation": "publisher-captions", "payload": {}}),
            serde_json::json!({"operation": "publisher-withdrawal", "id": id, "kind": "captions"}),
            serde_json::json!({"operation": "publisher-described", "payload": {}}),
            serde_json::json!({"operation": "publisher-withdrawal", "id": id, "kind": "described"}),
        ] {
            assert!(serde_json::from_value::<MeetingsRequest>(request).is_ok());
        }
        assert_eq!(PublicationKind::Captions.path(), "captions");
        assert_eq!(PublicationKind::Described.path(), "described");
        assert_eq!(
            request_timeout_for("/desktop/v1/portal/publications/described"),
            300
        );
        assert_eq!(
            request_timeout_for("/desktop/v1/portal/publications/captions"),
            request_timeout_for("/desktop/v1/portal/publications/recording")
        );
    }

    /// A made-up request at the service: the steps still to do, and one step that can fail.
    struct FakeFinish {
        left: Vec<&'static str>,
        approved: &'static str,
        fail: Option<FinishStep>,
        stuck: bool,
        ran: Vec<FinishStep>,
    }

    impl FakeFinish {
        fn new(left: &[&'static str]) -> std::cell::RefCell<Self> {
            std::cell::RefCell::new(Self {
                left: left.to_vec(),
                approved: "seen",
                fail: None,
                stuck: false,
                ran: Vec::new(),
            })
        }

        fn finish(fake: &std::cell::RefCell<Self>) -> Result<Value, DomainError> {
            tauri::async_runtime::block_on(finish_steps(
                "seen",
                || {
                    let fake = fake.borrow();
                    let next = fake.left.first().copied().unwrap_or("done");
                    let answer = serde_json::json!({"approved_response_sha256": fake.approved, "next_step": next});
                    std::future::ready(Ok(answer))
                },
                |step| {
                    let mut fake = fake.borrow_mut();
                    if fake.fail == Some(step) {
                        return std::future::ready(Err(DomainError::transport(true)));
                    }
                    fake.ran.push(step);
                    if !fake.stuck {
                        fake.left.remove(0);
                    }
                    std::future::ready(Ok(()))
                },
            ))
        }
    }

    #[test]
    fn finish_goes_on_after_a_failure_and_does_no_step_twice() {
        use FinishStep::{Close, Export, Fulfil, Package};
        let fake = FakeFinish::new(&["export", "package", "fulfil", "close"]);
        fake.borrow_mut().fail = Some(Fulfil);
        assert!(FakeFinish::finish(&fake).unwrap_err().outcome_unknown);
        assert_eq!(fake.borrow().ran, [Export, Package]);
        fake.borrow_mut().fail = None;
        assert_eq!(FakeFinish::finish(&fake).unwrap()["next_step"], "done");
        assert_eq!(fake.borrow().ran, [Export, Package, Fulfil, Close]);
        // A press after the end does nothing.
        FakeFinish::finish(&fake).unwrap();
        assert_eq!(fake.borrow().ran.len(), 4);
    }

    #[test]
    fn finish_does_a_step_again_when_the_service_asks_for_it_again() {
        use FinishStep::{Close, Export, Fulfil, Package};
        // A copy changed on the way, so the service wants a new export and a new package.
        let steps = ["export", "package", "export", "package", "fulfil", "close"];
        let fake = FakeFinish::new(&steps);
        assert_eq!(FakeFinish::finish(&fake).unwrap()["next_step"], "done");
        assert_eq!(
            fake.borrow().ran,
            [Export, Package, Export, Package, Fulfil, Close]
        );
        // The same after a new press.
        fake.borrow_mut().left = steps.to_vec();
        FakeFinish::finish(&fake).unwrap();
        assert_eq!(fake.borrow().ran.len(), 12);
        // It never goes on without an end.
        let endless = FakeFinish::new(&["export", "package"].repeat(20));
        assert_eq!(
            FakeFinish::finish(&endless).unwrap_err().code,
            "not-finished"
        );
        assert_eq!(endless.borrow().ran.len(), MAX_FINISH_STEPS);
    }

    #[test]
    fn finish_says_that_the_approval_does_not_count_any_more() {
        let fake = FakeFinish::new(&["approve"]);
        fake.borrow_mut().approved = "";
        let error = FakeFinish::finish(&fake).unwrap_err();
        assert_eq!(error.code, "conflict");
        assert_eq!(
            error.message,
            "This answer is not approved now. Read and approve the letter again."
        );
        assert!(fake.borrow().ran.is_empty());
    }

    #[test]
    fn finish_builds_no_package_when_the_service_asks_for_none() {
        let fake = FakeFinish::new(&["export", "fulfil", "close"]);
        FakeFinish::finish(&fake).unwrap();
        assert!(!fake.borrow().ran.contains(&FinishStep::Package));
        assert_eq!(fake.borrow().ran.len(), 3);
    }

    #[test]
    fn finish_stops_before_any_step_when_the_answer_is_another_one() {
        let changed = FakeFinish::new(&["export", "close"]);
        changed.borrow_mut().approved = "another letter";
        assert_eq!(FakeFinish::finish(&changed).unwrap_err().code, "conflict");
        assert!(changed.borrow().ran.is_empty());
        let not_approved = FakeFinish::new(&["approve"]);
        assert_eq!(
            FakeFinish::finish(&not_approved).unwrap_err().code,
            "conflict"
        );
        assert!(not_approved.borrow().ran.is_empty());
        let unknown = FakeFinish::new(&["send-by-mail"]);
        assert!(FakeFinish::finish(&unknown).is_err());
        assert!(unknown.borrow().ran.is_empty());
    }

    #[test]
    fn finish_stops_when_a_step_changes_nothing() {
        let fake = FakeFinish::new(&["export"]);
        fake.borrow_mut().stuck = true;
        assert_eq!(FakeFinish::finish(&fake).unwrap_err().code, "not-finished");
        assert_eq!(fake.borrow().ran, [FinishStep::Export]);
    }

    /// Answers like the service and writes down each call: method, path and body.
    fn fake_finish_service(
        listener: std::net::TcpListener,
        id: Uuid,
        artifacts: [Uuid; 2],
    ) -> Vec<(String, Value)> {
        use std::io::{BufRead, BufReader, Read};
        const STEPS: [&str; 5] = ["export", "package", "fulfil", "close", "done"];
        let mut calls = Vec::new();
        let mut step = 0;
        let mut plans = 0;
        loop {
            let (stream, _) = listener.accept().unwrap();
            let mut reader = BufReader::new(stream);
            let mut first = String::new();
            reader.read_line(&mut first).unwrap();
            let mut length = 0;
            loop {
                let mut line = String::new();
                reader.read_line(&mut line).unwrap();
                if line.trim().is_empty() {
                    break;
                }
                if let Some(value) = line.to_ascii_lowercase().strip_prefix("content-length:") {
                    length = value.trim().parse().unwrap();
                }
            }
            let mut body = vec![0; length];
            reader.read_exact(&mut body).unwrap();
            let body: Value = serde_json::from_slice(&body).unwrap_or(Value::Null);
            let call = first.trim_end().trim_end_matches(" HTTP/1.1").to_string();
            let answer = if call.starts_with("GET ") {
                serde_json::json!({"request_id": id, "approved_response_sha256": "seen", "next_step": STEPS[step]})
            } else if call.ends_with("/artifacts") {
                use sha2::{Digest, Sha256};
                let content = "Made-up export";
                plans += 1;
                serde_json::json!({"artifact_id": artifacts[plans - 1], "file_name": format!("{}.md", artifacts[plans - 1]),
                    "content": content, "sha256": format!("{:x}", Sha256::digest(content)), "created_at_unix_seconds": 1000})
            } else {
                step += 1;
                serde_json::json!({})
            };
            let last = call.starts_with("GET ") && STEPS[step] == "done";
            calls.push((call, body));
            let answer = answer.to_string();
            write!(
                reader.get_mut(),
                "HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: {}\r\nconnection: close\r\n\r\n{answer}",
                answer.len()
            )
            .unwrap();
            if last {
                return calls;
            }
        }
    }

    #[test]
    fn finish_calls_the_route_of_each_step_in_order() {
        let _lock = crate::first_run::test_env_lock()
            .lock()
            .unwrap_or_else(|poisoned| poisoned.into_inner());
        // The export files go to a folder of this test.
        let root = std::env::temp_dir().join(format!("townlight-finish-test-{}", Uuid::new_v4()));
        std::fs::create_dir_all(root.join("config")).unwrap();
        std::fs::write(
            root.join("config").join("locations.json"),
            serde_json::json!({"install_root": root, "data_root": root, "backup_root": root})
                .to_string(),
        )
        .unwrap();
        let before = std::env::var_os("TOWNLIGHT_DESKTOP_STATE_DIR");
        std::env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        let listener = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
        let origin = format!("http://{}", listener.local_addr().unwrap());
        let (id, artifacts) = (Uuid::new_v4(), [Uuid::new_v4(), Uuid::new_v4()]);
        let (sender, receiver) = std::sync::mpsc::channel();
        std::thread::spawn(move || sender.send(fake_finish_service(listener, id, artifacts)));
        FAKE_ORIGIN.set(Some(origin));
        let result = tauri::async_runtime::block_on(finish_request(id, "seen", "proof"));
        FAKE_ORIGIN.set(None);
        match before {
            Some(value) => std::env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", value),
            None => std::env::remove_var("TOWNLIGHT_DESKTOP_STATE_DIR"),
        }
        let _ = std::fs::remove_dir_all(&root);
        assert_eq!(result.unwrap()["next_step"], "done");

        let calls = receiver.recv_timeout(Duration::from_secs(10)).unwrap();
        let routes: Vec<&str> = calls.iter().map(|(call, _)| call.as_str()).collect();
        let answer = format!("GET /desktop/v1/request-pile/requests/{id}/answer");
        let request = format!("POST /desktop/v1/requests/{id}");
        assert_eq!(
            routes,
            [
                answer.clone(),
                format!("{request}/artifacts"),
                format!("{request}/artifacts/{}/complete", artifacts[0]),
                answer.clone(),
                format!("{request}/artifacts"),
                format!("{request}/artifacts/{}/complete", artifacts[1]),
                answer.clone(),
                format!("{request}/actions"),
                answer.clone(),
                format!("{request}/actions"),
                answer,
            ]
        );
        assert_eq!(calls[1].1, serde_json::json!({"kind": "response"}));
        assert_eq!(calls[4].1, serde_json::json!({"kind": "release-package"}));
        assert_eq!(
            calls[7].1,
            serde_json::json!({"action": "fulfill-records-request", "payload": {}})
        );
        assert_eq!(
            calls[9].1,
            serde_json::json!({"action": "close-records-request", "payload": {}})
        );
    }

    #[test]
    fn one_request_is_finished_by_one_call_at_a_time() {
        let id = Uuid::new_v4();
        let first = FinishGuard::take(id).unwrap();
        assert_eq!(FinishGuard::take(id).err().unwrap().code, "conflict");
        assert!(FinishGuard::take(Uuid::new_v4()).is_ok());
        drop(first);
        assert!(FinishGuard::take(id).is_ok());
    }

    #[test]
    fn mailbox_sign_in_asks_for_the_city_host() {
        let parsed: RecordsRequest = serde_json::from_value(serde_json::json!({
            "operation": "start-pile-mailbox-sign-in",
            "kind": "google",
            "client_id": "example.apps.googleusercontent.com",
            "client_secret": "made-up-secret",
            "address": "records@town.example.invalid",
            "folder": "Inbox"
        }))
        .unwrap();
        assert!(mail_sign_in_needs_city_host(&parsed));
        let (method, path, body) = parsed.wire().unwrap();
        assert_eq!(method, Method::POST);
        assert_eq!(path, "/desktop/v1/request-pile/mailbox/sign-in");
        let body = body.unwrap();
        assert_eq!(body["kind"], "google");
        assert_eq!(body["shared"], false);
        assert_eq!(body["folder"], "Inbox");
        assert!(body["tenant_id"].is_null());
        assert!(body["read_from"].is_null());

        let read: RecordsRequest = serde_json::from_value(serde_json::json!({
            "operation": "create-pile-mailbox-import"
        }))
        .unwrap();
        assert!(!mail_sign_in_needs_city_host(&read));
    }
}
