mod agent_access_client;
mod atomic_io;
mod auth;
mod backup_crypto;
mod code_client;
mod communications_client;
mod demo_fixture;
mod department_workpapers_client;
mod domain_client;
mod domain_files;
mod first_run;
mod headless;
mod inspections_client;
mod local_paths;
mod local_shell;
mod model;
mod module_registry;
mod municipal_staff;
mod notice_client;
mod parks_client;
mod permitting_client;
mod planning_client;
mod profile_gate;
mod profile_identity;
mod published_client;
mod records_authority;
mod service_requests_client;
mod shared_staff;
mod supervisor;
mod workflows;
mod zoning_client;

use auth::{AccessState, AuthActionResult, LocalUserSummary};
use first_run::{FirstRunActionResult, FirstRunState, SavedCityProfile};
use model::{ModelActionResult, ModelState};
use module_registry::{ModuleProfileSummary, ModuleSelectionState, ModuleSummary};
use serde::Serialize;
use serde_json::Value;
use std::panic::{catch_unwind, AssertUnwindSafe};
use supervisor::{RuntimeHealthItem, SupervisorActionResult};
use workflows::{CityWorkActionResult, CityWorkState};

const MODULES_JSON: &str = include_str!("../../../installer/modules.json");

#[derive(Serialize)]
struct NavigationItem {
    id: &'static str,
    label: &'static str,
    description: &'static str,
}

#[derive(Serialize)]
struct AppState {
    domain_authority: &'static str,
    product_name: &'static str,
    status_label: &'static str,
    local_only: bool,
    shared_staff: bool,
    navigation: Vec<NavigationItem>,
    modules: Vec<ModuleSummary>,
    module_profiles: Vec<ModuleProfileSummary>,
    module_selection: ModuleSelectionState,
    installer_steps: Vec<&'static str>,
    first_run: FirstRunState,
    city_profile: Option<SavedCityProfile>,
    users: Vec<LocalUserSummary>,
    access: AccessState,
    model: ModelState,
    health: Vec<RuntimeHealthItem>,
    city_work: CityWorkState,
}

#[derive(Serialize)]
struct ModuleActionResult {
    accepted: bool,
    action: String,
    status: &'static str,
    message: String,
    next_action: &'static str,
    selection: ModuleSelectionState,
    modules: Vec<ModuleSummary>,
}

fn navigation() -> Vec<NavigationItem> {
    vec![
        NavigationItem {
            id: "home",
            label: "Home",
            description: "Work that needs attention",
        },
        NavigationItem {
            id: "meetings",
            label: "Meetings & Notices",
            description: "Agendas, notices, minutes, votes",
        },
        NavigationItem {
            id: "records",
            label: "Records Requests",
            description: "Intake, review, response, exports",
        },
        NavigationItem {
            id: "code",
            label: "Code & Ordinances",
            description: "Search, imports, guidance, handoffs",
        },
        NavigationItem {
            id: "notice",
            label: "Public Notices",
            description: "Deadlines, proof, archive packets",
        },
        NavigationItem {
            id: "zoning".into(),
            label: "Zoning".into(),
            description: "Parcel information and cited rules".into(),
        },
        NavigationItem {
            id: "access",
            label: "Accessibility",
            description: "WCAG review, plain language, multilingual, exports",
        },
        NavigationItem {
            id: "permitting",
            label: "Permitting",
            description: "Pre-application intake and reviewed workpapers",
        },
        NavigationItem {
            id: "inspections",
            label: "Inspections",
            description: "Reviewed inspection workpapers and Records copies",
        },
        NavigationItem {
            id: "planning",
            label: "Planning",
            description: "Adopted policy sources and reviewed staff analysis",
        },
        NavigationItem {
            id: "boards",
            label: "Boards & Commissions",
            description: "Roster, terms, vacancies and attendance",
        },
        NavigationItem {
            id: "contracts",
            label: "Contracts",
            description: "Signed agreements and renewal dates",
        },
        NavigationItem {
            id: "procurement",
            label: "Procurement",
            description: "RFP drafts, proposal review and recorded awards",
        },
        NavigationItem {
            id: "data",
            label: "Data",
            description: "Open data, exports and municipal datasets",
        },
        NavigationItem {
            id: "budget",
            label: "Budget",
            description: "Budget proposals, council adoption and public summaries",
        },
        NavigationItem {
            id: "grants",
            label: "Grants",
            description: "Grant opportunities, staff review and award closeout",
        },
        NavigationItem {
            id: "service-requests",
            label: "311 Service Requests",
            description: "Resident intake, department queues and resolution",
        },
        NavigationItem {
            id: "communications",
            label: "Communications",
            description: "Approved announcements, publication and email",
        },
        NavigationItem {
            id: "parks",
            label: "Parks and Recreation",
            description: "Facilities, reservations, registration and maintenance",
        },
        NavigationItem {
            id: "utilities",
            label: "Utilities",
            description: "Approved policy replies to existing resident requests",
        },
        NavigationItem {
            id: "library",
            label: "Library",
            description: "Approved programs and scheduled announcements",
        },
        NavigationItem {
            id: "elections",
            label: "Elections",
            description: "Sourced checklists and designated official approval",
        },
        NavigationItem {
            id: "safety",
            label: "Safety",
            description: "Approved public information, training and aggregate statistics",
        },
        NavigationItem {
            id: "search",
            label: "Search City Knowledge",
            description: "Cross-module local search with citations",
        },
        NavigationItem {
            id: "health",
            label: "System Health",
            description: "Local services, model, backup, repair",
        },
        NavigationItem {
            id: "settings",
            label: "Settings",
            description: "City profile, users, modules",
        },
    ]
}

fn installer_steps() -> Vec<&'static str> {
    vec![
        "Choose install and local data locations.",
        "Install Townlight Core and the selected Townlight product profile.",
        "Create city profile and first admin user.",
        "Download and verify Gemma 4 12B quantization-aware weights.",
        "Verify local health, backup, repair, and uninstall entry points.",
    ]
}

fn module_summaries() -> Result<Vec<ModuleSummary>, String> {
    let _registry_source = MODULES_JSON;
    module_registry::module_summaries()
}

fn access_is_local_admin(access: &AccessState) -> bool {
    access.signed_in && access.role.as_deref() == Some("local-admin")
}

fn access_is_signed_in(access: &AccessState) -> bool {
    access.signed_in
}

fn require_role_for_city_work(
    access: &AccessState,
    action: &str,
    payload: Option<&Value>,
) -> Result<(), String> {
    let Some(role) = access.role.as_deref() else {
        return Err(
            "Sign in with a staff or Townlight admin account before changing city work."
                .to_string(),
        );
    };
    let Some((module_ids, allow_any)) = city_work_action_module_requirement(action, payload) else {
        return Ok(());
    };
    if auth::role_allows_modules(role, &module_ids, allow_any) {
        return Ok(());
    }
    Err(format!(
        "Your local role ({role}) is not allowed to use this module workflow. Ask a Townlight admin to adjust your account."
    ))
}

fn public_model_state(mut model: ModelState) -> ModelState {
    model.artifact.local_path =
        "Sign in as Townlight admin to view the model file path.".to_string();
    model
}

fn public_runtime_health(mut health: Vec<RuntimeHealthItem>) -> Vec<RuntimeHealthItem> {
    for item in &mut health {
        item.admin_detail.clear();
    }
    health
}

fn city_work_action_module_requirement(
    action: &str,
    payload: Option<&Value>,
) -> Option<(Vec<&'static str>, bool)> {
    match action {
        "create-meeting-body"
        | "add-meeting-member"
        | "create-meeting"
        | "add-agenda-item"
        | "submit-agenda-intake"
        | "review-agenda-intake"
        | "promote-agenda-intake"
        | "record-staff-report"
        | "add-meeting-attachment"
        | "finalize-meeting-packet"
        | "add-code-handoff-agenda"
        | "calculate-notice-deadline"
        | "complete-notice-checklist"
        | "post-notice"
        | "record-minutes"
        | "record-motion"
        | "add-minute-citation"
        | "suggest-minutes-draft"
        | "record-vote"
        | "record-member-vote"
        | "record-meeting-attendance"
        | "record-quorum-check"
        | "add-action-item"
        | "record-resident-comment"
        | "submit-public-comment"
        | "review-public-comment"
        | "redact-public-comment"
        | "adopt-minutes"
        | "sign-minutes"
        | "record-closed-session"
        | "export-meeting-packet"
        | "archive-meeting" => Some((vec!["townlight_meetings"], false)),
        "townlight_notice-calculate-deadline"
        | "townlight_notice-complete-checklist"
        | "townlight_notice-post-notice"
        | "townlight_notice-export-archive-packet" => {
            Some((vec!["townlight_meetings", "townlight_notice"], false))
        }
        "record-adopted-legislation" => Some((vec!["townlight_meetings", "townlight_code"], false)),
        "create-records-request"
        | "load-demo-town"
        | "submit-public-records-request"
        | "lookup-public-records-request"
        | "add-public-records-message"
        | "set-records-deadline"
        | "calculate-records-deadline"
        | "request-records-clarification"
        | "add-records-message"
        | "assign-records-request"
        | "record-records-search"
        | "record-records-search-session"
        | "add-records-document"
        | "add-records-release-copy"
        | "add-records-exemption-review"
        | "add-records-exemption-decision"
        | "estimate-records-fee"
        | "add-records-fee-line"
        | "waive-records-fee"
        | "suggest-records-response"
        | "draft-records-response"
        | "approve-records-response"
        | "build-records-release-package"
        | "export-records-response"
        | "fulfill-records-request"
        | "close-records-request"
        | "mark-notification-sent" => Some((vec!["townlight_records"], false)),
        "import-code-source"
        | "record-codifier-sync"
        | "record-codifier-sync-failure"
        | "retry-codifier-sync"
        | "mark-code-stale"
        | "suggest-code-guidance"
        | "draft-code-guidance"
        | "approve-code-guidance"
        | "publish-code-source"
        | "unpublish-code-source"
        | "create-code-handoff"
        | "answer-code-question" => Some((vec!["townlight_code"], false)),
        "search-city-knowledge" => Some((
            vec![
                "townlight_meetings",
                "townlight_records",
                "townlight_code",
                "townlight_notice",
                "townlight_access",
            ],
            true,
        )),
        "open-exports-folder" => match payload
            .and_then(|value| value.get("folder"))
            .and_then(Value::as_str)
        {
            Some("meetings") => Some((vec!["townlight_meetings"], false)),
            Some("records") => Some((vec!["townlight_records"], false)),
            Some("code") => Some((vec!["townlight_code"], false)),
            Some("notice") => Some((vec!["townlight_notice"], false)),
            Some("access") => Some((vec!["townlight_access"], false)),
            Some("planning") => Some((vec!["townlight_planning"], false)),
            Some("permitting") => Some((vec!["townlight_permitting"], false)),
            Some("inspections") => Some((vec!["townlight_inspections"], false)),
            _ => Some((
                vec![
                    "townlight_meetings",
                    "townlight_records",
                    "townlight_code",
                    "townlight_notice",
                ],
                true,
            )),
        },
        "accessibility-review"
        | "townlight_access-records-export"
        | "townlight_access-delete-review"
        | "townlight_access-plain-language"
        | "townlight_access-language-variant"
        | "townlight_access-form-plan"
        | "townlight_access-publishing-workflow"
        | "townlight_access-ada-title-ii"
        | "townlight_access-tagged-pdf" => Some((vec!["townlight_access"], false)),
        _ => None,
    }
}

fn module_display_name(module_id: &str) -> String {
    module_summaries()
        .ok()
        .and_then(|modules| {
            modules
                .into_iter()
                .find(|module| module.id == module_id)
                .map(|module| module.display_name)
        })
        .unwrap_or_else(|| module_id.to_string())
}

fn module_exports_folder(module_id: &str) -> Option<(&'static str, &'static str)> {
    match module_id {
        "townlight_meetings" => Some(("meetings", "meeting exports")),
        "townlight_records" => Some(("records", "records exports")),
        "townlight_code" => Some(("code", "code exports")),
        "townlight_notice" => Some(("notice", "notice exports")),
        "townlight_access" => Some(("access", "accessibility/records exports")),
        _ => None,
    }
}

fn require_enabled_city_modules(action: &str, payload: Option<&Value>) -> Result<(), String> {
    let Some((module_ids, allow_any)) = city_work_action_module_requirement(action, payload) else {
        return Ok(());
    };
    let selection = module_registry::module_selection_state()?;
    let enabled = module_ids
        .iter()
        .filter(|module_id| {
            selection
                .enabled_module_ids
                .iter()
                .any(|enabled_id| enabled_id == **module_id)
        })
        .copied()
        .collect::<Vec<_>>();
    if (allow_any && !enabled.is_empty()) || (!allow_any && enabled.len() == module_ids.len()) {
        return Ok(());
    }
    let missing = module_ids
        .iter()
        .filter(|module_id| !enabled.iter().any(|enabled_id| enabled_id == *module_id))
        .map(|module_id| module_display_name(module_id))
        .collect::<Vec<_>>();
    Err(format!(
        "{} {} not enabled in this local profile. Install or enable {} in Settings before using this workflow.",
        missing.join(", "),
        if missing.len() == 1 { "is" } else { "are" },
        if missing.len() == 1 { "it" } else { "them" }
    ))
}

fn filter_search_results_for_enabled_modules(
    result: &mut CityWorkActionResult,
) -> Result<(), String> {
    let selection = module_registry::module_selection_state()?;
    result.search_results.retain(|search_result| {
        selection
            .enabled_module_ids
            .iter()
            .any(|module_id| module_id == &search_result.module_id)
    });
    Ok(())
}

fn filter_search_results_for_access(result: &mut CityWorkActionResult, access: &AccessState) {
    let Some(role) = access.role.as_deref() else {
        return;
    };
    result
        .search_results
        .retain(|search_result| auth::role_allows_module(role, &search_result.module_id));
}

fn first_run_action_requires_admin_after_setup(action: &str) -> bool {
    matches!(
        action,
        "choose-location"
            | "select-modules"
            | "download-model"
            | "defer-model"
            | "create-city-profile"
            | "create-admin"
            | "choose-backup"
            | "verify-health"
            | "open-app"
            | "repair"
            | "backup"
            | "uninstall"
    )
}

fn app_state() -> Result<AppState, String> {
    let access = auth::access_state()?;
    let admin_signed_in = access_is_local_admin(&access);
    let signed_in = access_is_signed_in(&access);
    let authority = records_authority::read()?;
    let domain_authority = match authority.as_ref().map(|journal| journal.phase.as_str()) {
        Some("active") => "python-records",
        Some(_) => "records-migration-pending",
        None => "legacy",
    };
    let city_work = if authority.is_some() {
        // The typed async client loads canonical state; never read old JSON here.
        CityWorkState::default()
    } else if signed_in {
        workflows::city_work_state()?
    } else {
        workflows::public_city_work_state()?
    };
    let users = if admin_signed_in {
        auth::saved_users()?
    } else {
        Vec::new()
    };
    let model = if admin_signed_in {
        model::model_state()?
    } else {
        public_model_state(model::model_state()?)
    };
    let health = if admin_signed_in {
        supervisor::runtime_health()?
    } else {
        public_runtime_health(supervisor::runtime_health()?)
    };
    Ok(AppState {
        domain_authority,
        product_name: "Townlight",
        status_label: "Windows Local 1.0 desktop",
        local_only: true,
        shared_staff: false,
        navigation: navigation(),
        modules: module_summaries()?,
        module_profiles: module_registry::module_profiles()?,
        module_selection: module_registry::module_selection_state()?,
        installer_steps: installer_steps(),
        first_run: first_run::first_run_state(&[])?,
        city_profile: first_run::saved_city_profile()?,
        users,
        access,
        model,
        health,
        city_work,
    })
}

async fn shared_app_state() -> Result<AppState, String> {
    let access = shared_staff::access_state().await;
    let modules = [
        "townlight_core",
        "townlight_meetings",
        "townlight_records",
        "townlight_311",
        "townlight_comms",
        "townlight_parks",
        "townlight_utilities",
        "townlight_library",
        "townlight_elections",
        "townlight_safety",
    ]
    .into_iter()
    .map(str::to_string)
    .collect::<Vec<_>>();
    let module_selection = ModuleSelectionState {
        profile_id: "shared-staff".into(),
        profile_label: "City host".into(),
        installed_module_ids: modules.clone(),
        enabled_module_ids: modules,
        disabled_module_ids: Vec::new(),
        last_updated_unix_seconds: 0,
    };
    let catalog = module_registry::module_summaries_for(&module_selection)?
        .into_iter()
        .filter(|module| module.enabled)
        .collect();
    Ok(AppState {
        domain_authority: "python-records",
        product_name: "Townlight",
        status_label: "Windows shared staff",
        local_only: false,
        shared_staff: true,
        navigation: navigation()
            .into_iter()
            .filter(|item| {
                matches!(
                    item.id,
                    "home"
                        | "meetings"
                        | "records"
                        | "service-requests"
                        | "communications"
                        | "parks"
                        | "utilities"
                        | "library"
                        | "elections"
                        | "safety"
                )
            })
            .collect(),
        modules: catalog,
        module_profiles: Vec::new(),
        module_selection,
        installer_steps: Vec::new(),
        first_run: FirstRunState {
            profile: "shared-staff".into(),
            profile_label: "City host".into(),
            local_only: false,
            finished: true,
            status: "Connect to the city host",
            current_step_id: None,
            locations: first_run::FirstRunLocations {
                install_root: String::new(),
                data_root: String::new(),
                backup_root: String::new(),
            },
            available_actions: Vec::new(),
            steps: Vec::new(),
        },
        city_profile: None,
        users: Vec::new(),
        access,
        model: public_model_state(model::model_state()?),
        health: Vec::new(),
        city_work: CityWorkState::default(),
    })
}

#[tauri::command]
async fn get_app_state() -> Result<AppState, String> {
    if shared_staff::configured() {
        return shared_app_state().await;
    }
    tauri::async_runtime::spawn_blocking(move || {
        catch_unwind(AssertUnwindSafe(|| {
            #[cfg(windows)]
            supervisor::refresh_upgraded_python_runtime()?;
            app_state()
        })).map_err(|_| {
            "App state stopped unexpectedly. Restart Townlight and retry; if this repeats, use Repair from System Health."
                .to_string()
        })?
    })
    .await
    .map_err(|error| format!("App state could not load: {error}"))?
}

#[tauri::command]
fn get_model_state() -> Result<ModelState, String> {
    let access = auth::access_state()?;
    let model = model::model_state()?;
    if access_is_local_admin(&access) {
        Ok(model)
    } else {
        Ok(public_model_state(model))
    }
}

fn model_action_authorized(action: String) -> Result<ModelActionResult, String> {
    let access = auth::access_state()?;
    if !access_is_local_admin(&access) {
        if !access.configured {
            return Err(
                "Create the first Townlight admin and sign in before changing local model setup."
                    .to_string(),
            );
        }
        return Err(
            "Sign in as the Townlight admin before changing local model setup.".to_string(),
        );
    }
    model::model_action(&action)
}

#[tauri::command]
async fn model_action(action: String) -> Result<ModelActionResult, String> {
    tauri::async_runtime::spawn_blocking(move || {
        catch_unwind(AssertUnwindSafe(|| model_action_authorized(action)))
            .map_err(|_| "Model setup action stopped unexpectedly. Restart Townlight and retry; if this repeats, use Repair from System Health.".to_string())?
    })
    .await
    .map_err(|error| format!("Model setup action could not complete: {error}"))?
}

#[tauri::command]
fn preview_first_run_state(completed_step_ids: Vec<String>) -> Result<FirstRunState, String> {
    first_run::first_run_state(&completed_step_ids)
}

fn first_run_action_authorized(
    action: String,
    step_id: Option<String>,
    payload: Option<Value>,
) -> Result<FirstRunActionResult, String> {
    let access = auth::access_state()?;
    if access.configured
        && !access_is_local_admin(&access)
        && first_run_action_requires_admin_after_setup(&action)
    {
        return Err(
            "Sign in as the Townlight admin before changing setup, profile, model, backup, or runtime settings."
                .to_string(),
        );
    }
    first_run::first_run_action(&action, step_id.as_deref(), payload.as_ref())
}

#[tauri::command]
async fn first_run_action(
    action: String,
    step_id: Option<String>,
    payload: Option<Value>,
) -> Result<FirstRunActionResult, String> {
    tauri::async_runtime::spawn_blocking(move || {
        catch_unwind(AssertUnwindSafe(|| {
            first_run_action_authorized(action, step_id, payload)
        }))
        .map_err(|_| {
            "First-run action stopped unexpectedly. Restart Townlight and retry; if this repeats, use Repair from System Health."
                .to_string()
        })?
    })
    .await
    .map_err(|error| format!("First-run action could not complete: {error}"))?
}

fn update_city_self_approval_authorized(
    value: String,
) -> Result<first_run::SavedCityProfile, String> {
    auth::require_admin_session()?;
    first_run::update_city_self_approval(&value)
}

#[tauri::command]
fn update_city_self_approval(value: String) -> Result<first_run::SavedCityProfile, String> {
    update_city_self_approval_authorized(value)
}

#[tauri::command]
async fn auth_action(action: String, payload: Option<Value>) -> Result<AuthActionResult, String> {
    if shared_staff::configured() {
        return shared_staff::auth_action(action, payload).await;
    }
    auth::auth_action(&action, payload.as_ref())
}

fn supervisor_action_authorized(
    action: String,
    service_id: Option<String>,
) -> Result<SupervisorActionResult, String> {
    if action != "health" {
        auth::require_admin_session()?;
    }
    supervisor::supervisor_action(&action, service_id.as_deref())
}

#[tauri::command]
async fn supervisor_action(
    action: String,
    service_id: Option<String>,
) -> Result<SupervisorActionResult, String> {
    tauri::async_runtime::spawn_blocking(move || {
        catch_unwind(AssertUnwindSafe(|| {
            supervisor_action_authorized(action, service_id)
        }))
        .map_err(|_| {
            "System Health action stopped unexpectedly. Restart Townlight and retry; if this repeats, use Repair from System Health."
                .to_string()
        })?
    })
    .await
    .map_err(|error| format!("System Health action could not complete: {error}"))?
}

#[tauri::command]
async fn station_action(
    action: String,
    selected_directory: Option<String>,
    meeting_id: Option<uuid::Uuid>,
) -> Result<Value, String> {
    if matches!(action.as_str(), "setup" | "backup" | "restore" | "stop") {
        auth::require_admin_session()?;
    } else {
        auth::require_signed_in_session()?;
    }
    tauri::async_runtime::spawn_blocking(move || {
        supervisor::station_action_with_context(&action, selected_directory.as_deref(), meeting_id)
    })
    .await
    .map_err(|e| format!("Recorder action could not complete: {e}"))?
}

fn picked_file_path_for_desktop() -> Result<Option<String>, String> {
    if let Ok(path) = std::env::var("TOWNLIGHT_TEST_FILE_PICKER_PATH") {
        let trimmed = path.trim();
        return Ok(if trimmed.is_empty() {
            None
        } else {
            Some(trimmed.to_string())
        });
    }

    #[cfg(target_os = "windows")]
    {
        Ok(rfd::FileDialog::new()
            .set_title("Choose Townlight evidence file")
            .pick_file()
            .map(|path| path.display().to_string()))
    }

    #[cfg(not(target_os = "windows"))]
    {
        Err("Native file selection is only available in the Windows desktop app.".to_string())
    }
}

fn picked_folder_path_for_desktop() -> Result<Option<String>, String> {
    if let Ok(path) = std::env::var("TOWNLIGHT_TEST_FOLDER_PICKER_PATH") {
        let trimmed = path.trim();
        return Ok(if trimmed.is_empty() {
            None
        } else {
            Some(trimmed.to_string())
        });
    }

    #[cfg(target_os = "windows")]
    {
        Ok(rfd::FileDialog::new()
            .set_title("Choose Townlight folder")
            .pick_folder()
            .map(|path| path.display().to_string()))
    }

    #[cfg(not(target_os = "windows"))]
    {
        Err("Native folder selection is only available in the Windows desktop app.".to_string())
    }
}

fn save_records_attachment_path(
    attachment_id: uuid::Uuid,
    suggested_file_name: &str,
) -> Result<Option<String>, String> {
    #[cfg(target_os = "windows")]
    {
        let name = std::path::Path::new(suggested_file_name)
            .file_name()
            .and_then(|n| n.to_str())
            .filter(|n| !n.is_empty() && *n != "." && *n != "..")
            .map(str::to_string)
            .unwrap_or_else(|| format!("records-attachment-{attachment_id}.bin"));
        Ok(rfd::FileDialog::new()
            .set_title("Save private Records attachment")
            .set_file_name(name)
            .save_file()
            .map(|path| path.display().to_string()))
    }
    #[cfg(not(target_os = "windows"))]
    {
        Err("Saving Records attachments is only available in the Windows desktop app.".to_string())
    }
}

#[tauri::command]
async fn download_records_attachment(
    request_id: uuid::Uuid,
    attachment_id: uuid::Uuid,
    suggested_file_name: String,
) -> Result<Value, String> {
    if !shared_staff::configured() {
        return Err(
            "Private Records downloads require the signed-in city staff connection.".into(),
        );
    }
    let proof = shared_staff::proof()?;
    let Some(path) = save_records_attachment_path(attachment_id, &suggested_file_name)? else {
        return Err("Download cancelled.".into());
    };
    domain_client::download_records_attachment(request_id, attachment_id, proof, path)
        .await
        .map_err(|error| error.message.to_string())
}

#[tauri::command]
fn choose_file_path() -> Result<Option<String>, String> {
    if shared_staff::configured() {
        shared_staff::proof()?;
    } else {
        auth::require_signed_in_session()?;
    }
    picked_file_path_for_desktop()
}

#[tauri::command]
fn choose_folder_path() -> Result<Option<String>, String> {
    let access = auth::access_state()?;
    if access.configured && !access_is_local_admin(&access) {
        return Err("Sign in as the Townlight admin before choosing folders.".to_string());
    }
    picked_folder_path_for_desktop()
}

fn picked_save_path_for_desktop() -> Result<Option<String>, String> {
    if let Ok(path) = std::env::var("TOWNLIGHT_TEST_SAVE_PICKER_PATH") {
        let trimmed = path.trim();
        return Ok(if trimmed.is_empty() {
            None
        } else {
            Some(trimmed.to_string())
        });
    }

    #[cfg(target_os = "windows")]
    {
        Ok(rfd::FileDialog::new()
            .set_title("Save Townlight recovery key")
            .set_file_name("townlight-recovery-key.txt")
            .save_file()
            .map(|path| path.display().to_string()))
    }

    #[cfg(not(target_os = "windows"))]
    {
        Err("Saving the recovery key is only available in the Windows desktop app.".to_string())
    }
}

#[tauri::command]
fn choose_recovery_key_save_path() -> Result<Option<String>, String> {
    let access = auth::access_state()?;
    if access.configured && !access_is_local_admin(&access) {
        return Err("Sign in as the Townlight admin before saving a recovery key.".to_string());
    }
    picked_save_path_for_desktop()
}

fn export_backup_recovery_key_authorized(path: String) -> Result<Value, String> {
    auth::require_admin_session()?;
    supervisor::export_recovery_key_file(std::path::Path::new(&path))?;
    Ok(serde_json::json!({
        "accepted": true,
        "status": "Recovery key saved",
        "message": format!("The Townlight backup recovery key was saved to {path}."),
        "next_action": "Keep this file somewhere safe, off this PC. Without it, backups cannot be restored on a new PC."
    }))
}

#[tauri::command]
async fn export_backup_recovery_key(path: String) -> Result<Value, String> {
    tauri::async_runtime::spawn_blocking(move || export_backup_recovery_key_authorized(path))
        .await
        .map_err(|error| format!("Saving the recovery key could not complete: {error}"))?
}

fn restore_backup_with_recovery_key_authorized(
    backup_id: String,
    recovery_key_path: String,
) -> Result<SupervisorActionResult, String> {
    auth::require_admin_session()?;
    supervisor::restore_backup_with_recovery_key_file(
        &backup_id,
        std::path::Path::new(&recovery_key_path),
    )
}

#[tauri::command]
async fn restore_backup_with_recovery_key(
    backup_id: String,
    recovery_key_path: String,
) -> Result<SupervisorActionResult, String> {
    tauri::async_runtime::spawn_blocking(move || {
        restore_backup_with_recovery_key_authorized(backup_id, recovery_key_path)
    })
    .await
    .map_err(|error| format!("Restore with the recovery key could not complete: {error}"))?
}

#[tauri::command]
fn module_action(action: String, module_id: String) -> Result<ModuleActionResult, String> {
    let access = auth::access_state()?;
    if access.configured && !access_is_local_admin(&access) {
        return Err(
            "Sign in as the Townlight admin before changing installed modules.".to_string(),
        );
    }
    // Removal holds the exclusive lifecycle guard across validation, backup and
    // commit. Other module changes must not race that maintenance transaction.
    let _operation = if action != "remove-module" {
        Some(profile_gate::operation()?)
    } else {
        None
    };
    let previous_selection = module_registry::module_selection_state()?;
    let was_installed = previous_selection
        .installed_module_ids
        .iter()
        .any(|installed_id| installed_id == &module_id);
    let display_name = module_display_name(&module_id);
    let mut removal_backup_message = None;
    let selection = match action.as_str() {
        "enable-module" => module_registry::set_module_enabled(&module_id, true)?,
        "disable-module" => module_registry::set_module_enabled(&module_id, false)?,
        "install-module" => module_registry::set_module_installed(&module_id, true)?,
        "remove-module" => {
            if was_installed {
                let (selection, backup) = supervisor::remove_module_after_backup(&module_id)?;
                removal_backup_message = Some(backup.message);
                selection
            } else {
                previous_selection
            }
        }
        "update-module" => previous_selection,
        "open-module-exports" => {
            if !was_installed {
                return Err(format!(
                    "{display_name} is not installed in this local profile. Install it before opening its exports folder."
                ));
            }
            let Some((folder, _label)) = module_exports_folder(&module_id) else {
                return Err(format!(
                    "{display_name} does not have a module exports folder."
                ));
            };
            let path = local_paths::data_root().join("exports").join(folder);
            local_shell::open_local_folder(&path)?;
            previous_selection
        }
        _ => return Err(format!("Unsupported module action: {action}")),
    };
    let modules = module_summaries()?;
    let is_installed = selection
        .installed_module_ids
        .iter()
        .any(|installed_id| installed_id == &module_id);
    let is_enabled = selection
        .enabled_module_ids
        .iter()
        .any(|enabled_id| enabled_id == &module_id);
    let (status, message, next_action) = match action.as_str() {
        "enable-module" => (
            "Module enabled",
            format!("{display_name} is enabled in the local Townlight shell."),
            "Review the module list or continue city work.",
        ),
        "disable-module" => (
            "Module disabled",
            format!("{display_name} is disabled in the local Townlight shell. Its data remains installed and can be re-enabled."),
            "Review the module list or continue city work.",
        ),
        "install-module" if was_installed => (
            "Module already installed",
            format!("{display_name} is already installed in this local profile."),
            "Enable the module if it is disabled, or continue city work.",
        ),
        "install-module" => (
            "Module installed",
            format!("{display_name} is installed and enabled in this local profile."),
            "Review the module list or open the module work area.",
        ),
        "remove-module" if !was_installed => (
            "Module not installed",
            format!("{display_name} is not installed in this local profile."),
            "Choose an available module to install.",
        ),
        "remove-module" => (
            "Module removed",
            format!(
                "{display_name} is removed from the active local profile after a verified profile backup. Existing module data was not deleted and remains covered by profile backup/restore. {}",
                removal_backup_message
                    .as_deref()
                    .unwrap_or("The profile backup completed before removal.")
            ),
            "Install the module again if staff need this work area.",
        ),
        "update-module" => (
            "Module current",
            if is_installed {
                format!("{display_name} is already on the pinned version for this module manifest.")
            } else {
                format!("{display_name} is not installed; install it before checking updates.")
            },
            "Review module versions in Settings.",
        ),
        "open-module-exports" => {
            let (folder, label) =
                module_exports_folder(&module_id).expect("module export folder already checked");
            let path = local_paths::data_root().join("exports").join(folder);
            (
                "Module exports opened",
                format!(
                    "Opened the local {label} folder for {display_name}: {}",
                    path.display()
                ),
                "Use generated export files for clerk review, public records response, or local backup evidence.",
            )
        }
        _ => unreachable!("unsupported module action already returned"),
    };
    Ok(ModuleActionResult {
        accepted: true,
        action,
        status,
        message,
        next_action: if is_enabled || !matches!(status, "Module installed") {
            next_action
        } else {
            "Enable required dependencies before opening this module."
        },
        selection,
        modules,
    })
}

#[tauri::command]
fn get_city_work_state() -> Result<CityWorkState, String> {
    let access = auth::access_state()?;
    if access_is_signed_in(&access) {
        workflows::city_work_state()
    } else {
        workflows::public_city_work_state()
    }
}

/// Typed domain transport remains inactive until coherent profile activation.
/// Retired JSON municipal actions cannot substitute for that activation.
#[tauri::command]
async fn records_domain_request(
    request: domain_client::RecordsRequest,
) -> Result<Value, domain_client::DomainError> {
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| domain_client::DomainError::denied())?;
        return domain_client::execute(request, proof).await;
    }
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "create-records-request", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    require_enabled_city_modules("create-records-request", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    domain_client::execute(request, proof).await
}

#[tauri::command]
async fn records_public_request(
    request: domain_client::PublicRecordsRequest,
) -> Result<Value, domain_client::DomainError> {
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    require_enabled_city_modules("submit-public-records-request", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_public_proof().map_err(|_| domain_client::DomainError::denied())?;
    domain_client::execute_public(request, proof).await
}

#[tauri::command]
async fn access_domain_request(
    request: domain_client::AccessRequest,
) -> Result<Value, domain_client::DomainError> {
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "accessibility-review", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    require_enabled_city_modules("accessibility-review", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    domain_client::execute_access(request, proof).await
}

#[tauri::command]
async fn notice_domain_request(
    request: notice_client::NoticeRequest,
) -> Result<Value, domain_client::DomainError> {
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "townlight_notice-complete-checklist", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    if !module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?
        .enabled_module_ids
        .iter()
        .any(|id| id == "townlight_notice")
    {
        return Err(domain_client::DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    notice_client::execute(request, proof).await
}

#[tauri::command]
async fn suite_domain_request(
    request: domain_client::SuiteRequest,
) -> Result<Value, domain_client::DomainError> {
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "search-city-knowledge", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    require_enabled_city_modules("search-city-knowledge", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    domain_client::execute_suite(request, proof).await
}

#[tauri::command]
async fn meetings_domain_request(
    request: domain_client::MeetingsRequest,
) -> Result<Value, domain_client::DomainError> {
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| domain_client::DomainError::denied())?;
        return domain_client::execute_meetings(request, proof).await;
    }
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let profile_id = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?
        .profile_id;
    if !matches!(
        profile_id.as_str(),
        "meetings-beta"
            | "city-core"
            | "zoning-beta"
            | "planning-preview"
            | "permitting-preview"
            | "inspections-preview"
    ) {
        return Err(domain_client::DomainError::denied());
    }
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "create-meeting", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    require_enabled_city_modules("create-meeting", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    domain_client::execute_meetings(request, proof).await
}

#[tauri::command]
async fn code_domain_request(
    request: code_client::CodeRequest,
) -> Result<Value, domain_client::DomainError> {
    let _operation =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let profile_id = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?
        .profile_id;
    if !matches!(
        profile_id.as_str(),
        "city-core"
            | "zoning-beta"
            | "planning-preview"
            | "permitting-preview"
            | "inspections-preview"
    ) {
        return Err(domain_client::DomainError::denied());
    }
    let access =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    require_role_for_city_work(&access, "import-code-source", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    require_enabled_city_modules("import-code-source", None)
        .map_err(|_| domain_client::DomainError::denied())?;
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    code_client::execute(request, proof).await
}

#[tauri::command]
fn open_mail_sign_in(url: String) -> Result<(), String> {
    if shared_staff::configured() {
        return Err("Do the mailbox sign-in on the city host PC.".into());
    }
    local_shell::open_mail_sign_in_url(&url)
}

#[tauri::command]
async fn open_domain_exports(request: domain_files::OpenExports) -> Result<Value, String> {
    if shared_staff::configured() {
        let access = shared_staff::access_state().await;
        if request.folder.name() != "meetings"
            || !matches!(
                access.role.as_deref(),
                Some("local-admin" | "city-staff" | "clerk")
            )
        {
            return Err(
                "Sign in with a Meetings role to open files downloaded on this workstation.".into(),
            );
        }
        let message = tauri::async_runtime::spawn_blocking(move || {
            domain_files::open_exports(request.folder)
        })
        .await
        .map_err(|_| "Could not open the local Meetings exports folder.")??;
        return Ok(serde_json::json!({"message":message}));
    }
    let access = auth::require_signed_in_session()?;
    let payload = serde_json::json!({"folder":request.folder.name()});
    require_role_for_city_work(&access, "open-exports-folder", Some(&payload))?;
    require_enabled_city_modules("open-exports-folder", Some(&payload))?;
    let message =
        tauri::async_runtime::spawn_blocking(move || domain_files::open_exports(request.folder))
            .await
            .map_err(|_| "Could not open the local exports folder.".to_string())??;
    Ok(serde_json::json!({"message":message}))
}

#[tauri::command]
async fn zoning_domain_request(
    request: zoning_client::ZoningRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !selection
        .enabled_module_ids
        .iter()
        .any(|id| id == "townlight_zoning")
    {
        return Err(domain_client::DomainError::denied());
    }
    let session =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    let role = session.role.as_deref();
    if role != Some("local-admin") && role != Some("city-staff") {
        return Err(domain_client::DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())?;
    zoning_client::execute(request, proof, false).await
}

#[tauri::command]
async fn zoning_public_request(
    request: zoning_client::ZoningRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !selection
        .enabled_module_ids
        .iter()
        .any(|id| id == "townlight_zoning")
    {
        return Err(domain_client::DomainError::denied());
    }
    zoning_client::execute(request, String::new(), true).await
}

#[tauri::command]
async fn published_domain_request(
    request: published_client::PublishedRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !selection
        .enabled_module_ids
        .iter()
        .any(|id| id == request.module_id())
    {
        return Err(domain_client::DomainError::denied());
    }
    published_client::execute(request).await
}

fn planning_capability(staff: bool) -> Result<String, domain_client::DomainError> {
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !matches!(
        selection.profile_id.as_str(),
        "planning-preview" | "permitting-preview" | "inspections-preview"
    ) || !selection
        .enabled_module_ids
        .iter()
        .any(|id| id == "townlight_planning")
    {
        return Err(domain_client::DomainError::denied());
    }
    if !staff {
        return Ok(String::new());
    }
    let session =
        auth::require_signed_in_session().map_err(|_| domain_client::DomainError::denied())?;
    if !matches!(
        session.role.as_deref(),
        Some("local-admin") | Some("city-staff")
    ) {
        return Err(domain_client::DomainError::denied());
    }
    auth::domain_session_proof().map_err(|_| domain_client::DomainError::denied())
}

#[tauri::command]
async fn planning_domain_request(
    request: planning_client::PlanningRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    planning_client::execute(request, planning_capability(true)?, false).await
}

fn permitting_capability() -> Result<String, domain_client::DomainError> {
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !matches!(
        selection.profile_id.as_str(),
        "permitting-preview" | "inspections-preview"
    ) || !selection
        .enabled_module_ids
        .iter()
        .any(|id| id == "townlight_permitting")
    {
        return Err(domain_client::DomainError::denied());
    }
    planning_capability(true)
}

#[tauri::command]
async fn permitting_domain_request(
    request: permitting_client::PermittingRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    permitting_client::execute(request, permitting_capability()?).await
}

fn inspections_capability() -> Result<String, domain_client::DomainError> {
    let selection = module_registry::module_selection_state()
        .map_err(|_| domain_client::DomainError::denied())?;
    if !matches!(selection.profile_id.as_str(), "inspections-preview")
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_inspections")
    {
        return Err(domain_client::DomainError::denied());
    }
    planning_capability(true)
}

#[tauri::command]
async fn service_requests_request(
    request: service_requests_client::ServiceRequestsRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return service_requests_client::execute(request, proof).await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_311")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_311"))
        || (matches!(
            &request,
            service_requests_client::ServiceRequestsRequest::SaveCategory { .. }
        ) && !access_is_local_admin(&access))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    service_requests_client::execute(request, proof).await
}

#[tauri::command]
async fn communications_request(
    request: communications_client::CommunicationsRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return communications_client::execute(request, proof).await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_comms")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_comms"))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    communications_client::execute(request, proof).await
}

#[tauri::command]
async fn parks_request(
    request: parks_client::ParksRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return parks_client::execute(request, proof).await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_parks")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_parks"))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    parks_client::execute(request, proof).await
}

#[tauri::command]
async fn agent_access_request(
    request: agent_access_client::AgentAccessRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    // A staff workstation cannot manage agents. Only the city host can.
    if shared_staff::configured() {
        return Err(DomainError::denied());
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    if !access_is_local_admin(&access) {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    agent_access_client::execute(request, &proof).await
}

#[tauri::command]
async fn utilities_request(
    request: department_workpapers_client::UtilitiesRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return department_workpapers_client::execute_utilities(request, proof).await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_utilities")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_utilities"))
        || (matches!(
            &request,
            department_workpapers_client::UtilitiesRequest::RegisterPolicy { .. }
        ) && !access_is_local_admin(&access))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    department_workpapers_client::execute_utilities(request, proof).await
}

#[tauri::command]
async fn library_request(
    request: department_workpapers_client::PublicationRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return department_workpapers_client::execute_publication(
            department_workpapers_client::PublicationModule::Library,
            request,
            proof,
        )
        .await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_library")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_library"))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    department_workpapers_client::execute_publication(
        department_workpapers_client::PublicationModule::Library,
        request,
        proof,
    )
    .await
}

#[tauri::command]
async fn elections_request(
    request: department_workpapers_client::PublicationRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return department_workpapers_client::execute_publication(
            department_workpapers_client::PublicationModule::Elections,
            request,
            proof,
        )
        .await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_elections")
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, "townlight_elections"))
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    department_workpapers_client::execute_publication(
        department_workpapers_client::PublicationModule::Elections,
        request,
        proof,
    )
    .await
}

#[tauri::command]
async fn safety_request(
    request: department_workpapers_client::SafetyRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    if shared_staff::configured() {
        let proof = shared_staff::proof().map_err(|_| DomainError::denied())?;
        return department_workpapers_client::execute_safety(request, proof).await;
    }
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    if selection.profile_id != "inspections-preview"
        || !selection
            .enabled_module_ids
            .iter()
            .any(|id| id == "townlight_safety")
        || !access.role.as_deref().is_some_and(auth::role_allows_safety)
    {
        return Err(DomainError::denied());
    }
    let proof = auth::domain_session_proof().map_err(|_| DomainError::denied())?;
    department_workpapers_client::execute_safety(request, proof).await
}

#[tauri::command]
async fn municipal_staff_request(
    request: municipal_staff::StaffRequest,
) -> Result<Value, domain_client::DomainError> {
    use domain_client::DomainError;
    let _guard = profile_gate::operation().map_err(|_| DomainError::maintenance())?;
    let access = auth::require_signed_in_session().map_err(|_| DomainError::denied())?;
    let selection = module_registry::module_selection_state().map_err(|_| DomainError::denied())?;
    let (modules, grant, admin_only) = request.requirements();
    if selection.profile_id != "inspections-preview"
        || !modules
            .iter()
            .all(|id| selection.enabled_module_ids.iter().any(|item| item == id))
        || !access
            .role
            .as_deref()
            .is_some_and(|role| auth::role_allows_module(role, grant))
        || (admin_only && !access_is_local_admin(&access))
    {
        return Err(DomainError::denied());
    }
    request
        .execute(&auth::domain_session_proof().map_err(|_| DomainError::denied())?)
        .await
}

#[tauri::command]
async fn inspections_domain_request(
    request: inspections_client::InspectionsRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    inspections_client::execute(request, inspections_capability()?).await
}

#[tauri::command]
async fn permitting_pick_bundle() -> Result<Value, String> {
    permitting_capability().map_err(|_| "Sign in with an authorized Permitting account.")?;
    planning_pick_bundle().await
}

#[tauri::command]
async fn planning_public_request(
    request: planning_client::PlanningRequest,
) -> Result<Value, domain_client::DomainError> {
    let _guard =
        profile_gate::operation().map_err(|_| domain_client::DomainError::maintenance())?;
    planning_client::execute(request, planning_capability(false)?, true).await
}

#[tauri::command]
async fn planning_pick_bundle() -> Result<Value, String> {
    let _guard = profile_gate::operation().map_err(|_| "Profile maintenance in progress.")?;
    planning_capability(true).map_err(|_| "Sign in with an authorized Planning account.")?;
    tauri::async_runtime::spawn_blocking(|| {
        #[cfg(windows)]
        {
            use std::io::Read;
            let Some(path) = picked_file_path_for_desktop()? else {
                return Ok(Value::Null);
            };
            let mut file =
                std::fs::File::open(path).map_err(|_| "Could not read the selected bundle.")?;
            let mut bytes = Vec::new();
            file.by_ref()
                .take(36_000_001)
                .read_to_end(&mut bytes)
                .map_err(|_| "Could not read the bundle.")?;
            if bytes.len() > 36_000_000 {
                return Err("Bundle exceeds the local import limit.".into());
            }
            serde_json::from_slice(&bytes)
                .map_err(|_| "Choose a valid Planning JSON source bundle.".into())
        }
        #[cfg(not(windows))]
        {
            Err("Planning file picker requires Windows.".into())
        }
    })
    .await
    .map_err(|_| "Could not complete the source picker.".to_string())?
}

fn city_work_action_authorized(
    action: String,
    payload: Option<Value>,
) -> Result<CityWorkActionResult, String> {
    let mut payload = payload;
    let access = auth::access_state()?;
    let signed_in = access_is_signed_in(&access);
    let public_action = workflows::city_work_action_allows_public(&action);
    if action == "load-demo-town" && !access_is_local_admin(&access) {
        return Err(
            "Sign in with a Townlight admin account before loading demonstration data.".to_string(),
        );
    }
    if !signed_in {
        if !access.configured {
            return Err(
                "Finish first-run setup before public city workflows are available.".to_string(),
            );
        }
        if !public_action {
            auth::require_signed_in_session()?;
        }
        if action == "answer-code-question" {
            let mut public_payload = payload.unwrap_or_else(|| serde_json::json!({}));
            let Some(fields) = public_payload.as_object_mut() else {
                return Err("Public code questions must use a JSON object payload.".to_string());
            };
            fields.insert("publicOnly".to_string(), Value::Bool(true));
            payload = Some(public_payload);
        }
    } else {
        require_role_for_city_work(&access, &action, payload.as_ref())?;
    }
    require_enabled_city_modules(&action, payload.as_ref())?;
    if module_registry::module_selection_state()?.profile_id == "meetings-beta" {
        // This development profile has a single Python Meetings authority.
        // Unmigrated shared actions stay unavailable, never write old JSON.
        return Err("Use the typed Python product workflow in this Meetings candidate; legacy actions are unavailable.".into());
    }
    let mut result = workflows::city_work_action(&action, payload.as_ref())?;
    if action == "search-city-knowledge" {
        filter_search_results_for_enabled_modules(&mut result)?;
        filter_search_results_for_access(&mut result, &access);
        result.message = format!(
            "Local search completed across enabled modules with {} result(s).",
            result.search_results.len()
        );
    }
    if !signed_in
        && public_action
        && action != "lookup-public-records-request"
        && action != "add-public-records-message"
    {
        result.state = workflows::city_work_public_projection(&result.state);
    }
    Ok(result)
}

#[tauri::command]
async fn city_work_action(
    action: String,
    payload: Option<Value>,
) -> Result<CityWorkActionResult, String> {
    tauri::async_runtime::spawn_blocking(move || {
        catch_unwind(AssertUnwindSafe(|| {
            city_work_action_authorized(action, payload)
        }))
        .map_err(|_| {
            "City workflow action stopped unexpectedly. Restart Townlight and retry; if this repeats, use Repair from System Health."
                .to_string()
        })?
    })
    .await
    .map_err(|error| format!("City workflow action could not complete: {error}"))?
}

#[cfg_attr(mobile, tauri::mobile_entry_point)]
pub fn run() {
    let handler: fn(tauri::ipc::Invoke<tauri::Wry>) -> bool = tauri::generate_handler![
        get_app_state,
        get_model_state,
        model_action,
        preview_first_run_state,
        first_run_action,
        update_city_self_approval,
        auth_action,
        supervisor_action,
        station_action,
        choose_file_path,
        choose_folder_path,
        choose_recovery_key_save_path,
        export_backup_recovery_key,
        restore_backup_with_recovery_key,
        download_records_attachment,
        module_action,
        get_city_work_state,
        records_domain_request,
        records_public_request,
        access_domain_request,
        notice_domain_request,
        suite_domain_request,
        meetings_domain_request,
        code_domain_request,
        zoning_domain_request,
        zoning_public_request,
        published_domain_request,
        planning_domain_request,
        permitting_domain_request,
        inspections_domain_request,
        municipal_staff_request,
        service_requests_request,
        communications_request,
        agent_access_request,
        utilities_request,
        library_request,
        elections_request,
        safety_request,
        parks_request,
        permitting_pick_bundle,
        planning_public_request,
        planning_pick_bundle,
        open_mail_sign_in,
        open_domain_exports,
        city_work_action
    ];
    tauri::Builder::default()
        .setup(|_| {
            if !shared_staff::configured() {
                profile_identity::prepare().map_err(std::io::Error::other)?;
            }
            Ok(())
        })
        .plugin(tauri_plugin_single_instance::init(|app, _argv, _cwd| {
            // A second launch was attempted. Keep local data under one writer.
            use tauri::Manager;
            if let Some(window) = app.get_webview_window("main") {
                let _ = window.unminimize();
                let _ = window.show();
                let _ = window.set_focus();
            }
        }))
        .on_window_event(|window, event| {
            if let tauri::WindowEvent::CloseRequested { api, .. } = event {
                if !shared_staff::configured() && !shared_staff::hosting() {
                    close_window(window, api);
                }
            }
        })
        .invoke_handler(move |invoke| {
            if shared_staff::configured()
                && !matches!(
                    invoke.message.command(),
                    "get_app_state"
                        | "auth_action"
                        | "choose_file_path"
                        | "records_domain_request"
                        | "download_records_attachment"
                        | "meetings_domain_request"
                        | "service_requests_request"
                        | "communications_request"
                        | "utilities_request"
                        | "library_request"
                        | "elections_request"
                        | "safety_request"
                        | "parks_request"
                        | "open_mail_sign_in"
                        | "open_domain_exports"
                )
            {
                invoke
                    .resolver
                    .reject("Use the city host for this operation.");
                return true;
            }
            handler(invoke)
        })
        .run(tauri::generate_context!())
        .expect("failed to run Townlight desktop");
}

/// Stops the local services before the window closes. A running operation
/// refuses the stop, so the window then stays until that operation is done.
/// A second close does not wait.
fn close_window(window: &tauri::Window, api: &tauri::CloseRequestApi) {
    use std::sync::atomic::{AtomicBool, Ordering};
    static WAITING: AtomicBool = AtomicBool::new(false);
    if !profile_gate::busy() {
        let _ = supervisor::supervisor_action("stop", None);
        return;
    }
    if WAITING.swap(true, Ordering::AcqRel) {
        return;
    }
    api.prevent_close();
    let _ = window.set_title("Townlight - closes when the current work is done");
    let window = window.clone();
    std::thread::spawn(move || {
        profile_gate::wait_until_idle(|| {
            // Work that starts between the check and the stop is waited for too.
            supervisor::supervisor_action("stop", None).is_err() && profile_gate::busy()
        });
        let _ = window.destroy();
    });
}

fn main() {
    #[cfg(windows)]
    if let Some(code) = shared_staff::run_host_cli().or_else(shared_staff::run_client_cli) {
        std::process::exit(code);
    }
    match headless::startup_mode(std::env::args().skip(1)) {
        Ok(headless::StartupMode::Headless) => std::process::exit(headless::run_headless()),
        Ok(headless::StartupMode::Window) => run(),
        Err(error) => {
            eprintln!("{error}");
            std::process::exit(2);
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::env;
    use std::fs;
    use std::path::PathBuf;

    fn with_clean_first_run_state<T>(test: impl FnOnce(PathBuf) -> T) -> T {
        let _guard = first_run::test_env_lock().lock().expect("test env lock");
        let root = env::temp_dir().join(format!(
            "townlight-desktop-app-state-test-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&root);
        env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        let result = test(root.clone());
        env::remove_var("TOWNLIGHT_DESKTOP_STATE_DIR");
        let _ = fs::remove_dir_all(root);
        result
    }

    fn create_first_admin() {
        first_run::first_run_action("choose-location", Some("locations"), None)
            .expect("locations saved");
        let module_payload = serde_json::json!({ "profileId": "city-core" });
        first_run::first_run_action("select-modules", Some("modules"), Some(&module_payload))
            .expect("modules saved");
        let city_payload = serde_json::json!({
            "cityName": "Cedar Bend",
            "state": "CO",
            "timeZone": "America/Denver",
            "recordsContact": "records@example.gov",
            "clerkContact": "clerk@example.gov"
        });
        first_run::first_run_action(
            "create-city-profile",
            Some("city-profile"),
            Some(&city_payload),
        )
        .expect("city profile saved");
        let admin_payload = serde_json::json!({
            "adminName": "Alex Clerk",
            "adminEmail": "alex@example.gov",
            "adminPasscode": "correct horse battery staple"
        });
        let result =
            first_run::first_run_action("create-admin", Some("first-admin"), Some(&admin_payload))
                .expect("admin saved");
        assert!(result.accepted);
    }

    fn sign_in_as_first_admin() {
        let sign_in_payload = serde_json::json!({
            "email": "alex@example.gov",
            "passcode": "correct horse battery staple"
        });
        auth::auth_action("sign-in", Some(&sign_in_payload)).expect("admin signed in");
    }

    fn create_staff_user(name: &str, email: &str, role: &str, passcode: &str) {
        let payload = serde_json::json!({
            "userName": name,
            "userEmail": email,
            "userRole": role,
            "userPasscode": passcode
        });
        auth::auth_action("create-user", Some(&payload)).expect("staff user saved");
    }

    fn sign_in_as_user(email: &str, passcode: &str) {
        let payload = serde_json::json!({
            "email": email,
            "passcode": passcode
        });
        auth::auth_action("sign-in", Some(&payload)).expect("user signed in");
    }

    #[test]
    fn self_approval_update_requires_a_signed_in_local_admin() {
        with_clean_first_run_state(|_| {
            create_first_admin();

            let signed_out = update_city_self_approval_authorized("allow".to_string())
                .expect_err("a signed-out caller is refused");
            assert!(
                signed_out.contains("admin"),
                "unexpected refusal: {signed_out}"
            );

            sign_in_as_first_admin();
            let updated = update_city_self_approval_authorized("allow".to_string())
                .expect("local admin may change the rule");
            assert_eq!(updated.self_approval.as_deref(), Some("allow"));

            create_staff_user(
                "Casey Clerk",
                "casey@example.gov",
                "clerk",
                "clerk passcode 123",
            );
            auth::auth_action("sign-out", None).expect("admin signed out");
            sign_in_as_user("casey@example.gov", "clerk passcode 123");
            let refused = update_city_self_approval_authorized("prohibit".to_string())
                .expect_err("staff cannot change the rule");
            assert!(refused.contains("admin"), "unexpected refusal: {refused}");
        });
    }

    #[test]
    fn recovery_key_export_is_allowed_for_admin_and_refused_for_staff() {
        with_clean_first_run_state(|root| {
            let path = root.join("recovery.key");
            let unconfigured = export_backup_recovery_key_authorized(path.display().to_string());
            assert!(unconfigured.is_err(), "setup is required before export");

            create_first_admin();
            sign_in_as_first_admin();
            let saved = export_backup_recovery_key_authorized(path.display().to_string())
                .expect("local admin may save the recovery key");
            assert_eq!(saved["accepted"], true);
            assert!(path.is_file(), "recovery key file was written");
            let contents = fs::read_to_string(&path).expect("read recovery key");
            assert!(contents.starts_with("TOWNLIGHT-RECOVERY-KEY-V1"));

            create_staff_user(
                "Casey Clerk",
                "casey@example.gov",
                "clerk",
                "clerk passcode 123",
            );
            auth::auth_action("sign-out", None).expect("admin signed out");
            sign_in_as_user("casey@example.gov", "clerk passcode 123");
            let refused = export_backup_recovery_key_authorized(
                root.join("staff-recovery.key").display().to_string(),
            )
            .expect_err("staff cannot export the recovery key");
            assert!(refused.contains("admin"), "unexpected refusal: {refused}");

            auth::auth_action("sign-out", None).expect("staff signed out");
            sign_in_as_first_admin();
            let inside_backup = root.join("Backups").join("recovery.key");
            assert!(
                export_backup_recovery_key_authorized(inside_backup.display().to_string()).is_err(),
                "recovery key never lands in the backup folder"
            );
        });
    }

    #[test]
    fn records_beta_modules_are_reported_installed() {
        module_registry::validate_default_registry().expect("module registry contract validates");
        let modules = module_summaries().expect("module registry parses");
        for module_id in [
            "townlight_core",
            "townlight_records",
            "townlight_notice",
            "townlight_access",
        ] {
            let module = modules
                .iter()
                .find(|candidate| candidate.id == module_id)
                .expect("records-beta module exists");
            assert!(
                module.installed,
                "{module_id} should be installed in records-beta"
            );
        }
        for module_id in ["townlight_meetings", "townlight_code"] {
            let module = modules
                .iter()
                .find(|candidate| candidate.id == module_id)
                .expect("queued module exists");
            assert!(
                !module.installed,
                "{module_id} should not be installed in records-beta"
            );
        }
    }

    #[test]
    fn navigation_is_task_first() {
        let labels: Vec<&str> = navigation().into_iter().map(|item| item.label).collect();
        assert!(labels.contains(&"Meetings & Notices"));
        assert!(labels.contains(&"Records Requests"));
        assert!(labels.contains(&"Code & Ordinances"));
        assert!(!labels.contains(&"Docker"));
        assert!(!labels.contains(&"WSL"));
    }

    #[test]
    fn navigation_matches_frontend_fallback_state() {
        // The offline preview has no staff session or municipal runtime.
        // Keep the shared tabs in parity and require these tabs only in native navigation.
        let native_staff_ids = [
            "boards",
            "contracts",
            "procurement",
            "data",
            "budget",
            "grants",
            "service-requests",
            "communications",
            "parks",
            "utilities",
            "library",
            "elections",
            "safety",
        ];
        let main_js = include_str!("../../src/main.js");
        let start = main_js
            .find("navigation: [")
            .expect("fallbackState.navigation block");
        let end = main_js[start..]
            .find("].map(")
            .expect("end of fallbackState.navigation");
        let mut fallback_ids: Vec<&str> = main_js[start..start + end]
            .lines()
            .filter_map(|line| line.trim().strip_prefix("[\""))
            .map(|line| line.split('"').next().expect("fallback navigation id"))
            .collect();
        let native_ids: Vec<&str> = navigation().into_iter().map(|item| item.id).collect();

        for id in native_staff_ids {
            assert!(
                native_ids.contains(&id),
                "native staff tab `{id}` is missing"
            );
            assert!(
                !fallback_ids.contains(&id),
                "staff tab `{id}` is in the offline preview"
            );
        }

        let mut shared_native_ids: Vec<&str> = native_ids
            .into_iter()
            .filter(|id| !native_staff_ids.contains(id))
            .collect();
        shared_native_ids.sort_unstable();
        fallback_ids.sort_unstable();
        assert_eq!(shared_native_ids, fallback_ids);
    }

    #[test]
    fn app_state_reports_runtime_health_from_manifest() {
        with_clean_first_run_state(|_| {
            let state = app_state().expect("app state builds");
            assert!(state.health.iter().any(|item| item.id == "desktop-shell"));
            assert!(state.health.iter().any(|item| item.id == "postgres"));
            assert!(state.health.iter().any(|item| item.id == "model-runtime"));
        });
    }

    #[test]
    fn app_state_reports_model_readiness_contract() {
        with_clean_first_run_state(|_| {
            let state = app_state().expect("app state builds");
            assert_eq!(state.model.display_name, "Gemma 4 12B QAT Q4_0");
            assert_eq!(state.model.status, "Needs download");
            assert!(state.model.artifact.checksum_required);
            assert!(state
                .model
                .checks
                .iter()
                .any(|check| check.id == "checksum" && !check.ok));
        });
    }

    #[test]
    fn model_state_hides_local_path_without_admin_session() {
        with_clean_first_run_state(|_| {
            create_first_admin();

            let public_model = get_model_state().expect("model state");
            assert_eq!(
                public_model.artifact.local_path,
                "Sign in as Townlight admin to view the model file path."
            );

            sign_in_as_first_admin();
            let staff_model = get_model_state().expect("staff model state");
            assert!(staff_model
                .artifact
                .local_path
                .contains("gemma-4-12b-it-qat-q4_0.gguf"));
        });
    }

    #[test]
    fn model_actions_require_local_admin_session() {
        with_clean_first_run_state(|_| {
            let pre_admin_result = model_action_authorized("open-model-folder".to_string());
            assert!(pre_admin_result.is_err());
            assert!(pre_admin_result
                .err()
                .expect("pre-admin model action auth error")
                .contains("Create the first Townlight admin and sign in"));

            create_first_admin();

            let signed_out_result = model_action_authorized("open-model-folder".to_string());

            assert!(signed_out_result.is_err());
            assert!(signed_out_result
                .err()
                .expect("model action auth error")
                .contains("Sign in as the Townlight admin"));

            sign_in_as_first_admin();
            let signed_in_result = model_action_authorized("open-model-folder".to_string())
                .expect("model action allowed");
            assert!(signed_in_result.accepted);
        });
    }

    #[test]
    fn supervisor_command_wrapper_completes_backup_action() {
        with_clean_first_run_state(|root| {
            create_first_admin();
            sign_in_as_first_admin();

            let result =
                tauri::async_runtime::block_on(supervisor_action("backup".to_string(), None))
                    .expect("backup command returns through async wrapper");

            assert!(result.accepted);
            assert_eq!(result.status, "Backup complete");
            assert!(result.message.contains("backup-manifest.json"));
            assert!(fs::read_dir(root.join("Backups"))
                .expect("backup root exists")
                .any(|entry| entry
                    .expect("backup entry")
                    .path()
                    .join("backup-manifest.json")
                    .is_file()));
        });
    }

    #[test]
    fn module_actions_require_admin_after_first_admin_exists() {
        with_clean_first_run_state(|root| {
            create_first_admin();

            let signed_out_result =
                module_action("disable-module".to_string(), "townlight_code".to_string());

            assert!(signed_out_result.is_err());
            assert!(signed_out_result
                .err()
                .expect("module action auth error")
                .contains("Sign in as the Townlight admin"));

            sign_in_as_first_admin();
            let disabled =
                module_action("disable-module".to_string(), "townlight_code".to_string())
                    .expect("module disable allowed");
            assert!(disabled.accepted);
            assert_eq!(disabled.status, "Module disabled");
            assert!(disabled
                .selection
                .installed_module_ids
                .iter()
                .any(|module_id| module_id == "townlight_code"));
            assert!(!disabled
                .selection
                .enabled_module_ids
                .iter()
                .any(|module_id| module_id == "townlight_code"));
            assert!(disabled
                .modules
                .iter()
                .any(|module| module.id == "townlight_code"
                    && module.installed
                    && !module.enabled));

            let enabled = module_action("enable-module".to_string(), "townlight_code".to_string())
                .expect("module enable allowed");
            assert!(enabled
                .selection
                .enabled_module_ids
                .iter()
                .any(|module_id| module_id == "townlight_code"));

            let current = module_action("update-module".to_string(), "townlight_code".to_string())
                .expect("module update check allowed");
            assert_eq!(current.status, "Module current");
            assert!(current.message.contains("pinned version"));

            let opened_exports = module_action(
                "open-module-exports".to_string(),
                "townlight_code".to_string(),
            )
            .expect("module exports open");
            assert_eq!(opened_exports.status, "Module exports opened");
            assert!(opened_exports.message.contains("code exports"));
            assert!(root.join("Data").join("exports").join("code").is_dir());

            let removed = module_action("remove-module".to_string(), "townlight_code".to_string())
                .expect("module remove allowed");
            assert_eq!(removed.status, "Module removed");
            assert!(removed.message.contains("verified profile backup"));
            assert!(removed.message.contains("was not deleted"));
            assert!(!removed
                .selection
                .installed_module_ids
                .iter()
                .any(|module_id| module_id == "townlight_code"));
            let backup_count = fs::read_dir(root.join("Backups"))
                .expect("backup root exists")
                .filter(|entry| {
                    entry
                        .as_ref()
                        .map(|entry| entry.path().join("backup-manifest.json").is_file())
                        .unwrap_or(false)
                })
                .count();
            assert_eq!(backup_count, 1);

            let removed_exports = module_action(
                "open-module-exports".to_string(),
                "townlight_code".to_string(),
            );
            assert!(removed_exports.is_err());
            assert!(removed_exports
                .err()
                .expect("removed module export error")
                .contains("is not installed in this local profile"));

            let installed =
                module_action("install-module".to_string(), "townlight_code".to_string())
                    .expect("module install allowed");
            assert_eq!(installed.status, "Module installed");
            assert!(installed
                .selection
                .enabled_module_ids
                .iter()
                .any(|module_id| module_id == "townlight_code"));
        });
    }

    #[test]
    fn choose_file_path_requires_signed_in_staff_and_uses_native_picker_result() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            env::set_var(
                "TOWNLIGHT_TEST_FILE_PICKER_PATH",
                r"C:\City\Records\packet.pdf",
            );
            let signed_out = choose_file_path();
            env::remove_var("TOWNLIGHT_TEST_FILE_PICKER_PATH");
            assert!(signed_out.is_err());

            sign_in_as_first_admin();
            env::set_var(
                "TOWNLIGHT_TEST_FILE_PICKER_PATH",
                r"C:\City\Records\packet.pdf",
            );
            let picked = choose_file_path().expect("signed-in file picker");
            env::remove_var("TOWNLIGHT_TEST_FILE_PICKER_PATH");

            assert_eq!(picked.as_deref(), Some(r"C:\City\Records\packet.pdf"));
        });
    }

    #[test]
    fn choose_folder_path_allows_first_run_then_requires_local_admin() {
        with_clean_first_run_state(|_| {
            env::set_var(
                "TOWNLIGHT_TEST_FOLDER_PICKER_PATH",
                r"C:\City\TownlightData",
            );
            let first_run_folder = choose_folder_path().expect("pre-admin folder picker");
            env::remove_var("TOWNLIGHT_TEST_FOLDER_PICKER_PATH");
            assert_eq!(first_run_folder.as_deref(), Some(r"C:\City\TownlightData"));

            create_first_admin();
            env::set_var(
                "TOWNLIGHT_TEST_FOLDER_PICKER_PATH",
                r"C:\City\TownlightBackups",
            );
            let signed_out = choose_folder_path();
            env::remove_var("TOWNLIGHT_TEST_FOLDER_PICKER_PATH");
            assert!(signed_out.is_err());

            sign_in_as_first_admin();
            env::set_var(
                "TOWNLIGHT_TEST_FOLDER_PICKER_PATH",
                r"C:\City\TownlightBackups",
            );
            let picked = choose_folder_path().expect("admin folder picker");
            env::remove_var("TOWNLIGHT_TEST_FOLDER_PICKER_PATH");

            assert_eq!(picked.as_deref(), Some(r"C:\City\TownlightBackups"));
        });
    }

    #[test]
    fn staff_user_roles_gate_city_work_modules() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();
            create_staff_user(
                "Riley Records",
                "riley@example.gov",
                "records-staff",
                "records passcode 123",
            );
            create_staff_user(
                "Casey Clerk",
                "casey@example.gov",
                "clerk",
                "clerk passcode 123",
            );
            create_staff_user(
                "Jordan Code",
                "jordan@example.gov",
                "code-staff",
                "code passcode 123",
            );
            auth::auth_action("sign-out", None).expect("admin signed out");

            sign_in_as_user("riley@example.gov", "records passcode 123");
            let records_payload = serde_json::json!({
                "requester": "Alex Rivera",
                "summary": "Emails about park contract",
                "deadline": "2026-07-10"
            });
            assert!(require_role_for_city_work(
                &auth::access_state().unwrap(),
                "create-records-request",
                Some(&records_payload)
            )
            .is_ok());
            let meeting_body = serde_json::json!({
                "meetingBodyName": "City Council",
                "meetingBodyType": "legislative",
                "meetingBodyStatutoryBasis": "City Charter Section 2.1",
                "meetingBodyCadence": "Third Wednesday",
                "meetingBodyDefaultNoticeDays": "3",
                "meetingBodyQuorumRule": "majority of seated members"
            });
            let records_error = match city_work_action_authorized(
                "create-meeting-body".to_string(),
                Some(meeting_body.clone()),
            ) {
                Ok(_) => panic!("records staff cannot create meeting body"),
                Err(error) => error,
            };
            assert!(records_error.contains("not allowed"));
            auth::auth_action("sign-out", None).expect("records staff signed out");

            sign_in_as_user("casey@example.gov", "clerk passcode 123");
            assert!(require_role_for_city_work(
                &auth::access_state().unwrap(),
                "create-meeting-body",
                Some(&meeting_body)
            )
            .is_ok());
            let clerk_error = match city_work_action_authorized(
                "create-records-request".to_string(),
                Some(records_payload),
            ) {
                Ok(_) => panic!("clerk cannot create records request"),
                Err(error) => error,
            };
            assert!(clerk_error.contains("not allowed"));
            auth::auth_action("sign-out", None).expect("clerk signed out");

            sign_in_as_user("jordan@example.gov", "code passcode 123");
            let code_payload = serde_json::json!({
                "title": "Noise Ordinance",
                "citation": "CMC 8.12",
                "body": "Quiet hours begin at 10 PM.",
                "importedBy": "Deputy Clerk"
            });
            assert!(require_role_for_city_work(
                &auth::access_state().unwrap(),
                "import-code-source",
                Some(&code_payload)
            )
            .is_ok());
            let code_error = match city_work_action_authorized(
                "create-records-request".to_string(),
                Some(serde_json::json!({
                    "requester": "Blake Chen",
                    "summary": "Permit logs",
                    "deadline": "2026-07-12"
                })),
            ) {
                Ok(_) => panic!("code staff cannot create records request"),
                Err(error) => error,
            };
            assert!(code_error.contains("not allowed"));
        });
    }

    #[test]
    fn only_local_admin_can_load_demo_town() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();
            create_staff_user(
                "Riley Records",
                "riley@example.gov",
                "records-staff",
                "records passcode 123",
            );
            auth::auth_action("sign-out", None).expect("admin signed out");
            sign_in_as_user("riley@example.gov", "records passcode 123");

            let error = city_work_action_authorized("load-demo-town".to_string(), None)
                .err()
                .expect("records staff must not load a demo town");
            assert!(error.contains("Townlight admin"));
            assert!(workflows::city_work_state()
                .expect("city state remains readable")
                .demo_fixture
                .is_none());
        });
    }

    #[test]
    fn disabled_modules_block_owned_city_work_actions() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();
            module_action("disable-module".to_string(), "townlight_code".to_string())
                .expect("townlight_code disabled");

            let code_payload = serde_json::json!({
                "title": "Backyard Chicken Rules",
                "citation": "CMC 6.16.040",
                "body": "Backyard chickens are allowed with a coop permit."
            });
            let result =
                city_work_action_authorized("import-code-source".to_string(), Some(code_payload));

            assert!(result.is_err());
            assert!(result
                .err()
                .expect("disabled module error")
                .contains("Townlight Code is not enabled"));
        });
    }

    #[test]
    fn townlight_access_only_profile_can_still_reach_search_city_knowledge() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();
            for m in [
                "townlight_code",
                "townlight_notice",
                "townlight_meetings",
                "townlight_records",
            ] {
                module_action("disable-module".to_string(), m.to_string()).unwrap();
            }
            require_enabled_city_modules("search-city-knowledge", None)
                .expect("search-city-knowledge should remain enabled");
            let err = city_work_action_authorized(
                "search-city-knowledge".into(),
                Some(serde_json::json!({"query": "water"})),
            )
            .err()
            .unwrap();
            assert!(err.contains("retired"));
        });
    }

    #[test]
    fn disabled_modules_are_filtered_from_cross_module_search() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();
            module_action("disable-module".to_string(), "townlight_code".to_string()).unwrap();
            let mut result = CityWorkActionResult {
                accepted: true,
                action: "search-city-knowledge".into(),
                status: "Saved".into(),
                message: String::new(),
                next_action: String::new(),
                state: CityWorkState::default(),
                search_results: vec![workflows::SearchResult {
                    module_id: "townlight_code".into(),
                    record_id: "synthetic".into(),
                    title: "Synthetic".into(),
                    snippet: String::new(),
                    citation: String::new(),
                    status: "draft".into(),
                }],
                next_steps: vec![],
                disclaimer: String::new(),
            };
            filter_search_results_for_enabled_modules(&mut result).unwrap();
            assert!(result.search_results.is_empty());
        });
    }

    #[test]
    fn first_run_setup_actions_require_admin_after_first_admin_exists() {
        with_clean_first_run_state(|_| {
            create_first_admin();

            let city_payload = serde_json::json!({
                "cityName": "Cedar Bend",
                "state": "CO",
                "timeZone": "America/Denver",
                "recordsContact": "records@example.gov",
                "clerkContact": "clerk@example.gov"
            });
            let signed_out_profile_result = first_run_action_authorized(
                "create-city-profile".to_string(),
                Some("city-profile".to_string()),
                Some(city_payload),
            );
            assert!(signed_out_profile_result.is_err());
            assert!(signed_out_profile_result
                .err()
                .expect("first-run profile auth error")
                .contains("Sign in as the Townlight admin"));

            let signed_out_model_result = first_run_action_authorized(
                "download-model".to_string(),
                Some("model".to_string()),
                None,
            );
            assert!(signed_out_model_result.is_err());
            assert!(signed_out_model_result
                .err()
                .expect("first-run model auth error")
                .contains("Sign in as the Townlight admin"));

            let signed_out_result = first_run_action_authorized("backup".to_string(), None, None);
            let signed_out_deferral = first_run_action_authorized(
                "defer-model".to_string(),
                Some("model".to_string()),
                None,
            );
            assert!(signed_out_deferral.is_err());

            assert!(signed_out_result.is_err());
            assert!(signed_out_result
                .err()
                .expect("first-run lifecycle auth error")
                .contains("Sign in as the Townlight admin"));

            sign_in_as_first_admin();
            let signed_in_result = first_run_action_authorized("backup".to_string(), None, None)
                .expect("backup allowed");
            assert!(signed_in_result.accepted);
            assert_eq!(signed_in_result.action, "backup");
        });
    }

    #[test]
    fn first_run_setup_actions_can_bootstrap_before_admin_exists() {
        with_clean_first_run_state(|_| {
            first_run_action_authorized(
                "choose-location".to_string(),
                Some("locations".to_string()),
                None,
            )
            .expect("locations can bootstrap before admin exists");
            let module_payload = serde_json::json!({ "profileId": "city-core" });
            first_run_action_authorized(
                "select-modules".to_string(),
                Some("modules".to_string()),
                Some(module_payload),
            )
            .expect("module selection can bootstrap before admin exists");
            let city_payload = serde_json::json!({
                "cityName": "Cedar Bend",
                "state": "CO",
                "timeZone": "America/Denver",
                "recordsContact": "records@example.gov",
                "clerkContact": "clerk@example.gov"
            });
            let city_result = first_run_action_authorized(
                "create-city-profile".to_string(),
                Some("city-profile".to_string()),
                Some(city_payload),
            )
            .expect("city profile can bootstrap before admin exists");
            assert!(city_result.accepted);

            let admin_payload = serde_json::json!({
                "adminName": "Alex Clerk",
                "adminEmail": "alex@example.gov",
                "adminPasscode": "correct horse battery staple"
            });
            let admin_result = first_run_action_authorized(
                "create-admin".to_string(),
                Some("first-admin".to_string()),
                Some(admin_payload),
            )
            .expect("first admin can bootstrap local access");
            assert!(admin_result.accepted);
            assert!(admin_result.next_action.contains("Sign in"));
        });
    }

    #[test]
    fn app_state_reports_first_run_setup_contract() {
        with_clean_first_run_state(|_| {
            let state = app_state().expect("app state builds");
            assert_eq!(state.first_run.status, "Needs setup");
            assert_eq!(
                state.first_run.current_step_id.as_deref(),
                Some("locations")
            );
            assert!(state.first_run.local_only);
        });
    }

    #[test]
    fn app_state_reports_saved_city_profile_and_first_admin() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            sign_in_as_first_admin();

            let state = app_state().expect("app state");

            let profile = state.city_profile.expect("city profile");
            assert_eq!(profile.city_name, "Cedar Bend");
            assert_eq!(profile.records_contact, "records@example.gov");
            assert_eq!(state.users.len(), 1);
            assert_eq!(state.users[0].email, "alex@example.gov");
            assert_eq!(state.users[0].role, "local-admin");
        });
    }

    #[test]
    fn app_state_reports_module_selection_profile() {
        with_clean_first_run_state(|_| {
            module_registry::persist_profile_selection("city-core")
                .expect("module selection persists");
            let state = app_state().expect("app state");
            assert_eq!(state.module_selection.profile_id, "city-core");
            assert_eq!(state.module_selection.installed_module_ids.len(), 6);
            assert!(state
                .module_profiles
                .iter()
                .any(|profile| profile.id == "city-core" && profile.selected));
            assert!(state
                .modules
                .iter()
                .filter(|module| module.installed)
                .all(|module| !module.proof_required.is_empty()));
        });
    }

    #[test]
    fn app_state_reports_local_city_work_state() {
        with_clean_first_run_state(|_| {
            let state = app_state().expect("app state builds");
            assert_eq!(state.city_work.meetings.len(), 0);
            assert_eq!(state.city_work.records_requests.len(), 0);
            assert_eq!(state.city_work.code_sources.len(), 0);
        });
    }

    #[test]
    fn unauthenticated_city_work_state_is_public_projection() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            let mut raw = serde_json::to_value(CityWorkState::default()).unwrap();
            raw["records_requests"] = serde_json::json!([{"id":"old","requester":"Synthetic","summary":"Private","deadline":"2026-11-01","status":"received","requester_contact":"private@example.invalid","created_at_unix_seconds":1},
                {"id":"released","requester":"Fictional neighbor","summary":"Neighbor words","deadline":"2026-11-01","status":"fulfilled","public_tracking_number":"REQ-0002","created_at_unix_seconds":1,"fulfilled_at_unix_seconds":2}]);
            raw["publication_events"] = serde_json::json!([
                {"id":"p1","source_module":"townlight_records","source_record_id":"released","record_type":"records-response","public_payload":"Neighbor words","payload_hash":"aa","published_at_unix_seconds":2},
                {"id":"p2","source_module":"townlight_meetings","source_record_id":"m1","record_type":"meeting","public_payload":"Agenda","payload_hash":"bb","published_at_unix_seconds":2}]);
            let path = local_paths::data_root().join("workflows/city-work.json");
            std::fs::create_dir_all(path.parent().unwrap()).unwrap();
            let original = serde_json::to_vec(&raw).unwrap();
            std::fs::write(&path, &original).unwrap();
            let public = get_city_work_state().expect("...");
            assert!(public.records_requests.is_empty());
            assert_eq!(public.publication_events.len(), 1);
            let answer = serde_json::to_string(&public).unwrap();
            for private in [
                "Fictional neighbor",
                "Neighbor words",
                "REQ-0002",
                "released",
            ] {
                assert!(!answer.contains(private), "{private}");
            }
            let state = app_state().expect("...");
            assert!(state.users.is_empty());
            assert!(state.health.iter().all(|item| item.admin_detail.is_empty()));
            sign_in_as_first_admin();
            let admin = get_city_work_state().expect("...");
            assert_eq!(admin.records_requests.len(), 2);
            assert_eq!(
                admin.records_requests[0].requester_contact,
                "private@example.invalid"
            );
            assert_eq!(std::fs::read(&path).unwrap(), original);
        });
    }

    #[test]
    fn public_city_work_actions_require_first_run_owner() {
        with_clean_first_run_state(|_| {
            let public_payload = serde_json::json!({
                "requester": "Riley Resident",
                "requesterContact": "riley@example.org",
                "summary": "Please provide the current council packet."
            });
            let result = city_work_action_authorized(
                "submit-public-records-request".to_string(),
                Some(public_payload),
            );

            assert!(result.is_err());
            assert!(result
                .err()
                .expect("setup error")
                .contains("Finish first-run setup"));
        });
    }

    #[test]
    fn public_city_work_actions_do_not_require_admin_session() {
        with_clean_first_run_state(|_| {
            create_first_admin();
            for action in [
                "submit-public-records-request",
                "lookup-public-records-request",
            ] {
                let err = city_work_action_authorized(action.to_string(), None)
                    .err()
                    .unwrap_or_else(|| panic!("expected retired error for {action}"));
                assert!(format!("{err:?}").contains("retired"), "{action}: {err:?}");
            }
            let err = city_work_action_authorized("create-records-request".to_string(), None)
                .err()
                .unwrap_or_else(|| panic!("expected sign-in error"));
            assert!(
                err.contains("Sign in with a staff or Townlight admin account"),
                "{err:?}"
            );
        });
    }
}
