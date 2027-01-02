use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::env;
use std::fs::{self, OpenOptions};
use std::io::{Read, Write};
use std::net::{TcpStream, ToSocketAddrs};
use std::path::{Path, PathBuf};
use std::process::{Command, Stdio};
use std::thread;
use std::time::{Duration, Instant, SystemTime, UNIX_EPOCH};

use crate::backup_crypto::{self, BackupKey};
use crate::local_paths;

const RUNTIME_MANIFEST_JSON: &str = include_str!("../../runtime/windows-local-runtime.json");
const RUNTIME_PAYLOADS_JSON: &str = include_str!("../../runtime/windows-runtime-payloads.json");
const REQUIRED_ACTIONS: [&str; 12] = [
    "install",
    "start",
    "stop",
    "health",
    "repair",
    "logs",
    "support-bundle",
    "backup",
    "open-backup-folder",
    "restore",
    "uninstall",
    "open-windows-uninstall",
];
const LOCAL_DB_NAME: &str = "townlight";
const LOCAL_DB_USER: &str = "townlight";
const LOCAL_DB_PORT: u16 = 15432;
const PROFILE_REPLACE_ATTEMPTS: usize = 12;
const PROFILE_REPLACE_RETRY_DELAY: Duration = Duration::from_millis(750);
const SERVICE_COMMAND_TIMEOUT: Duration = Duration::from_secs(60);
// First-run initdb must finish syncing the new cluster to disk before returning.
const POSTGRES_INITIALIZATION_TIMEOUT: Duration = Duration::from_secs(300);
// Cold schema initialization imports and upgrades several packaged modules.
// Keep short utility budgets separate from this bounded migration process.
const MIGRATION_COMMAND_TIMEOUT: Duration = Duration::from_secs(300);

// Resolve a Windows system binary to its absolute path under %SystemRoot% instead of
// relying on PATH lookup. CreateProcess searches the app dir and CWD before System32,
// so spawning system binaries by bare name is a PATH/CWD-hijack vector.
#[cfg(windows)]
fn system32_exe(relative: &str) -> PathBuf {
    let system_root = env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".to_string());
    let mut path = PathBuf::from(system_root);
    path.push("System32");
    for part in relative.split('\\') {
        path.push(part);
    }
    path
}

// Non-Windows builds keep the bare name so Linux/macOS behavior is unchanged.
#[cfg(not(windows))]
fn system32_exe(relative: &str) -> PathBuf {
    PathBuf::from(relative.rsplit('\\').next().unwrap_or(relative))
}

#[derive(Deserialize)]
struct OperatorPath {
    requires_docker: bool,
    requires_wsl: bool,
    requires_terminal: bool,
}

#[derive(Deserialize)]
struct RuntimeManifest {
    schema_version: u16,
    profile: String,
    local_only: bool,
    operator_path: OperatorPath,
    lifecycle_actions: Vec<String>,
    services: Vec<ServiceDefinition>,
}

#[derive(Deserialize)]
struct RuntimePayloadManifest {
    schema_version: u16,
    profile: String,
    local_only: bool,
    payload_root: String,
    install_root: String,
    payloads: Vec<RuntimePayloadDefinition>,
}

#[derive(Deserialize)]
struct RuntimePayloadDefinition {
    id: String,
    label: String,
    services: Vec<String>,
    source_dir: String,
    destination_dir: String,
    required_files: Vec<String>,
    #[serde(default)]
    profile_required_files: std::collections::HashMap<String, Vec<String>>,
}

#[derive(Deserialize)]
struct RuntimePayloadLock {
    schema_version: u16,
    profile: String,
    payloads: Vec<RuntimePayloadLockEntry>,
}

#[derive(Deserialize)]
struct RuntimePayloadLockEntry {
    id: String,
    source_dir: String,
    required_files: Vec<RuntimePayloadLockFile>,
}

#[derive(Deserialize)]
struct RuntimePayloadLockFile {
    path: String,
    size_bytes: u64,
    sha256: String,
}

#[derive(Deserialize)]
struct ServiceDefinition {
    id: String,
    label: String,
    admin_label: String,
    kind: String,
    required: bool,
    binary: String,
    args: Vec<String>,
    health: HealthDefinition,
    log_path: String,
    next_action: String,
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "kebab-case")]
enum HealthDefinition {
    Tcp { host: String, port: u16 },
    Http { endpoint: String },
    Supervisor { service: String },
    Filesystem { path: String },
}

#[derive(Serialize)]
pub struct RuntimeHealthItem {
    pub id: String,
    pub label: String,
    pub ok: bool,
    pub status: &'static str,
    pub message: String,
    pub next_action: String,
    pub admin_detail: String,
    pub actionable: bool,
}

#[derive(Serialize)]
pub struct SupervisorActionResult {
    pub accepted: bool,
    pub action: String,
    pub service_id: Option<String>,
    pub status: &'static str,
    pub message: String,
    pub next_action: String,
}

#[derive(Deserialize, Serialize, Default)]
struct RuntimeState {
    services: Vec<ServiceRuntimeState>,
    last_action: Option<String>,
    last_updated_unix_seconds: u64,
}

#[derive(Deserialize, Serialize, Clone)]
struct ServiceRuntimeState {
    id: String,
    installed: bool,
    pid: Option<u32>,
    last_action: Option<String>,
    last_updated_unix_seconds: u64,
}

#[derive(Deserialize, Serialize, Clone, Debug, Eq, PartialEq)]
struct BackupFileEntry {
    path: String,
    size_bytes: u64,
    sha256: String,
}

#[derive(Deserialize, Serialize, Clone, Debug, Eq, PartialEq)]
struct SkippedBackupFileEntry {
    path: String,
    reason: String,
}

#[derive(Deserialize, Serialize, Clone)]
struct BackupManifest {
    schema_version: u16,
    /// Backup format version. 1 = plaintext (historical backups),
    /// 2 = AES-256-GCM without path binding (never shipped),
    /// 3 = AES-256-GCM bound to each file path plus an authenticated manifest.
    #[serde(default = "backup_format_version_one")]
    version: u16,
    #[serde(default)]
    key_id: Option<String>,
    /// HMAC-SHA256 over this manifest with this field empty, keyed by a MAC key
    /// derived from the backup key. Version 3 requires it.
    #[serde(default, skip_serializing_if = "Option::is_none")]
    manifest_mac: Option<String>,
    kind: String,
    created_unix_seconds: u64,
    source_root: String,
    data_source: String,
    config_source: String,
    backup_root: String,
    contains_data: bool,
    contains_config: bool,
    file_count: usize,
    files: Vec<BackupFileEntry>,
    #[serde(default)]
    skipped_files: Vec<SkippedBackupFileEntry>,
    #[serde(default)]
    database_consistency: Option<String>,
}

#[derive(Clone, Copy)]
struct BackupOptions {
    include_model_cache: bool,
}

impl Default for BackupOptions {
    fn default() -> Self {
        Self {
            include_model_cache: true,
        }
    }
}

#[derive(Clone, Copy, Default)]
struct RestoreProfileOptions {
    skip_source_model_cache: bool,
    preserve_destination_model_cache: bool,
    /// Never copy a legacy backup's secrets folder over the live install.
    skip_source_secrets: bool,
    /// Keep the live (per-install) secrets folder when swapping the config dir
    /// from a backup, so the local database password survives a restore.
    preserve_destination_secrets: bool,
}

#[derive(Serialize)]
struct SupportBundleManifest {
    schema_version: u16,
    kind: String,
    created_unix_seconds: u64,
    source_root: String,
    data_source: String,
    backup_root: String,
    selected_services: Vec<String>,
    file_count: usize,
    files: Vec<BackupFileEntry>,
    skipped_files: Vec<SkippedBackupFileEntry>,
}

fn parse_manifest() -> Result<RuntimeManifest, String> {
    serde_json::from_str(RUNTIME_MANIFEST_JSON)
        .map_err(|error| format!("Could not parse Windows runtime manifest: {error}"))
}

fn parse_payload_manifest() -> Result<RuntimePayloadManifest, String> {
    payload_manifest_for_profile(&crate::module_registry::module_selection_state()?.profile_id)
}

fn payload_manifest_for_profile(profile: &str) -> Result<RuntimePayloadManifest, String> {
    let mut manifest: RuntimePayloadManifest = serde_json::from_str(RUNTIME_PAYLOADS_JSON)
        .map_err(|error| format!("Could not parse Windows runtime payload manifest: {error}"))?;
    for payload in &mut manifest.payloads {
        if let Some(files) = payload.profile_required_files.get(profile) {
            for file in files {
                if !payload.required_files.contains(file) {
                    payload.required_files.push(file.clone());
                }
            }
        }
    }
    Ok(manifest)
}

pub fn prepare_planning_selection() -> Result<crate::module_registry::ModuleSelectionState, String>
{
    prepare_candidate_selection("planning-preview")
}

pub fn prepare_permitting_selection() -> Result<crate::module_registry::ModuleSelectionState, String>
{
    prepare_candidate_selection("permitting-preview")
}

pub fn prepare_inspections_selection(
) -> Result<crate::module_registry::ModuleSelectionState, String> {
    prepare_candidate_selection("inspections-preview")
}

fn prepare_candidate_selection(
    profile: &str,
) -> Result<crate::module_registry::ModuleSelectionState, String> {
    let _lifecycle = crate::profile_gate::lifecycle()?;
    if crate::module_registry::module_selection_state()?.profile_id == profile {
        return crate::module_registry::module_selection_state();
    }
    // Verify the selected development payload before stopping services or changing
    // a profile. An old signed 1.4 payload must never activate this composition.
    let payloads = payload_manifest_for_profile(profile)?;
    for payload in &payloads.payloads {
        let (root, source) = first_payload_source(payload)
            .ok_or_else(|| "The matching Planning development payload is missing.".to_string())?;
        verify_payload_files_against_lock(payload, &root, &source)?;
    }
    stop_data_writers_for_snapshot()?;
    let backup = create_backup(&format!("pre-{profile}"))?;
    verified_backup_manifest(&backup)?;
    crate::atomic_io::atomic_write_json(
        &config_dir().join(format!("{profile}-activation.json")),
        &serde_json::json!({
            "schema_version":1, "profile":profile, "phase":"backed-up-before-migration",
            "backup_path":backup, "recovery":"Restore the coherent profile backup; do not drop or downgrade schemas."
        }),
    )?;
    crate::module_registry::persist_profile_selection(profile)
}

fn validate_manifest(manifest: &RuntimeManifest) -> Result<(), String> {
    if manifest.schema_version != 1 {
        return Err(format!(
            "Unsupported Windows runtime manifest schema {}",
            manifest.schema_version
        ));
    }
    if manifest.profile != "windows-local-1.0" {
        return Err("Windows runtime manifest profile must be windows-local-1.0".to_string());
    }
    if !manifest.local_only {
        return Err("Windows runtime manifest must be local-only".to_string());
    }
    if manifest.operator_path.requires_docker
        || manifest.operator_path.requires_wsl
        || manifest.operator_path.requires_terminal
    {
        return Err("Windows operator path cannot require developer tooling".to_string());
    }
    for action in REQUIRED_ACTIONS {
        if !manifest
            .lifecycle_actions
            .iter()
            .any(|candidate| candidate == action)
        {
            return Err(format!("Windows runtime manifest is missing {action}"));
        }
    }
    if manifest.services.is_empty() {
        return Err("Windows runtime manifest must define at least one service".to_string());
    }
    Ok(())
}

fn validate_payload_manifest(
    manifest: &RuntimeManifest,
    payload_manifest: &RuntimePayloadManifest,
) -> Result<(), String> {
    if payload_manifest.schema_version != 1 {
        return Err(format!(
            "Unsupported Windows runtime payload manifest schema {}",
            payload_manifest.schema_version
        ));
    }
    if payload_manifest.profile != manifest.profile {
        return Err(
            "Windows runtime payload manifest profile does not match runtime profile".to_string(),
        );
    }
    if !payload_manifest.local_only {
        return Err("Windows runtime payload manifest must be local-only".to_string());
    }
    if payload_manifest.payload_root != "runtime/payload" {
        return Err("Windows runtime payload root must be runtime/payload".to_string());
    }
    if payload_manifest.install_root != "runtime" {
        return Err("Windows runtime payload install root must be runtime".to_string());
    }
    for service in &manifest.services {
        if !payload_manifest
            .payloads
            .iter()
            .any(|payload| payload.services.iter().any(|id| id == &service.id))
        {
            return Err(format!(
                "Windows runtime payload manifest is missing service {}",
                service.id
            ));
        }
    }
    Ok(())
}

fn townlight_root() -> PathBuf {
    local_paths::townlight_root()
}

fn data_root() -> PathBuf {
    local_paths::data_root()
}

fn config_dir() -> PathBuf {
    local_paths::config_dir()
}

fn secrets_dir() -> PathBuf {
    config_dir().join("secrets")
}

fn backup_root() -> PathBuf {
    local_paths::backup_root()
}

fn backup_format_version_one() -> u16 {
    1
}

/// The DPAPI-protected backup key lives next to the config.
#[cfg(windows)]
fn backup_key_path() -> PathBuf {
    config_dir().join("backup-key.dpapi")
}

/// The backup key lives next to the config in a 0600 key file that only the
/// Townlight service user can read.
#[cfg(not(windows))]
fn backup_key_path() -> PathBuf {
    config_dir().join("backup-key.local")
}

/// Protects the backup key for this host and writes it next to the config. On
/// Windows it is wrapped with DPAPI and written to `config/backup-key.dpapi`.
/// On Unix the wrapped key goes to `config/backup-key.local`, created 0600 in
/// one step so it is never readable by other users, not even briefly.
fn write_protected_backup_key(key: &BackupKey) -> Result<(), String> {
    let protected = backup_crypto::protect_key(key)?;
    let path = backup_key_path();
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    #[cfg(unix)]
    {
        use std::os::unix::fs::OpenOptionsExt;
        let parent = path
            .parent()
            .ok_or_else(|| format!("Could not resolve parent folder for {}", path.display()))?;
        let file_name = path
            .file_name()
            .map(|name| name.to_string_lossy().to_string())
            .unwrap_or_else(|| "backup-key.local".to_string());
        let tmp = parent.join(format!(".{file_name}.{}.tmp", std::process::id()));
        {
            let mut file = OpenOptions::new()
                .write(true)
                .create(true)
                .truncate(true)
                .mode(0o600)
                .open(&tmp)
                .map_err(|error| format!("Could not open temp file {}: {error}", tmp.display()))?;
            file.write_all(&protected)
                .map_err(|error| format!("Could not write temp file {}: {error}", tmp.display()))?;
            file.sync_all()
                .map_err(|error| format!("Could not flush temp file {}: {error}", tmp.display()))?;
        }
        if let Err(error) = fs::rename(&tmp, &path) {
            let _ = fs::remove_file(&tmp);
            return Err(format!(
                "Could not move {} to {}: {error}",
                tmp.display(),
                path.display()
            ));
        }
        Ok(())
    }
    #[cfg(not(unix))]
    {
        crate::atomic_io::atomic_write_bytes(&path, &protected)
            .map_err(|error| format!("Could not write the protected backup key: {error}"))?;
        backup_crypto::restrict_to_owner(&path)
    }
}

/// Loads the protected backup key, creating and protecting a fresh key if the
/// host does not have one yet. On Unix the key file is refused unless only the
/// service user can read or write it.
fn load_or_create_backup_key() -> Result<BackupKey, String> {
    let path = backup_key_path();
    if path.is_file() {
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&path)
                .map_err(|error| {
                    format!(
                        "Could not inspect the backup key {}: {error}",
                        path.display()
                    )
                })?
                .permissions()
                .mode();
            if mode & 0o077 != 0 {
                return Err(format!(
                    "The backup key {} is readable or writable by other users (mode {:o}). Run `chmod 600 {}` and try again.",
                    path.display(),
                    mode & 0o777,
                    path.display()
                ));
            }
        }
        let protected = fs::read(&path).map_err(|error| {
            format!(
                "Could not read the protected backup key {}: {error}",
                path.display()
            )
        })?;
        return backup_crypto::unprotect_key(&protected);
    }
    let key = backup_crypto::generate_key()?;
    write_protected_backup_key(&key)?;
    Ok(key)
}

/// Resolves the key for a backup: an explicit recovery key file wins, then the
/// host's local key (DPAPI on Windows, a 0600 key file on Unix).
fn resolve_backup_key(recovery_key: Option<&Path>) -> Result<BackupKey, String> {
    if let Some(path) = recovery_key {
        let (key, _) = backup_crypto::import_recovery_key(path)?;
        return Ok(key);
    }
    let path = backup_key_path();
    if path.is_file() {
        #[cfg(unix)]
        {
            use std::os::unix::fs::PermissionsExt;
            let mode = fs::metadata(&path)
                .map_err(|error| {
                    format!(
                        "Could not inspect the backup key {}: {error}",
                        path.display()
                    )
                })?
                .permissions()
                .mode();
            if mode & 0o077 != 0 {
                return Err(format!(
                    "The backup key {} is readable or writable by other users (mode {:o}). Run `chmod 600 {}` and try again.",
                    path.display(),
                    mode & 0o777,
                    path.display()
                ));
            }
        }
        let protected = fs::read(&path).map_err(|error| {
            format!(
                "Could not read the protected backup key {}: {error}",
                path.display()
            )
        })?;
        return backup_crypto::unprotect_key(&protected);
    }
    Err(
        "Townlight has no backup key on this PC. Restore this backup with its recovery key file."
            .to_string(),
    )
}

/// Files that stay in plaintext inside a backup: the human-readable README and
/// (implicitly) the manifest itself.
fn backup_file_is_plaintext(relative_path: &str) -> bool {
    relative_path == "README.txt"
}

/// Decrypts every encrypted file of a backup into `destination`, preserving
/// the backup-relative paths.
fn decrypt_backup_to_staging(
    source: &Path,
    manifest: &BackupManifest,
    key: &BackupKey,
    destination: &Path,
) -> Result<(), String> {
    for entry in &manifest.files {
        if backup_file_is_plaintext(&entry.path) {
            continue;
        }
        if Path::new(&entry.path)
            .components()
            .any(|component| matches!(component, std::path::Component::ParentDir))
        {
            return Err(format!(
                "Backup manifest contains an unsafe path: {}",
                entry.path
            ));
        }
        backup_crypto::decrypt_file(
            key,
            &entry.path,
            &source.join(&entry.path),
            &destination.join(&entry.path),
        )?;
    }
    Ok(())
}

fn support_bundle_root() -> PathBuf {
    backup_root().join("support-bundles")
}

fn runtime_root() -> PathBuf {
    env::var("TOWNLIGHT_RUNTIME_ROOT")
        .map(PathBuf::from)
        .unwrap_or_else(|_| {
            local_paths::effective_locations()
                .map(|locations| PathBuf::from(locations.install_root))
                .unwrap_or_else(|_| townlight_root())
        })
}

fn random_hex_secret(byte_count: usize) -> Result<String, String> {
    let mut bytes = vec![0_u8; byte_count];
    getrandom::getrandom(&mut bytes)
        .map_err(|error| format!("Could not generate local runtime secret: {error}"))?;
    Ok(bytes.iter().map(|byte| format!("{byte:02x}")).collect())
}

fn read_or_create_secret(file_name: &str, byte_count: usize) -> Result<String, String> {
    let path = secrets_dir().join(file_name);
    if path.is_file() {
        return fs::read_to_string(&path)
            .map(|value| value.trim().to_string())
            .map_err(|error| format!("Could not read {}: {error}", path.display()));
    }
    fs::create_dir_all(secrets_dir())
        .map_err(|error| format!("Could not create local secret folder: {error}"))?;
    let value = random_hex_secret(byte_count)?;
    crate::atomic_io::atomic_write_bytes(&path, format!("{value}\n").as_bytes())?;
    Ok(value)
}

fn postgres_password() -> Result<String, String> {
    read_or_create_secret("postgres-password.txt", 32)
}

fn townlight_access_trusted_write_token() -> Result<String, String> {
    read_or_create_secret("townlight_access-trusted-write-token.txt", 32)
}

fn local_database_url(driver: &str) -> Result<String, String> {
    Ok(format!(
        "{driver}://{LOCAL_DB_USER}:{}@127.0.0.1:{LOCAL_DB_PORT}/{LOCAL_DB_NAME}",
        postgres_password()?
    ))
}

/// Recorder actions use the installed Python entry point, never shell-built commands.
pub fn station_action(
    action: &str,
    selected_directory: Option<&str>,
) -> Result<serde_json::Value, String> {
    station_action_with_context(action, selected_directory, None)
}

pub fn station_action_with_context(
    action: &str,
    selected_directory: Option<&str>,
    meeting_id: Option<uuid::Uuid>,
) -> Result<serde_json::Value, String> {
    let python = runtime_payload_roots()
        .into_iter()
        .map(|root| root.join("python/python.exe"))
        .find(|path| path.is_file())
        .unwrap_or_else(|| runtime_root().join("runtime/python/python.exe"));
    if !python.is_file() {
        return Err("Install the Townlight runtime before setting up meeting recording.".into());
    }
    let pairing_path = townlight_root().join("config/station.json");
    let mut command = Command::new(&python);
    command.args(["-B", "-m", "townlight_station.cli"]);
    match action {
        "setup" => {
            let payload = runtime_payload_roots().into_iter()
                .find(|p| p.join("station/media-runtime/python.exe").is_file()
                    && p.join("station/media-source/civiccast/egress/gst/worker.py").is_file())
                .ok_or("Station media runtime is missing. Repair this Townlight candidate before setup.")?;
            let station_data = data_root().join("station");
            command
                .arg("setup")
                .arg("--payload-root")
                .arg(&payload)
                .arg("--data-root")
                .arg(&station_data);
            let result = command_output_with_timeout(
                &mut command,
                "Meeting recorder setup",
                MIGRATION_COMMAND_TIMEOUT,
            )?;
            let value: serde_json::Value = serde_json::from_str(result.trim())
                .map_err(|_| "Recorder setup returned an invalid result".to_string())?;
            crate::atomic_io::atomic_write_bytes(
                &pairing_path,
                serde_json::to_vec(&value)
                    .map_err(|e| e.to_string())?
                    .as_slice(),
            )?;
            Ok(value)
        }
        "open" => {
            if !pairing_path.is_file() {
                return Err("Set up meeting recording from Townlight first.".into());
            }
            command
                .arg("operator")
                .arg("--profile-root")
                .arg(townlight_root());
            if let Some(id) = meeting_id {
                command.arg("--meeting-id").arg(id.to_string());
            }
            let launch = command_output_with_timeout(
                &mut command,
                "Open meeting recorder",
                SERVICE_COMMAND_TIMEOUT,
            )?;
            if env::var("TOWNLIGHT_SUPPRESS_OPEN_BROWSER").as_deref() == Ok("1") {
                return serde_json::from_str(launch.trim())
                    .map_err(|_| "Recorder did not return the installed test launch.".into());
            }
            Ok(
                serde_json::json!({"opened":true,"message":"Station opened using your current staff authority. An existing recording continues while you reconnect."}),
            )
        }
        "stop" => {
            let pairing: serde_json::Value = serde_json::from_slice(
                &fs::read(&pairing_path).map_err(|_| "Recorder is not configured")?,
            )
            .map_err(|_| "Recorder pairing is invalid")?;
            let data = PathBuf::from(
                pairing["data_directory"]
                    .as_str()
                    .ok_or("Recorder directory missing")?,
            );
            command
                .arg("stop")
                .arg("--config")
                .arg(data.join("settings.json"));
            let result = command_output_with_timeout(
                &mut command,
                "Stop meeting recorder",
                Duration::from_secs(210),
            )?;
            serde_json::from_str(result.trim()).map_err(|_| "Invalid recorder stop result".into())
        }
        "backup" | "restore" => {
            let pairing: serde_json::Value = serde_json::from_slice(
                &fs::read(&pairing_path)
                    .map_err(|_| "Set up the recorder before backup or restore")?,
            )
            .map_err(|_| "Recorder pairing is invalid")?;
            let data = PathBuf::from(
                pairing["data_directory"]
                    .as_str()
                    .ok_or("Recorder data directory missing")?,
            );
            let destination = if action == "backup" {
                selected_directory.map(PathBuf::from).unwrap_or_else(|| {
                    backup_root().join(format!(
                        "station-{}",
                        SystemTime::now()
                            .duration_since(UNIX_EPOCH)
                            .unwrap_or_default()
                            .as_secs()
                    ))
                })
            } else {
                let selected = PathBuf::from(
                    selected_directory.ok_or("Select the Station backup directory to restore")?,
                );
                if !selected.is_absolute() {
                    return Err("Backup directory must be absolute".into());
                }
                selected
            };
            command
                .arg(action)
                .arg("--config")
                .arg(data.join("settings.json"))
                .arg("--destination")
                .arg(destination);
            let result = command_output_with_timeout(
                &mut command,
                "Station backup/restore",
                Duration::from_secs(1800),
            )?;
            serde_json::from_str(result.trim()).map_err(|_| "Invalid Station backup result".into())
        }
        "status" => Ok(serde_json::json!({"configured":pairing_path.is_file(),
            "ready":http_health_ok("http://127.0.0.1:8756/health")})),
        _ => Err("Unsupported recorder action".into()),
    }
}

fn append_executable_payload_roots(candidates: &mut Vec<PathBuf>, executable_parent: &Path) {
    candidates.push(executable_parent.join("runtime").join("payload"));
    candidates.push(
        executable_parent
            .join("_up_")
            .join("runtime")
            .join("payload"),
    );
    candidates.push(
        executable_parent
            .join("resources")
            .join("runtime")
            .join("payload"),
    );
    candidates.push(executable_parent.join("resources").join("runtime-payload"));
    candidates.push(
        executable_parent
            .join("_up_")
            .join("resources")
            .join("runtime")
            .join("payload"),
    );
    candidates.push(
        executable_parent
            .join("_up_")
            .join("resources")
            .join("runtime-payload"),
    );
}

fn runtime_payload_roots() -> Vec<PathBuf> {
    let mut candidates = Vec::new();
    if let Ok(root) = env::var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR") {
        candidates.push(PathBuf::from(root));
    }
    if let Ok(exe) = env::current_exe() {
        if let Some(parent) = exe.parent() {
            append_executable_payload_roots(&mut candidates, parent);
        }
    }
    candidates.push(runtime_root().join("runtime").join("payload"));
    candidates
}

fn state_path() -> PathBuf {
    config_dir().join("runtime-state.json")
}

fn now_unix_seconds() -> u64 {
    SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_secs())
        .unwrap_or(0)
}

fn ensure_profile_child_for_delete(path: &Path) -> Result<(), String> {
    if !path.exists() {
        return Ok(());
    }
    let root = townlight_root();
    fs::create_dir_all(&root)
        .map_err(|error| format!("Could not create Townlight profile root: {error}"))?;
    let canonical_root = fs::canonicalize(&root)
        .map_err(|error| format!("Could not resolve {}: {error}", root.display()))?;
    let canonical_path = fs::canonicalize(path)
        .map_err(|error| format!("Could not resolve {}: {error}", path.display()))?;
    if canonical_path == canonical_root || !canonical_path.starts_with(&canonical_root) {
        return Err(format!(
            "Refusing to remove {} because it is outside the Townlight profile.",
            path.display()
        ));
    }
    Ok(())
}

fn copy_path_recursive(source: &Path, destination: &Path) -> Result<(), String> {
    if !source.exists() {
        return Ok(());
    }
    let metadata = fs::symlink_metadata(source)
        .map_err(|error| format!("Could not inspect {}: {error}", source.display()))?;
    if metadata.file_type().is_symlink() {
        return Err(format!(
            "Refusing to follow symbolic link during backup: {}",
            source.display()
        ));
    }
    if metadata.is_dir() {
        fs::create_dir_all(destination)
            .map_err(|error| format!("Could not create {}: {error}", destination.display()))?;
        for entry in fs::read_dir(source)
            .map_err(|error| format!("Could not read {}: {error}", source.display()))?
        {
            let entry = entry.map_err(|error| format!("Could not read backup entry: {error}"))?;
            let child_source = entry.path();
            let child_destination = destination.join(entry.file_name());
            copy_path_recursive(&child_source, &child_destination)?;
        }
    } else if metadata.is_file() {
        if let Some(parent) = destination.parent() {
            fs::create_dir_all(parent)
                .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
        }
        fs::copy(source, destination).map_err(|error| {
            format!(
                "Could not copy {} to {}: {error}",
                source.display(),
                destination.display()
            )
        })?;
    }
    Ok(())
}

fn relative_path_is_model_cache(source_root: &Path, current: &Path) -> bool {
    relative_path_first_component_is(source_root, current, "models")
}

fn relative_path_is_secrets(source_root: &Path, current: &Path) -> bool {
    relative_path_first_component_is(source_root, current, "secrets")
}

fn relative_path_first_component_is(source_root: &Path, current: &Path, name: &str) -> bool {
    let Ok(relative) = current.strip_prefix(source_root) else {
        return false;
    };
    relative
        .components()
        .next()
        .map(|component| {
            component
                .as_os_str()
                .to_string_lossy()
                .eq_ignore_ascii_case(name)
        })
        .unwrap_or(false)
}

fn copy_path_recursive_for_restore(
    source: &Path,
    destination: &Path,
    options: RestoreProfileOptions,
) -> Result<(), String> {
    fn copy(
        source_root: &Path,
        current: &Path,
        destination: &Path,
        options: RestoreProfileOptions,
    ) -> Result<(), String> {
        if !current.exists() {
            return Ok(());
        }
        if options.skip_source_model_cache && relative_path_is_model_cache(source_root, current) {
            return Ok(());
        }
        if options.skip_source_secrets && relative_path_is_secrets(source_root, current) {
            return Ok(());
        }
        let metadata = fs::symlink_metadata(current)
            .map_err(|error| format!("Could not inspect {}: {error}", current.display()))?;
        if metadata.file_type().is_symlink() {
            return Err(format!(
                "Refusing to follow symbolic link during restore: {}",
                current.display()
            ));
        }
        if metadata.is_dir() {
            fs::create_dir_all(destination)
                .map_err(|error| format!("Could not create {}: {error}", destination.display()))?;
            for entry in fs::read_dir(current)
                .map_err(|error| format!("Could not read {}: {error}", current.display()))?
            {
                let entry =
                    entry.map_err(|error| format!("Could not read restore entry: {error}"))?;
                copy(
                    source_root,
                    &entry.path(),
                    &destination.join(entry.file_name()),
                    options,
                )?;
            }
        } else if metadata.is_file() {
            if let Some(parent) = destination.parent() {
                fs::create_dir_all(parent)
                    .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
            }
            fs::copy(current, destination).map_err(|error| {
                format!(
                    "Could not copy {} to {}: {error}",
                    current.display(),
                    destination.display()
                )
            })?;
        }
        Ok(())
    }

    copy(source, source, destination, options)
}

fn backup_relative_copy_path(prefix: &str, source_root: &Path, current: &Path) -> String {
    let path = current
        .strip_prefix(source_root)
        .ok()
        .filter(|relative| !relative.as_os_str().is_empty())
        .map(|relative| PathBuf::from(prefix).join(relative))
        .unwrap_or_else(|| PathBuf::from(prefix));
    path.components()
        .map(|component| component.as_os_str().to_string_lossy())
        .collect::<Vec<_>>()
        .join("/")
}

fn backup_relative_path_is_model_cache(prefix: &str, source_root: &Path, current: &Path) -> bool {
    let relative_path = backup_relative_copy_path(prefix, source_root, current);
    relative_path == "Data/models" || relative_path.starts_with("Data/models/")
}

/// The per-install secrets folder (e.g. the local Postgres password) must never
/// be written into a backup artifact. Backups land in the user's Documents
/// folder, so copying the plaintext database password there would expose it.
/// The secret is per-install and stays with the install; restore preserves the
/// live secrets folder rather than relying on the backup to carry it.
fn backup_relative_path_is_secret(prefix: &str, source_root: &Path, current: &Path) -> bool {
    let relative_path = backup_relative_copy_path(prefix, source_root, current);
    relative_path == "config/secrets"
        || relative_path.starts_with("config/secrets/")
        || relative_path == "Data/station"
        || relative_path.starts_with("Data/station/")
}

fn push_backup_copy_skip(
    skipped: &mut Vec<SkippedBackupFileEntry>,
    prefix: &str,
    source_root: &Path,
    current: &Path,
    reason: impl Into<String>,
) {
    skipped.push(SkippedBackupFileEntry {
        path: backup_relative_copy_path(prefix, source_root, current),
        reason: reason.into(),
    });
}

fn copy_path_recursive_for_backup(
    source: &Path,
    destination: &Path,
    backup_path_prefix: &str,
    skipped: &mut Vec<SkippedBackupFileEntry>,
) {
    copy_path_recursive_for_backup_with_options(
        source,
        destination,
        backup_path_prefix,
        skipped,
        BackupOptions::default(),
    );
}

fn copy_path_recursive_for_backup_with_options(
    source: &Path,
    destination: &Path,
    backup_path_prefix: &str,
    skipped: &mut Vec<SkippedBackupFileEntry>,
    options: BackupOptions,
) {
    fn copy(
        source_root: &Path,
        current: &Path,
        destination: &Path,
        backup_path_prefix: &str,
        skipped: &mut Vec<SkippedBackupFileEntry>,
        options: BackupOptions,
    ) {
        if !current.exists() {
            return;
        }
        // The host's protected backup key is machine-bound and useless in a
        // backup; a recovery key file is the portable copy.
        if backup_path_prefix == "config"
            && backup_relative_copy_path(backup_path_prefix, source_root, current)
                == "config/backup-key.dpapi"
        {
            return;
        }
        if backup_relative_path_is_secret(backup_path_prefix, source_root, current) {
            push_backup_copy_skip(
                skipped,
                backup_path_prefix,
                source_root,
                current,
                "per-install local secret excluded from backups; it stays with the install and is preserved across restore",
            );
            return;
        }
        if !options.include_model_cache
            && backup_relative_path_is_model_cache(backup_path_prefix, source_root, current)
        {
            push_backup_copy_skip(
                skipped,
                backup_path_prefix,
                source_root,
                current,
                "local model cache skipped for restore safety backup; Townlight verifies or redownloads model files after restore",
            );
            return;
        }
        let metadata = match fs::symlink_metadata(current) {
            Ok(metadata) => metadata,
            Err(error) => {
                push_backup_copy_skip(
                    skipped,
                    backup_path_prefix,
                    source_root,
                    current,
                    format!("inspect failed before copy: {error}"),
                );
                return;
            }
        };
        if metadata.file_type().is_symlink() {
            push_backup_copy_skip(
                skipped,
                backup_path_prefix,
                source_root,
                current,
                "symbolic link skipped during backup copy",
            );
            return;
        }
        if metadata.is_dir() {
            if let Err(error) = fs::create_dir_all(destination) {
                push_backup_copy_skip(
                    skipped,
                    backup_path_prefix,
                    source_root,
                    current,
                    format!("backup folder create failed: {error}"),
                );
                return;
            }
            let children = match fs::read_dir(current) {
                Ok(children) => children,
                Err(error) => {
                    push_backup_copy_skip(
                        skipped,
                        backup_path_prefix,
                        source_root,
                        current,
                        format!("folder read failed during backup copy: {error}"),
                    );
                    return;
                }
            };
            for entry in children {
                let entry = match entry {
                    Ok(entry) => entry,
                    Err(error) => {
                        push_backup_copy_skip(
                            skipped,
                            backup_path_prefix,
                            source_root,
                            current,
                            format!("folder entry read failed during backup copy: {error}"),
                        );
                        continue;
                    }
                };
                copy(
                    source_root,
                    &entry.path(),
                    &destination.join(entry.file_name()),
                    backup_path_prefix,
                    skipped,
                    options,
                );
            }
            return;
        }
        if metadata.is_file() {
            if let Some(parent) = destination.parent() {
                if let Err(error) = fs::create_dir_all(parent) {
                    push_backup_copy_skip(
                        skipped,
                        backup_path_prefix,
                        source_root,
                        current,
                        format!("backup parent folder create failed: {error}"),
                    );
                    return;
                }
            }
            if let Err(error) = fs::copy(current, destination) {
                push_backup_copy_skip(
                    skipped,
                    backup_path_prefix,
                    source_root,
                    current,
                    format!("backup file copy failed: {error}"),
                );
            }
        }
    }

    copy(
        source,
        source,
        destination,
        backup_path_prefix,
        skipped,
        options,
    );
}

fn normalized_backup_path(root: &Path, path: &Path) -> Result<String, String> {
    let relative = path.strip_prefix(root).map_err(|error| {
        format!(
            "Could not calculate backup-relative path for {}: {error}",
            path.display()
        )
    })?;
    Ok(relative
        .components()
        .map(|component| component.as_os_str().to_string_lossy())
        .collect::<Vec<_>>()
        .join("/"))
}

fn sha256_file(path: &Path) -> Result<(u64, String), String> {
    let mut file = fs::File::open(path)
        .map_err(|error| format!("Could not open {}: {error}", path.display()))?;
    let mut hasher = Sha256::new();
    let mut size = 0_u64;
    let mut buffer = [0_u8; 8192];
    loop {
        let read = file
            .read(&mut buffer)
            .map_err(|error| format!("Could not read {}: {error}", path.display()))?;
        if read == 0 {
            break;
        }
        size += read as u64;
        hasher.update(&buffer[..read]);
    }
    Ok((
        size,
        hasher
            .finalize()
            .iter()
            .map(|byte| format!("{byte:02x}"))
            .collect(),
    ))
}

fn collect_backup_files_with_skips(
    root: &Path,
) -> Result<(Vec<BackupFileEntry>, Vec<SkippedBackupFileEntry>), String> {
    fn collect(
        root: &Path,
        current: &Path,
        entries: &mut Vec<BackupFileEntry>,
        skipped: &mut Vec<SkippedBackupFileEntry>,
    ) -> Result<(), String> {
        let skipped_path =
            normalized_backup_path(root, current).unwrap_or_else(|_| current.display().to_string());
        if !current.exists() {
            return Ok(());
        }
        let metadata = match fs::symlink_metadata(current) {
            Ok(metadata) => metadata,
            Err(error) => {
                skipped.push(SkippedBackupFileEntry {
                    path: skipped_path,
                    reason: format!("inspect failed: {error}"),
                });
                return Ok(());
            }
        };
        if metadata.file_type().is_symlink() {
            skipped.push(SkippedBackupFileEntry {
                path: skipped_path,
                reason: "symbolic link skipped".to_string(),
            });
            return Ok(());
        }
        if metadata.is_dir() {
            let mut children = match fs::read_dir(current) {
                Ok(children) => match children.collect::<Result<Vec<_>, _>>() {
                    Ok(children) => children,
                    Err(error) => {
                        skipped.push(SkippedBackupFileEntry {
                            path: skipped_path,
                            reason: format!("folder entry read failed: {error}"),
                        });
                        return Ok(());
                    }
                },
                Err(error) => {
                    skipped.push(SkippedBackupFileEntry {
                        path: skipped_path,
                        reason: format!("folder read failed: {error}"),
                    });
                    return Ok(());
                }
            };
            children.sort_by_key(|entry| entry.path());
            for child in children {
                collect(root, &child.path(), entries, skipped)?;
            }
            return Ok(());
        }
        if metadata.is_file()
            && current != root.join("backup-manifest.json")
            && current != root.join("support-manifest.json")
        {
            match sha256_file(current) {
                Ok((size_bytes, sha256)) => entries.push(BackupFileEntry {
                    path: normalized_backup_path(root, current)?,
                    size_bytes,
                    sha256,
                }),
                Err(error) => skipped.push(SkippedBackupFileEntry {
                    path: skipped_path,
                    reason: error,
                }),
            }
        }
        Ok(())
    }

    let mut entries = Vec::new();
    let mut skipped = Vec::new();
    collect(root, root, &mut entries, &mut skipped)?;
    entries.sort_by(|left, right| left.path.cmp(&right.path));
    skipped.sort_by(|left, right| left.path.cmp(&right.path));
    Ok((entries, skipped))
}

fn payloads_for_services<'a>(
    payload_manifest: &'a RuntimePayloadManifest,
    services: &[&ServiceDefinition],
) -> Vec<&'a RuntimePayloadDefinition> {
    payload_manifest
        .payloads
        .iter()
        .filter(|payload| {
            services.iter().any(|service| {
                payload
                    .services
                    .iter()
                    .any(|payload_service| payload_service == &service.id)
            })
        })
        .collect()
}

fn payload_destination(payload: &RuntimePayloadDefinition) -> PathBuf {
    let destination = PathBuf::from(payload.destination_dir.replace('/', "\\"));
    if destination.is_absolute() {
        destination
    } else {
        runtime_root().join(destination)
    }
}

fn payload_required_files_present(payload: &RuntimePayloadDefinition) -> bool {
    let destination = payload_destination(payload);
    payload
        .required_files
        .iter()
        .all(|file| destination.join(file.replace('/', "\\")).exists())
}

fn normalized_payload_file_path(path: &str) -> String {
    path.replace('\\', "/")
}

fn parse_payload_lock(payload_root: &Path) -> Result<RuntimePayloadLock, String> {
    let lock_path = payload_root.join("runtime-payload-lock.json");
    let contents = fs::read_to_string(&lock_path)
        .map_err(|error| format!("Could not read {}: {error}", lock_path.display()))?;
    serde_json::from_str(contents.trim_start_matches('\u{feff}'))
        .map_err(|error| format!("Could not parse {}: {error}", lock_path.display()))
}

fn verify_payload_files_against_lock(
    payload: &RuntimePayloadDefinition,
    payload_root: &Path,
    base_dir: &Path,
) -> Result<(), String> {
    let lock = parse_payload_lock(payload_root)?;
    if lock.schema_version != 1 {
        return Err(format!(
            "Unsupported runtime payload lock schema {}",
            lock.schema_version
        ));
    }
    if lock.profile != "windows-local-1.0" {
        return Err("Runtime payload lock profile must be windows-local-1.0".to_string());
    }
    let entry = lock
        .payloads
        .iter()
        .find(|entry| entry.id == payload.id)
        .ok_or_else(|| format!("Runtime payload lock is missing {}", payload.id))?;
    if normalized_payload_file_path(&entry.source_dir)
        != normalized_payload_file_path(&payload.source_dir)
    {
        return Err(format!(
            "Runtime payload lock source for {} does not match the payload manifest",
            payload.id
        ));
    }
    for required_file in &payload.required_files {
        let normalized_required_file = normalized_payload_file_path(required_file);
        let locked_file = entry
            .required_files
            .iter()
            .find(|file| normalized_payload_file_path(&file.path) == normalized_required_file)
            .ok_or_else(|| {
                format!(
                    "Runtime payload lock missing required file {} for {}",
                    required_file, payload.id
                )
            })?;
        if locked_file.sha256.len() != 64
            || !locked_file
                .sha256
                .chars()
                .all(|character| character.is_ascii_hexdigit())
        {
            return Err(format!(
                "Runtime payload lock has an invalid SHA-256 for {} in {}",
                required_file, payload.id
            ));
        }
        let path = base_dir.join(required_file.replace('/', "\\"));
        if !path.is_file() {
            return Err(format!(
                "Runtime payload file is missing: {}",
                path.display()
            ));
        }
        let (size_bytes, sha256) = sha256_file(&path)?;
        if size_bytes != locked_file.size_bytes || sha256 != locked_file.sha256.to_lowercase() {
            return Err(format!(
                "Runtime payload file failed integrity check: {}",
                required_file
            ));
        }
    }
    Ok(())
}

fn first_payload_source(payload: &RuntimePayloadDefinition) -> Option<(PathBuf, PathBuf)> {
    runtime_payload_roots()
        .into_iter()
        .filter_map(|root| {
            let source = root.join(payload.source_dir.replace('/', "\\"));
            source.is_dir().then_some((root, source))
        })
        .next()
}

fn install_runtime_payloads(payloads: &[&RuntimePayloadDefinition]) -> Result<Vec<String>, String> {
    let mut missing = Vec::new();
    for payload in payloads {
        let destination = payload_destination(payload);
        if payload_required_files_present(payload) {
            if let Some((payload_root, _)) = first_payload_source(payload) {
                if verify_payload_files_against_lock(payload, &payload_root, &destination).is_ok() {
                    continue;
                }
            } else {
                continue;
            }
        }
        let Some((payload_root, source)) = first_payload_source(payload) else {
            missing.push(format!("{} ({})", payload.label, payload.id));
            continue;
        };
        if let Err(error) = verify_payload_files_against_lock(payload, &payload_root, &source) {
            missing.push(format!(
                "{} ({}) source payload integrity check failed: {}",
                payload.label, payload.id, error
            ));
            continue;
        }
        copy_path_recursive(&source, &destination)?;
        if !payload_required_files_present(payload) {
            missing.push(format!("{} ({})", payload.label, payload.id));
            continue;
        }
        if let Err(error) = verify_payload_files_against_lock(payload, &payload_root, &destination)
        {
            missing.push(format!(
                "{} ({}) copied payload integrity check failed: {}",
                payload.label, payload.id, error
            ));
        }
    }
    Ok(missing)
}

#[cfg(windows)]
pub(crate) fn refresh_upgraded_python_runtime() -> Result<(), String> {
    if !crate::first_run::first_run_state(&[])?.finished {
        return Ok(());
    }

    let payload_manifest = parse_payload_manifest()?;
    let payload = payload_manifest
        .payloads
        .iter()
        .find(|payload| payload.id == "cpython-services")
        .ok_or_else(|| {
            "The bundled Python services are missing from the runtime manifest.".to_string()
        })?;
    let Some((root, source)) = first_payload_source(payload) else {
        return Ok(());
    };
    let destination = payload_destination(payload);
    let pending = config_dir().join("python-runtime-refresh-pending");
    let needs_refresh = || {
        pending.exists() || verify_payload_files_against_lock(payload, &root, &destination).is_err()
    };
    if !needs_refresh() {
        return Ok(());
    }

    let _lifecycle = crate::profile_gate::lifecycle()?;
    if !needs_refresh() {
        return Ok(());
    }
    verify_payload_files_against_lock(payload, &root, &source)?;
    let manifest = parse_manifest()?;
    validate_manifest(&manifest)?;
    validate_payload_manifest(&manifest, &payload_manifest)?;
    let services = target_services_with_start_dependencies(&manifest, Some("task-queue"))?;
    let executable = service_binary_path(service_by_id(&manifest, "python-services")?);

    if fs::read_to_string(&pending).as_deref().ok() != Some("start")
        || verify_payload_files_against_lock(payload, &root, &destination).is_err()
    {
        // An interrupted copy must be repeated before any updated service starts.
        fs::write(&pending, "copy")
            .map_err(|error| format!("Could not mark the runtime refresh: {error}"))?;
        stop_processes_for_executable(&executable);
        if !process_ids_for_executable(&executable).is_empty() {
            return Err(
                "Townlight Python services are still stopping. Retry the runtime refresh."
                    .to_string(),
            );
        }
        copy_path_recursive(&source, &destination)?;
        verify_payload_files_against_lock(payload, &root, &destination)?;
        let mut state = read_state()?;
        for service in services.iter().filter(|service| service.id != "postgres") {
            update_service_state(&mut state, &service.id, true, None, "refresh");
        }
        write_state(&state)?;
        fs::write(&pending, "start").map_err(|error| {
            format!("Could not mark the refreshed runtime ready to start: {error}")
        })?;
    }
    let started = start_services(&services, false)?;
    if !started.accepted {
        return Err(started.message);
    }
    wait_for_services_health(&services)?;
    let state = read_state()?;
    if !services
        .iter()
        .all(|service| probe_service_health(service, &state))
    {
        return Err("The updated Townlight runtime is starting. Retry in a moment.".to_string());
    }
    fs::remove_file(&pending)
        .map_err(|error| format!("Could not finish the runtime refresh: {error}"))
}

fn remove_profile_dir_once(path: &Path) -> Result<bool, String> {
    if !path.exists() {
        return Ok(false);
    }
    ensure_profile_child_for_delete(path)?;
    fs::remove_dir_all(path)
        .map_err(|error| format!("Could not remove {}: {error}", path.display()))?;
    Ok(true)
}

fn remove_profile_dir(path: &Path) -> Result<bool, String> {
    let mut last_error = None;
    for attempt in 1..=PROFILE_REPLACE_ATTEMPTS {
        match remove_profile_dir_once(path) {
            Ok(removed) => return Ok(removed),
            Err(error) => {
                last_error = Some(error);
                if attempt < PROFILE_REPLACE_ATTEMPTS {
                    thread::sleep(PROFILE_REPLACE_RETRY_DELAY);
                }
            }
        }
    }
    Err(last_error.unwrap_or_else(|| format!("Could not remove {}.", path.display())))
}

fn restore_swap_path(destination: &Path, suffix: &str) -> Result<PathBuf, String> {
    let parent = destination.parent().ok_or_else(|| {
        format!(
            "Could not resolve parent folder for restore target {}.",
            destination.display()
        )
    })?;
    let name = destination
        .file_name()
        .map(|name| name.to_string_lossy().to_string())
        .ok_or_else(|| {
            format!(
                "Could not resolve restore target name: {}",
                destination.display()
            )
        })?;
    Ok(parent.join(format!(
        ".townlight-restore-{suffix}-{name}-{}-{}",
        now_unix_seconds(),
        std::process::id()
    )))
}

fn rename_path_with_retries(source: &Path, destination: &Path) -> Result<(), String> {
    let mut last_error = None;
    for attempt in 1..=PROFILE_REPLACE_ATTEMPTS {
        match fs::rename(source, destination) {
            Ok(()) => return Ok(()),
            Err(error) => {
                last_error = Some(error);
                if attempt < PROFILE_REPLACE_ATTEMPTS {
                    thread::sleep(PROFILE_REPLACE_RETRY_DELAY);
                }
            }
        }
    }
    Err(format!(
        "Could not move {} to {}: {}",
        source.display(),
        destination.display(),
        last_error
            .map(|error| error.to_string())
            .unwrap_or_else(|| "unknown error".to_string())
    ))
}

// Move file leaves, retaining directory identities. Explorer can hold an export
// directory open without allowing its rename, while allowing its files to move.
// Every completed move is journaled and reversed on failure in either phase.
fn move_children_except(
    source_dir: &Path,
    destination_dir: &Path,
    excluded_names: &[&str],
) -> Result<Vec<String>, String> {
    fn visit(
        source: &Path,
        destination: &Path,
        journal: &mut Vec<(PathBuf, PathBuf)>,
    ) -> Result<(), String> {
        let metadata = fs::symlink_metadata(source)
            .map_err(|error| format!("Could not inspect {}: {error}", source.display()))?;
        if metadata.file_type().is_symlink() {
            return Err("Restore cannot follow a symbolic link.".into());
        }
        #[cfg(windows)]
        {
            use std::os::windows::fs::MetadataExt;
            if metadata.file_attributes() & 0x400 != 0 {
                return Err("Restore cannot follow a reparse point.".into());
            }
        }
        if metadata.is_dir() {
            if destination.exists() && !destination.is_dir() {
                return Err(format!(
                    "Restore destination is not a directory: {}",
                    destination.display()
                ));
            }
            fs::create_dir_all(destination)
                .map_err(|error| format!("Could not create {}: {error}", destination.display()))?;
            let mut entries = fs::read_dir(source)
                .map_err(|error| format!("Could not inspect {}: {error}", source.display()))?
                .collect::<Result<Vec<_>, _>>()
                .map_err(|error| error.to_string())?;
            entries.sort_by_key(|entry| entry.file_name());
            for entry in entries {
                visit(&entry.path(), &destination.join(entry.file_name()), journal)?;
            }
        } else if metadata.is_file() {
            if destination.exists() {
                return Err(format!(
                    "Restore refuses to overwrite unstaged file {}",
                    destination.display()
                ));
            }
            rename_path_with_retries(source, destination)?;
            journal.push((source.to_path_buf(), destination.to_path_buf()));
        } else {
            return Err(format!("Unsupported restore entry {}", source.display()));
        }
        Ok(())
    }
    if !source_dir.exists() {
        return Ok(Vec::new());
    }
    fs::create_dir_all(destination_dir).map_err(|error| error.to_string())?;
    let mut journal = Vec::new();
    let outcome = (|| {
        let mut names = Vec::new();
        let mut entries = fs::read_dir(source_dir)
            .map_err(|error| error.to_string())?
            .collect::<Result<Vec<_>, _>>()
            .map_err(|error| error.to_string())?;
        entries.sort_by_key(|entry| entry.file_name());
        for entry in entries {
            let name = entry.file_name();
            if excluded_names
                .iter()
                .any(|excluded| name.to_string_lossy().eq_ignore_ascii_case(excluded))
            {
                continue;
            }
            visit(&entry.path(), &destination_dir.join(&name), &mut journal)?;
            names.push(name.to_string_lossy().to_string());
        }
        Ok(names)
    })();
    if let Err(error) = outcome {
        let mut rollback_errors = Vec::new();
        for (original, moved) in journal.iter().rev() {
            if let Err(problem) = rename_path_with_retries(moved, original) {
                rollback_errors.push(problem);
            }
        }
        return Err(if rollback_errors.is_empty() {
            format!("{error}. Completed file moves were rolled back.")
        } else {
            format!(
                "{error}. Rollback needs recovery: {}. Retained files at {} and {}.",
                rollback_errors.join("; "),
                source_dir.display(),
                destination_dir.display()
            )
        });
    }
    outcome
}

fn replace_profile_dir_from_backup_with_options(
    source: &Path,
    destination: &Path,
    label: &str,
    options: RestoreProfileOptions,
) -> Result<Vec<String>, String> {
    if let Some(parent) = destination.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }

    if !source.exists() && !options.preserve_destination_model_cache {
        remove_profile_dir(destination)?;
        return Ok(Vec::new());
    }

    let stage = restore_swap_path(destination, "stage")?;
    if stage.exists() {
        remove_profile_dir(&stage)?;
    }
    (if source.exists() {
        copy_path_recursive_for_restore(source, &stage, options)
    } else {
        fs::create_dir_all(&stage).map_err(|error| error.to_string())
    })
    .map_err(|error| {
        let _ = remove_profile_dir(&stage);
        error
    })?;

    if options.preserve_destination_model_cache {
        let old = restore_swap_path(destination, "old")?;
        if old.exists() {
            remove_profile_dir(&old)?;
        }
        fs::create_dir_all(destination)
            .map_err(|error| format!("Could not create {}: {error}", destination.display()))?;
        ensure_profile_child_for_delete(destination)?;
        let moved_old = move_children_except(destination, &old, &["models", "station"])?;
        if let Err(error) = move_children_except(&stage, destination, &["models", "station"]) {
            let rollback = move_children_except(&old, destination, &[]);
            return Err(match rollback {
                Ok(_) => format!("{error} Original profile files restored; staged backup retained at {}.", stage.display()),
                Err(problem) => format!("{error} Original profile rollback needs recovery: {problem}. Safety copies retained at {} and {}.",old.display(),stage.display()),
            });
        }
        let mut notes = Vec::new();
        if destination.join("models").exists() {
            notes.push(format!(
                "{label} restored; existing local model cache was preserved at {}.",
                destination.join("models").display()
            ));
        }
        if stage.join("models").exists() && !destination.join("models").exists() {
            notes.push(format!(
                "{label} restored; backup model cache remains pending at {} because the local model cache was preserved.",
                stage.join("models").display()
            ));
        }
        let _ = remove_profile_dir(&stage);
        if !moved_old.is_empty() || old.exists() {
            notes.push(format!(
                "{label} restored; old folder cleanup is pending at {}.",
                old.display()
            ));
        }
        return Ok(notes);
    }

    let old = restore_swap_path(destination, "old")?;
    if destination.exists() {
        ensure_profile_child_for_delete(destination)?;
        rename_path_with_retries(destination, &old)?;
    }
    if let Err(error) = rename_path_with_retries(&stage, destination) {
        if old.exists() && !destination.exists() {
            let _ = rename_path_with_retries(&old, destination);
        }
        let _ = remove_profile_dir(&stage);
        return Err(error);
    }

    let mut notes = Vec::new();
    if old.exists() {
        if options.preserve_destination_model_cache {
            let old_models = old.join("models");
            let restored_models = destination.join("models");
            if old_models.exists() && !restored_models.exists() {
                match rename_path_with_retries(&old_models, &restored_models) {
                    Ok(()) => notes.push(format!(
                        "{label} restored; existing local model cache was preserved at {}.",
                        restored_models.display()
                    )),
                    Err(error) => notes.push(format!(
                        "{label} restored; local model cache preservation is pending at {} because {error}.",
                        old_models.display()
                    )),
                }
            }
        }
        if options.preserve_destination_secrets {
            // The per-install secret (local DB password) and the DPAPI-wrapped
            // backup key are never carried in a backup; keep the live copies
            // across the config swap.
            for name in ["secrets", "backup-key.dpapi"] {
                let old_secrets = old.join(name);
                let restored_secrets = destination.join(name);
                if old_secrets.exists() {
                    if restored_secrets.exists() {
                        if restored_secrets.is_dir() {
                            let _ = remove_profile_dir(&restored_secrets);
                        } else {
                            let _ = fs::remove_file(&restored_secrets);
                        }
                    }
                    match rename_path_with_retries(&old_secrets, &restored_secrets) {
                        Ok(()) => notes.push(format!(
                            "{label} restored; the per-install local secret was preserved at {}.",
                            restored_secrets.display()
                        )),
                        Err(error) => notes.push(format!(
                            "{label} restored; local secret preservation is pending at {} because {error}.",
                            old_secrets.display()
                        )),
                    }
                }
            }
        }
        notes.push(format!(
            "{label} restored; old folder cleanup is pending at {}.",
            old.display()
        ));
    }

    Ok(notes)
}

fn create_backup(kind: &str) -> Result<PathBuf, String> {
    create_backup_with_options(kind, BackupOptions::default())
}

const SNAPSHOT_STOPPED_SERVICES: [&str; 3] = ["python-services", "task-queue", "postgres"];

fn stop_data_writers_for_snapshot() -> Result<(), String> {
    let manifest = parse_manifest()?;
    // Do not unload the model. Stop only this install's domain/queue writers,
    // then PostgreSQL. The native profile gate excludes concurrent commands.
    let services = SNAPSHOT_STOPPED_SERVICES
        .iter()
        .map(|id| service_by_id(&manifest, id))
        .collect::<Result<Vec<_>, _>>()?;
    stop_services(&services)?;
    wait_for_services_to_release_profile(&services);
    let state = read_state()?;
    if services
        .iter()
        .any(|service| service_process_health_ok(service, &state))
    {
        return Err("Data services did not stop; no consistent backup can be made.".to_string());
    }
    Ok(())
}

fn verify_cold_database() -> Result<Option<String>, String> {
    let data = postgres_data_dir();
    if !data.join("PG_VERSION").is_file() {
        return Ok(None);
    }
    if postgres_tcp_ready() || data.join("postmaster.pid").exists() {
        return Err("PostgreSQL is not stopped; refusing a live-directory backup.".to_string());
    }
    let manifest = parse_manifest()?;
    let binary = postgres_binary(service_by_id(&manifest, "postgres")?, "pg_controldata.exe")?;
    let control = command_output(
        Command::new(binary).arg(&data).env("LC_ALL", "C"),
        "Database snapshot readiness",
    )?;
    let clean = control.lines().any(|line| {
        line.split_once(':').is_some_and(|(name, value)| {
            name.trim() == "Database cluster state" && value.trim() == "shut down"
        })
    });
    if !clean {
        return Err(
            "PostgreSQL has not completed a clean shutdown; no backup certified.".to_string(),
        );
    }
    Ok(Some("postgres-clean-shutdown-v1".to_string()))
}

fn create_backup_with_options(kind: &str, options: BackupOptions) -> Result<PathBuf, String> {
    // A PostgreSQL directory is a valid snapshot only after verified clean shutdown.
    // Never certify a live or crash-stopped directory just because its files copied.
    let database_consistency = verify_cold_database()?;
    let created = now_unix_seconds();
    let root = backup_root();
    fs::create_dir_all(&root)
        .map_err(|error| format!("Could not create backup folder {}: {error}", root.display()))?;
    let destination = root.join(format!(
        "townlight-{kind}-backup-{created}-{}",
        std::process::id()
    ));
    fs::create_dir_all(&destination).map_err(|error| {
        format!(
            "Could not create backup destination {}: {error}",
            destination.display()
        )
    })?;

    let data = data_root();
    let config = config_dir();
    let contains_data = data.exists();
    let contains_config = config.exists();
    let mut skipped_files = Vec::new();
    copy_path_recursive_for_backup_with_options(
        &data,
        &destination.join("Data"),
        "Data",
        &mut skipped_files,
        options,
    );
    copy_path_recursive_for_backup(
        &config,
        &destination.join("config"),
        "config",
        &mut skipped_files,
    );
    fs::write(
        destination.join("README.txt"),
        format!(
            "Townlight Backup\n\nThis folder is a local Townlight backup created before a lifecycle action or by Backup Now.\nRestore verification starts from backup-manifest.json in this folder.\n\nBackup folder:\n{}\nCreated at unix seconds: {created}\n",
            destination.display()
        ),
    )
    .map_err(|error| format!("Could not write backup README: {error}"))?;
    if config_dir().join("station.json").is_file() {
        station_action(
            "backup",
            Some(destination.join("Station").to_string_lossy().as_ref()),
        )?;
    }
    let (files, mut hash_skipped_files) = collect_backup_files_with_skips(&destination)?;
    skipped_files.append(&mut hash_skipped_files);
    skipped_files.sort_by(|left, right| {
        left.path
            .cmp(&right.path)
            .then_with(|| left.reason.cmp(&right.reason))
    });
    skipped_files.dedup();
    if database_consistency.is_some()
        && skipped_files.iter().any(|entry| {
            let path = entry.path.replace('\\', "/");
            !(path == "config/secrets"
                || path.starts_with("config/secrets/")
                || path == "Data/station"
                || path.starts_with("Data/station/")
                || (!options.include_model_cache
                    && (path == "Data/models" || path.starts_with("Data/models/"))))
        })
    {
        return Err(
            "Database backup is incomplete; no restore-ready manifest was written.".to_string(),
        );
    }

    // Encrypt every copied file in place. The manifest keeps each file's
    // plaintext size and SHA-256 so verification can check both the GCM tag and
    // the plaintext hash.
    let key = load_or_create_backup_key()?;
    let key_id = backup_crypto::key_id(&key);
    for entry in &files {
        if backup_file_is_plaintext(&entry.path) {
            continue;
        }
        backup_crypto::encrypt_file(&key, &entry.path, &destination.join(&entry.path))?;
    }

    let mut manifest = BackupManifest {
        schema_version: 1,
        version: 3,
        key_id: Some(key_id),
        manifest_mac: None,
        kind: kind.to_string(),
        created_unix_seconds: created,
        source_root: townlight_root().display().to_string(),
        data_source: data.display().to_string(),
        config_source: config.display().to_string(),
        backup_root: root.display().to_string(),
        contains_data,
        contains_config,
        file_count: files.len(),
        files,
        skipped_files,
        database_consistency,
    };
    // Authenticate the whole manifest, including its version and key id, before
    // it is written. The MAC key is derived from the backup key under a fixed
    // label, so it is a separate key use from the file encryption.
    let unsigned = serde_json::to_vec(&manifest)
        .map_err(|error| format!("Could not serialize backup manifest: {error}"))?;
    manifest.manifest_mac = Some(backup_crypto::manifest_tag(&key, &unsigned));
    let contents = serde_json::to_string_pretty(&manifest)
        .map_err(|error| format!("Could not serialize backup manifest: {error}"))?;
    fs::write(
        destination.join("backup-manifest.json"),
        format!("{contents}\n"),
    )
    .map_err(|error| format!("Could not write backup manifest: {error}"))?;
    Ok(destination)
}

/// True when the file begins with the encrypted-backup magic. Used to refuse a
/// v3 backup whose manifest was rewritten as a historical v1 plaintext backup.
fn file_starts_with_backup_magic(path: &Path) -> bool {
    let mut magic = [0_u8; crate::backup_crypto::FILE_MAGIC.len()];
    fs::File::open(path)
        .and_then(|mut file| file.read_exact(&mut magic))
        .is_ok()
        && &magic == crate::backup_crypto::FILE_MAGIC
}

/// Checks the manifest MAC before any entry is trusted. The tag covers every
/// manifest field except the tag itself, including `version` and `key_id`.
fn verify_manifest_mac(manifest: &BackupManifest, key: &BackupKey) -> Result<(), String> {
    let recorded = manifest
        .manifest_mac
        .as_deref()
        .ok_or_else(|| "Backup manifest is not authenticated.".to_string())?;
    let mut unsigned = manifest.clone();
    unsigned.manifest_mac = None;
    let bytes = serde_json::to_vec(&unsigned)
        .map_err(|error| format!("Could not serialize backup manifest: {error}"))?;
    let expected = backup_crypto::manifest_tag(key, &bytes);
    if !backup_crypto::tags_match(recorded, &expected) {
        return Err(
            "Backup manifest authentication failed: the manifest was changed or the key is wrong."
                .to_string(),
        );
    }
    Ok(())
}

fn verified_backup_manifest(source: &Path) -> Result<BackupManifest, String> {
    verified_backup_manifest_with_key(source, None)
}

fn verified_backup_manifest_with_key(
    source: &Path,
    recovery_key: Option<&Path>,
) -> Result<BackupManifest, String> {
    let manifest_path = source.join("backup-manifest.json");
    let contents = fs::read_to_string(&manifest_path)
        .map_err(|error| format!("Could not read {}: {error}", manifest_path.display()))?;
    let manifest: BackupManifest = serde_json::from_str(&contents)
        .map_err(|error| format!("Could not parse backup manifest: {error}"))?;
    if manifest.schema_version != 1 {
        return Err(format!(
            "unsupported backup manifest schema {}",
            manifest.schema_version
        ));
    }
    let key: Option<BackupKey> = match manifest.version {
        // Historical plaintext backup.
        1 => None,
        3 => {
            // Authenticate the manifest before trusting any field or entry.
            let key = resolve_backup_key(recovery_key)?;
            let key_id = backup_crypto::key_id(&key);
            if manifest.key_id.as_deref() != Some(key_id.as_str()) {
                return Err(
                    "Backup decryption failed: the backup was changed or the key is wrong."
                        .to_string(),
                );
            }
            verify_manifest_mac(&manifest, &key)?;
            Some(key)
        }
        2 => {
            return Err(
                "Backup format version 2 is not supported: it did not bind files to their paths. Create a new backup with this version of Townlight."
                    .to_string(),
            )
        }
        other => {
            return Err(format!("unsupported backup format version {other}"));
        }
    };
    if source.join("Data/postgres/PG_VERSION").is_file()
        && manifest.database_consistency.as_deref() != Some("postgres-clean-shutdown-v1")
    {
        return Err("This backup has no verified consistent PostgreSQL snapshot; preserve it, but do not restore it over current Records.".to_string());
    }
    let (actual_files, actual_skipped_files) = collect_backup_files_with_skips(source)?;
    if manifest.file_count != manifest.files.len() {
        return Err("backup manifest file count does not match its file list".to_string());
    }
    if manifest.version == 1 {
        // A version 1 manifest claims plaintext files. Refuse one that actually
        // holds encrypted files, so an encrypted backup cannot be downgraded to
        // a "plaintext" backup to skip the key and MAC checks.
        for entry in &actual_files {
            if !backup_file_is_plaintext(&entry.path)
                && file_starts_with_backup_magic(&source.join(&entry.path))
            {
                return Err(
                    "This backup manifest claims an unencrypted backup but the files are encrypted; refusing a downgraded manifest."
                        .to_string(),
                );
            }
        }
        if manifest.file_count != actual_files.len() || manifest.files != actual_files {
            return Err("backup files do not match the recorded SHA-256 manifest".to_string());
        }
    } else {
        let key = key.ok_or_else(|| "Backup key is missing.".to_string())?;
        let mut actual_paths = actual_files
            .iter()
            .map(|entry| entry.path.clone())
            .collect::<Vec<_>>();
        let mut manifest_paths = manifest
            .files
            .iter()
            .map(|entry| entry.path.clone())
            .collect::<Vec<_>>();
        actual_paths.sort();
        manifest_paths.sort();
        if actual_paths != manifest_paths {
            return Err("backup files do not match the recorded SHA-256 manifest".to_string());
        }
        for entry in &manifest.files {
            let path = source.join(&entry.path);
            let plaintext = if backup_file_is_plaintext(&entry.path) {
                fs::read(&path)
                    .map_err(|error| format!("Could not read {}: {error}", path.display()))?
            } else {
                let ciphertext = fs::read(&path)
                    .map_err(|error| format!("Could not read {}: {error}", path.display()))?;
                backup_crypto::decrypt_bytes(&key, &entry.path, &ciphertext)?
            };
            let size_bytes = plaintext.len() as u64;
            let sha256 = Sha256::digest(&plaintext)
                .iter()
                .map(|byte| format!("{byte:02x}"))
                .collect::<String>();
            if size_bytes != entry.size_bytes || sha256 != entry.sha256 {
                return Err("backup files do not match the recorded SHA-256 manifest".to_string());
            }
        }
    }
    if !actual_skipped_files
        .iter()
        .all(|entry| manifest.skipped_files.contains(entry))
    {
        return Err(
            "backup skipped-file evidence does not match the current backup folder".to_string(),
        );
    }
    Ok(manifest)
}

fn latest_backup_dir() -> Result<Option<PathBuf>, String> {
    let root = backup_root();
    if !root.is_dir() {
        return Ok(None);
    }
    let mut candidates = Vec::new();
    for entry in fs::read_dir(&root)
        .map_err(|error| format!("Could not read backup folder {}: {error}", root.display()))?
    {
        let entry = entry.map_err(|error| format!("Could not inspect backup folder: {error}"))?;
        let path = entry.path();
        if path.is_dir()
            && path.join("backup-manifest.json").is_file()
            && entry
                .file_name()
                .to_string_lossy()
                .starts_with("townlight-")
        {
            let manifest_path = path.join("backup-manifest.json");
            let manifest_sort_key = fs::read_to_string(&manifest_path)
                .ok()
                .and_then(|contents| serde_json::from_str::<BackupManifest>(&contents).ok())
                .and_then(|manifest| {
                    if manifest.kind == "pre-restore" {
                        None
                    } else {
                        Some(manifest.created_unix_seconds)
                    }
                });
            if let Some(created_unix_seconds) = manifest_sort_key {
                candidates.push((created_unix_seconds, entry.file_name().to_os_string(), path));
            }
        }
    }
    candidates.sort_by(|left, right| left.0.cmp(&right.0).then_with(|| left.1.cmp(&right.1)));
    Ok(candidates.pop().map(|candidate| candidate.2))
}

fn read_state() -> Result<RuntimeState, String> {
    let path = state_path();
    if !path.is_file() {
        return Ok(RuntimeState::default());
    }
    let contents = fs::read_to_string(&path)
        .map_err(|error| format!("Could not read runtime state: {error}"))?;
    serde_json::from_str(&contents)
        .map_err(|error| format!("Could not parse runtime state: {error}"))
}

fn write_state(state: &RuntimeState) -> Result<(), String> {
    fs::create_dir_all(config_dir())
        .map_err(|error| format!("Could not create runtime config folder: {error}"))?;
    crate::atomic_io::atomic_write_json(&state_path(), state)
}

fn update_service_state(
    state: &mut RuntimeState,
    service_id: &str,
    installed: bool,
    pid: Option<u32>,
    action: &str,
) {
    let now = now_unix_seconds();
    if let Some(service) = state
        .services
        .iter_mut()
        .find(|candidate| candidate.id == service_id)
    {
        service.installed = installed;
        service.pid = pid;
        service.last_action = Some(action.to_string());
        service.last_updated_unix_seconds = now;
    } else {
        state.services.push(ServiceRuntimeState {
            id: service_id.to_string(),
            installed,
            pid,
            last_action: Some(action.to_string()),
            last_updated_unix_seconds: now,
        });
    }
    state.last_action = Some(action.to_string());
    state.last_updated_unix_seconds = now;
}

fn service_state<'a>(
    state: &'a RuntimeState,
    service: &ServiceDefinition,
) -> Option<&'a ServiceRuntimeState> {
    state
        .services
        .iter()
        .find(|candidate| candidate.id == service.id)
}

fn expand_runtime_template(template: &str) -> String {
    template
        .replace("{data_dir}", &data_root().to_string_lossy())
        .replace('/', "\\")
}

fn service_binary_path(service: &ServiceDefinition) -> PathBuf {
    let binary = PathBuf::from(expand_runtime_template(&service.binary));
    if binary.is_absolute() {
        binary
    } else {
        runtime_root().join(binary)
    }
}

fn service_log_path(service: &ServiceDefinition) -> PathBuf {
    PathBuf::from(expand_runtime_template(&service.log_path))
}

fn service_arg_values(service: &ServiceDefinition) -> Vec<String> {
    service
        .args
        .iter()
        .map(|arg| expand_runtime_template(arg))
        .collect()
}

fn postgres_data_dir() -> PathBuf {
    data_root().join("postgres")
}

fn postgres_binary(service: &ServiceDefinition, file_name: &str) -> Result<PathBuf, String> {
    let Some(bin_dir) = service_binary_path(service).parent().map(Path::to_path_buf) else {
        return Err(format!(
            "Could not resolve local data store binary folder for {}.",
            service.label
        ));
    };
    Ok(bin_dir.join(file_name))
}

fn command_output(command: &mut Command, label: &str) -> Result<String, String> {
    command_output_with_timeout(command, label, SERVICE_COMMAND_TIMEOUT)
}

fn command_output_with_timeout(
    command: &mut Command,
    label: &str,
    timeout: Duration,
) -> Result<String, String> {
    let capture_id = SystemTime::now()
        .duration_since(UNIX_EPOCH)
        .map(|duration| duration.as_nanos())
        .unwrap_or(0);
    let stdout_path = env::temp_dir().join(format!(
        "townlight-command-{}-{capture_id}-stdout.log",
        std::process::id()
    ));
    let stderr_path = env::temp_dir().join(format!(
        "townlight-command-{}-{capture_id}-stderr.log",
        std::process::id()
    ));
    let stdout_file = fs::File::create(&stdout_path)
        .map_err(|error| format!("{label} stdout capture could not start: {error}"))?;
    let stderr_file = fs::File::create(&stderr_path)
        .map_err(|error| format!("{label} stderr capture could not start: {error}"))?;
    let mut child = command
        .stdout(Stdio::from(stdout_file))
        .stderr(Stdio::from(stderr_file))
        .spawn()
        .map_err(|error| {
            let _ = fs::remove_file(&stdout_path);
            let _ = fs::remove_file(&stderr_path);
            format!("{label} could not start: {error}")
        })?;
    let started = Instant::now();
    let status = loop {
        if let Some(status) = child
            .try_wait()
            .map_err(|error| format!("{label} status check failed: {error}"))?
        {
            break status;
        }
        if started.elapsed() >= timeout {
            let _ = child.kill();
            let _ = child.wait();
            let stdout = fs::read_to_string(&stdout_path).unwrap_or_default();
            let stderr = fs::read_to_string(&stderr_path).unwrap_or_default();
            let _ = fs::remove_file(&stdout_path);
            let _ = fs::remove_file(&stderr_path);
            let detail = [stdout.trim(), stderr.trim()]
                .into_iter()
                .filter(|part| !part.is_empty())
                .collect::<Vec<_>>()
                .join("; ");
            return Err(format!(
                "{label} timed out after {} seconds{}",
                timeout.as_secs(),
                if detail.is_empty() {
                    ".".to_string()
                } else {
                    format!(": {detail}")
                }
            ));
        }
        thread::sleep(Duration::from_millis(250));
    };
    let stdout = fs::read_to_string(&stdout_path).unwrap_or_default();
    let stderr = fs::read_to_string(&stderr_path).unwrap_or_default();
    let _ = fs::remove_file(&stdout_path);
    let _ = fs::remove_file(&stderr_path);
    let stdout = stdout.trim().to_string();
    let stderr = stderr.trim().to_string();
    if status.success() {
        return Ok(stdout);
    }
    let detail = [stdout.as_str(), stderr.as_str()]
        .into_iter()
        .filter(|part| !part.is_empty())
        .collect::<Vec<_>>()
        .join("; ");
    Err(if detail.is_empty() {
        format!("{label} failed with status {status}.")
    } else {
        format!("{label} failed with status {status}: {detail}")
    })
}

fn command_status_with_timeout(
    command: &mut Command,
    label: &str,
    timeout: Duration,
) -> Result<(), String> {
    let mut child = command
        .spawn()
        .map_err(|error| format!("{label} could not start: {error}"))?;
    let started = Instant::now();
    loop {
        if let Some(status) = child
            .try_wait()
            .map_err(|error| format!("{label} status check failed: {error}"))?
        {
            return if status.success() {
                Ok(())
            } else {
                Err(format!("{label} failed with status {status}."))
            };
        }
        if started.elapsed() >= timeout {
            let _ = child.kill();
            let _ = child.wait();
            return Err(format!(
                "{label} timed out after {} seconds.",
                timeout.as_secs()
            ));
        }
        thread::sleep(Duration::from_millis(250));
    }
}

fn ensure_postgres_initialized(
    service: &ServiceDefinition,
    allow_repair_reset: bool,
) -> Result<Option<String>, String> {
    let data_dir = postgres_data_dir();
    if data_dir.join("PG_VERSION").is_file() {
        return Ok(None);
    }
    let mut repair_note = None;
    if data_dir.exists() {
        let mut entries = fs::read_dir(&data_dir)
            .map_err(|error| format!("Could not inspect local data store folder: {error}"))?;
        if entries.next().is_some() {
            if !allow_repair_reset {
                return Err(format!(
                    "The local data store folder {} exists but is not initialized. Use Repair after backing up this profile.",
                    data_dir.display()
                ));
            }
            let old = restore_swap_path(&data_dir, "postgres-repair-old")?;
            rename_path_with_retries(&data_dir, &old)?;
            repair_note = Some(format!(
                "Moved incomplete local data store initialization to {} before repair.",
                old.display()
            ));
        }
    }
    fs::create_dir_all(&data_dir)
        .map_err(|error| format!("Could not create local data store folder: {error}"))?;
    ensure_postgres_data_dir_uncompressed(&data_dir)?;

    let _ = postgres_password()?;
    let password_file = secrets_dir().join("postgres-password.txt");

    let initdb = postgres_binary(service, "initdb.exe")?;
    if !initdb.is_file() {
        return Err(format!(
            "Local data store initializer is missing: {}",
            initdb.display()
        ));
    }
    let mut command = Command::new(&initdb);
    command
        .arg("-D")
        .arg(&data_dir)
        .arg("--username")
        .arg(LOCAL_DB_USER)
        .arg("--pwfile")
        .arg(&password_file)
        .arg("--auth-host")
        .arg("scram-sha-256")
        .arg("--auth-local")
        .arg("trust")
        .arg("--encoding")
        .arg("UTF8");
    if let Some(parent) = initdb.parent() {
        command.current_dir(parent);
    }
    command_output_with_timeout(
        &mut command,
        "Local data store initialization",
        POSTGRES_INITIALIZATION_TIMEOUT,
    )?;

    fs::write(
        data_dir.join("postgresql.auto.conf"),
        format!(
            "# Townlight Windows local runtime\nlisten_addresses = '127.0.0.1'\nport = {LOCAL_DB_PORT}\n"
        ),
    )
    .map_err(|error| format!("Could not write local data store configuration: {error}"))?;
    Ok(repair_note)
}

fn postgres_tcp_ready() -> bool {
    tcp_health_ok("127.0.0.1", LOCAL_DB_PORT)
}

fn postgres_pid_file() -> PathBuf {
    postgres_data_dir().join("postmaster.pid")
}

fn clear_stale_postgres_pid_file() -> Result<Option<String>, String> {
    let pid_file = postgres_pid_file();
    if !pid_file.is_file() || postgres_tcp_ready() {
        return Ok(None);
    }
    let contents = fs::read_to_string(&pid_file)
        .map_err(|error| format!("Could not read {}: {error}", pid_file.display()))?;
    let pid = contents
        .lines()
        .next()
        .and_then(|line| line.trim().parse::<u32>().ok());
    if pid.map(process_running).unwrap_or(false) {
        return Ok(None);
    }
    fs::remove_file(&pid_file)
        .map_err(|error| format!("Could not remove stale {}: {error}", pid_file.display()))?;
    Ok(Some(format!(
        "Removed stale local data store PID file {} before start.",
        pid_file.display()
    )))
}

fn ensure_postgres_data_dir_uncompressed(data_dir: &Path) -> Result<(), String> {
    #[cfg(target_os = "windows")]
    {
        if !data_dir.exists() {
            return Ok(());
        }
        for arg in [
            data_dir.to_string_lossy().to_string(),
            format!("/S:{}", data_dir.display()),
        ] {
            let status = Command::new(system32_exe("compact.exe"))
                .arg("/U")
                .arg("/I")
                .arg("/Q")
                .arg(&arg)
                .stdout(Stdio::null())
                .stderr(Stdio::null())
                .status()
                .map_err(|error| {
                    format!(
                        "Could not clear NTFS compression from local data store {}: {error}",
                        data_dir.display()
                    )
                })?;
            if !status.success() {
                return Err(format!(
                    "Could not clear NTFS compression from local data store {}: compact exited with {status}.",
                    data_dir.display()
                ));
            }
        }
    }
    #[cfg(not(target_os = "windows"))]
    {
        let _ = data_dir;
    }
    Ok(())
}

fn recent_log_excerpt(path: &Path, max_bytes: usize) -> Option<String> {
    let bytes = fs::read(path).ok()?;
    let start = bytes.len().saturating_sub(max_bytes);
    let excerpt = String::from_utf8_lossy(&bytes[start..]).trim().to_string();
    (!excerpt.is_empty()).then_some(excerpt.replace("\r\n", " ").replace('\n', " "))
}

fn run_postgres_with_password(
    service: &ServiceDefinition,
    binary_name: &str,
    args: &[&str],
    label: &str,
) -> Result<String, String> {
    let password = postgres_password()?;
    let binary = postgres_binary(service, binary_name)?;
    if !binary.is_file() {
        return Err(format!(
            "Local data store tool is missing: {}",
            binary.display()
        ));
    }
    let mut command = Command::new(&binary);
    command.env("PGPASSWORD", password);
    for arg in args {
        command.arg(arg);
    }
    if let Some(parent) = binary.parent() {
        command.current_dir(parent);
    }
    command_output(&mut command, label)
}

fn ensure_postgres_database(service: &ServiceDefinition) -> Result<(), String> {
    let port = LOCAL_DB_PORT.to_string();
    let existing = run_postgres_with_password(
        service,
        "psql.exe",
        &[
            "-h",
            "127.0.0.1",
            "-p",
            port.as_str(),
            "-U",
            LOCAL_DB_USER,
            "-d",
            "postgres",
            "-At",
            "-c",
            "SELECT 1 FROM pg_database WHERE datname = 'townlight';",
        ],
        "Local data store database check",
    )?;
    if existing.trim() != "1" {
        run_postgres_with_password(
            service,
            "createdb.exe",
            &[
                "-h",
                "127.0.0.1",
                "-p",
                port.as_str(),
                "-U",
                LOCAL_DB_USER,
                LOCAL_DB_NAME,
            ],
            "Local data store database creation",
        )?;
    }
    run_postgres_with_password(
        service,
        "psql.exe",
        &[
            "-h",
            "127.0.0.1",
            "-p",
            port.as_str(),
            "-U",
            LOCAL_DB_USER,
            "-d",
            LOCAL_DB_NAME,
            "-v",
            "ON_ERROR_STOP=1",
            "-c",
            "CREATE EXTENSION IF NOT EXISTS vector;",
        ],
        "Local data store extension setup",
    )?;
    Ok(())
}

fn run_python_migrations() -> Result<(), String> {
    let python = runtime_root()
        .join("runtime")
        .join("python")
        .join("python.exe");
    if !python.is_file() {
        return Ok(());
    }
    let mut command = Command::new(python);
    for (name, value) in service_environment(&ServiceDefinition {
        id: "python-services".to_string(),
        label: "City workflow services".to_string(),
        admin_label: "Bundled CPython module services".to_string(),
        kind: "python-services".to_string(),
        required: true,
        binary: "runtime/python/python.exe".to_string(),
        args: Vec::new(),
        health: HealthDefinition::Supervisor {
            service: "python-services".to_string(),
        },
        log_path: "{data_dir}/logs/python-services.log".to_string(),
        next_action: String::new(),
    })? {
        command.env(name, value);
    }
    command.arg("-u").arg("-m").arg("townlight_runtime.migrate");
    command_output_with_timeout(
        &mut command,
        "City-core database migrations",
        MIGRATION_COMMAND_TIMEOUT,
    )?;
    Ok(())
}

/// The software that last changed the database, and the backup made before it.
#[derive(Default, Deserialize, Serialize)]
#[serde(default)]
struct DatabaseUpdate {
    runtime: String,
    backup_path: String,
    done: bool,
}

const PRE_UPDATE_BACKUP: &str = "pre-update";

fn database_update_path() -> PathBuf {
    config_dir().join("database-update.json")
}

fn read_database_update() -> DatabaseUpdate {
    // An unreadable record only causes one more backup.
    fs::read_to_string(database_update_path())
        .ok()
        .and_then(|contents| serde_json::from_str(&contents).ok())
        .unwrap_or_default()
}

/// Identifies the installed software: a new installer brings a new payload lock.
fn current_runtime_id() -> Result<String, String> {
    let lock = runtime_payload_roots()
        .into_iter()
        .map(|root| root.join("runtime-payload-lock.json"))
        .find(|path| path.is_file());
    let lock_hash = match lock {
        Some(path) => sha256_file(&path)?.1,
        None => String::new(),
    };
    Ok(format!("{}:{lock_hash}", env!("CARGO_PKG_VERSION")))
}

/// Makes one backup before new software changes an existing database. Returns
/// true when it made a backup; PostgreSQL is then stopped. A failed migration
/// can be tried again without one more backup.
fn backup_before_database_update(runtime: &str) -> Result<bool, String> {
    let last = read_database_update();
    if last.runtime == runtime
        && (last.done
            || Path::new(&last.backup_path)
                .join("backup-manifest.json")
                .is_file())
    {
        return Ok(false);
    }
    remove_unfinished_update_backups();
    let backup = stop_data_writers_for_snapshot()
        .and_then(|()| {
            create_backup_with_options(
                PRE_UPDATE_BACKUP,
                BackupOptions {
                    include_model_cache: false,
                },
            )
        })
        .and_then(|backup| verified_backup_manifest(&backup).map(|_| backup))
        .map_err(|error| {
            format!(
                "Townlight did not change the city data, because it could not make a backup before the update. Make sure that the backup drive has free space, then start Townlight again. Details: {error}"
            )
        })?;
    crate::atomic_io::atomic_write_json(
        &database_update_path(),
        &DatabaseUpdate {
            runtime: runtime.to_string(),
            backup_path: backup.display().to_string(),
            done: false,
        },
    )?;
    Ok(true)
}

/// A backup without a manifest is not complete and cannot be restored. Without
/// this cleanup, each try on a full drive would leave one more folder there.
fn remove_unfinished_update_backups() {
    let Ok(entries) = fs::read_dir(backup_root()) else {
        return;
    };
    let prefix = format!("townlight-{PRE_UPDATE_BACKUP}-backup-");
    for entry in entries.flatten() {
        let path = entry.path();
        if entry.file_name().to_string_lossy().starts_with(&prefix)
            && entry.file_type().is_ok_and(|kind| kind.is_dir())
            && !path.join("backup-manifest.json").exists()
        {
            let _ = fs::remove_dir_all(path);
        }
    }
}

fn record_database_updated(runtime: &str) -> Result<(), String> {
    let last = read_database_update();
    if last.runtime == runtime && last.done {
        return Ok(());
    }
    crate::atomic_io::atomic_write_json(
        &database_update_path(),
        &DatabaseUpdate {
            backup_path: if last.runtime == runtime {
                last.backup_path
            } else {
                String::new()
            },
            runtime: runtime.to_string(),
            done: true,
        },
    )
}

fn start_postgres_service(
    service: &ServiceDefinition,
    allow_repair_reset: bool,
) -> Result<Option<String>, String> {
    let had_data = postgres_data_dir().join("PG_VERSION").is_file();
    let repair_note = start_postgres_server(service, allow_repair_reset)?;
    let has_migrations = runtime_root().join("runtime/python/python.exe").is_file();
    let runtime = current_runtime_id()?;
    // The server has just started, so an unclean stop is repaired by now and
    // the backup can stop it cleanly.
    if had_data && has_migrations && backup_before_database_update(&runtime)? {
        start_postgres_server(service, false)?;
    }
    ensure_postgres_database(service)?;
    run_python_migrations()?;
    if has_migrations {
        record_database_updated(&runtime)?;
    }
    Ok(repair_note)
}

fn start_postgres_server(
    service: &ServiceDefinition,
    allow_repair_reset: bool,
) -> Result<Option<String>, String> {
    let repair_note = ensure_postgres_initialized(service, allow_repair_reset)?;
    ensure_postgres_data_dir_uncompressed(&postgres_data_dir())?;
    if !postgres_tcp_ready() {
        let stale_pid_note = clear_stale_postgres_pid_file()?;
        let binary = service_binary_path(service);
        let log_path = service_log_path(service);
        if let Some(parent) = log_path.parent() {
            fs::create_dir_all(parent)
                .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
        }
        let mut command = Command::new(binary);
        command
            .args(service_arg_values(service))
            .args(["-t", "180"])
            .stdout(Stdio::null())
            .stderr(Stdio::null());
        if let Some(parent) = service_binary_path(service).parent() {
            command.current_dir(parent);
        }
        if let Err(error) = command_status_with_timeout(
            &mut command,
            "Local data store start",
            Duration::from_secs(185),
        ) {
            let mut details = Vec::new();
            if let Some(note) = stale_pid_note {
                details.push(note);
            }
            if let Some(log) = recent_log_excerpt(&log_path, 4096) {
                details.push(format!("Recent local data store log: {log}"));
            }
            if details.is_empty() {
                return Err(error);
            }
            return Err(format!("{} {}", error, details.join(" ")));
        }
        for _ in 0..40 {
            if postgres_tcp_ready() {
                break;
            }
            thread::sleep(Duration::from_millis(500));
        }
        if !postgres_tcp_ready() {
            if let Some(log) = recent_log_excerpt(&log_path, 4096) {
                return Err(format!(
                    "Local data store did not become ready on localhost. Recent local data store log: {log}"
                ));
            }
            return Err("Local data store did not become ready on localhost.".to_string());
        }
    }
    Ok(repair_note)
}

fn service_environment(service: &ServiceDefinition) -> Result<Vec<(String, String)>, String> {
    let data = data_root();
    let db_url = local_database_url("postgresql+asyncpg")?;
    let mut env = vec![
        (
            "TOWNLIGHT_PROFILE_ROOT".to_string(),
            townlight_root().display().to_string(),
        ),
        (
            "TOWNLIGHT_DATA_DIR".to_string(),
            data.to_string_lossy().to_string(),
        ),
        (
            "TOWNLIGHT_FILE_STORAGE_DIR".to_string(),
            data.join("files").to_string_lossy().to_string(),
        ),
        ("DATABASE_URL".to_string(), db_url.to_string()),
        ("PORTAL_MODE".to_string(), "private".to_string()),
        (
            "TOWNLIGHT_PRODUCT_PROFILE".to_string(),
            match crate::module_registry::module_selection_state()?
                .profile_id
                .as_str()
            {
                "city-core" => "city-core".to_string(),
                "meetings-beta" => "meetings-beta".to_string(),
                "zoning-beta" => "zoning-beta".to_string(),
                "planning-preview" => "planning-preview".to_string(),
                "permitting-preview" => "permitting-preview".to_string(),
                "inspections-preview" => "inspections-preview".to_string(),
                _ => "records-beta".to_string(),
            },
        ),
        (
            "OLLAMA_BASE_URL".to_string(),
            "http://127.0.0.1:15434".to_string(),
        ),
        (
            "TOWNLIGHT_MEETINGS_OLLAMA_BASE_URL".to_string(),
            "http://127.0.0.1:15434".to_string(),
        ),
        ("TOWNLIGHT_CODE_AI_MODE".to_string(), "ollama".to_string()),
        (
            "TOWNLIGHT_CODE_OLLAMA_URL".to_string(),
            "http://127.0.0.1:15434".to_string(),
        ),
        (
            "TOWNLIGHT_CODE_OLLAMA_MODEL".to_string(),
            crate::model::pinned_runtime_model()?,
        ),
        (
            "LLM_MODEL".to_string(),
            crate::model::pinned_runtime_model()?,
        ),
        (
            "TOWNLIGHT_CORE_LLM_PROVIDER".to_string(),
            "ollama".to_string(),
        ),
    ];
    if service.kind.contains("python") || service.binary.ends_with("python.exe") {
        env.push(("PYTHONNOUSERSITE".to_string(), "1".to_string()));
        // Station's packaged media tools stay with the installed resources,
        // while Python may be provisioned to a separately selected runtime root.
        if let Some(ffmpeg) = runtime_payload_roots()
            .iter()
            .map(|root| root.join("station").join("bin").join("ffmpeg.exe"))
            .find(|path| path.is_file())
        {
            env.push((
                "TOWNLIGHT_INSPECTIONS_FFMPEG".to_string(),
                ffmpeg.display().to_string(),
            ));
        }
        // Configure TownlightAccess's durable-write guard so its persistence-write routes accept the
        // staff surface's token (pairs with the module's server-side X-Townlight-Access-Write-Token).
        env.push((
            "TOWNLIGHT_ACCESS_TRUSTED_WRITE_TOKEN".to_string(),
            townlight_access_trusted_write_token()?,
        ));
    }
    if service.id == "model-runtime" {
        env.push(("OLLAMA_HOST".to_string(), "127.0.0.1:15434".to_string()));
        // Ollama 0.30.10 stops with "ggml-cuda/fattn.cu: fatal error" when Gemma 4 E4B, the model
        // of the Records repeat finder, runs with flash attention on an NVIDIA card.
        env.push(("OLLAMA_FLASH_ATTENTION".to_string(), "0".to_string()));
        env.push((
            "OLLAMA_MODELS".to_string(),
            data.join("models")
                .join("ollama")
                .to_string_lossy()
                .to_string(),
        ));
    }
    if let Some(self_approval) =
        crate::first_run::saved_city_profile()?.and_then(|p| p.self_approval)
    {
        env.push(("TOWNLIGHT_SELF_APPROVAL".to_string(), self_approval));
    }
    Ok(env)
}

fn health_detail(health: &HealthDefinition) -> String {
    match health {
        HealthDefinition::Tcp { host, port } => format!("tcp {host}:{port}"),
        HealthDefinition::Http { endpoint } => endpoint.to_owned(),
        HealthDefinition::Supervisor { service } => format!("supervisor service {service}"),
        HealthDefinition::Filesystem { path } => expand_runtime_template(path),
    }
}

fn tcp_health_ok(host: &str, port: u16) -> bool {
    let address = format!("{host}:{port}");
    address
        .to_socket_addrs()
        .ok()
        .and_then(|mut addresses| addresses.next())
        .and_then(|address| TcpStream::connect_timeout(&address, Duration::from_millis(500)).ok())
        .is_some()
}

fn http_health_ok(endpoint: &str) -> bool {
    http_get_response(endpoint)
        .map(|(status_code, _)| (200..300).contains(&status_code))
        .unwrap_or(false)
}

fn http_get_response(endpoint: &str) -> Option<(u16, String)> {
    http_get_response_within(endpoint, Duration::from_millis(500))
}

fn http_get_response_within(endpoint: &str, read_timeout: Duration) -> Option<(u16, String)> {
    let Some(rest) = endpoint.strip_prefix("http://") else {
        return None;
    };
    let (host_port, path) = rest.split_once('/').unwrap_or((rest, ""));
    let path = format!("/{path}");
    let mut stream = match TcpStream::connect_timeout(
        &host_port
            .to_socket_addrs()
            .ok()
            .and_then(|mut addresses| addresses.next())
            .unwrap_or_else(|| "127.0.0.1:0".parse().expect("fallback socket")),
        Duration::from_millis(500),
    ) {
        Ok(stream) => stream,
        Err(_) => return None,
    };
    let _ = stream.set_read_timeout(Some(read_timeout));
    let request = format!("GET {path} HTTP/1.1\r\nHost: {host_port}\r\nConnection: close\r\n\r\n");
    if stream.write_all(request.as_bytes()).is_err() {
        return None;
    }
    let mut response = String::new();
    if stream.read_to_string(&mut response).is_err() {
        return None;
    }
    let status_code = response
        .lines()
        .next()
        .and_then(|line| line.split_whitespace().nth(1))
        .and_then(|code| code.parse::<u16>().ok())?;
    let body = response
        .split_once("\r\n\r\n")
        .map(|(_, body)| body.to_string())
        .unwrap_or_default();
    Some((status_code, body))
}

fn process_running(pid: u32) -> bool {
    if cfg!(target_os = "windows") {
        Command::new(system32_exe("tasklist.exe"))
            .arg("/FI")
            .arg(format!("PID eq {pid}"))
            .arg("/FO")
            .arg("CSV")
            .arg("/NH")
            .output()
            .map(|output| {
                output.status.success()
                    && String::from_utf8_lossy(&output.stdout).contains(&pid.to_string())
            })
            .unwrap_or(false)
    } else {
        Command::new("kill")
            .arg("-0")
            .arg(pid.to_string())
            .status()
            .map(|status| status.success())
            .unwrap_or(false)
    }
}

fn process_ids_for_executable(_executable: &Path) -> Vec<u32> {
    #[cfg(target_os = "windows")]
    {
        let script = r#"
$target = [System.IO.Path]::GetFullPath($env:TOWNLIGHT_PROCESS_LOOKUP_TARGET)
Get-CimInstance Win32_Process |
  Where-Object { $_.ExecutablePath -and ([System.IO.Path]::GetFullPath($_.ExecutablePath) -ieq $target) } |
  Select-Object -ExpandProperty ProcessId
"#;
        let mut command = Command::new(system32_exe("WindowsPowerShell\\v1.0\\powershell.exe"));
        command
            .arg("-NoProfile")
            .arg("-NonInteractive")
            .arg("-ExecutionPolicy")
            .arg("Bypass")
            .arg("-Command")
            .arg(script)
            .env("TOWNLIGHT_PROCESS_LOOKUP_TARGET", _executable);
        return command_output_with_timeout(
            &mut command,
            "Windows process lookup",
            Duration::from_secs(10),
        )
        .map(|stdout| {
            stdout
                .lines()
                .filter_map(|line| line.trim().parse::<u32>().ok())
                .collect()
        })
        .unwrap_or_default();
    }
    #[cfg(not(target_os = "windows"))]
    {
        Vec::new()
    }
}

fn stop_processes_for_executable(executable: &Path) -> usize {
    let current_pid = std::process::id();
    let mut stopped = 0;
    for pid in process_ids_for_executable(executable) {
        if pid != current_pid && stop_pid(pid) {
            stopped += 1;
        }
    }
    stopped
}

fn settled_service_pid(binary: &Path, spawned_pid: u32, existing_pids: &[u32]) -> u32 {
    for _ in 0..20 {
        if process_running(spawned_pid) {
            return spawned_pid;
        }
        let mut candidates: Vec<u32> = process_ids_for_executable(binary)
            .into_iter()
            .filter(|pid| *pid != std::process::id() && !existing_pids.contains(pid))
            .collect();
        candidates.sort_unstable();
        if let Some(pid) = candidates.pop() {
            return pid;
        }
        thread::sleep(Duration::from_millis(250));
    }
    spawned_pid
}

fn probe_service_health(service: &ServiceDefinition, state: &RuntimeState) -> bool {
    probe_service_health_within(service, state, Duration::from_millis(500))
}

fn probe_service_health_within(
    service: &ServiceDefinition,
    state: &RuntimeState,
    http_timeout: Duration,
) -> bool {
    match &service.health {
        HealthDefinition::Tcp { host, port } => tcp_health_ok(host, *port),
        HealthDefinition::Http { endpoint } => http_get_response_within(endpoint, http_timeout)
            .is_some_and(|(status_code, _)| (200..300).contains(&status_code)),
        HealthDefinition::Filesystem { path } => {
            PathBuf::from(expand_runtime_template(path)).is_dir()
        }
        HealthDefinition::Supervisor {
            service: service_id,
        } => state
            .services
            .iter()
            .find(|candidate| &candidate.id == service_id)
            .and_then(|candidate| candidate.pid)
            .map(process_running)
            .unwrap_or(false),
    }
}

fn service_needs_binary(service: &ServiceDefinition) -> bool {
    service.kind != "file-storage"
}

fn service_health(
    service: &ServiceDefinition,
    state: &RuntimeState,
    ok: bool,
) -> RuntimeHealthItem {
    let state_entry = service_state(state, service);
    let installed = state_entry.map(|entry| entry.installed).unwrap_or(false);
    let binary_path = service_binary_path(service);
    let binary_exists = !service_needs_binary(service) || binary_path.is_file();
    let requirement = if service.required {
        "required"
    } else {
        "optional"
    };

    let (status, message, next_action) = if ok {
        (
            "OK",
            format!("{} is ready on this Windows profile.", service.label),
            "Continue local setup.".to_string(),
        )
    } else if !binary_exists {
        (
            "Needs install",
            format!(
                "{} is missing its bundled runtime executable.",
                service.label
            ),
            "Install or repair the bundled Windows runtime.".to_string(),
        )
    } else if installed {
        (
            "Needs start",
            format!(
                "{} is installed but is not responding to its health check.",
                service.label
            ),
            "Start or repair the local service from System Health.".to_string(),
        )
    } else {
        (
            "Needs setup",
            format!(
                "{} is defined for the Windows local runtime but has not been installed yet.",
                service.label
            ),
            service.next_action.clone(),
        )
    };

    RuntimeHealthItem {
        id: service.id.clone(),
        label: service.label.clone(),
        ok,
        status,
        message,
        next_action,
        admin_detail: format!(
            "{}; {}; kind {}; binary {}; binary_present {}; args {}; health {}; log {}; pid {}",
            service.admin_label,
            requirement,
            service.kind,
            binary_path.display(),
            binary_exists,
            service_arg_values(service).join(" "),
            health_detail(&service.health),
            service_log_path(service).display(),
            state_entry
                .and_then(|entry| entry.pid)
                .map(|pid| pid.to_string())
                .unwrap_or_else(|| "none".to_string())
        ),
        actionable: true,
    }
}

fn local_folder_health(
    id: &str,
    label: &str,
    path: PathBuf,
    missing_action: &str,
    permission_action: &str,
) -> RuntimeHealthItem {
    let exists = path.is_dir();
    let write_probe = if exists {
        folder_write_probe(&path)
    } else {
        Err("folder is missing".to_string())
    };
    let ok = exists && write_probe.is_ok();
    let (status, message, next_action) = if ok {
        (
            "OK",
            format!("{label} is available and writable on this Windows profile."),
            "Continue local setup.".to_string(),
        )
    } else if exists {
        (
            "Needs access",
            format!("{label} exists, but Townlight cannot save files there."),
            permission_action.to_string(),
        )
    } else {
        (
            "Needs setup",
            format!("{label} has not been created yet."),
            missing_action.to_string(),
        )
    };
    let write_check = match &write_probe {
        Ok(()) => "ok".to_string(),
        Err(error) => error.clone(),
    };

    RuntimeHealthItem {
        id: id.to_string(),
        label: label.to_string(),
        ok,
        status,
        message,
        next_action,
        admin_detail: format!(
            "kind local-folder; path {}; exists {}; writable {}; write_check {}",
            path.display(),
            exists,
            write_probe.is_ok(),
            write_check
        ),
        actionable: false,
    }
}

fn task_queue_schema_unreachable_health(endpoint: &str) -> RuntimeHealthItem {
    RuntimeHealthItem {
        id: "task-queue-schema".to_string(),
        label: "Task queue schema".to_string(),
        ok: false,
        status: "Needs services",
        message: "City workflow services are not running yet, so Townlight cannot verify the PostgreSQL task queue schema.".to_string(),
        next_action: "Start or repair City workflow services after the local data store is installed.".to_string(),
        admin_detail: format!("kind postgres-task-queue-schema; endpoint {endpoint}; http_status none"),
        actionable: false,
    }
}

fn task_queue_schema_health_from_response(
    endpoint: &str,
    http_status: u16,
    body: &str,
) -> RuntimeHealthItem {
    let parsed = serde_json::from_str::<serde_json::Value>(body).ok();
    let database = parsed.as_ref().and_then(|value| value.get("database"));
    let ok = database
        .and_then(|value| value.get("ok"))
        .and_then(|value| value.as_bool())
        .unwrap_or(false);
    let database_status = database
        .and_then(|value| value.get("status"))
        .and_then(|value| value.as_str())
        .unwrap_or("unknown");
    let detail_message = database
        .and_then(|value| value.get("message"))
        .and_then(|value| value.as_str())
        .unwrap_or("City workflow services did not report database queue schema detail.");
    let (status, next_action) = if ok {
        ("OK", "Continue local setup.")
    } else {
        match database_status {
            "migrations-needed" => (
                "Needs migrations",
                "Run Install or Repair for City workflow services after the local data store is ready.",
            ),
            "missing" => (
                "Needs configuration",
                "Repair City workflow services so they receive the local database connection.",
            ),
            "unavailable" => (
                "Needs data store",
                "Start or repair the Local data store, then check City workflow services again.",
            ),
            _ => (
                "Needs attention",
                "Check City workflow services and repair the local runtime if the status does not clear.",
            ),
        }
    };

    RuntimeHealthItem {
        id: "task-queue-schema".to_string(),
        label: "Task queue schema".to_string(),
        ok,
        status,
        message: detail_message.to_string(),
        next_action: next_action.to_string(),
        admin_detail: format!(
            "kind postgres-task-queue-schema; endpoint {endpoint}; http_status {http_status}; database_status {database_status}"
        ),
        actionable: false,
    }
}

fn python_services_endpoint(manifest: &RuntimeManifest) -> Option<&str> {
    manifest.services.iter().find_map(|service| {
        if service.id == "python-services" {
            if let HealthDefinition::Http { endpoint } = &service.health {
                return Some(endpoint.as_str());
            }
        }
        None
    })
}

/// How to restart the Python services on the System Health page.
///
/// Stop on that card also ends the background work queue, because both run from
/// the same program file. Start on the queue's card starts everything that the
/// queue needs first, so this one step leaves all of them running.
fn python_services_restart_step(manifest: &RuntimeManifest) -> Result<String, String> {
    Ok(format!(
        "choose Stop on {}, then choose Start on {}, which starts both",
        service_by_id(manifest, "python-services")?.label,
        service_by_id(manifest, "task-queue")?.label
    ))
}

/// Departments that run without their own service. The Python services keep
/// running, and answer their health check, when one of these cannot open its
/// database, so each one is read from the `spine` part of that answer.
const DATABASE_DEPARTMENTS: [(&str, &str); 4] = [
    ("elections", "Elections"),
    ("library", "Library"),
    ("safety", "Safety"),
    ("utilities", "Utilities"),
];

struct StoppedDepartment {
    id: &'static str,
    label: &'static str,
    reason: String,
    restart_step: String,
}

fn stopped_departments_from_response(restart_step: &str, body: &str) -> Vec<StoppedDepartment> {
    let Ok(payload) = serde_json::from_str::<serde_json::Value>(body) else {
        return Vec::new();
    };
    DATABASE_DEPARTMENTS
        .into_iter()
        .filter_map(|(id, label)| {
            let entry = &payload["spine"]["departments"][id];
            (entry["backend"] == "unavailable").then(|| StoppedDepartment {
                id,
                label,
                reason: entry["reason"].as_str().unwrap_or("not reported").into(),
                restart_step: restart_step.to_string(),
            })
        })
        .collect()
}

/// Message and next step for the stopped departments, in words for city staff.
fn stopped_departments_text(stopped: &[&StoppedDepartment]) -> (String, String) {
    let names: Vec<&str> = stopped.iter().map(|department| department.label).collect();
    let (names, verb, its) = match names.as_slice() {
        [one] => (one.to_string(), "is", "its"),
        [first @ .., last] => (format!("{} and {last}", first.join(", ")), "are", "their"),
        [] => return (String::new(), String::new()),
    };
    let restart_step = &stopped[0].restart_step;
    (
        format!("{names} {verb} stopped because Townlight cannot open {its} database. Saved records were not changed."),
        format!("Ask a Townlight admin to {restart_step}. If {names} {verb} still stopped, choose Support Bundle and give the bundle to IT support."),
    )
}

/// Show each stopped department, and do not call the Python services OK.
fn add_stopped_departments(health: &mut Vec<RuntimeHealthItem>, stopped: &[StoppedDepartment]) {
    if stopped.is_empty() {
        return;
    }
    let (message, _) = stopped_departments_text(&stopped.iter().collect::<Vec<_>>());
    if let Some(services) = health
        .iter_mut()
        .find(|item| item.id == "python-services" && item.ok)
    {
        services.ok = false;
        services.status = "Needs attention";
        services.message = format!("{} is running, but {message}", services.label);
        services.next_action = "Follow the next step for each stopped department.".to_string();
    }
    // Directly after the desktop shell, so a stopped department is easy to see.
    let position = health.len().min(1);
    health.splice(
        position..position,
        stopped.iter().map(|department| {
            let (message, next_action) = stopped_departments_text(&[department]);
            RuntimeHealthItem {
                id: format!("department-{}", department.id),
                label: department.label.to_string(),
                ok: false,
                status: "Stopped",
                message,
                next_action,
                admin_detail: format!(
                    "kind department-store; department {}; backend unavailable; reason {}",
                    department.id, department.reason
                ),
                actionable: false,
            }
        }),
    );
}

fn folder_write_probe(path: &Path) -> Result<(), String> {
    let check_path = path.join(format!(
        ".townlight-health-check-{}-{}.tmp",
        std::process::id(),
        now_unix_seconds()
    ));
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&check_path)
        .map_err(|error| format!("could not create temporary write check: {error}"))?;
    if let Err(error) = file.write_all(b"Townlight local folder health check\n") {
        let _ = fs::remove_file(&check_path);
        return Err(format!("could not write temporary check file: {error}"));
    }
    drop(file);
    fs::remove_file(&check_path)
        .map_err(|error| format!("could not remove temporary write check: {error}"))?;
    Ok(())
}

pub fn runtime_health() -> Result<Vec<RuntimeHealthItem>, String> {
    let (mut health, stopped) = service_runtime_health()?;
    add_stopped_departments(&mut health, &stopped);
    Ok(health)
}

/// Health of the desktop, the folders and the services, with the departments
/// that are stopped inside the running Python services returned beside it.
fn service_runtime_health() -> Result<(Vec<RuntimeHealthItem>, Vec<StoppedDepartment>), String> {
    let manifest = parse_manifest()?;
    validate_manifest(&manifest)?;
    let state = read_state()?;
    let mut health = vec![RuntimeHealthItem {
        id: "desktop-shell".to_string(),
        label: "Desktop shell".to_string(),
        ok: true,
        status: "OK",
        message: "Tauri/WebView2 shell is running locally.".to_string(),
        next_action: "Continue the Windows local setup.".to_string(),
        admin_detail: "The desktop process is active.".to_string(),
        actionable: false,
    }];
    health.push(local_folder_health(
        "local-data-folder",
        "City data folder",
        data_root(),
        "Use First Run or Repair to create the city data folder.",
        "Choose another city data folder in Settings or ask IT to grant write access.",
    ));
    health.push(local_folder_health(
        "backup-folder",
        "Backup folder",
        backup_root(),
        "Use First Run or Backup Now to create the backup folder.",
        "Choose another backup folder in Settings or ask IT to grant write access.",
    ));
    let mut stopped = Vec::new();
    // Read the runtime once. With a second reading, a service could look OK
    // while the reading that names its stopped departments had failed.
    let mut python_services_ok = false;
    if let Some(endpoint) = python_services_endpoint(&manifest) {
        health.push(match http_get_response(endpoint) {
            Some((status_code, body)) => {
                python_services_ok = (200..300).contains(&status_code);
                stopped = stopped_departments_from_response(
                    &python_services_restart_step(&manifest)?,
                    &body,
                );
                task_queue_schema_health_from_response(endpoint, status_code, &body)
            }
            None => task_queue_schema_unreachable_health(endpoint),
        });
    }
    health.extend(manifest.services.iter().map(|service| {
        let ok = if service.id == "python-services" {
            python_services_ok
        } else {
            probe_service_health(service, &state)
        };
        service_health(service, &state, ok)
    }));
    Ok((health, stopped))
}

fn target_services<'a>(
    manifest: &'a RuntimeManifest,
    service_id: Option<&str>,
) -> Result<Vec<&'a ServiceDefinition>, String> {
    if let Some(id) = service_id {
        return manifest
            .services
            .iter()
            .find(|service| service.id == id)
            .map(|service| vec![service])
            .ok_or_else(|| format!("Unknown supervisor service: {id}"));
    }
    Ok(manifest.services.iter().collect())
}

fn service_by_id<'a>(
    manifest: &'a RuntimeManifest,
    service_id: &str,
) -> Result<&'a ServiceDefinition, String> {
    manifest
        .services
        .iter()
        .find(|service| service.id == service_id)
        .ok_or_else(|| format!("Unknown supervisor service: {service_id}"))
}

fn target_services_with_start_dependencies<'a>(
    manifest: &'a RuntimeManifest,
    service_id: Option<&str>,
) -> Result<Vec<&'a ServiceDefinition>, String> {
    let Some(id) = service_id else {
        return Ok(manifest.services.iter().collect());
    };
    let mut services = Vec::new();
    if matches!(id, "python-services" | "task-queue") {
        services.push(service_by_id(manifest, "postgres")?);
    }
    if id == "task-queue" {
        services.push(service_by_id(manifest, "python-services")?);
    }
    services.push(service_by_id(manifest, id)?);
    services.dedup_by(|left, right| left.id == right.id);
    Ok(services)
}

fn ensure_runtime_dirs(service: &ServiceDefinition) -> Result<(), String> {
    fs::create_dir_all(data_root().join("logs"))
        .map_err(|error| format!("Could not create runtime log folder: {error}"))?;
    fs::create_dir_all(data_root().join("files"))
        .map_err(|error| format!("Could not create local document storage: {error}"))?;
    fs::create_dir_all(backup_root())
        .map_err(|error| format!("Could not create local backup folder: {error}"))?;
    if service.id == "postgres" {
        fs::create_dir_all(data_root().join("postgres"))
            .map_err(|error| format!("Could not create local database folder: {error}"))?;
    }
    if service.id == "model-runtime" {
        fs::create_dir_all(data_root().join("models").join("ollama"))
            .map_err(|error| format!("Could not create local model runtime folder: {error}"))?;
    }
    if let Some(parent) = service_log_path(service).parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    Ok(())
}

fn install_or_repair(
    action: &str,
    manifest: &RuntimeManifest,
    services: &[&ServiceDefinition],
) -> Result<SupervisorActionResult, String> {
    let payload_manifest = parse_payload_manifest()?;
    validate_payload_manifest(manifest, &payload_manifest)?;
    let payloads = payloads_for_services(&payload_manifest, services);
    let missing_payloads = install_runtime_payloads(&payloads)?;
    let mut state = read_state()?;
    let mut missing_required = Vec::new();
    for service in services {
        ensure_runtime_dirs(service)?;
        let binary_exists =
            !service_needs_binary(service) || service_binary_path(service).is_file();
        if service.required && !binary_exists {
            missing_required.push(service.label.clone());
        }
        update_service_state(&mut state, &service.id, binary_exists, None, action);
    }
    write_state(&state)?;

    if missing_required.is_empty() && missing_payloads.is_empty() {
        Ok(SupervisorActionResult {
            accepted: true,
            action: action.to_string(),
            service_id: None,
            status: "Installed",
            message:
                "The bundled local runtime payloads, folders, and service state were prepared."
                    .to_string(),
            next_action: "Start the local services and run health verification.".to_string(),
        })
    } else {
        let mut details = Vec::new();
        if !missing_payloads.is_empty() {
            details.push(format!("missing payloads: {}", missing_payloads.join(", ")));
        }
        if !missing_required.is_empty() {
            details.push(format!(
                "missing service executables: {}",
                missing_required.join(", ")
            ));
        }
        Ok(SupervisorActionResult {
            accepted: false,
            action: action.to_string(),
            service_id: None,
            status: "Needs runtime files",
            message: format!(
                "Local folders were prepared, but required Windows runtime files are incomplete: {}.",
                details.join("; ")
            ),
            next_action: "Repair or install the bundled Windows runtime files, then retry."
                .to_string(),
        })
    }
}

fn repair_services(
    manifest: &RuntimeManifest,
    services: &[&ServiceDefinition],
) -> Result<SupervisorActionResult, String> {
    let install_result = install_or_repair("repair", manifest, services)?;
    if !install_result.accepted {
        return Ok(install_result);
    }
    let start_result = start_services(services, true)?;
    Ok(SupervisorActionResult {
        accepted: start_result.accepted,
        action: "repair".to_string(),
        service_id: start_result.service_id,
        status: if start_result.accepted {
            "Repaired"
        } else {
            start_result.status
        },
        message: format!(
            "{} {}",
            install_result.message.trim_end_matches('.'),
            start_result.message
        ),
        next_action: "Run Check from System Health after services finish warming up.".to_string(),
    })
}

fn start_services(
    services: &[&ServiceDefinition],
    allow_repair_reset: bool,
) -> Result<SupervisorActionResult, String> {
    let mut state = read_state()?;
    let mut started = Vec::new();
    let mut notes = Vec::new();
    for service in services {
        ensure_runtime_dirs(service)?;
        if service.id == "postgres" {
            let binary = service_binary_path(service);
            if !binary.is_file() {
                return Ok(SupervisorActionResult {
                    accepted: false,
                    action: "start".to_string(),
                    service_id: Some(service.id.clone()),
                    status: "Needs install",
                    message: format!(
                        "{} cannot start because {} is missing.",
                        service.label,
                        binary.display()
                    ),
                    next_action: "Install or repair the bundled Windows runtime files, then retry."
                        .to_string(),
                });
            }
            if let Some(note) = start_postgres_service(service, allow_repair_reset)? {
                notes.push(note);
            }
            update_service_state(&mut state, &service.id, true, None, "start");
            started.push(service.label.clone());
            continue;
        }
        if probe_service_health(service, &state) {
            let existing_pid = service_state(&state, service).and_then(|entry| entry.pid);
            update_service_state(&mut state, &service.id, true, existing_pid, "start");
            started.push(service.label.clone());
            continue;
        }
        if !service_needs_binary(service) {
            update_service_state(&mut state, &service.id, true, None, "start");
            started.push(service.label.clone());
            continue;
        }
        let binary = service_binary_path(service);
        let existing_pids = process_ids_for_executable(&binary);
        if !binary.is_file() {
            return Ok(SupervisorActionResult {
                accepted: false,
                action: "start".to_string(),
                service_id: Some(service.id.clone()),
                status: "Needs install",
                message: format!(
                    "{} cannot start because {} is missing.",
                    service.label,
                    binary.display()
                ),
                next_action: "Install or repair the bundled Windows runtime files, then retry."
                    .to_string(),
            });
        }
        let log_path = service_log_path(service);
        let log = OpenOptions::new()
            .create(true)
            .append(true)
            .open(&log_path)
            .map_err(|error| format!("Could not open {}: {error}", log_path.display()))?;
        let mut command = Command::new(&binary);
        command
            .args(service_arg_values(service))
            .envs(service_environment(service)?)
            .stdout(Stdio::from(log.try_clone().map_err(|error| {
                format!("Could not prepare service log: {error}")
            })?))
            .stderr(Stdio::from(log));
        if let Some(parent) = binary.parent() {
            command.current_dir(parent);
        }
        let child = command
            .spawn()
            .map_err(|error| format!("Could not start {}: {error}", service.label))?;
        let pid = settled_service_pid(&binary, child.id(), &existing_pids);
        update_service_state(&mut state, &service.id, true, Some(pid), "start");
        started.push(service.label.clone());
    }
    write_state(&state)?;

    Ok(SupervisorActionResult {
        accepted: true,
        action: "start".to_string(),
        service_id: None,
        status: "Started",
        message: if notes.is_empty() {
            format!(
                "Started or verified local runtime service state for {}.",
                started.join(", ")
            )
        } else {
            format!(
                "Started or verified local runtime service state for {}. {}",
                started.join(", "),
                notes.join(" ")
            )
        },
        next_action: "Run health verification after services finish warming up.".to_string(),
    })
}

fn stop_pid(pid: u32) -> bool {
    if cfg!(target_os = "windows") {
        Command::new(system32_exe("taskkill.exe"))
            .arg("/PID")
            .arg(pid.to_string())
            .arg("/T")
            .arg("/F")
            .stdout(Stdio::null())
            .stderr(Stdio::null())
            .status()
            .map(|status| status.success())
            .unwrap_or(false)
    } else {
        Command::new("kill")
            .arg(pid.to_string())
            .status()
            .map(|status| status.success())
            .unwrap_or(false)
    }
}

fn stop_services(services: &[&ServiceDefinition]) -> Result<SupervisorActionResult, String> {
    let mut state = read_state()?;
    let mut stopped = Vec::new();
    for service in services {
        if service.id == "postgres" {
            if postgres_tcp_ready() {
                let binary = service_binary_path(service);
                if binary.is_file() {
                    command_status_with_timeout(
                        Command::new(binary)
                            .arg("stop")
                            .arg("-D")
                            .arg(postgres_data_dir())
                            .arg("-m")
                            .arg("fast")
                            .arg("-w")
                            .arg("-t")
                            .arg("120")
                            .stdout(Stdio::null())
                            .stderr(Stdio::null()),
                        "Local data store stop",
                        Duration::from_secs(125),
                    )?;
                }
            }
            // A live-directory backup must never follow a forced PostgreSQL
            // termination. Preserve an incomplete shutdown for Start/recovery.
            if postgres_tcp_ready() || postgres_pid_file().exists() {
                return Err("PostgreSQL has not completed a clean shutdown. Use Start to recover, then Stop and retry; no backup or profile change was made.".to_string());
            }
            update_service_state(&mut state, &service.id, true, None, "stop");
            stopped.push(service.label.clone());
            continue;
        }
        if let Some(pid) = service_state(&state, service).and_then(|entry| entry.pid) {
            let _ = stop_pid(pid);
        }
        if service_needs_binary(service) {
            let _ = stop_processes_for_executable(&service_binary_path(service));
        }
        update_service_state(&mut state, &service.id, true, None, "stop");
        stopped.push(service.label.clone());
    }
    write_state(&state)?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "stop".to_string(),
        service_id: None,
        status: "Stopped",
        message: format!(
            "Stopped local runtime service state for {}.",
            stopped.join(", ")
        ),
        next_action: "Start services again from System Health when needed.".to_string(),
    })
}

fn service_process_health_ok(service: &ServiceDefinition, state: &RuntimeState) -> bool {
    match &service.health {
        HealthDefinition::Tcp { host, port } => tcp_health_ok(host, *port),
        HealthDefinition::Http { endpoint } => http_health_ok(endpoint),
        HealthDefinition::Supervisor { .. } => service_state(state, service)
            .and_then(|entry| entry.pid)
            .map(process_running)
            .unwrap_or(false),
        HealthDefinition::Filesystem { .. } => false,
    }
}

fn wait_for_services_to_release_profile(services: &[&ServiceDefinition]) {
    for _ in 0..PROFILE_REPLACE_ATTEMPTS {
        let state = read_state().unwrap_or_default();
        if services
            .iter()
            .all(|service| !service_process_health_ok(service, &state))
        {
            return;
        }
        thread::sleep(PROFILE_REPLACE_RETRY_DELAY);
    }
}

fn prepare_log_artifacts(services: &[&ServiceDefinition]) -> Result<PathBuf, String> {
    let logs_dir = data_root().join("logs");
    fs::create_dir_all(&logs_dir).map_err(|error| {
        format!(
            "Could not create logs folder {}: {error}",
            logs_dir.display()
        )
    })?;
    let mut service_lines = Vec::new();
    for service in services {
        ensure_runtime_dirs(service)?;
        let log_path = service_log_path(service);
        if let Some(parent) = log_path.parent() {
            fs::create_dir_all(parent)
                .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
        }
        if !log_path.is_file() {
            fs::write(
                &log_path,
                format!(
                    "{} log file prepared by Townlight System Health.\nService id: {}\n",
                    service.label, service.id
                ),
            )
            .map_err(|error| format!("Could not prepare {}: {error}", log_path.display()))?;
        }
        service_lines.push(format!(
            "- {} (`{}`): {}",
            service.label,
            service.id,
            log_path
                .file_name()
                .map(|name| name.to_string_lossy().to_string())
                .unwrap_or_else(|| log_path.display().to_string())
        ));
    }
    let readme = format!(
        "Townlight Local Logs\n\nThis folder is stored inside the selected city data folder.\nUse these files when IT or Townlight support asks for local runtime evidence.\n\nSelected service logs:\n{}\n\nCity data folder:\n{}\n",
        service_lines.join("\n"),
        data_root().display()
    );
    fs::write(logs_dir.join("README.txt"), readme)
        .map_err(|error| format!("Could not write logs README: {error}"))?;
    Ok(logs_dir)
}

fn log_action(services: &[&ServiceDefinition]) -> Result<SupervisorActionResult, String> {
    let logs_dir = prepare_log_artifacts(services)?;
    crate::local_shell::open_local_folder(&logs_dir)?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "logs".to_string(),
        service_id: services.first().map(|service| service.id.clone()),
        status: "Logs folder open",
        message: format!(
            "Prepared and opened the Townlight logs folder under the selected city data folder: {}.",
            logs_dir.display()
        ),
        next_action: "Share README.txt and the relevant service log with IT or Townlight support."
            .to_string(),
    })
}

fn create_support_bundle(services: &[&ServiceDefinition]) -> Result<PathBuf, String> {
    let created = now_unix_seconds();
    let bundle_root = support_bundle_root();
    fs::create_dir_all(&bundle_root).map_err(|error| {
        format!(
            "Could not create support bundle folder {}: {error}",
            bundle_root.display()
        )
    })?;
    let destination = bundle_root.join(format!(
        "townlight-support-bundle-{created}-{}",
        std::process::id()
    ));
    fs::create_dir_all(&destination).map_err(|error| {
        format!(
            "Could not create support bundle {}: {error}",
            destination.display()
        )
    })?;

    let mut bundle_notes = Vec::new();
    if let Err(error) = prepare_log_artifacts(services) {
        bundle_notes.push(format!("Could not prepare live log artifacts: {error}"));
    }
    let bundle_logs = destination.join("logs");
    fs::create_dir_all(&bundle_logs).map_err(|error| {
        format!(
            "Could not create support bundle logs folder {}: {error}",
            bundle_logs.display()
        )
    })?;
    for service in services {
        let source = service_log_path(service);
        if source.is_file() {
            match source.file_name() {
                Some(file_name) => {
                    if let Err(error) = fs::copy(&source, bundle_logs.join(file_name)) {
                        bundle_notes.push(format!(
                            "Could not copy service log {} into support bundle: {error}",
                            source.display()
                        ));
                    }
                }
                None => {
                    bundle_notes.push(format!("Could not name service log {}", source.display()))
                }
            }
        }
    }

    let health = match runtime_health() {
        Ok(health) => serde_json::to_value(health)
            .map_err(|error| format!("Could not serialize health summary: {error}"))?,
        Err(error) => {
            bundle_notes.push(format!("Could not collect runtime health: {error}"));
            serde_json::json!({ "error": error })
        }
    };
    fs::write(
        destination.join("health-summary.json"),
        format!(
            "{}\n",
            serde_json::to_string_pretty(&health)
                .map_err(|error| format!("Could not serialize health summary: {error}"))?
        ),
    )
    .map_err(|error| format!("Could not write support bundle health summary: {error}"))?;

    let runtime_state = match read_state() {
        Ok(state) => serde_json::to_value(state)
            .map_err(|error| format!("Could not serialize runtime state: {error}"))?,
        Err(error) => {
            bundle_notes.push(format!("Could not collect runtime state: {error}"));
            serde_json::json!({ "error": error })
        }
    };
    fs::write(
        destination.join("runtime-state.json"),
        format!(
            "{}\n",
            serde_json::to_string_pretty(&runtime_state)
                .map_err(|error| format!("Could not serialize runtime state: {error}"))?
        ),
    )
    .map_err(|error| format!("Could not write support bundle runtime state: {error}"))?;

    let selected_services = services
        .iter()
        .map(|service| format!("{} ({})", service.label, service.id))
        .collect::<Vec<_>>();
    let readme = format!(
        "Townlight Support Bundle\n\nThis local package contains health, runtime-state, and selected service logs for Townlight support or local IT.\nIt does not copy city records, uploaded documents, backup contents, or local secrets.\n\nSelected services:\n{}\n\nCity data folder:\n{}\nBackup folder:\n{}\n\nShare this support bundle folder only with trusted Townlight support or city IT.\n",
        selected_services.join("\n"),
        data_root().display(),
        backup_root().display()
    );
    fs::write(destination.join("README.txt"), readme)
        .map_err(|error| format!("Could not write support bundle README: {error}"))?;
    if !bundle_notes.is_empty() {
        fs::write(
            destination.join("collection-notes.txt"),
            format!("{}\n", bundle_notes.join("\n")),
        )
        .map_err(|error| format!("Could not write support bundle collection notes: {error}"))?;
    }

    let (files, skipped_files) = collect_backup_files_with_skips(&destination)?;
    let manifest = SupportBundleManifest {
        schema_version: 1,
        kind: "support-bundle".to_string(),
        created_unix_seconds: created,
        source_root: townlight_root().display().to_string(),
        data_source: data_root().display().to_string(),
        backup_root: backup_root().display().to_string(),
        selected_services: services.iter().map(|service| service.id.clone()).collect(),
        file_count: files.len(),
        files,
        skipped_files,
    };
    fs::write(
        destination.join("support-manifest.json"),
        format!(
            "{}\n",
            serde_json::to_string_pretty(&manifest)
                .map_err(|error| format!("Could not serialize support manifest: {error}"))?
        ),
    )
    .map_err(|error| format!("Could not write support bundle manifest: {error}"))?;

    Ok(destination)
}

fn support_bundle_action(
    services: &[&ServiceDefinition],
) -> Result<SupervisorActionResult, String> {
    let bundle = create_support_bundle(services)?;
    let open_result = crate::local_shell::open_local_folder(&bundle);
    let open_note = open_result
        .err()
        .map(|error| format!(" Folder open was skipped or blocked: {error}"))
        .unwrap_or_default();
    Ok(SupervisorActionResult {
        accepted: true,
        action: "support-bundle".to_string(),
        service_id: if services.len() == 1 {
            services.first().map(|service| service.id.clone())
        } else {
            None
        },
        status: "Support bundle ready",
        message: format!(
            "Created a Townlight support bundle with health, runtime-state, selected service logs, and support-manifest.json at {}.{}",
            bundle.display(),
            open_note
        ),
        next_action: format!(
            "Verify {} exists, then share README.txt and support-manifest.json only with trusted Townlight support or city IT.",
            bundle.join("support-manifest.json").display()
        )
            .to_string(),
    })
}

/// Mark an accepted all-services result so a deferred local AI reads as
/// deferred rather than as a silently missing service.
fn note_deferred_model_runtime(
    mut result: SupervisorActionResult,
    deferred: bool,
) -> SupervisorActionResult {
    if deferred && result.accepted {
        result.message = format!(
            "{} The local AI model runtime is deferred, so it was not started.",
            result.message
        );
    }
    result
}

/// Health over the selected services, ignoring services the caller deliberately
/// left out of this check (for example the model runtime when local AI is deferred).
fn health_action_excluding(
    service_id: Option<&str>,
    excluded: &[&str],
) -> Result<SupervisorActionResult, String> {
    let (health, stopped) = service_runtime_health()?;
    Ok(health_action_result(
        &health, &stopped, service_id, excluded,
    ))
}

fn health_action_result(
    health: &[RuntimeHealthItem],
    stopped: &[StoppedDepartment],
    service_id: Option<&str>,
    excluded: &[&str],
) -> SupervisorActionResult {
    let services_ok = health
        .iter()
        .filter(|item| item.id != "desktop-shell")
        .filter(|item| !excluded.contains(&item.id.as_str()))
        .filter(|item| service_id.map(|id| item.id == id).unwrap_or(true))
        .all(|item| item.ok);
    // The departments run inside the Python services.
    let stopped: Vec<&StoppedDepartment> = stopped
        .iter()
        .filter(|_| service_id.is_none_or(|id| id == "python-services"))
        .collect();
    let (stopped_message, stopped_next_action) = stopped_departments_text(&stopped);
    let ok = services_ok && stopped.is_empty();
    SupervisorActionResult {
        accepted: ok,
        action: "health".to_string(),
        service_id: service_id.map(str::to_string),
        status: if ok { "Ready" } else { "Needs attention" },
        message: if ok {
            "Selected local runtime services passed health checks.".to_string()
        } else if services_ok {
            stopped_message
        } else {
            format!("One or more selected local runtime services are not healthy yet. {stopped_message}")
                .trim_end()
                .to_string()
        },
        next_action: if ok {
            "Continue first-run health verification.".to_string()
        } else if services_ok {
            stopped_next_action
        } else {
            "Install, start, or repair the local runtime services, then run health again."
                .to_string()
        },
    }
}

fn wait_for_services_health(services: &[&ServiceDefinition]) -> Result<(), String> {
    for _ in 0..120 {
        let state = read_state()?;
        if services
            .iter()
            .filter(|service| service.required)
            .all(|service| probe_service_health(service, &state))
        {
            return Ok(());
        }
        thread::sleep(Duration::from_millis(500));
    }
    Ok(())
}

fn services_have_startable_runtime(services: &[&ServiceDefinition]) -> bool {
    services
        .iter()
        .all(|service| !service_needs_binary(service) || service_binary_path(service).is_file())
}

fn rewrite_service_state_after_restore(services: &[&ServiceDefinition]) -> Result<(), String> {
    let mut state = read_state().unwrap_or_default();
    for service in services {
        let installed = !service_needs_binary(service) || service_binary_path(service).is_file();
        update_service_state(&mut state, &service.id, installed, None, "restore");
    }
    write_state(&state)
}

/// The services first-run health must install, start and verify.
///
/// A deferred local AI means the bundled model runtime (and its multi-gigabyte
/// payload) is out of scope for setup; every other required service stays in.
fn bootstrap_services<'a>(
    manifest: &'a RuntimeManifest,
    local_ai_deferred: bool,
) -> Vec<&'a ServiceDefinition> {
    manifest
        .services
        .iter()
        .filter(|service| !(local_ai_deferred && service.id == "model-runtime"))
        .collect()
}

pub(crate) fn bootstrap_required_runtime(
    local_ai_deferred: bool,
) -> Result<SupervisorActionResult, String> {
    let manifest = parse_manifest()?;
    validate_manifest(&manifest)?;
    // Local AI is optional. When the operator deferred it, do not install or
    // start the bundled model runtime during first-run health: that service
    // carries the multi-gigabyte runtime payload and must not gate setup.
    let excluded: &[&str] = if local_ai_deferred {
        &["model-runtime"]
    } else {
        &[]
    };
    let services = bootstrap_services(&manifest, local_ai_deferred);

    let install = install_or_repair("install", &manifest, &services)?;
    if !install.accepted {
        return Ok(SupervisorActionResult {
            accepted: false,
            action: "bootstrap".to_string(),
            service_id: None,
            status: install.status,
            message: format!(
                "Townlight could not prepare the required local runtime files. {}",
                install.message
            ),
            next_action: install.next_action,
        });
    }

    let start = start_services(&services, true)?;
    if !start.accepted {
        return Ok(SupervisorActionResult {
            accepted: false,
            action: "bootstrap".to_string(),
            service_id: start.service_id,
            status: start.status,
            message: format!(
                "Townlight prepared the runtime files, but a required service did not start. {}",
                start.message
            ),
            next_action: start.next_action,
        });
    }

    wait_for_services_health(&services)?;
    // One stopped department must not lock the whole city out of setup, so it is
    // named in the result below and in System Health, but does not fail setup.
    let check = || -> Result<_, String> {
        let (health, stopped) = service_runtime_health()?;
        Ok((health_action_result(&health, &[], None, excluded), stopped))
    };
    let (mut health, mut stopped) = check()?;
    // The HTTP listener can respond before its database readiness check.
    for _ in 0..30 {
        if health.accepted {
            break;
        }
        thread::sleep(Duration::from_secs(1));
        (health, stopped) = check()?;
    }
    if !health.accepted {
        return Ok(SupervisorActionResult {
            accepted: false,
            action: "bootstrap".to_string(),
            service_id: None,
            status: health.status,
            message: format!(
                "Townlight started local services, but health verification is not complete. {}",
                health.message
            ),
            next_action: health.next_action,
        });
    }

    let (stopped_message, _) = stopped_departments_text(&stopped.iter().collect::<Vec<_>>());
    Ok(SupervisorActionResult {
        accepted: true,
        action: "bootstrap".to_string(),
        service_id: None,
        status: "Ready",
        message: format!(
            "Townlight prepared, started, and verified the required local runtime services. {stopped_message}"
        )
        .trim_end()
        .to_string(),
        next_action: "Finish first-run setup and begin local city work.".to_string(),
    })
}

fn backup_action() -> Result<SupervisorActionResult, String> {
    stop_data_writers_for_snapshot()?;
    let destination = create_backup("manual")?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "backup".to_string(),
        service_id: None,
        status: "Backup complete",
        message: format!(
            "Townlight local data and configuration were backed up to {}; manifest: {}.",
            destination.display(),
            destination.join("backup-manifest.json").display()
        ),
        next_action: format!(
            "Local data services remain stopped. Use Start to resume; keep {} for recovery.",
            destination.join("backup-manifest.json").display()
        )
        .to_string(),
    })
}

/// How long Townlight waits for the services that it stopped for a backup.
const SERVICES_READY_LIMIT: Duration = Duration::from_secs(180);

/// Every service that `stop_data_writers_for_snapshot` stops, in start order.
fn snapshot_services(manifest: &RuntimeManifest) -> Result<Vec<&ServiceDefinition>, String> {
    target_services_with_start_dependencies(manifest, Some("task-queue"))
}

/// What is not ready yet after a start.
#[derive(Debug, Default, PartialEq)]
struct NotReady {
    /// Labels of the services that do not answer their own health check.
    services: Vec<String>,
    /// The runtime's `/ready` check that did not pass. That check stops at the
    /// first module whose tables it cannot use, so this can be another module
    /// than Records.
    check: Option<String>,
}

impl NotReady {
    fn is_empty(&self) -> bool {
        self.services.is_empty() && self.check.is_none()
    }
}

/// Name the check that the runtime's `/ready` answer reports as failed.
fn failed_ready_check(body: &str) -> String {
    let payload = serde_json::from_str::<serde_json::Value>(body).unwrap_or_default();
    let reason = payload["reason"].as_str().unwrap_or("no reason given");
    match reason {
        "domain-inactive" => "Records is not turned on in the running services",
        "domain-schema-unavailable" => "the Records database tables",
        "meetings-schema-unready" => "the Meetings database tables",
        "code-schema-unavailable" => "the Code database tables",
        "zoning-schema-unavailable" => "the Zoning database tables",
        "planning-schema-unavailable" => "the Planning database tables",
        "planning-providers-unavailable" => "the modules that Planning needs",
        "permitting-schema-unavailable" => "the Permitting database tables",
        "inspections-schema-unavailable" => "the Inspections database tables",
        other => return format!("the readiness check ({other})"),
    }
    .to_string()
}

/// `check_modules` also asks the runtime's `/ready` check. It can pass only
/// after Records has moved to the database. No answer is awaited longer than
/// `time_left`. A runtime that has just started can answer slowly, so this check
/// is more patient than the System Health page.
fn services_not_ready(
    services: &[&ServiceDefinition],
    check_modules: bool,
    time_left: Duration,
) -> Result<NotReady, String> {
    let started = std::time::Instant::now();
    let state = read_state()?;
    let mut waiting = NotReady {
        services: services
            .iter()
            .filter(|service| {
                let patience = time_left.min(Duration::from_secs(5));
                !probe_service_health_within(service, &state, patience)
            })
            .map(|service| service.label.clone())
            .collect(),
        check: None,
    };
    if !check_modules || !waiting.services.is_empty() {
        return Ok(waiting);
    }
    for service in services {
        let HealthDefinition::Http { endpoint } = &service.health else {
            continue;
        };
        let ready = endpoint.replace("/health", "/ready");
        // This check opens the database, so it needs more time than /health.
        let patience = time_left
            .saturating_sub(started.elapsed())
            .clamp(Duration::from_millis(1), Duration::from_secs(10));
        waiting.check = match http_get_response_within(&ready, patience) {
            Some((200, _)) => None,
            Some((_, body)) => Some(failed_ready_check(&body)),
            None => Some("the readiness check (no answer)".to_string()),
        };
    }
    Ok(waiting)
}

/// Repeat `not_ready` until it names nothing or the time limit passes, and
/// return the last answer. `not_ready` gets the time that is left.
fn wait_until_ready(
    limit: Duration,
    delay: Duration,
    mut not_ready: impl FnMut(Duration) -> Result<NotReady, String>,
) -> Result<NotReady, String> {
    let started = std::time::Instant::now();
    let mut time_left = limit;
    loop {
        let waiting = not_ready(time_left)?;
        if waiting.is_empty() || started.elapsed() + delay >= limit {
            return Ok(waiting);
        }
        thread::sleep(delay);
        // The pause can last longer than asked. A try without time left would call
        // every service not ready, so the last real answer counts.
        time_left = limit.saturating_sub(started.elapsed());
        if time_left.is_zero() {
            return Ok(waiting);
        }
    }
}

/// Run `work` between `stop` and `restart`. `restart` runs on every way out, also
/// when `stop` fails after it has stopped some of the services.
fn with_services_stopped<T>(
    stop: impl FnOnce() -> Result<(), String>,
    work: impl FnOnce() -> Result<(), String>,
    restart: impl FnOnce() -> T,
) -> (Result<(), String>, T) {
    let outcome = stop().and_then(|()| work());
    (outcome, restart())
}

/// Start everything that the snapshot stopped and wait until it is ready.
fn restart_snapshot_services(manifest: &RuntimeManifest) -> Result<NotReady, String> {
    let services = snapshot_services(manifest)?;
    let started = start_services(&services, false)?;
    if !started.accepted {
        return Err(started.message);
    }
    let records_moved =
        matches!(crate::records_authority::read(), Ok(Some(journal)) if journal.phase == "active");
    wait_until_ready(
        SERVICES_READY_LIMIT,
        Duration::from_millis(500),
        |time_left| services_not_ready(&services, records_moved, time_left),
    )
}

/// The words for one action that stops the services and starts them again.
struct StoppedServicesAction {
    action: &'static str,
    ready_status: &'static str,
    ready_message: &'static str,
    ready_next_action: &'static str,
    /// What is true when the work is done but the services are not ready.
    done: &'static str,
    failed_status: &'static str,
    /// What is true when the work reported an error.
    failed: &'static str,
    /// The next step after an error, when the services run.
    retry: &'static str,
}

const PREPARE_RECORDS: StoppedServicesAction = StoppedServicesAction {
    action: "activate-records",
    ready_status: "Records is ready",
    ready_message: "Saved Records work is available for staff. Townlight kept the previous data and verified recovery backup.",
    ready_next_action: "Open Records to verify your saved work and review files attached from Townlight modules.",
    done: "Your saved Records work was moved and is safe. You do not need to prepare Records again.",
    failed_status: "Records was not prepared",
    failed: "",
    retry: "Choose Prepare Records again. If it fails again, open System Health,",
};

/// The move can report an error after it has made the database the home of the
/// Records work. The Prepare Records button is then gone.
const RECORDS_MOVED_WITH_ERROR: StoppedServicesAction = StoppedServicesAction {
    failed_status: "Records was moved, but one step failed",
    failed: PREPARE_RECORDS.done,
    retry: "Open Records and check your saved work. Then open System Health,",
    ..PREPARE_RECORDS
};

const RECORDS_STATE_UNKNOWN: StoppedServicesAction = StoppedServicesAction {
    failed_status: "Records needs IT support",
    failed: "Townlight cannot read whether your saved Records work was moved.",
    retry: "Do not prepare Records again before IT support has checked it. Open System Health,",
    ..PREPARE_RECORDS
};

/// Choose the words for a failed move from the saved state, not from the error.
fn failed_move_words() -> &'static StoppedServicesAction {
    match crate::records_authority::read() {
        Ok(Some(journal)) if journal.phase == "active" => &RECORDS_MOVED_WITH_ERROR,
        Ok(_) => &PREPARE_RECORDS,
        Err(_) => &RECORDS_STATE_UNKNOWN,
    }
}

const LOAD_RECORDS_DEMO: StoppedServicesAction = StoppedServicesAction {
    action: "load-records-demo",
    ready_status: "Demo ready",
    ready_message: "The canonical synthetic demo is loaded; repeat loading does not duplicate or overwrite work.",
    ready_next_action: "Review the visibly marked Records demonstration.",
    done: "The demonstration is loaded.",
    failed_status: "The demonstration was not loaded",
    failed: "",
    retry: "Load the demonstration again. If it fails again, open System Health,",
};

fn stopped_services_result(
    words: &StoppedServicesAction,
    manifest: &RuntimeManifest,
    outcome: Result<(), String>,
    restarted: Result<NotReady, String>,
) -> Result<SupervisorActionResult, String> {
    const SUPPORT: &str = "choose Support Bundle and give the bundle to IT support.";
    let all_ready = restarted.as_ref().is_ok_and(NotReady::is_empty);
    let start_queue = format!(
        "Open System Health and choose Start on {}. That also starts the services that it needs. If a service still does not start, {SUPPORT}",
        service_by_id(manifest, "task-queue")?.label
    );
    let (services_message, services_next_action) = match restarted {
        Err(error) => (
            format!(
                "Townlight could not start its services again: {}.",
                error.trim_end_matches('.')
            ),
            start_queue,
        ),
        Ok(waiting) if !waiting.services.is_empty() => (
            format!(
                "After {} minutes these services are not ready: {}.",
                SERVICES_READY_LIMIT.as_secs() / 60,
                waiting.services.join(", ")
            ),
            start_queue,
        ),
        Ok(NotReady {
            check: Some(check), ..
        }) => (
            format!(
                "The local services are running, but after {} minutes one check still fails: {check}.",
                SERVICES_READY_LIMIT.as_secs() / 60
            ),
            format!(
                "Open System Health, {}. If Townlight still does not work after that, {SUPPORT}",
                python_services_restart_step(manifest)?
            ),
        ),
        Ok(_) => (
            "The local services are running again.".to_string(),
            String::new(),
        ),
    };
    let (status, message, next_action) = match outcome {
        Ok(()) if all_ready => (
            words.ready_status,
            words.ready_message.to_string(),
            words.ready_next_action.to_string(),
        ),
        Ok(()) => (
            "Services are not ready yet",
            format!("{} {services_message}", words.done),
            services_next_action,
        ),
        Err(error) => (
            words.failed_status,
            format!(
                "{} {}. {services_message}",
                words.failed,
                error.trim_end_matches('.')
            )
            .trim_start()
            .to_string(),
            if all_ready {
                format!("{} {SUPPORT}", words.retry)
            } else {
                format!(
                    "{services_next_action} When the services run: {} {SUPPORT}",
                    words.retry
                )
            },
        ),
    };
    Ok(SupervisorActionResult {
        accepted: status == words.ready_status,
        action: words.action.to_string(),
        service_id: None,
        status,
        message,
        next_action,
    })
}

fn activate_records_action() -> Result<SupervisorActionResult, String> {
    crate::auth::require_admin_session()?;
    let _writer = crate::workflows::migration_write_fence()?;
    let manifest = parse_manifest()?;
    let (outcome, restarted) = with_services_stopped(
        stop_data_writers_for_snapshot,
        || move_records_to_database(&manifest),
        || restart_snapshot_services(&manifest),
    );
    let words = if outcome.is_err() {
        failed_move_words()
    } else {
        &PREPARE_RECORDS
    };
    stopped_services_result(words, &manifest, outcome, restarted)
}

fn move_records_to_database(manifest: &RuntimeManifest) -> Result<(), String> {
    let mut journal = if let Some(journal) = crate::records_authority::read()? {
        journal
    } else {
        crate::workflows::initialize_empty_migration_source()?;
        let (_, hash) = sha256_file(&data_root().join("workflows/city-work.json"))?;
        let journal = crate::records_authority::Journal {
            schema_version: 1,
            phase: "importing".to_string(),
            source_sha256: hash,
            backup_path: String::new(),
        };
        crate::records_authority::write(&journal)?;
        journal
    };
    if journal.backup_path.is_empty() {
        let backup = create_backup("pre-records-migration")?;
        verified_backup_manifest(&backup)?;
        journal.backup_path = backup
            .join("Data/workflows/city-work.json")
            .display()
            .to_string();
        crate::records_authority::write(&journal)?;
    }
    start_postgres_service(service_by_id(manifest, "postgres")?, false)?;
    let python = service_by_id(manifest, "python-services")?;
    let mut command = Command::new(service_binary_path(python));
    command.args(["-m", "townlight_runtime.records_cutover"]);
    for (name, value) in service_environment(python)? {
        command.env(name, value);
    }
    command.env(
        "TOWNLIGHT_MIGRATION_PROOF",
        crate::auth::domain_session_proof()?,
    );
    command_output(&mut command, "Records migration")?;
    if crate::records_authority::read()?.is_none_or(|receipt| receipt.phase != "active") {
        return Err(
            "Records migration has no active receipt; no legacy fallback is permitted.".to_string(),
        );
    }
    Ok(())
}

fn load_records_demo_action() -> Result<SupervisorActionResult, String> {
    crate::auth::require_admin_session()?;
    if crate::records_authority::read()?.is_none_or(|journal| journal.phase != "active") {
        return Err("Finish Records migration before loading its demonstration.".to_string());
    }
    let manifest = parse_manifest()?;
    let (outcome, restarted) = with_services_stopped(
        stop_data_writers_for_snapshot,
        || load_records_demo(&manifest),
        || restart_snapshot_services(&manifest),
    );
    let result = stopped_services_result(&LOAD_RECORDS_DEMO, &manifest, outcome, restarted)?;
    if !result.accepted {
        // The Records page shows an error in full. It refreshes Records after any
        // other answer, which would hide this message while the services are down.
        return Err(format!("{} {}", result.message, result.next_action));
    }
    Ok(result)
}

fn load_records_demo(manifest: &RuntimeManifest) -> Result<(), String> {
    let backup = create_backup("pre-demo")?;
    verified_backup_manifest(&backup)?;
    start_postgres_service(service_by_id(manifest, "postgres")?, false)?;
    let python = service_by_id(manifest, "python-services")?;
    let mut command = Command::new(service_binary_path(python));
    command.args(["-m", "townlight_runtime.records_demo"]);
    for (name, value) in service_environment(python)? {
        command.env(name, value);
    }
    command.env(
        "TOWNLIGHT_MIGRATION_PROOF",
        crate::auth::domain_session_proof()?,
    );
    command_output(&mut command, "Canonical Records demo").map(|_| ())
}

fn open_backup_folder_action() -> Result<SupervisorActionResult, String> {
    let path = backup_root();
    crate::local_shell::open_local_folder(&path)?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "open-backup-folder".to_string(),
        service_id: None,
        status: "Backup folder open",
        message: format!("Opened the Townlight backup folder: {}.", path.display()),
        next_action: "Use Backup Now before restore, reinstall, or uninstall work.".to_string(),
    })
}

fn restore_action(services: &[&ServiceDefinition]) -> Result<SupervisorActionResult, String> {
    let Some(source) = latest_backup_dir()? else {
        return Ok(SupervisorActionResult {
            accepted: false,
            action: "restore".to_string(),
            service_id: None,
            status: "No backup found",
            message: format!(
                "No Townlight backup manifest was found under {}.",
                backup_root().display()
            ),
            next_action: "Create a backup before using restore on this Windows profile."
                .to_string(),
        });
    };
    restore_source_with_key(&source, None, services)
}

/// Restores a specific backup. `recovery_key` is the admin's recovery key file,
/// used on a clean PC where the host has no DPAPI-protected key.
/// A restored backup does not know what staff took back after it was made.
/// The runtime sends nothing to the city website, and takes nothing from it,
/// while this file is there (see `website_pause.py`). Staff remove it in
/// Records, Settings, Town website.
fn pause_website_after_restore() -> Result<(), String> {
    fs::create_dir_all(config_dir())
        .and_then(|()| {
            fs::write(
                config_dir().join("website-paused.json"),
                format!(
                    "{{\"reason\": \"restore\", \"at\": {}}}\n",
                    now_unix_seconds()
                ),
            )
        })
        .map_err(|error| {
            format!("Townlight could not turn the website connection off after the restore: {error}. Do not start Townlight. Restore again.")
        })
}

fn restore_source_with_key(
    source: &Path,
    recovery_key: Option<&Path>,
    services: &[&ServiceDefinition],
) -> Result<SupervisorActionResult, String> {
    let manifest = match verified_backup_manifest_with_key(source, recovery_key) {
        Ok(manifest) => manifest,
        Err(error) => {
            return Ok(SupervisorActionResult {
                accepted: false,
                action: "restore".to_string(),
                service_id: None,
                status: "Backup verification failed",
                message: format!(
                    "Townlight did not restore from {} because backup verification failed: {error}.",
                    source.display()
                ),
                next_action: "Use another backup or create a fresh verified backup before retrying restore."
                    .to_string(),
            });
        }
    };
    if !manifest.contains_data && !manifest.contains_config {
        return Ok(SupervisorActionResult {
            accepted: false,
            action: "restore".to_string(),
            service_id: None,
            status: "Backup has no data",
            message: format!(
                "Townlight did not restore from {} because that backup contains no local data or setup/config files.",
                source.display()
            ),
            next_action:
                "Choose a backup that contains city data or setup/config before retrying restore."
                    .to_string(),
        });
    }
    // Resolve the decryption key once. When the admin supplies a recovery key
    // file (a clean PC), protect it with this PC's DPAPI before the safety
    // backup is written, so the safety backup and every later backup use the
    // same key id as the restored backup.
    let restore_key = if manifest.version >= 2 {
        Some(resolve_backup_key(recovery_key)?)
    } else {
        None
    };
    if recovery_key.is_some() {
        if let Some(key) = restore_key.as_ref() {
            write_protected_backup_key(key)?;
        }
    }
    stop_data_writers_for_snapshot()?;
    let safety_backup = create_backup_with_options(
        "pre-restore",
        BackupOptions {
            include_model_cache: false,
        },
    )?;
    let _ = stop_services(services)?;
    wait_for_services_to_release_profile(services);

    // Encrypted backups are decrypted into a temporary plaintext staging
    // folder so the restore swap works on real files. The staging folder is
    // removed however restore finishes.
    let staging = if let Some(key) = restore_key.as_ref() {
        let staging = env::temp_dir().join(format!(
            "townlight-restore-{}-{}",
            std::process::id(),
            now_unix_seconds()
        ));
        let _ = fs::remove_dir_all(&staging);
        fs::create_dir_all(&staging)
            .map_err(|error| format!("Could not create restore staging folder: {error}"))?;
        if let Err(error) = decrypt_backup_to_staging(source, &manifest, key, &staging) {
            let _ = fs::remove_dir_all(&staging);
            return Err(error);
        }
        Some(staging)
    } else {
        None
    };
    let content_root = staging.as_deref().unwrap_or(source);
    let outcome = (|| -> Result<SupervisorActionResult, String> {
        let mut cleanup_notes = Vec::new();
        cleanup_notes.extend(replace_profile_dir_from_backup_with_options(
            &content_root.join("Data"),
            &data_root(),
            "City data",
            RestoreProfileOptions {
                skip_source_model_cache: true,
                preserve_destination_model_cache: true,
                ..RestoreProfileOptions::default()
            },
        )?);
        cleanup_notes.extend(replace_profile_dir_from_backup_with_options(
            &content_root.join("config"),
            &config_dir(),
            "Setup/config",
            RestoreProfileOptions {
                // The per-install secret (local DB password) is never carried
                // in a backup and is preserved from the live install across
                // restore, so the restored database keeps authenticating.
                skip_source_secrets: true,
                preserve_destination_secrets: true,
                ..RestoreProfileOptions::default()
            },
        )?);
        pause_website_after_restore()?;
        // The config swap copied the source PC's backup-key.dpapi. When the
        // restore used a recovery key file, re-protect that key with this PC's
        // DPAPI so the next backup works and keeps the same key id.
        if recovery_key.is_some() {
            if let Some(key) = restore_key.as_ref() {
                write_protected_backup_key(key)?;
                cleanup_notes.push(
                    "The backup key from the recovery key file now protects this PC.".to_string(),
                );
            }
        }
        if content_root.join("Station/manifest.json").is_file() {
            // Pairing paths belong to this installation, never to the backup's machine.
            station_action("setup", None)?;
            station_action(
                "restore",
                Some(content_root.join("Station").to_string_lossy().as_ref()),
            )?;
        }

        rewrite_service_state_after_restore(services)?;
        let cleanup_message = if cleanup_notes.is_empty() {
            String::new()
        } else {
            format!(" {}", cleanup_notes.join(" "))
        };
        let restored_message = format!(
            "Restored Townlight local data from {}. The connection to the city website is off until staff turn it on in Records, Settings, Town website. A pre-restore safety backup was saved to {}.{}",
            source.display(),
            safety_backup.display(),
            cleanup_message
        );
        if !services_have_startable_runtime(services) {
            return Ok(SupervisorActionResult {
                accepted: true,
                action: "restore".to_string(),
                service_id: None,
                status: "Restore complete",
                message: restored_message,
                next_action:
                    "Repair or install the bundled Windows runtime files, then start local services."
                        .to_string(),
            });
        }
        Ok(SupervisorActionResult {
            accepted: false,
            action: "restore".to_string(),
            service_id: None,
            status: "Restore needs service start",
            message: format!(
                "{restored_message} Local services were left stopped so Start can verify database, migration, and service health against the restored profile."
            ),
            next_action:
                "Use Start, then Check from System Health. If services still do not respond, use Repair and Start again."
                    .to_string(),
        })
    })();
    if let Some(staging) = staging {
        let _ = fs::remove_dir_all(&staging);
    }
    outcome
}

/// Case-insensitive, separator-insensitive test for `path` living inside `root`.
fn path_is_within(path: &Path, root: &Path) -> bool {
    let normalize = |value: &Path| {
        value
            .to_string_lossy()
            .replace('/', "\\")
            .trim_end_matches('\\')
            .to_lowercase()
    };
    let path = normalize(path);
    let root = normalize(root);
    !root.is_empty() && (path == root || path.starts_with(&format!("{root}\\")))
}

/// Saves the raw backup key as a recovery key file at an admin-chosen path.
/// The caller must have verified the local-admin role. The key file is a
/// secret, so this refuses paths inside the live data root, config folder or
/// backup folder. The written file is restricted to the owner, SYSTEM and
/// Administrators.
pub fn export_recovery_key_file(path: &Path) -> Result<(), String> {
    if !path.is_absolute() {
        return Err("Choose an absolute path for the recovery key file.".to_string());
    }
    if path
        .components()
        .any(|component| matches!(component, std::path::Component::ParentDir))
    {
        return Err("The recovery key path cannot contain '..'".to_string());
    }
    if path_is_within(path, &data_root())
        || path_is_within(path, &config_dir())
        || path_is_within(path, &backup_root())
    {
        return Err(
            "Save the recovery key somewhere else, outside the Townlight data folder, config folder and backup folder."
                .to_string(),
        );
    }
    let key = load_or_create_backup_key()?;
    backup_crypto::export_recovery_key(&key, path)?;
    backup_crypto::restrict_to_owner(path)
}

/// Resolves a backup id (the backup folder name) to a backup folder under the
/// configured backup root. Rejects separators and `..` so an id can never
/// escape the backup folder.
fn backup_path_for_id(backup_id: &str) -> Result<PathBuf, String> {
    let trimmed = backup_id.trim();
    if trimmed.is_empty()
        || trimmed == "."
        || trimmed == ".."
        || trimmed.contains('/')
        || trimmed.contains('\\')
    {
        return Err("Choose a Townlight backup folder, not an arbitrary path.".to_string());
    }
    let root = backup_root();
    let candidate = root.join(trimmed);
    if !candidate.is_dir() || !candidate.join("backup-manifest.json").is_file() {
        return Err(format!(
            "No Townlight backup named {trimmed} was found under {}.",
            root.display()
        ));
    }
    Ok(candidate)
}

/// Restores a named backup using the admin's recovery key file, for a clean PC
/// that has no DPAPI-protected backup key. The caller must have verified the
/// local-admin role.
pub fn restore_backup_with_recovery_key_file(
    backup_id: &str,
    recovery_key_path: &Path,
) -> Result<SupervisorActionResult, String> {
    if !recovery_key_path.is_file() {
        return Err(format!(
            "Could not find the recovery key file {}.",
            recovery_key_path.display()
        ));
    }
    let source = backup_path_for_id(backup_id)?;
    let _lifecycle = crate::profile_gate::lifecycle()?;
    let manifest = parse_manifest()?;
    validate_manifest(&manifest)?;
    let services = target_services(&manifest, None)?;
    restore_source_with_key(&source, Some(recovery_key_path), &services)
}

fn uninstall_action(services: &[&ServiceDefinition]) -> Result<SupervisorActionResult, String> {
    stop_data_writers_for_snapshot()?;
    let final_backup = create_backup("final-uninstall")?;
    if config_dir().join("station.json").is_file() {
        station_action("stop", None)?;
    }
    let _ = stop_services(services)?;
    let removed_data = remove_profile_dir(&data_root())?;
    let removed_config = remove_profile_dir(&config_dir())?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "uninstall".to_string(),
        service_id: None,
        status: "Local profile removed",
        message: format!(
            "Stopped local services, saved a final backup to {}, removed data: {}, removed setup/config: {}.",
            final_backup.display(),
            removed_data,
            removed_config
        ),
        next_action: "Choose Open Windows Uninstall, find Townlight in Installed apps, and uninstall it. Reinstall can restore from the final backup.".to_string(),
    })
}

fn open_windows_uninstall_action() -> Result<SupervisorActionResult, String> {
    crate::local_shell::open_windows_uninstall_settings()?;
    Ok(SupervisorActionResult {
        accepted: true,
        action: "open-windows-uninstall".to_string(),
        service_id: None,
        status: "Windows uninstall opened",
        message: "Opened Windows Installed apps so Townlight program files can be removed through the normal Windows uninstall entry.".to_string(),
        next_action: "Find Townlight in Installed apps and choose Uninstall. Keep the final-uninstall backup if staff may reinstall later.".to_string(),
    })
}

pub fn remove_module_after_backup(
    module_id: &str,
) -> Result<
    (
        crate::module_registry::ModuleSelectionState,
        SupervisorActionResult,
    ),
    String,
> {
    let _guard = crate::profile_gate::lifecycle()?;
    // No service stop, backup write or selection mutation until validation passes.
    crate::module_registry::plan_module_installed(module_id, false)?;
    let backup = supervisor_action_under_gate("backup", None)?;
    if !backup.accepted {
        return Err(backup.message);
    }
    let selection = crate::module_registry::set_module_installed(module_id, false)?;
    Ok((selection, backup))
}

pub fn supervisor_action(
    action: &str,
    service_id: Option<&str>,
) -> Result<SupervisorActionResult, String> {
    let _lifecycle = if matches!(
        action,
        "install"
            | "repair"
            | "start"
            | "stop"
            | "backup"
            | "restore"
            | "uninstall"
            | "activate-records"
            | "load-records-demo"
    ) {
        Some(crate::profile_gate::lifecycle()?)
    } else {
        None
    };
    supervisor_action_under_gate(action, service_id)
}

// Caller must hold the profile lifecycle gate. Kept private so native commands
// cannot bypass the exclusion used by backup/restore and file operations.
fn supervisor_action_under_gate(
    action: &str,
    service_id: Option<&str>,
) -> Result<SupervisorActionResult, String> {
    let manifest = parse_manifest()?;
    validate_manifest(&manifest)?;
    if !manifest
        .lifecycle_actions
        .iter()
        .any(|candidate| candidate == action)
    {
        return Err(format!("Unsupported supervisor action: {action}"));
    }

    // A deferred local AI takes the bundled model runtime out of every
    // start-all, install-all, repair-all and health-all action, exactly as
    // first-run bootstrap does. An explicit model-runtime request is untouched.
    let deferred_all = service_id.is_none()
        && matches!(action, "install" | "repair" | "start" | "health")
        && crate::first_run::local_ai_deferred();

    match action {
        "install" => {
            let services = match service_id {
                Some(_) => target_services(&manifest, service_id)?,
                None => bootstrap_services(&manifest, deferred_all),
            };
            install_or_repair(action, &manifest, &services)
        }
        "repair" => {
            let services = match service_id {
                Some(_) => target_services_with_start_dependencies(&manifest, service_id)?,
                None => bootstrap_services(&manifest, deferred_all),
            };
            Ok(note_deferred_model_runtime(
                repair_services(&manifest, &services)?,
                deferred_all,
            ))
        }
        "start" => {
            let services = match service_id {
                Some(_) => target_services_with_start_dependencies(&manifest, service_id)?,
                None => bootstrap_services(&manifest, deferred_all),
            };
            Ok(note_deferred_model_runtime(
                start_services(&services, false)?,
                deferred_all,
            ))
        }
        "stop" => {
            let services = target_services(&manifest, service_id)?;
            stop_services(&services)
        }
        "health" => {
            let excluded: &[&str] = if deferred_all {
                &["model-runtime"]
            } else {
                &[]
            };
            health_action_excluding(service_id, excluded)
        }
        "logs" => {
            let services = target_services(&manifest, service_id)?;
            log_action(&services)
        }
        "support-bundle" => {
            let services = target_services(&manifest, service_id)?;
            support_bundle_action(&services)
        }
        "backup" => backup_action(),
        "activate-records" => activate_records_action(),
        "load-records-demo" => load_records_demo_action(),
        "open-backup-folder" => open_backup_folder_action(),
        "restore" => {
            let services = target_services(&manifest, service_id)?;
            restore_action(&services)
        }
        "uninstall" => {
            let services = target_services(&manifest, service_id)?;
            uninstall_action(&services)
        }
        "open-windows-uninstall" => open_windows_uninstall_action(),
        _ => Err(format!("Unsupported supervisor action: {action}")),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn deferred_local_ai_skips_the_model_runtime_and_its_payload() {
        let manifest = parse_manifest().expect("runtime manifest parses");
        let deferred = bootstrap_services(&manifest, true);
        let deferred_ids: Vec<&str> = deferred.iter().map(|service| service.id.as_str()).collect();
        assert!(!deferred_ids.contains(&"model-runtime"));
        for required in ["postgres", "python-services", "task-queue", "file-storage"] {
            assert!(
                deferred_ids.contains(&required),
                "deferred bootstrap must keep {required}"
            );
        }

        let all = bootstrap_services(&manifest, false);
        assert!(all.iter().any(|service| service.id == "model-runtime"));

        let payloads = parse_payload_manifest().expect("runtime payload manifest parses");
        let deferred_payloads: Vec<&str> = payloads_for_services(&payloads, &deferred)
            .iter()
            .map(|payload| payload.id.as_str())
            .collect();
        assert!(!deferred_payloads.contains(&"ollama-runtime"));
        assert!(deferred_payloads.contains(&"cpython-services"));
        assert!(deferred_payloads.contains(&"postgres-17-pgvector"));
    }

    /// A two-service manifest where the only startable service is file-storage,
    /// so a start-all only succeeds when the model runtime is left out.
    fn model_runtime_test_manifest() -> RuntimeManifest {
        let service = |id: &str, kind: &str, binary: &str| ServiceDefinition {
            id: id.to_string(),
            label: id.to_string(),
            admin_label: id.to_string(),
            kind: kind.to_string(),
            required: true,
            binary: binary.to_string(),
            args: Vec::new(),
            health: HealthDefinition::Filesystem {
                path: format!("{{local_app_data}}/CivicSuite/runtime/never-{id}"),
            },
            log_path: format!("{{local_app_data}}/CivicSuite/logs/{id}.log"),
            next_action: String::new(),
        };
        RuntimeManifest {
            schema_version: 1,
            profile: "test".to_string(),
            local_only: true,
            operator_path: OperatorPath {
                requires_docker: false,
                requires_wsl: false,
                requires_terminal: false,
            },
            lifecycle_actions: vec!["start".to_string()],
            services: vec![
                service(
                    "model-runtime",
                    "ollama",
                    "Runtime/runtime/ollama/ollama.exe",
                ),
                service("file-storage", "file-storage", ""),
            ],
        }
    }

    #[test]
    fn start_all_with_deferred_local_ai_skips_the_model_runtime_and_accepts() {
        with_temp_state_dir(|_root| {
            let manifest = model_runtime_test_manifest();
            let services = bootstrap_services(&manifest, true);
            let ids: Vec<&str> = services.iter().map(|service| service.id.as_str()).collect();
            assert!(!ids.contains(&"model-runtime"));
            assert!(ids.contains(&"file-storage"));

            let result = start_services(&services, false).expect("start response");
            assert!(
                result.accepted,
                "deferred start-all must accept: {}",
                result.message
            );
            let noted = note_deferred_model_runtime(result, true);
            assert!(
                noted.message.contains("deferred"),
                "deferred model runtime must be reported as deferred: {}",
                noted.message
            );
        });
    }

    #[test]
    fn start_all_without_deferred_local_ai_still_requires_the_model_runtime() {
        with_temp_state_dir(|_root| {
            let manifest = model_runtime_test_manifest();
            let services = bootstrap_services(&manifest, false);
            assert!(services.iter().any(|service| service.id == "model-runtime"));

            let result = start_services(&services, false).expect("start response");
            assert!(!result.accepted, "missing model runtime must still fail");
            assert_eq!(result.service_id.as_deref(), Some("model-runtime"));
            assert_eq!(result.status, "Needs install");
        });
    }

    #[test]
    fn explicit_model_runtime_start_is_unchanged_when_local_ai_is_deferred() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("config")).unwrap();
            fs::write(
                root.join("config/first-run-progress.json"),
                r#"{"local_ai_deferred":true,"completed_step_ids":[],"last_action":null,"last_updated_unix_seconds":0}"#,
            )
            .unwrap();
            assert!(crate::first_run::local_ai_deferred());

            let result = supervisor_action("start", Some("model-runtime"))
                .expect("explicit start returns a structured response");
            assert!(
                !result.accepted,
                "explicit model runtime start may need install"
            );
            assert_eq!(result.service_id.as_deref(), Some("model-runtime"));
            assert_eq!(result.status, "Needs install");
        });
    }

    #[test]
    fn refused_removal_does_not_create_backup_or_stop_services() {
        with_temp_state_dir(|root| {
            crate::module_registry::persist_profile_selection("inspections-preview").unwrap();
            fs::create_dir_all(root.join("config")).unwrap();
            let state = root.join("config/runtime-state.json");
            fs::write(&state, "sentinel-live-service-state").unwrap();
            let error = remove_module_after_backup("townlight_code")
                .err()
                .expect("dependent removal refused");
            assert!(error.contains("dependent module"));
            assert_eq!(
                fs::read_to_string(state).unwrap(),
                "sentinel-live-service-state"
            );
            assert!(!root.join("Backups").exists());
        });
    }

    #[test]
    fn restore_move_rolls_back_earlier_files_when_a_later_entry_conflicts() {
        with_temp_state_dir(|root| {
            let source = root.join("Data/source");
            let destination = root.join("Data/destination");
            fs::create_dir_all(&source).unwrap();
            fs::create_dir_all(&destination).unwrap();
            fs::write(source.join("a.txt"), "first-original").unwrap();
            fs::write(source.join("z.txt"), "last-original").unwrap();
            fs::write(destination.join("z.txt"), "preserve-conflict").unwrap();
            let error = move_children_except(&source, &destination, &[]).unwrap_err();
            assert!(error.contains("rolled back"));
            assert_eq!(
                fs::read_to_string(source.join("a.txt")).unwrap(),
                "first-original"
            );
            assert_eq!(
                fs::read_to_string(source.join("z.txt")).unwrap(),
                "last-original"
            );
            assert_eq!(
                fs::read_to_string(destination.join("z.txt")).unwrap(),
                "preserve-conflict"
            );
            assert!(!destination.join("a.txt").exists());
        });
    }

    #[test]
    #[cfg(windows)]
    fn restore_preserves_open_export_directory_and_model_cache() {
        use std::os::windows::fs::OpenOptionsExt;
        with_temp_state_dir(|root| {
            let destination = root.join("Data");
            let source = root.join("Backups/fixture/Data");
            fs::create_dir_all(destination.join("exports/records")).unwrap();
            fs::create_dir_all(destination.join("models")).unwrap();
            fs::create_dir_all(destination.join("station/postgres")).unwrap();
            fs::create_dir_all(source.join("exports/records")).unwrap();
            fs::write(destination.join("exports/records/proof.txt"), "changed").unwrap();
            fs::write(destination.join("models/cache.bin"), "keep-model").unwrap();
            fs::write(destination.join("station/postgres/PG_VERSION"), "17").unwrap();
            fs::write(source.join("exports/records/proof.txt"), "original").unwrap();
            // Explorer-like directory handle: FILE_SHARE_READ|WRITE, no DELETE.
            let held = fs::OpenOptions::new()
                .read(true)
                .share_mode(3)
                .custom_flags(0x02000000)
                .open(destination.join("exports"))
                .unwrap();
            assert!(fs::rename(
                destination.join("exports"),
                destination.join("cannot-rename")
            )
            .is_err());
            replace_profile_dir_from_backup_with_options(
                &source,
                &destination,
                "Test data",
                RestoreProfileOptions {
                    preserve_destination_model_cache: true,
                    skip_source_model_cache: true,
                    ..RestoreProfileOptions::default()
                },
            )
            .unwrap();
            assert_eq!(
                fs::read_to_string(destination.join("exports/records/proof.txt")).unwrap(),
                "original"
            );
            assert_eq!(
                fs::read_to_string(destination.join("models/cache.bin")).unwrap(),
                "keep-model"
            );
            assert_eq!(
                fs::read_to_string(destination.join("station/postgres/PG_VERSION")).unwrap(),
                "17"
            );
            drop(held);
        });
    }

    #[test]
    #[ignore = "Requires explicit disposable stopped database and cached PostgreSQL payload"]
    fn records_cold_backup_restores_real_database_and_files() {
        let source =
            PathBuf::from(env::var("TOWNLIGHT_TEST_COLD_DATABASE").expect("disposable database"));
        let payload =
            PathBuf::from(env::var("TOWNLIGHT_TEST_POSTGRES_PAYLOAD").expect("cached PostgreSQL"));
        assert!(
            !source.join("postmaster.pid").exists(),
            "source must be stopped"
        );
        assert!(
            std::net::TcpListener::bind(("127.0.0.1", 25433)).is_ok(),
            "test port is occupied"
        );
        with_temp_state_dir(|root| {
            copy_path_recursive(&source, &postgres_data_dir()).expect("copy disposable database");
            let installed = root.join("Runtime/runtime/postgres");
            copy_path_recursive(&payload, &installed).expect("copy cached runtime");
            let ctl = installed.join("bin/pg_ctl.exe");
            let psql = installed.join("bin/psql.exe");
            let database = postgres_data_dir();
            struct StopOnExit(PathBuf, PathBuf);
            impl Drop for StopOnExit {
                fn drop(&mut self) {
                    let _ = Command::new(&self.0)
                        .args(["stop", "-m", "fast", "-w", "-D"])
                        .arg(&self.1)
                        .stdout(Stdio::null())
                        .stderr(Stdio::null())
                        .status();
                }
            }
            let _cleanup = StopOnExit(ctl.clone(), database.clone());
            let start = || {
                command_output(
                    Command::new(&ctl)
                        .args(["start", "-w", "-D"])
                        .arg(&database)
                        .arg("-l")
                        .arg(root.join("test-postgres.log"))
                        .args([
                            "-o",
                            "-p 25433 -h 127.0.0.1 -c shared_buffers=128MB -c max_connections=20",
                        ]),
                    "test database start",
                )
                .unwrap()
            };
            let stop = || {
                command_output(
                    Command::new(&ctl)
                        .args(["stop", "-m", "fast", "-w", "-D"])
                        .arg(&database),
                    "test database stop",
                )
                .unwrap()
            };
            let sql = |query: &str| {
                command_output(
                    Command::new(&psql).args([
                        "-h",
                        "127.0.0.1",
                        "-p",
                        "25433",
                        "-U",
                        "townlight_convergence",
                        "-d",
                        "townlight_records",
                        "-At",
                        "-v",
                        "ON_ERROR_STOP=1",
                        "-c",
                        query,
                    ]),
                    "test SQL",
                )
                .unwrap()
            };
            start();
            sql("CREATE TABLE records_recovery_proof (content text NOT NULL); INSERT INTO records_recovery_proof VALUES ('before-backup')");
            assert!(create_backup("must-refuse-live").is_err());
            stop();
            let file = data_root().join("files/records/proof.txt");
            fs::create_dir_all(file.parent().unwrap()).unwrap();
            fs::write(&file, "before-backup").unwrap();
            let backup = create_backup("manual").expect("cold backup");
            assert_eq!(
                verified_backup_manifest(&backup)
                    .unwrap()
                    .database_consistency
                    .as_deref(),
                Some("postgres-clean-shutdown-v1")
            );
            start();
            sql("UPDATE records_recovery_proof SET content='newer-work'");
            stop();
            fs::write(&file, "newer-work").unwrap();
            let restored = restore_action(&[]).expect("restore with safety backup");
            assert_eq!(
                restored.status, "Restore needs service start",
                "{}",
                restored.message
            );
            assert!(restored
                .message
                .starts_with("Restored Townlight local data"));
            assert_eq!(fs::read_to_string(&file).unwrap(), "before-backup");
            start();
            assert_eq!(
                sql("SELECT content FROM records_recovery_proof").trim(),
                "before-backup"
            );
            stop();
            let safety = fs::read_dir(backup_root())
                .unwrap()
                .flatten()
                .map(|entry| entry.path())
                .find(|path| {
                    path.file_name()
                        .unwrap()
                        .to_string_lossy()
                        .contains("pre-restore")
                })
                .unwrap();
            assert_eq!(
                fs::read_to_string(safety.join("Data/files/records/proof.txt")).unwrap(),
                "newer-work"
            );
            verified_backup_manifest(&safety).expect("newer-work safety backup retained");
        });
    }

    #[cfg(windows)]
    #[test]
    fn system32_exe_resolves_absolute_path_under_system_root() {
        let resolved = system32_exe("tasklist.exe");
        assert!(
            resolved.is_absolute(),
            "expected absolute path: {resolved:?}"
        );
        let system_root = env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".to_string());
        assert!(
            resolved.starts_with(&system_root),
            "expected {resolved:?} under {system_root}"
        );
        assert!(
            resolved.ends_with("System32\\tasklist.exe"),
            "got {resolved:?}"
        );
    }

    fn with_temp_state_dir<T>(test: impl FnOnce(PathBuf) -> T) -> T {
        let _guard = crate::first_run::test_env_lock()
            .lock()
            .expect("test env lock");
        let root = env::temp_dir().join(format!(
            "townlight-desktop-supervisor-test-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&root);
        env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        env::set_var("TOWNLIGHT_RUNTIME_ROOT", root.join("Runtime"));
        env::set_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR", root.join("Payload"));
        env::set_var("TOWNLIGHT_BACKUP_DIR", root.join("Backups"));
        let result = test(root.clone());
        env::remove_var("TOWNLIGHT_DESKTOP_STATE_DIR");
        env::remove_var("TOWNLIGHT_RUNTIME_ROOT");
        env::remove_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR");
        env::remove_var("TOWNLIGHT_BACKUP_DIR");
        let _ = fs::remove_dir_all(root);
        result
    }

    #[cfg(unix)]
    #[test]
    fn backup_key_file_is_created_0600() {
        use std::os::unix::fs::PermissionsExt;
        with_temp_state_dir(|_root| {
            let key = backup_crypto::generate_key().unwrap();
            write_protected_backup_key(&key).unwrap();
            let path = backup_key_path();
            let mode = fs::metadata(&path).unwrap().permissions().mode();
            assert_eq!(mode & 0o777, 0o600, "key file mode was {mode:o}");
            assert_eq!(load_or_create_backup_key().unwrap(), key);
        });
    }

    #[cfg(unix)]
    #[test]
    fn backup_key_file_refuses_group_or_other_access() {
        use std::os::unix::fs::PermissionsExt;
        with_temp_state_dir(|_root| {
            let key = backup_crypto::generate_key().unwrap();
            write_protected_backup_key(&key).unwrap();
            let path = backup_key_path();
            fs::set_permissions(&path, fs::Permissions::from_mode(0o644)).unwrap();
            let error = load_or_create_backup_key().expect_err("0644 key file must be refused");
            assert!(error.contains("chmod 600"), "unexpected error: {error}");
            assert!(error.contains("backup-key.local"));
            let error = resolve_backup_key(None).expect_err("0644 key file must be refused");
            assert!(error.contains("chmod 600"));
        });
    }

    fn write_test_payload_lock(
        payload_root: &Path,
        payload_id: &str,
        label: &str,
        source_dir: &str,
        required_files: &[&str],
    ) {
        let source_root = payload_root.join(source_dir);
        let files = required_files
            .iter()
            .map(|required_file| {
                let path = source_root.join(required_file.replace('/', "\\"));
                let (size_bytes, sha256) = sha256_file(&path).expect("test payload hash");
                serde_json::json!({
                    "path": required_file,
                    "size_bytes": size_bytes,
                    "sha256": sha256
                })
            })
            .collect::<Vec<_>>();
        let lock = serde_json::json!({
            "schema_version": 1,
            "profile": "windows-local-1.0",
            "generated_at": "test",
            "payload_root": payload_root.to_string_lossy(),
            "payloads": [
                {
                    "id": payload_id,
                    "label": label,
                    "source_dir": source_dir,
                    "status": "present",
                    "required_files": files
                }
            ]
        });
        fs::write(
            payload_root.join("runtime-payload-lock.json"),
            serde_json::to_string_pretty(&lock).expect("lock serializes"),
        )
        .expect("lock writes");
    }

    fn write_test_postgres_payload(payload_root: &Path) {
        for file in [
            "bin/pg_ctl.exe",
            "bin/pg_controldata.exe",
            "bin/initdb.exe",
            "bin/postgres.exe",
            "bin/zlib1.dll",
            "bin/vcruntime140.dll",
            "bin/vcruntime140_1.dll",
            "bin/msvcp140.dll",
            "share/extension/vector.control",
            "lib/vector.dll",
        ] {
            let path = payload_root.join("postgres").join(file.replace('/', "\\"));
            fs::create_dir_all(path.parent().expect("payload parent")).expect("payload dir");
            fs::write(path, "fake runtime file").expect("payload file");
        }
        write_test_payload_lock(
            payload_root,
            "postgres-17-pgvector",
            "Portable PostgreSQL 17 with pgvector",
            "postgres",
            &[
                "bin/pg_ctl.exe",
                "bin/pg_controldata.exe",
                "bin/initdb.exe",
                "bin/postgres.exe",
                "bin/zlib1.dll",
                "bin/vcruntime140.dll",
                "bin/vcruntime140_1.dll",
                "bin/msvcp140.dll",
                "share/extension/vector.control",
                "lib/vector.dll",
            ],
        );
    }

    fn with_temp_state_dir_and_payload<T>(
        payload_dir: PathBuf,
        test: impl FnOnce(PathBuf) -> T,
    ) -> T {
        let _guard = crate::first_run::test_env_lock()
            .lock()
            .expect("test env lock");
        let root = env::temp_dir().join(format!(
            "townlight-desktop-supervisor-real-test-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&root);
        // Restore each var's PRIOR value on exit instead of blindly removing:
        // TOWNLIGHT_RUNTIME_PAYLOAD_DIR is supplied by the CI step env, and
        // the first gated test's cleanup used to delete it out from under the
        // second gated test in the same process (the helper predates running
        // more than one payload test per invocation).
        let prior: Vec<(&str, Option<std::ffi::OsString>)> = [
            "TOWNLIGHT_DESKTOP_STATE_DIR",
            "TOWNLIGHT_RUNTIME_ROOT",
            "TOWNLIGHT_RUNTIME_PAYLOAD_DIR",
            "TOWNLIGHT_BACKUP_DIR",
        ]
        .iter()
        .map(|name| (*name, env::var_os(name)))
        .collect();
        env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        env::set_var("TOWNLIGHT_RUNTIME_ROOT", root.join("Runtime"));
        env::set_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR", &payload_dir);
        env::set_var("TOWNLIGHT_BACKUP_DIR", root.join("Backups"));
        let result = test(root.clone());
        for (name, value) in prior {
            match value {
                Some(value) => env::set_var(name, value),
                None => env::remove_var(name),
            }
        }
        remove_payload_runtime_links(&root);
        let _ = fs::remove_dir_all(root);
        result
    }

    #[cfg(windows)]
    fn link_payload_runtime(root: &Path, payload_dir: &Path) {
        link_payload_runtime_set(root, payload_dir, &["postgres", "python"]);
    }

    #[cfg(windows)]
    fn link_payload_runtime_set(root: &Path, payload_dir: &Path, payloads: &[&str]) {
        let runtime_dir = root.join("Runtime").join("runtime");
        fs::create_dir_all(&runtime_dir).expect("runtime dir");
        for payload in payloads {
            let source = payload_dir.join(payload);
            assert!(
                source.is_dir(),
                "payload source exists: {}",
                source.display()
            );
            let destination = runtime_dir.join(payload);
            let _ = fs::remove_dir(&destination);
            if let Err(symlink_error) = std::os::windows::fs::symlink_dir(&source, &destination) {
                let status = Command::new("cmd")
                    .arg("/C")
                    .arg("mklink")
                    .arg("/J")
                    .arg(&destination)
                    .arg(&source)
                    .status()
                    .expect("junction fallback starts");
                assert!(
                    status.success(),
                    "payload link failed for {}: symlink error {}; junction status {}",
                    payload,
                    symlink_error,
                    status
                );
            }
        }
    }

    fn remove_payload_runtime_links(root: &Path) {
        let runtime_dir = root.join("Runtime").join("runtime");
        for payload in ["postgres", "python", "ollama"] {
            let _ = fs::remove_dir(runtime_dir.join(payload));
        }
    }

    #[test]
    fn manifest_declares_no_developer_tooling_on_operator_path() {
        let manifest = parse_manifest().expect("manifest parses");
        validate_manifest(&manifest).expect("manifest validates");
        assert!(!manifest.operator_path.requires_docker);
        assert!(!manifest.operator_path.requires_wsl);
        assert!(!manifest.operator_path.requires_terminal);
    }

    #[test]
    fn manifest_actions_cover_required_lifecycle() {
        let manifest = parse_manifest().expect("manifest parses");
        for action in REQUIRED_ACTIONS {
            assert!(manifest
                .lifecycle_actions
                .iter()
                .any(|candidate| candidate == action));
        }
    }

    #[test]
    fn task_queue_schema_health_reports_runtime_database_detail() {
        let ready = task_queue_schema_health_from_response(
            "http://127.0.0.1:15480/health",
            200,
            r#"{"database":{"ok":true,"status":"ready","message":"Local database and task queue schema are ready."}}"#,
        );
        assert!(ready.ok);
        assert_eq!(ready.status, "OK");
        assert!(ready.message.contains("task queue schema are ready"));
        assert!(!ready.actionable);

        let needs_migrations = task_queue_schema_health_from_response(
            "http://127.0.0.1:15480/health",
            503,
            r#"{"database":{"ok":false,"status":"migrations-needed","message":"Local database is reachable but task queue migrations are not applied."}}"#,
        );
        assert!(!needs_migrations.ok);
        assert_eq!(needs_migrations.status, "Needs migrations");
        assert!(needs_migrations
            .next_action
            .contains("Run Install or Repair"));
    }

    fn healthy_services() -> Vec<RuntimeHealthItem> {
        [
            ("desktop-shell", "Desktop shell"),
            ("postgres", "Local data store"),
            ("python-services", "City workflow services"),
        ]
        .into_iter()
        .map(|(id, label)| RuntimeHealthItem {
            id: id.to_string(),
            label: label.to_string(),
            ok: true,
            status: "OK",
            message: format!("{label} is ready on this Windows profile."),
            next_action: "Continue local setup.".to_string(),
            admin_detail: String::new(),
            actionable: true,
        })
        .collect()
    }

    // The runtime answers 200 and "ok" while one department is stopped.
    const STOPPED_LIBRARY: &str = r#"{"status":"ok","database":{"ok":true},"spine":{"strict":false,"departments":{
        "library":{"backend":"unavailable","reason":"the Library PostgreSQL store package is not installed"},
        "elections":{"backend":"postgres","reason":"ready"},
        "utilities":{"backend":"sqlite","reason":"DATABASE_URL is not set"}}}}"#;

    #[test]
    fn system_health_names_a_stopped_department() {
        let stopped = stopped_departments_from_response("choose Start on Queue", STOPPED_LIBRARY);
        let mut health = healthy_services();
        add_stopped_departments(&mut health, &stopped);

        let departments: Vec<_> = health
            .iter()
            .filter(|item| item.id.starts_with("department-"))
            .collect();
        assert_eq!(departments.len(), 1, "a SQLite department is not stopped");
        let library = departments[0];
        assert_eq!(
            (library.label.as_str(), library.ok, library.status),
            ("Library", false, "Stopped")
        );
        assert!(library.message.starts_with("Library is stopped because"));
        assert!(library.next_action.contains("choose Start on Queue."));
        for text in [&library.message, &library.next_action] {
            assert!(!text.contains("PostgreSQL") && !text.contains("DATABASE_URL"));
        }
        assert!(library.admin_detail.contains("package is not installed"));

        let services = health
            .iter()
            .find(|item| item.id == "python-services")
            .unwrap();
        assert!(!services.ok);
        assert!(services.message.contains("Library is stopped"));
        assert!(health.iter().any(|item| item.id == "postgres" && item.ok));
    }

    /// Answer the runtime's health address with one fixed body while `work` runs.
    fn with_runtime_health<T>(body: &'static str, work: impl FnOnce() -> T) -> Option<T> {
        with_runtime(|_| (200, body), work)
    }

    /// Answer each request path on the runtime's address while `work` runs.
    /// Returns `None` when the address is in use on this computer.
    fn with_runtime<T>(
        answer: impl Fn(&str) -> (u16, &'static str) + Sync,
        work: impl FnOnce() -> T,
    ) -> Option<T> {
        use std::sync::atomic::{AtomicBool, Ordering};
        let listener = std::net::TcpListener::bind(("127.0.0.1", 15480)).ok()?;
        listener.set_nonblocking(true).unwrap();
        let done = AtomicBool::new(false);
        Some(std::thread::scope(|scope| {
            scope.spawn(|| {
                while !done.load(Ordering::SeqCst) {
                    let Ok((mut stream, _)) = listener.accept() else {
                        thread::sleep(Duration::from_millis(5));
                        continue;
                    };
                    let _ = stream.set_nonblocking(false);
                    let _ = stream.set_read_timeout(Some(Duration::from_millis(500)));
                    let mut request = [0_u8; 1024];
                    let length = stream.read(&mut request).unwrap_or(0);
                    let request = String::from_utf8_lossy(&request[..length]).into_owned();
                    let (status, body) =
                        answer(request.split_whitespace().nth(1).unwrap_or_default());
                    let _ = write!(
                        stream,
                        "HTTP/1.1 {status} Test\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
                        body.len()
                    );
                }
            });
            let result = std::panic::catch_unwind(std::panic::AssertUnwindSafe(work));
            done.store(true, Ordering::SeqCst);
            result.unwrap_or_else(|panic| std::panic::resume_unwind(panic))
        }))
    }

    #[test]
    fn runtime_health_is_not_all_ok_with_a_stopped_department() {
        with_temp_state_dir(|_| {
            let Some(health) = with_runtime_health(STOPPED_LIBRARY, runtime_health) else {
                eprintln!("port 15480 is in use; skipped");
                return;
            };
            let health = health.expect("health builds");
            let services = health
                .iter()
                .find(|item| item.id == "python-services")
                .unwrap();
            assert!(!services.ok, "{}: {}", services.status, services.message);
            let library = health.iter().find(|item| item.label == "Library").unwrap();
            assert_eq!(library.status, "Stopped");
            // The next step names the cards as the page shows them.
            let queue = health.iter().find(|item| item.id == "task-queue").unwrap();
            for card in [services, queue] {
                assert!(card.actionable && library.next_action.contains(&card.label));
            }
        });
    }

    #[test]
    fn snapshot_restart_starts_every_service_it_stopped() {
        let manifest = parse_manifest().expect("manifest parses");
        let started: Vec<&str> = snapshot_services(&manifest)
            .expect("services resolve")
            .iter()
            .map(|service| service.id.as_str())
            .collect();
        assert_eq!(started, ["postgres", "python-services", "task-queue"]);
        for stopped in SNAPSHOT_STOPPED_SERVICES {
            assert!(started.contains(&stopped), "{stopped} stays stopped");
        }
    }

    #[test]
    fn the_wait_is_patient_with_a_slow_health_answer() {
        const LONG: Duration = Duration::from_secs(10);
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().expect("manifest parses");
            let service = service_by_id(&manifest, "python-services").unwrap();
            let answer = |_: &str| {
                thread::sleep(Duration::from_millis(900));
                (200, "{}")
            };
            let Some((card, short, long)) = with_runtime(answer, || {
                (
                    probe_service_health(service, &read_state().unwrap()),
                    services_not_ready(&[service], false, Duration::from_millis(100)),
                    services_not_ready(&[service], false, LONG),
                )
            }) else {
                eprintln!("port 15480 is in use; skipped");
                return;
            };
            assert!(!card, "the page keeps its short limit");
            assert!(!short.unwrap().is_empty(), "the time left is the limit");
            assert!(long.unwrap().is_empty());
        });
    }

    #[test]
    fn a_failed_move_is_described_from_the_saved_state() {
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().expect("manifest parses");
            let result = || {
                stopped_services_result(
                    failed_move_words(),
                    &manifest,
                    Err("Records migration failed.".into()),
                    Ok(NotReady::default()),
                )
                .unwrap()
            };
            fs::create_dir_all(config_dir()).unwrap();
            assert!(result()
                .next_action
                .contains("Choose Prepare Records again"));
            for (phase, moved) in [("importing", false), ("active", true)] {
                crate::records_authority::write(&crate::records_authority::Journal {
                    schema_version: 1,
                    phase: phase.to_string(),
                    source_sha256: "0".repeat(64),
                    backup_path: String::new(),
                })
                .unwrap();
                let result = result();
                assert!(!result.accepted);
                assert!(result.message.contains("Records migration failed."));
                assert_eq!(result.message.contains("was moved and is safe"), moved);
                assert_eq!(result.status == "Records was not prepared", !moved);
                assert_eq!(
                    result.next_action.contains("Choose Prepare Records again"),
                    !moved
                );
            }
            fs::write(crate::records_authority::path(), "not json").unwrap();
            assert_eq!(result().status, "Records needs IT support");
        });
    }

    #[test]
    fn services_are_ready_only_after_the_module_check_passes() {
        const LONG: Duration = Duration::from_secs(10);
        use std::sync::atomic::{AtomicUsize, Ordering};
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().expect("manifest parses");
            let services = [service_by_id(&manifest, "python-services").unwrap()];
            // The runtime is healthy at once; its modules are ready on the third check.
            let checks = AtomicUsize::new(0);
            let answer = |path: &str| match path {
                "/ready" if checks.fetch_add(1, Ordering::SeqCst) < 2 => (
                    503,
                    r#"{"status":"not-ready","reason":"zoning-schema-unavailable"}"#,
                ),
                "/ready" | "/health" => (200, "{}"),
                _ => (404, ""),
            };
            let Some((before_move, first, last)) = with_runtime(answer, || {
                (
                    services_not_ready(&services, false, LONG),
                    services_not_ready(&services, true, LONG),
                    wait_until_ready(
                        Duration::from_secs(10),
                        Duration::from_millis(1),
                        |time_left| services_not_ready(&services, true, time_left),
                    ),
                )
            }) else {
                eprintln!("port 15480 is in use; skipped");
                return;
            };
            assert!(before_move.unwrap().is_empty());
            let first = first.unwrap();
            assert!(first.services.is_empty());
            // The failed check belongs to Zoning, so it is not called Records.
            assert_eq!(first.check.unwrap(), "the Zoning database tables");
            assert!(last.unwrap().is_empty());
            assert_eq!(checks.load(Ordering::SeqCst), 3);
        });
    }

    #[test]
    fn waiting_for_services_stops_at_the_limit() {
        let mut checks = 0;
        let waiting = wait_until_ready(
            Duration::from_millis(300),
            Duration::from_millis(1),
            |time_left| {
                assert!(!time_left.is_zero() && time_left <= Duration::from_millis(300));
                checks += 1;
                Ok(NotReady {
                    services: vec!["Local data store".to_string()],
                    check: None,
                })
            },
        )
        .unwrap();
        assert!(checks > 1, "it must keep checking until the limit");
        assert_eq!(waiting.services, ["Local data store"]);

        // One check uses up all the time: its answer stands, and no check gets zero time.
        let mut checks = 0;
        let waiting = wait_until_ready(
            Duration::from_millis(40),
            Duration::from_millis(30),
            |time_left| {
                assert!(!time_left.is_zero());
                checks += 1;
                thread::sleep(Duration::from_millis(if checks == 1 { 5 } else { 60 }));
                Ok(NotReady {
                    services: vec![format!("answer {checks}")],
                    check: None,
                })
            },
        )
        .unwrap();
        assert_eq!(waiting.services, [format!("answer {checks}")]);
    }

    #[test]
    fn services_restart_when_the_stop_or_the_work_fails() {
        for (stop, work) in [
            (Ok(()), Ok(())),
            (Ok(()), Err("backup failed".to_string())),
            (Err("stop failed".to_string()), Ok(())),
        ] {
            let expected = stop.clone().and(work.clone());
            let stop_failed = stop.is_err();
            let mut worked = false;
            let mut restarts = 0;
            let (outcome, ()) = with_services_stopped(
                || stop,
                || {
                    worked = true;
                    work
                },
                || restarts += 1,
            );
            assert_eq!(outcome, expected);
            assert_eq!(restarts, 1);
            assert_eq!(worked, !stop_failed);
        }
    }

    #[test]
    fn a_restart_that_cannot_start_is_reported() {
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().expect("manifest parses");
            let error = restart_snapshot_services(&manifest).unwrap_err();
            assert!(error.contains("cannot start"), "{error}");
        });
    }

    #[test]
    fn stopped_services_actions_say_what_happened_and_what_runs() {
        let manifest = parse_manifest().expect("manifest parses");
        let result = |words, outcome, restarted| {
            stopped_services_result(words, &manifest, outcome, restarted).unwrap()
        };
        let check = || NotReady {
            services: Vec::new(),
            check: Some("the Zoning database tables".to_string()),
        };
        let down = || NotReady {
            services: vec!["Local data store".to_string()],
            check: None,
        };
        for words in [&PREPARE_RECORDS, &LOAD_RECORDS_DEMO] {
            let ready = result(words, Ok(()), Ok(NotReady::default()));
            assert!(ready.accepted);
            assert_eq!(ready.status, words.ready_status);
            assert_eq!(ready.action, words.action);

            let slow = result(words, Ok(()), Ok(down()));
            assert!(!slow.accepted);
            assert!(slow.message.starts_with(words.done));
            assert!(slow.message.contains("not ready: Local data store."));
            assert!(slow
                .next_action
                .contains("choose Start on Background work queue."));

            // Start does nothing for a running service, so the step is a restart.
            let failing = result(words, Ok(()), Ok(check()));
            assert!(!failing.accepted);
            assert!(failing
                .message
                .contains("are running, but after 3 minutes one check still fails: the Zoning"));
            assert!(failing.next_action.contains("choose Stop on"));

            let failed = result(
                words,
                Err("The disk is full.".into()),
                Ok(NotReady::default()),
            );
            assert!(!failed.accepted);
            assert_eq!(failed.status, words.failed_status);
            assert_eq!(
                failed.message,
                "The disk is full. The local services are running again."
            );
            assert!(failed.next_action.starts_with(words.retry));

            let both = result(
                words,
                Err("The disk is full.".into()),
                Err("No program.".into()),
            );
            assert!(both
                .message
                .contains("could not start its services again: No program."));
            assert!(both.next_action.contains(words.retry));
        }
    }

    #[test]
    fn system_health_reads_the_runtime_once() {
        use std::sync::atomic::{AtomicUsize, Ordering};
        with_temp_state_dir(|_| {
            // Only the first reading succeeds.
            let readings = AtomicUsize::new(0);
            let answer = |_: &str| match readings.fetch_add(1, Ordering::SeqCst) {
                0 => (200, STOPPED_LIBRARY),
                _ => (500, ""),
            };
            let Some(health) = with_runtime(answer, runtime_health) else {
                eprintln!("port 15480 is in use; skipped");
                return;
            };
            assert!(health.unwrap().iter().any(|item| item.label == "Library"));
            assert_eq!(readings.load(Ordering::SeqCst), 1);
        });
    }

    #[test]
    fn the_restart_step_starts_everything_that_its_stop_ends() {
        let manifest = parse_manifest().expect("manifest parses");
        let binary = &service_by_id(&manifest, "python-services").unwrap().binary;
        let started = target_services_with_start_dependencies(&manifest, Some("task-queue"))
            .expect("services resolve");
        let ended: Vec<_> = manifest
            .services
            .iter()
            .filter(|service| service_needs_binary(service) && &service.binary == binary)
            .collect();
        assert_eq!(ended.len(), 2, "the Python services and the queue");
        for service in ended {
            assert!(started.iter().any(|other| other.id == service.id));
        }
    }

    #[test]
    fn health_check_fails_and_names_the_stopped_departments() {
        let stopped = stopped_departments_from_response("choose Start on Queue", STOPPED_LIBRARY);
        for service_id in [None, Some("python-services")] {
            let result = health_action_result(&healthy_services(), &stopped, service_id, &[]);
            assert!(!result.accepted);
            assert_eq!(result.status, "Needs attention");
            assert!(result.message.starts_with("Library is stopped"));
            assert!(result.next_action.contains("choose Start on Queue."));
        }
        // Another service's own check is not about departments.
        assert!(
            health_action_result(&healthy_services(), &stopped, Some("postgres"), &[]).accepted
        );

        let mut broken = healthy_services();
        broken[1].ok = false;
        let result = health_action_result(&broken, &stopped, None, &[]);
        assert!(result
            .message
            .contains("not healthy yet. Library is stopped"));
        assert!(result.next_action.contains("repair"));

        let both = stopped_departments_from_response(
            "choose Start on Queue",
            r#"{"spine":{"departments":{"library":{"backend":"unavailable"},"utilities":{"backend":"unavailable"}}}}"#,
        );
        let result = health_action_result(&healthy_services(), &both, None, &[]);
        assert!(result
            .message
            .starts_with("Library and Utilities are stopped"));
    }

    #[test]
    fn working_departments_leave_system_health_unchanged() {
        for body in [
            "",
            r#"{"status":"ok"}"#,
            r#"{"spine":{"departments":{"library":{"backend":"pending","reason":"not selected yet"}}}}"#,
        ] {
            let stopped = stopped_departments_from_response("choose Start on Queue", body);
            assert!(stopped.is_empty());
            let mut health = healthy_services();
            add_stopped_departments(&mut health, &stopped);
            assert!(health.iter().all(|item| item.ok));
            assert!(health_action_result(&health, &stopped, None, &[]).accepted);
        }
    }

    #[test]
    fn command_output_times_out_instead_of_hanging() {
        // Use a lightweight hang that needs no managed runtime. powershell.exe
        // intermittently fails to load its CLR under heavy parallel CI load
        // (error 8009001d), unrelated to the timeout logic under test; ping waits
        // ~5s using only a native System32 binary. 1s timeout << the 5s hang.
        // Retry kept as belt-and-suspenders against any transient spawn error.
        let mut last_error = String::new();
        for _ in 0..5 {
            let mut command = if cfg!(target_os = "windows") {
                let mut command = Command::new("ping");
                command.arg("-n").arg("6").arg("127.0.0.1");
                command
            } else {
                let mut command = Command::new("sh");
                command.arg("-c").arg("sleep 5; echo late");
                command
            };

            match command_output_with_timeout(
                &mut command,
                "Hanging post-restore runtime command",
                Duration::from_secs(1),
            ) {
                Ok(output) => {
                    panic!("hanging command should time out, got Ok: {output}")
                }
                Err(error) if error.contains("Hanging post-restore runtime command timed out") => {
                    return;
                }
                Err(error) => {
                    last_error = error;
                    thread::sleep(Duration::from_millis(200));
                }
            }
        }
        panic!("command never hit the timeout path after retries; last error: {last_error}");
    }

    #[test]
    fn postgres_stop_preserves_incomplete_shutdown_and_refuses_backup() {
        with_temp_state_dir(|root| {
            let data = root.join("Data").join("postgres");
            fs::create_dir_all(&data).expect("postgres data directory");
            fs::write(data.join("postmaster.pid"), "999999\n").expect("pid file");
            let manifest = parse_manifest().expect("manifest");
            let postgres = service_by_id(&manifest, "postgres").expect("postgres service");
            let error = match stop_services(&[postgres]) {
                Err(error) => error,
                Ok(_) => panic!("incomplete shutdown must block"),
            };
            assert!(error.contains("has not completed a clean shutdown"));
            assert_eq!(
                fs::read_to_string(data.join("postmaster.pid")).unwrap(),
                "999999\n"
            );
            assert!(
                !backup_root().exists(),
                "no uncertified backup may be created"
            );
        });
    }

    #[test]
    fn stale_postgres_pid_file_is_removed_before_start() {
        with_temp_state_dir(|root| {
            let postgres = root.join("Data").join("postgres");
            fs::create_dir_all(&postgres).expect("postgres data dir");
            fs::write(postgres.join("postmaster.pid"), "999999\n").expect("pid file");

            let note = clear_stale_postgres_pid_file().expect("clear stale pid");

            assert!(note
                .expect("stale pid note")
                .contains("Removed stale local data store PID file"));
            assert!(!postgres.join("postmaster.pid").exists());
        });
    }

    #[test]
    fn postgres_start_verifies_database_even_when_tcp_port_is_open() {
        with_temp_state_dir(|root| {
            // Take the port only with the test lock: other tests need it free.
            let Ok(_listener) = std::net::TcpListener::bind(("127.0.0.1", LOCAL_DB_PORT)) else {
                return;
            };
            let bin_dir = root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin");
            fs::create_dir_all(&bin_dir).expect("postgres bin dir");
            fs::write(bin_dir.join("pg_ctl.exe"), "fake pg_ctl").expect("fake pg_ctl");

            let error = match supervisor_action("start", Some("postgres")) {
                Ok(_) => panic!("postgres start should verify database setup"),
                Err(error) => error,
            };

            assert!(error.contains("Local data store initializer is missing"));
        });
    }

    #[test]
    fn service_start_targets_include_runtime_dependencies() {
        let manifest = parse_manifest().expect("manifest parses");

        let python_services =
            target_services_with_start_dependencies(&manifest, Some("python-services"))
                .expect("python services target expands");
        assert_eq!(
            python_services
                .iter()
                .map(|service| service.id.as_str())
                .collect::<Vec<_>>(),
            vec!["postgres", "python-services"]
        );

        let task_queue = target_services_with_start_dependencies(&manifest, Some("task-queue"))
            .expect("task queue target expands");
        assert_eq!(
            task_queue
                .iter()
                .map(|service| service.id.as_str())
                .collect::<Vec<_>>(),
            vec!["postgres", "python-services", "task-queue"]
        );
    }

    #[test]
    fn postgres_repair_moves_incomplete_data_store_before_reinitializing() {
        with_temp_state_dir(|root| {
            let manifest = parse_manifest().expect("manifest parses");
            let service = service_by_id(&manifest, "postgres").expect("postgres service exists");
            let postgres = root.join("Data").join("postgres");
            fs::create_dir_all(postgres.join("base")).expect("partial postgres folder");
            fs::write(postgres.join("partial-init.txt"), "failed init").expect("partial marker");

            let error = ensure_postgres_initialized(service, true)
                .expect_err("missing initdb still reports a bounded repair error");

            assert!(error.contains("Local data store initializer is missing"));
            assert!(postgres.is_dir());
            assert!(!postgres.join("partial-init.txt").exists());
            let old_partial = fs::read_dir(root.join("Data"))
                .expect("data dir readable")
                .filter_map(Result::ok)
                .map(|entry| entry.path())
                .find(|path| {
                    path.file_name()
                        .map(|name| {
                            name.to_string_lossy()
                                .starts_with(".townlight-restore-postgres-repair-old-postgres-")
                        })
                        .unwrap_or(false)
                })
                .expect("partial postgres folder moved aside");
            assert!(old_partial.join("partial-init.txt").is_file());
        });
    }

    #[test]
    fn payload_manifest_covers_runtime_services() {
        let manifest = parse_manifest().expect("manifest parses");
        validate_manifest(&manifest).expect("manifest validates");
        let payload_manifest = parse_payload_manifest().expect("payload manifest parses");
        validate_payload_manifest(&manifest, &payload_manifest)
            .expect("payload manifest covers services");
    }

    #[test]
    fn service_environment_finds_station_ffmpeg_after_python_relocation() {
        with_temp_state_dir(|root| {
            let payload = root.join("installed-resources");
            let ffmpeg = payload.join("station").join("bin").join("ffmpeg.exe");
            fs::create_dir_all(ffmpeg.parent().unwrap()).unwrap();
            fs::write(&ffmpeg, b"synthetic path fixture").unwrap();
            let previous = env::var_os("TOWNLIGHT_RUNTIME_PAYLOAD_DIR");
            env::set_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR", &payload);
            let manifest = parse_manifest().unwrap();
            let service = manifest
                .services
                .iter()
                .find(|s| s.id == "python-services")
                .unwrap();
            let result = service_environment(service);
            match previous {
                Some(value) => env::set_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR", value),
                None => env::remove_var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR"),
            }
            let variables = result.unwrap();
            assert!(variables
                .iter()
                .any(|(name, value)| name == "TOWNLIGHT_INSPECTIONS_FFMPEG"
                    && value == &ffmpeg.display().to_string()));
        });
    }

    #[test]
    fn service_environment_sets_self_approval_only_when_profile_has_it() {
        with_temp_state_dir(|root| {
            let manifest = parse_manifest().unwrap();
            let service = manifest
                .services
                .iter()
                .find(|s| s.id == "python-services")
                .unwrap();

            let env_without = service_environment(service).unwrap();
            assert!(!env_without
                .iter()
                .any(|(name, _)| name == "TOWNLIGHT_SELF_APPROVAL"));

            fs::create_dir_all(root.join("config")).unwrap();
            fs::write(
                root.join("config").join("city-profile.json"),
                r#"{
  "city_name": "Cedar Bend",
  "state": "Colorado",
  "time_zone": "America/Denver",
  "records_contact": "records@cedar-bend.example.gov",
  "clerk_contact": "clerk@cedar-bend.example.gov",
  "self_approval": "prohibit"
}
"#,
            )
            .unwrap();

            let env_with = service_environment(service).unwrap();
            assert!(env_with
                .iter()
                .any(|(name, value)| name == "TOWNLIGHT_SELF_APPROVAL" && value == "prohibit"));
        });
    }

    #[test]
    fn service_environment_preserves_explicit_connected_profiles() {
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().unwrap();
            let service = manifest
                .services
                .iter()
                .find(|s| s.id == "python-services")
                .unwrap();
            for profile in ["records-beta", "meetings-beta", "city-core", "zoning-beta"] {
                crate::module_registry::persist_profile_selection(profile).unwrap();
                let env = service_environment(service).unwrap();
                assert!(env
                    .iter()
                    .any(|(name, value)| name == "TOWNLIGHT_PRODUCT_PROFILE" && value == profile));
            }
        });
    }

    #[test]
    fn service_environment_pins_city_modules_to_local_gemma_runtime_model() {
        with_temp_state_dir(|_| {
            let manifest = parse_manifest().expect("manifest parses");
            let service = manifest
                .services
                .iter()
                .find(|candidate| candidate.id == "python-services")
                .expect("python services declared");
            let env = service_environment(service).expect("service environment builds");
            assert!(env.iter().any(|(name, value)| {
                name == "TOWNLIGHT_PRODUCT_PROFILE" && value == "records-beta"
            }));
            assert!(env
                .iter()
                .any(|(name, value)| name == "TOWNLIGHT_CODE_AI_MODE" && value == "ollama"));
            assert!(env.iter().any(|(name, value)| {
                name == "TOWNLIGHT_CODE_OLLAMA_MODEL" && value == "townlight-gemma4-12b-qat:q4_0"
            }));
            assert!(env.iter().any(|(name, value)| {
                name == "LLM_MODEL" && value == "townlight-gemma4-12b-qat:q4_0"
            }));
        });
    }

    #[test]
    fn runtime_root_uses_saved_install_location_without_env_override() {
        with_temp_state_dir(|root| {
            env::remove_var("TOWNLIGHT_RUNTIME_ROOT");
            let install_root = root.join("selected-install-root");
            crate::local_paths::save_locations(&crate::local_paths::LocalLocations {
                install_root: install_root.to_string_lossy().to_string(),
                data_root: root.join("Data").to_string_lossy().to_string(),
                backup_root: root.join("Backups").to_string_lossy().to_string(),
            })
            .expect("locations saved");

            assert_eq!(runtime_root(), install_root);

            env::set_var("TOWNLIGHT_RUNTIME_ROOT", root.join("Runtime"));
        });
    }

    #[test]
    fn executable_payload_roots_include_tauri_up_payload_dir() {
        let executable_parent = PathBuf::from(r"C:\Program Files\Townlight");
        let mut roots = Vec::new();

        append_executable_payload_roots(&mut roots, &executable_parent);

        assert!(roots.contains(
            &executable_parent
                .join("_up_")
                .join("runtime")
                .join("payload")
        ));
    }

    #[test]
    fn model_runtime_environment_uses_local_model_store() {
        with_temp_state_dir(|root| {
            let manifest = parse_manifest().expect("manifest parses");
            let service = manifest
                .services
                .iter()
                .find(|candidate| candidate.id == "model-runtime")
                .expect("model runtime declared");

            ensure_runtime_dirs(service).expect("runtime dirs created");
            let env = service_environment(service).expect("service environment builds");
            let expected_models = root
                .join("Data")
                .join("models")
                .join("ollama")
                .to_string_lossy()
                .to_string();

            assert!(root.join("Data").join("models").join("ollama").is_dir());
            assert!(env
                .iter()
                .any(|(name, value)| name == "OLLAMA_HOST" && value == "127.0.0.1:15434"));
            assert!(env
                .iter()
                .any(|(name, value)| name == "OLLAMA_FLASH_ATTENTION" && value == "0"));
            assert!(env
                .iter()
                .any(|(name, value)| name == "OLLAMA_MODELS" && value == &expected_models));
        });
    }

    #[test]
    fn runtime_health_is_plain_english_before_install() {
        with_temp_state_dir(|_| {
            let health = runtime_health().expect("health builds from manifest");
            assert!(health
                .iter()
                .any(|item| item.id == "desktop-shell" && item.ok));
            assert!(health
                .iter()
                .any(|item| item.label == "Local data store" && !item.ok));
            assert!(health
                .iter()
                .any(|item| item.label == "Local AI model" && item.status == "Needs install"));
            assert!(!health.iter().any(|item| item.label.contains("PostgreSQL")));
        });
    }

    #[test]
    fn supervisor_install_prepares_local_dirs_but_reports_missing_runtime_files() {
        with_temp_state_dir(|root| {
            let result = supervisor_action("install", None).expect("action response is structured");
            assert!(!result.accepted);
            assert_eq!(result.status, "Needs runtime files");
            assert!(root.join("Data").join("files").is_dir());
            assert!(root.join("Data").join("logs").is_dir());
            assert!(root.join("config").join("runtime-state.json").is_file());
        });
    }

    #[test]
    fn supervisor_start_refuses_missing_binary() {
        with_temp_state_dir(|_| {
            let result = supervisor_action("start", Some("postgres"))
                .expect("action response is structured");
            assert!(!result.accepted);
            assert_eq!(result.status, "Needs install");
            assert!(result.message.contains("cannot start"));
        });
    }

    #[test]
    fn supervisor_install_copies_bundled_runtime_payload() {
        with_temp_state_dir(|root| {
            write_test_postgres_payload(&root.join("Payload"));

            let result = supervisor_action("install", Some("postgres"))
                .expect("action response is structured");

            assert!(result.accepted);
            assert_eq!(result.status, "Installed");
            assert!(root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin")
                .join("pg_ctl.exe")
                .is_file());
            assert!(root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin")
                .join("zlib1.dll")
                .is_file());
        });
    }

    #[test]
    fn supervisor_install_repairs_stale_postgres_runtime_missing_zlib() {
        with_temp_state_dir(|root| {
            let payload_root = root.join("Payload");
            write_test_postgres_payload(&payload_root);
            let stale_runtime = root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin");
            fs::create_dir_all(&stale_runtime).expect("stale runtime bin dir");
            for file in ["pg_ctl.exe", "initdb.exe", "postgres.exe"] {
                fs::write(stale_runtime.join(file), "fake runtime file")
                    .expect("stale runtime file");
            }

            let result = supervisor_action("install", Some("postgres"))
                .expect("action response is structured");

            assert!(result.accepted);
            assert_eq!(result.status, "Installed");
            assert!(stale_runtime.join("zlib1.dll").is_file());
        });
    }

    #[test]
    fn supervisor_install_accepts_utf8_bom_payload_lock() {
        with_temp_state_dir(|root| {
            let payload_root = root.join("Payload");
            write_test_postgres_payload(&payload_root);
            let lock_path = payload_root.join("runtime-payload-lock.json");
            let mut contents = vec![0xef, 0xbb, 0xbf];
            contents.extend(fs::read(&lock_path).expect("lock reads"));
            fs::write(&lock_path, contents).expect("bom lock writes");

            let result = supervisor_action("install", Some("postgres"))
                .expect("action response is structured");

            assert!(result.accepted, "{}: {}", result.status, result.message);
            assert_eq!(result.status, "Installed");
            assert!(root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin")
                .join("pg_ctl.exe")
                .is_file());
        });
    }

    #[test]
    fn supervisor_install_rejects_tampered_runtime_payload() {
        with_temp_state_dir(|root| {
            let payload_root = root.join("Payload");
            write_test_postgres_payload(&payload_root);
            fs::write(
                payload_root.join("postgres").join("bin").join("pg_ctl.exe"),
                "tampered runtime file",
            )
            .expect("tamper payload");

            let result = supervisor_action("install", Some("postgres"))
                .expect("action response is structured");

            assert!(!result.accepted);
            assert_eq!(result.status, "Needs runtime files");
            assert!(result.message.contains("integrity check"));
            assert!(result.message.contains("bin/pg_ctl.exe"));
            assert!(!root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin")
                .join("pg_ctl.exe")
                .is_file());
        });
    }

    #[test]
    fn filesystem_service_becomes_healthy_after_install() {
        with_temp_state_dir(|_| {
            supervisor_action("install", Some("file-storage")).expect("install file storage");
            let health = runtime_health().expect("health builds");
            assert!(health
                .iter()
                .any(|item| item.id == "file-storage" && item.ok));
        });
    }

    #[test]
    fn runtime_health_reports_selected_local_folders() {
        with_temp_state_dir(|root| {
            let custom_data = root.join("custom-city-data");
            let custom_backups = root.join("custom-backups");
            crate::local_paths::save_locations(&crate::local_paths::LocalLocations {
                install_root: root.to_string_lossy().to_string(),
                data_root: custom_data.to_string_lossy().to_string(),
                backup_root: custom_backups.to_string_lossy().to_string(),
            })
            .expect("custom locations save");

            let initial = runtime_health().expect("health builds before folders exist");
            let data_item = initial
                .iter()
                .find(|item| item.id == "local-data-folder")
                .expect("data folder health exists");
            assert_eq!(data_item.label, "City data folder");
            assert!(!data_item.ok);
            assert!(!data_item.actionable);
            assert!(data_item.admin_detail.contains("custom-city-data"));
            assert!(data_item.admin_detail.contains("writable false"));

            supervisor_action("install", Some("file-storage")).expect("install file storage");

            let installed = runtime_health().expect("health builds after install");
            let installed_data = installed
                .iter()
                .find(|item| item.id == "local-data-folder")
                .expect("data folder health remains present");
            assert!(installed_data.ok);
            assert!(!installed_data.actionable);
            assert!(installed_data
                .admin_detail
                .contains("writable true; write_check "));
            assert!(installed.iter().any(|item| {
                item.id == "backup-folder"
                    && item.ok
                    && !item.actionable
                    && item.admin_detail.contains("custom-backups")
                    && item.admin_detail.contains("writable true")
            }));
            let leftover_checks = fs::read_dir(&custom_data)
                .expect("data dir readable")
                .filter_map(Result::ok)
                .filter(|entry| {
                    entry
                        .file_name()
                        .to_string_lossy()
                        .starts_with(".townlight-health-check-")
                })
                .count();
            assert_eq!(leftover_checks, 0);
        });
    }

    #[test]
    fn real_postgres_payload_initializes_and_migrates_when_enabled() {
        if env::var("TOWNLIGHT_RUN_REAL_RUNTIME_TEST").ok().as_deref() != Some("1") {
            return;
        }
        let payload_dir = env::var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR")
            .map(PathBuf::from)
            .expect("TOWNLIGHT_RUNTIME_PAYLOAD_DIR points at prepared desktop runtime payload");
        let linked_payload_dir = payload_dir.clone();
        with_temp_state_dir_and_payload(payload_dir, |root| {
            #[cfg(windows)]
            link_payload_runtime(&root, &linked_payload_dir);
            if let Ok(profile) = env::var("TOWNLIGHT_TEST_RUNTIME_PROFILE") {
                if matches!(
                    profile.as_str(),
                    "planning-preview" | "permitting-preview" | "inspections-preview"
                ) {
                    // Explicit disposable fresh-profile seam. Operator activation
                    // uses prepare_planning_selection and its verified backup.
                    crate::module_registry::persist_profile_selection(&profile).unwrap();
                }
            }
            supervisor_action("install", Some("postgres")).expect("install postgres payload");
            supervisor_action("install", Some("python-services"))
                .expect("install python service payload");
            let start = supervisor_action("start", Some("postgres")).expect("start postgres");
            assert!(start.accepted);
            // Reverse-order drop guards: stop the services even if an assert
            // below panics (see ServiceStopGuard).
            let _postgres_guard = ServiceStopGuard {
                service_id: "postgres",
            };
            let python_start =
                supervisor_action("start", Some("python-services")).expect("start python services");
            assert!(python_start.accepted);
            let _python_guard = ServiceStopGuard {
                service_id: "python-services",
            };
            let worker_start =
                supervisor_action("start", Some("task-queue")).expect("start task queue");
            assert!(worker_start.accepted);
            let _worker_guard = ServiceStopGuard {
                service_id: "task-queue",
            };
            for _ in 0..40 {
                let health = runtime_health().expect("health builds");
                if health
                    .iter()
                    .any(|item| item.id == "python-services" && item.ok)
                    && health.iter().any(|item| item.id == "task-queue" && item.ok)
                {
                    break;
                }
                thread::sleep(Duration::from_millis(500));
            }
            let health = runtime_health().expect("health builds");
            assert!(health.iter().any(|item| item.id == "postgres" && item.ok));
            assert!(health
                .iter()
                .any(|item| item.id == "python-services" && item.ok));
            assert!(health.iter().any(|item| item.id == "task-queue" && item.ok));
            supervisor_action("stop", Some("task-queue")).expect("stop task queue");
            supervisor_action("stop", Some("python-services")).expect("stop python services");
            supervisor_action("stop", Some("postgres")).expect("stop postgres");

            // A first start has nothing to protect. An update has.
            assert!(update_backups().is_empty());
            fs::remove_file(database_update_path()).expect("forget the last version");
            let updated = supervisor_action("start", Some("postgres")).expect("updated start");
            assert!(updated.accepted);
            let made = update_backups();
            assert_eq!(made.len(), 1);
            assert_eq!(
                verified_backup_manifest(&made[0])
                    .expect("verified backup")
                    .database_consistency
                    .as_deref(),
                Some("postgres-clean-shutdown-v1")
            );
            assert!(read_database_update().done);
            supervisor_action("stop", Some("postgres")).expect("stop postgres again");
            supervisor_action("start", Some("postgres")).expect("plain start");
            assert_eq!(update_backups(), made, "a plain start makes no backup");
            supervisor_action("stop", Some("postgres")).expect("final stop");
        });
    }

    // The real empty model runtime can be healthy while generation is not ready.
    // Access fallback behavior remains covered on the canonical Python path;
    // retired JSON domain actions are not a runtime-readiness test seam.
    #[test]
    fn real_ollama_runtime_with_no_model_serves_the_not_ready_contract_when_enabled() {
        if env::var("TOWNLIGHT_RUN_REAL_RUNTIME_TEST").ok().as_deref() != Some("1") {
            return;
        }
        let payload_dir = env::var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR")
            .map(PathBuf::from)
            .expect("TOWNLIGHT_RUNTIME_PAYLOAD_DIR points at prepared desktop runtime payload");
        let linked_payload_dir = payload_dir.clone();
        with_temp_state_dir_and_payload(payload_dir, |root| {
            env::remove_var("TOWNLIGHT_FAKE_MODEL_RESPONSE");
            env::remove_var("TOWNLIGHT_FAKE_MODEL_ERROR");
            #[cfg(windows)]
            link_payload_runtime_set(&root, &linked_payload_dir, &["ollama"]);
            supervisor_action("install", Some("model-runtime")).expect("install ollama payload");
            let start = supervisor_action("start", Some("model-runtime")).expect("start ollama");
            assert!(start.accepted);
            // Stop the spawned ollama even if an assert below panics -- an
            // orphaned server would leak into the runner and poison the shared
            // test lock for the sibling gated test.
            let _stop_guard = ServiceStopGuard {
                service_id: "model-runtime",
            };
            let mut runtime_ok = false;
            for _ in 0..60 {
                let health = runtime_health().expect("health builds");
                if health
                    .iter()
                    .any(|item| item.id == "model-runtime" && item.ok)
                {
                    runtime_ok = true;
                    break;
                }
                thread::sleep(Duration::from_millis(500));
            }
            assert!(runtime_ok, "ollama serves /api/tags with zero models");
            let state = crate::model::model_state().expect("model state builds");
            assert!(
                !state.ready,
                "runtime up + weights absent must stay not-ready"
            );
            assert!(state
                .checks
                .iter()
                .any(|check| check.id == "runtime" && check.ok));
            assert!(state
                .checks
                .iter()
                .any(|check| check.id == "artifact-file" && !check.ok));
            let err = crate::model::generate_local_text("Synthetic readiness probe")
                .err()
                .expect("no model must refuse generation");
            assert!(err.contains("not ready"));
        });
    }

    // Drop-guard: best-effort service stop that also runs on panic, so a
    // failing gated test cannot orphan its spawned process into the runner.
    struct ServiceStopGuard {
        service_id: &'static str,
    }

    impl Drop for ServiceStopGuard {
        fn drop(&mut self) {
            let _ = supervisor_action("stop", Some(self.service_id));
        }
    }

    #[test]
    fn real_copied_payload_repair_recovers_partial_postgres_when_enabled() {
        if env::var("TOWNLIGHT_RUN_REAL_RUNTIME_COPY_TEST")
            .ok()
            .as_deref()
            != Some("1")
        {
            return;
        }
        let payload_dir = env::var("TOWNLIGHT_RUNTIME_PAYLOAD_DIR")
            .map(PathBuf::from)
            .expect("TOWNLIGHT_RUNTIME_PAYLOAD_DIR points at prepared desktop runtime payload");
        with_temp_state_dir_and_payload(payload_dir, |root| {
            let partial_postgres = root.join("Data").join("postgres");
            fs::create_dir_all(&partial_postgres).expect("partial postgres folder");
            fs::write(partial_postgres.join("partial-init.txt"), "failed init")
                .expect("partial marker");

            let repair =
                supervisor_action("repair", Some("postgres")).expect("repair postgres payload");

            assert!(repair.accepted);
            assert_eq!(repair.status, "Repaired");
            assert!(root
                .join("Runtime")
                .join("runtime")
                .join("postgres")
                .join("bin")
                .join("pg_ctl.exe")
                .is_file());
            assert!(root
                .join("Data")
                .join("postgres")
                .join("PG_VERSION")
                .is_file());
            assert!(runtime_health()
                .expect("health builds")
                .iter()
                .any(|item| item.id == "postgres" && item.ok));
            supervisor_action("stop", Some("postgres")).expect("stop postgres");
        });
    }

    #[test]
    fn backup_copies_local_data_and_config() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("Data").join("workflows")).expect("workflow folder");
            fs::write(
                root.join("Data").join("workflows").join("city-work.json"),
                r#"{"meetings":[{"id":"meeting-1","title":"Council"}]}"#,
            )
            .expect("workflow state");
            fs::create_dir_all(root.join("Data").join("exports").join("meetings"))
                .expect("exports folder");
            fs::write(
                root.join("Data")
                    .join("exports")
                    .join("meetings")
                    .join("packet.md"),
                "meeting packet",
            )
            .expect("export file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");

            let result = supervisor_action("backup", None).expect("backup response");

            assert!(result.accepted);
            let backups = root.join("Backups");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");
            assert!(backup.starts_with(backups));
            assert!(backup
                .join("Data")
                .join("files")
                .join("record.txt")
                .is_file());
            assert!(backup
                .join("Data")
                .join("workflows")
                .join("city-work.json")
                .is_file());
            assert!(backup
                .join("Data")
                .join("exports")
                .join("meetings")
                .join("packet.md")
                .is_file());
            assert!(backup.join("config").join("city.json").is_file());
            assert!(backup.join("README.txt").is_file());
            assert!(backup.join("backup-manifest.json").is_file());
            let backup_readme = fs::read_to_string(backup.join("README.txt")).expect("readme");
            assert!(backup_readme.contains("backup-manifest.json"));
            let manifest =
                verified_backup_manifest(&backup).expect("backup hash manifest verifies");
            assert_eq!(manifest.file_count, manifest.files.len());
            assert!(manifest.files.iter().any(|file| file.path == "README.txt"));
            assert!(manifest.files.iter().any(|file| {
                file.path == "Data/files/record.txt"
                    && file.size_bytes == "agenda".len() as u64
                    && file.sha256.len() == 64
            }));
            assert!(manifest.files.iter().any(|file| {
                file.path == "Data/workflows/city-work.json" && file.sha256.len() == 64
            }));
            assert!(manifest.files.iter().any(|file| {
                file.path == "Data/exports/meetings/packet.md" && file.sha256.len() == 64
            }));
            assert!(manifest
                .files
                .iter()
                .any(|file| { file.path == "config/city.json" && file.sha256.len() == 64 }));
        });
    }

    #[test]
    fn backup_copy_records_skipped_destination_errors_without_aborting() {
        with_temp_state_dir(|root| {
            let source = root.join("source-data");
            fs::create_dir_all(source.join("files")).expect("source folder");
            fs::write(source.join("files").join("record.txt"), "agenda").expect("source file");
            let destination = root.join("blocked-destination");
            fs::write(&destination, "not a directory").expect("blocking destination file");
            let mut skipped = Vec::new();

            copy_path_recursive_for_backup(&source, &destination, "Data", &mut skipped);

            assert!(skipped.iter().any(|entry| {
                entry.path == "Data" && entry.reason.contains("backup folder create failed")
            }));
        });
    }

    #[test]
    fn open_backup_folder_creates_and_opens_backup_root() {
        with_temp_state_dir(|root| {
            let result = supervisor_action("open-backup-folder", None).expect("action response");

            assert!(result.accepted);
            assert_eq!(result.status, "Backup folder open");
            assert!(root.join("Backups").is_dir());
        });
    }

    #[test]
    fn logs_action_prepares_selected_logs_folder() {
        with_temp_state_dir(|root| {
            let custom_data = root.join("selected-city-data");
            let custom_backups = root.join("selected-backups");
            crate::local_paths::save_locations(&crate::local_paths::LocalLocations {
                install_root: root.to_string_lossy().to_string(),
                data_root: custom_data.to_string_lossy().to_string(),
                backup_root: custom_backups.to_string_lossy().to_string(),
            })
            .expect("custom locations save");

            let result = supervisor_action("logs", Some("postgres")).expect("logs action");

            assert!(result.accepted);
            assert_eq!(result.status, "Logs folder open");
            assert!(result.message.contains("selected-city-data"));
            assert!(result.next_action.contains("README.txt"));
            let logs = custom_data.join("logs");
            assert!(logs.join("README.txt").is_file());
            assert!(logs.join("postgres.log").is_file());
            let readme = fs::read_to_string(logs.join("README.txt")).expect("readme");
            assert!(readme.contains("Townlight Local Logs"));
            assert!(readme.contains("Local data store"));
            assert!(readme.contains("postgres.log"));
        });
    }

    #[test]
    fn support_bundle_action_packages_selected_runtime_evidence() {
        with_temp_state_dir(|root| {
            let custom_data = root.join("selected-city-data");
            let custom_backups = root.join("selected-backups");
            crate::local_paths::save_locations(&crate::local_paths::LocalLocations {
                install_root: root.to_string_lossy().to_string(),
                data_root: custom_data.to_string_lossy().to_string(),
                backup_root: custom_backups.to_string_lossy().to_string(),
            })
            .expect("custom locations save");

            let result =
                supervisor_action("support-bundle", Some("postgres")).expect("support bundle");

            assert!(result.accepted);
            assert_eq!(result.status, "Support bundle ready");
            assert_eq!(result.service_id.as_deref(), Some("postgres"));
            assert!(result.message.contains("support-bundles"));
            assert!(result.next_action.contains("support-manifest.json"));

            let bundle_root = custom_backups.join("support-bundles");
            let mut bundles = fs::read_dir(&bundle_root)
                .expect("support bundle folder")
                .collect::<Result<Vec<_>, _>>()
                .expect("support bundle entries");
            bundles.sort_by_key(|entry| entry.path());
            assert_eq!(bundles.len(), 1);
            let bundle = bundles[0].path();

            assert!(bundle.join("README.txt").is_file());
            assert!(bundle.join("health-summary.json").is_file());
            assert!(bundle.join("runtime-state.json").is_file());
            assert!(bundle.join("support-manifest.json").is_file());
            assert!(bundle.join("logs").join("postgres.log").is_file());
            assert!(!bundle.join("Data").exists());
            assert!(!bundle.join("config").exists());

            let readme = fs::read_to_string(bundle.join("README.txt")).expect("readme");
            assert!(readme.contains("Townlight Support Bundle"));
            assert!(readme.contains("does not copy city records"));
            assert!(readme.contains("Local data store (postgres)"));

            let manifest: serde_json::Value = serde_json::from_str(
                &fs::read_to_string(bundle.join("support-manifest.json")).expect("manifest"),
            )
            .expect("support manifest json");
            assert_eq!(manifest["kind"], "support-bundle");
            assert_eq!(manifest["selected_services"][0], "postgres");
            let files = manifest["files"].as_array().expect("manifest files");
            assert!(files.iter().any(|file| file["path"] == "README.txt"));
            assert!(files
                .iter()
                .any(|file| file["path"] == "health-summary.json"));
            assert!(files
                .iter()
                .any(|file| file["path"] == "runtime-state.json"));
            assert!(files.iter().any(|file| {
                file["path"] == "logs/postgres.log"
                    && file["sha256"].as_str().map(|value| value.len()) == Some(64)
            }));
        });
    }

    #[test]
    fn restore_replaces_profile_from_latest_backup() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "before")
                .expect("data file");
            fs::create_dir_all(root.join("Data").join("workflows")).expect("workflow folder");
            fs::write(
                root.join("Data").join("workflows").join("city-work.json"),
                r#"{"records_requests":[{"id":"records-1","status":"released"}]}"#,
            )
            .expect("workflow state");
            fs::create_dir_all(root.join("Data").join("exports").join("records"))
                .expect("exports folder");
            fs::write(
                root.join("Data")
                    .join("exports")
                    .join("records")
                    .join("response.md"),
                "released response",
            )
            .expect("export file");
            fs::create_dir_all(root.join("Data").join("models").join("ollama"))
                .expect("model cache folder");
            fs::write(
                root.join("Data")
                    .join("models")
                    .join("ollama")
                    .join("model-cache.bin"),
                "backup-model-cache",
            )
            .expect("model cache file before backup");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "before").expect("config file");
            fs::write(
                root.join("config").join("runtime-state.json"),
                r#"{"services":[{"id":"python-services","installed":true,"pid":424242,"last_action":"start","last_updated_unix_seconds":1}],"last_action":"start","last_updated_unix_seconds":1}"#,
            )
            .expect("stale runtime state");
            supervisor_action("backup", None).expect("backup response");

            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");
            fs::write(
                root.join("Data")
                    .join("files")
                    .join("post-backup-extra.txt"),
                "extra",
            )
            .expect("extra data file");
            fs::write(
                root.join("Data").join("workflows").join("city-work.json"),
                r#"{"records_requests":[]}"#,
            )
            .expect("mutate workflow state");
            fs::remove_file(
                root.join("Data")
                    .join("exports")
                    .join("records")
                    .join("response.md"),
            )
            .expect("remove export");
            fs::write(
                root.join("Data")
                    .join("models")
                    .join("ollama")
                    .join("model-cache.bin"),
                "current-model-cache",
            )
            .expect("current model cache file");
            let _locked_model_cache = OpenOptions::new()
                .read(true)
                .open(
                    root.join("Data")
                        .join("models")
                        .join("ollama")
                        .join("model-cache.bin"),
                )
                .expect("hold live model cache handle during restore");
            fs::write(root.join("config").join("city.json"), "after").expect("mutate config");

            let result = supervisor_action("restore", None).expect("restore response");

            assert!(result.accepted);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "before"
            );
            assert_eq!(
                fs::read_to_string(root.join("config").join("city.json")).expect("restored config"),
                "before"
            );
            assert!(
                fs::read_to_string(root.join("Data").join("workflows").join("city-work.json"))
                    .expect("restored workflow state")
                    .contains("released")
            );
            assert!(root
                .join("Data")
                .join("exports")
                .join("records")
                .join("response.md")
                .is_file());
            assert_eq!(
                fs::read_to_string(
                    root.join("Data")
                        .join("models")
                        .join("ollama")
                        .join("model-cache.bin")
                )
                .expect("current model cache preserved"),
                "current-model-cache"
            );
            let runtime_state: RuntimeState = serde_json::from_str(
                &fs::read_to_string(root.join("config").join("runtime-state.json"))
                    .expect("runtime state"),
            )
            .expect("runtime state json");
            assert_eq!(runtime_state.last_action.as_deref(), Some("restore"));
            assert!(runtime_state.services.iter().any(|service| {
                service.id == "python-services"
                    && service.pid.is_none()
                    && service.last_action.as_deref() == Some("restore")
            }));
            assert!(runtime_state
                .services
                .iter()
                .all(|service| service.pid.is_none()));
            assert!(!root
                .join("Data")
                .join("files")
                .join("post-backup-extra.txt")
                .exists());
            let restore_swap_entries: Vec<String> = root
                .read_dir()
                .expect("profile entries")
                .filter_map(Result::ok)
                .map(|entry| entry.file_name().to_string_lossy().to_string())
                .filter(|name| name.starts_with(".townlight-restore-"))
                .collect();
            assert!(!restore_swap_entries
                .iter()
                .any(|name| name.contains("-stage-")));
            assert!(restore_swap_entries
                .iter()
                .any(|name| name.contains("-old-Data-")));
            assert!(restore_swap_entries
                .iter()
                .any(|name| name.contains("-old-config-")));
            assert!(result.message.contains("old folder cleanup is pending"));
            assert!(result
                .message
                .contains("existing local model cache was preserved"));
            let pre_restore_backup = root
                .join("Backups")
                .read_dir()
                .expect("backups")
                .filter_map(Result::ok)
                .find(|entry| entry.file_name().to_string_lossy().contains("pre-restore"))
                .expect("pre-restore safety backup")
                .path();
            assert!(!pre_restore_backup.join("Data").join("models").exists());
            let manifest =
                verified_backup_manifest(&pre_restore_backup).expect("pre-restore verifies");
            assert!(manifest.skipped_files.iter().any(|entry| {
                entry.path == "Data/models"
                    && entry
                        .reason
                        .contains("model cache skipped for restore safety backup")
            }));
        });
    }

    #[test]
    fn backups_exclude_per_install_secret_and_restore_preserves_it() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "before")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "before").expect("config file");
            let secrets = root.join("config").join("secrets");
            fs::create_dir_all(&secrets).expect("secrets folder");
            let secret_file = secrets.join("postgres-password.txt");
            fs::write(&secret_file, "ORIGINAL-LOCAL-DB-PASSWORD\n").expect("secret file");

            let backup_result = supervisor_action("backup", None).expect("backup response");
            assert!(backup_result.accepted);

            let manual_backup = root
                .join("Backups")
                .read_dir()
                .expect("backups")
                .filter_map(Result::ok)
                .find(|entry| entry.file_name().to_string_lossy().contains("manual"))
                .expect("manual backup folder")
                .path();

            // The plaintext secret must not be present anywhere in the backup.
            assert!(
                !manual_backup.join("config").join("secrets").exists(),
                "backup must not contain the per-install secrets folder"
            );
            let manifest =
                verified_backup_manifest(&manual_backup).expect("manual backup verifies");
            assert!(
                manifest
                    .files
                    .iter()
                    .all(|entry| !entry.path.contains("secrets")),
                "no backup manifest file entry may reference the secret"
            );
            assert!(
                manifest.skipped_files.iter().any(|entry| {
                    entry.path.starts_with("config/secrets")
                        && entry.reason.contains("per-install local secret excluded")
                }),
                "the secret must be recorded as an excluded file"
            );

            // Mutating then restoring must keep the live per-install secret.
            fs::write(root.join("config").join("city.json"), "after").expect("mutate config");
            fs::write(&secret_file, "ROTATED-LOCAL-DB-PASSWORD\n").expect("rotate secret");

            let restore_result = supervisor_action("restore", None).expect("restore response");
            assert!(restore_result.accepted);
            assert_eq!(
                fs::read_to_string(root.join("config").join("city.json")).expect("restored config"),
                "before"
            );
            assert!(
                secret_file.is_file(),
                "the live per-install secret must survive a restore"
            );
            assert_eq!(
                fs::read_to_string(&secret_file).expect("live secret"),
                "ROTATED-LOCAL-DB-PASSWORD\n",
                "restore preserves the live secret instead of wiping or reverting it"
            );

            // The pre-restore safety backup also excludes the secret.
            let pre_restore_backup = root
                .join("Backups")
                .read_dir()
                .expect("backups")
                .filter_map(Result::ok)
                .find(|entry| entry.file_name().to_string_lossy().contains("pre-restore"))
                .expect("pre-restore safety backup")
                .path();
            assert!(!pre_restore_backup.join("config").join("secrets").exists());
        });
    }

    fn update_backups() -> Vec<PathBuf> {
        let mut found: Vec<_> = fs::read_dir(backup_root())
            .into_iter()
            .flatten()
            .flatten()
            .map(|entry| entry.path())
            .filter(|path| path.to_string_lossy().contains("-pre-update-backup-"))
            .collect();
        found.sort();
        found
    }

    #[test]
    fn an_update_makes_one_verified_backup_before_the_database_changes() {
        with_temp_state_dir(|root| {
            let city_file = root.join("Data/files/permit.txt");
            fs::create_dir_all(city_file.parent().unwrap()).unwrap();
            fs::create_dir_all(root.join("config")).unwrap();
            fs::write(&city_file, "before the update").unwrap();

            assert!(backup_before_database_update("new").expect("backup"));
            let made = update_backups();
            assert_eq!(made.len(), 1);
            let manifest = verified_backup_manifest(&made[0]).expect("verified backup");
            assert_eq!(manifest.kind, "pre-update");
            assert!(manifest
                .files
                .iter()
                .any(|file| file.path.ends_with("permit.txt")));

            // The migration failed and is tried again: no second backup.
            assert!(!backup_before_database_update("new").unwrap());
            record_database_updated("new").unwrap();
            assert!(!backup_before_database_update("new").unwrap());
            assert_eq!(update_backups(), made);
            assert_eq!(
                read_database_update().backup_path,
                made[0].display().to_string()
            );

            // The next version gets its own backup, also when the record is bad.
            assert!(backup_before_database_update("newer").unwrap());
            fs::write(database_update_path(), "not json").unwrap();
            thread::sleep(Duration::from_millis(1100));
            assert!(backup_before_database_update("newer").unwrap());
        });
    }

    #[test]
    fn a_failed_update_backup_stops_the_update_and_leaves_no_rubbish() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data/postgres")).unwrap();
            let manual = backup_root().join("townlight-manual-backup-1-1");
            let broken = backup_root().join("townlight-pre-update-backup-1-1");
            fs::create_dir_all(&manual).unwrap();
            fs::create_dir_all(&broken).unwrap();
            // A database that cannot prove a clean stop must not be copied.
            fs::create_dir_all(postgres_data_dir()).unwrap();
            fs::write(postgres_data_dir().join("PG_VERSION"), "17").unwrap();

            let error = backup_before_database_update("new").expect_err("no backup");
            assert!(error.contains("did not change the city data"), "{error}");
            assert!(!database_update_path().exists());
            assert!(manual.is_dir(), "other backup folders stay");
            assert!(!broken.exists());
        });
    }

    #[test]
    fn restore_latest_ignores_stale_pre_restore_safety_backup() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "stale")
                .expect("stale data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "stale").expect("stale config");
            let stale_safety_backup = create_backup_with_options(
                "pre-restore",
                BackupOptions {
                    include_model_cache: false,
                },
            )
            .expect("stale pre-restore safety backup");

            fs::write(root.join("Data").join("files").join("record.txt"), "fresh")
                .expect("fresh data file");
            fs::write(root.join("config").join("city.json"), "fresh").expect("fresh config");
            let fresh_manual_backup = create_backup("manual").expect("fresh manual backup");

            let fresh_manifest_path = fresh_manual_backup.join("backup-manifest.json");
            let fresh_manifest: BackupManifest = serde_json::from_str(
                &fs::read_to_string(&fresh_manifest_path).expect("fresh manifest"),
            )
            .expect("fresh manifest json");
            let stale_manifest_path = stale_safety_backup.join("backup-manifest.json");
            let mut stale_manifest: BackupManifest = serde_json::from_str(
                &fs::read_to_string(&stale_manifest_path).expect("stale manifest"),
            )
            .expect("stale manifest json");
            stale_manifest.created_unix_seconds =
                fresh_manifest.created_unix_seconds.saturating_sub(300);
            fs::write(
                &stale_manifest_path,
                format!(
                    "{}\n",
                    serde_json::to_string_pretty(&stale_manifest)
                        .expect("serialize stale manifest")
                ),
            )
            .expect("rewrite stale manifest timestamp");

            assert!(
                stale_safety_backup
                    .file_name()
                    .expect("stale name")
                    .to_string_lossy()
                    > fresh_manual_backup
                        .file_name()
                        .expect("fresh name")
                        .to_string_lossy(),
                "pre-restore folder names sort after manual backup names"
            );
            assert_eq!(
                latest_backup_dir()
                    .expect("latest lookup")
                    .expect("latest backup"),
                fresh_manual_backup
            );

            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "current",
            )
            .expect("current data file");
            fs::write(root.join("config").join("city.json"), "current").expect("current config");

            let result = supervisor_action("restore", None).expect("restore response");

            assert!(result
                .message
                .contains(&fresh_manual_backup.display().to_string()));
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "fresh"
            );
            assert_eq!(
                fs::read_to_string(root.join("config").join("city.json")).expect("restored config"),
                "fresh"
            );
        });
    }

    #[test]
    fn restore_defers_service_restart_after_profile_swap() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "before")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "before").expect("config file");
            supervisor_action("backup", None).expect("backup response");

            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");
            fs::write(root.join("config").join("city.json"), "after").expect("mutate config");

            for binary in [
                root.join("Runtime")
                    .join("runtime")
                    .join("postgres")
                    .join("bin")
                    .join("pg_ctl.exe"),
                root.join("Runtime")
                    .join("runtime")
                    .join("python")
                    .join("python.exe"),
                root.join("Runtime")
                    .join("runtime")
                    .join("ollama")
                    .join("ollama.exe"),
            ] {
                fs::create_dir_all(binary.parent().expect("binary parent")).expect("binary dir");
                fs::write(binary, "fake runtime binary").expect("fake binary");
            }

            let result = supervisor_action("restore", None).expect("restore response");

            assert!(!result.accepted);
            assert_eq!(result.status, "Restore needs service start");
            assert!(root.join("config").join("website-paused.json").is_file());
            assert!(result.message.contains("Local services were left stopped"));
            assert!(result.message.contains("Start can verify database"));
            assert!(result.message.contains("old folder cleanup is pending"));
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "before"
            );
            assert_eq!(
                fs::read_to_string(root.join("config").join("city.json")).expect("restored config"),
                "before"
            );
            let runtime_state: RuntimeState = serde_json::from_str(
                &fs::read_to_string(root.join("config").join("runtime-state.json"))
                    .expect("runtime state"),
            )
            .expect("runtime state json");
            assert_eq!(runtime_state.last_action.as_deref(), Some("restore"));
            assert!(runtime_state
                .services
                .iter()
                .all(|service| service.pid.is_none()));
        });
    }

    #[test]
    fn restore_refuses_tampered_backup_manifest() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "before")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "before").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");
            fs::write(
                backup.join("Data").join("files").join("record.txt"),
                "tampered",
            )
            .expect("tamper with backup data");
            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "current",
            )
            .expect("current data");

            let result = supervisor_action("restore", None).expect("restore response");

            assert!(!result.accepted);
            assert_eq!(result.status, "Backup verification failed");
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("current data kept"),
                "current"
            );
            assert!(!root
                .join("Backups")
                .read_dir()
                .expect("backups")
                .filter_map(Result::ok)
                .any(|entry| entry.file_name().to_string_lossy().contains("pre-restore")));
        });
    }

    #[test]
    fn restore_refuses_empty_backup() {
        with_temp_state_dir(|root| {
            // The public backup action now stops writers and records their
            // service state, so it no longer produces an empty fixture.
            let empty_backup = create_backup("manual").expect("empty backup fixture");
            let manifest = verified_backup_manifest(&empty_backup).expect("valid empty fixture");
            assert!(!manifest.contains_data && !manifest.contains_config);
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "current",
            )
            .expect("current data");

            let result = supervisor_action("restore", None).expect("restore response");

            assert!(!result.accepted);
            assert_eq!(result.status, "Backup has no data");
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("current data kept"),
                "current"
            );
        });
    }

    #[test]
    fn backup_writes_encrypted_files_and_restores_them() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");

            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let raw = fs::read(backup.join("Data").join("files").join("record.txt"))
                .expect("encrypted data file");
            assert!(raw.starts_with(crate::backup_crypto::FILE_MAGIC));
            assert_ne!(raw, b"agenda");

            let manifest: serde_json::Value = serde_json::from_str(
                &fs::read_to_string(backup.join("backup-manifest.json")).expect("manifest"),
            )
            .expect("manifest json");
            assert_eq!(manifest["version"], 3);
            assert!(manifest["key_id"].as_str().is_some_and(|id| id.len() == 16));
            let expected_hash = sha256_file(&root.join("Data").join("files").join("record.txt"))
                .expect("plaintext hash")
                .1;
            assert!(manifest["files"]
                .as_array()
                .expect("files")
                .iter()
                .any(|file| {
                    file["path"] == "Data/files/record.txt"
                        && file["sha256"] == expected_hash
                        && file["size_bytes"].as_u64() == Some("agenda".len() as u64)
                }));

            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");
            let result = supervisor_action("restore", None).expect("restore response");
            assert!(result.accepted);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "agenda"
            );
        });
    }

    #[test]
    fn backup_file_moved_to_another_path_fails_to_decrypt() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("a.txt"), "alpha").expect("a");
            fs::write(root.join("Data").join("files").join("b.txt"), "bravo").expect("b");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            // Move a's ciphertext onto b's path without touching the manifest.
            let moved =
                fs::read(backup.join("Data").join("files").join("a.txt")).expect("ciphertext a");
            fs::write(backup.join("Data").join("files").join("b.txt"), moved)
                .expect("move ciphertext");

            let error = verified_backup_manifest(&backup)
                .err()
                .expect("a file moved to another path must not decrypt");
            assert!(
                error.contains("changed or the key is wrong"),
                "unexpected error: {error}"
            );
        });
    }

    #[test]
    fn backup_changed_manifest_fails_authentication() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let manifest_path = backup.join("backup-manifest.json");
            let mut manifest: serde_json::Value =
                serde_json::from_str(&fs::read_to_string(&manifest_path).expect("manifest"))
                    .expect("manifest json");
            manifest["created_unix_seconds"] =
                serde_json::json!(manifest["created_unix_seconds"].as_u64().expect("created") + 1);
            fs::write(
                &manifest_path,
                serde_json::to_string_pretty(&manifest).expect("manifest json"),
            )
            .expect("rewrite manifest");

            let error = verified_backup_manifest(&backup)
                .err()
                .expect("a changed manifest must not verify");
            assert!(
                error.contains("manifest authentication failed"),
                "unexpected error: {error}"
            );

            let result = restore_source_with_key(&backup, None, &[]).expect("restore response");
            assert!(!result.accepted);
            assert_eq!(result.status, "Backup verification failed");
        });
    }

    #[test]
    fn restore_refuses_version_two_backup() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let manifest_path = backup.join("backup-manifest.json");
            let mut manifest: serde_json::Value =
                serde_json::from_str(&fs::read_to_string(&manifest_path).expect("manifest"))
                    .expect("manifest json");
            manifest["version"] = serde_json::json!(2);
            fs::write(
                &manifest_path,
                serde_json::to_string_pretty(&manifest).expect("manifest json"),
            )
            .expect("rewrite manifest");

            let error = verified_backup_manifest(&backup)
                .err()
                .expect("a version 2 backup must be refused");
            assert!(error.contains("version 2"), "unexpected error: {error}");
        });
    }

    #[test]
    fn recovery_key_restore_renews_protected_key_and_next_backup_works() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let protected =
                fs::read(root.join("config").join("backup-key.dpapi")).expect("protected key");
            let key = crate::backup_crypto::unprotect_key(&protected).expect("unprotect key");
            let original_id = crate::backup_crypto::key_id(&key);
            let recovery_path = root.join("recovery.key");
            crate::backup_crypto::export_recovery_key(&key, &recovery_path)
                .expect("export recovery key");

            // Clean PC: no usable DPAPI blob for this key.
            fs::remove_file(root.join("config").join("backup-key.dpapi"))
                .expect("remove protected key for clean profile");
            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");

            let runtime_manifest = parse_manifest().expect("runtime manifest");
            let services = target_services(&runtime_manifest, None).expect("services");
            let result = restore_source_with_key(&backup, Some(&recovery_path), &services)
                .expect("restore response");
            assert!(result.accepted, "{}: {}", result.status, result.message);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "agenda"
            );

            // The restored profile now carries a fresh DPAPI blob for the same key.
            let renewed = fs::read(root.join("config").join("backup-key.dpapi"))
                .expect("renewed protected key");
            let renewed_key =
                crate::backup_crypto::unprotect_key(&renewed).expect("unprotect renewed key");
            assert_eq!(
                crate::backup_crypto::key_id(&renewed_key),
                original_id,
                "the renewed key must keep the backup's key id"
            );

            // The next backup now succeeds and restores without a recovery key.
            let second = create_backup("after-recovery").expect("second backup");
            verified_backup_manifest(&second).expect("second backup verifies with the local key");
            let second_manifest: serde_json::Value = serde_json::from_str(
                &fs::read_to_string(second.join("backup-manifest.json")).expect("manifest"),
            )
            .expect("manifest json");
            assert_eq!(second_manifest["version"], 3);
            assert_eq!(second_manifest["key_id"], original_id);

            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "drifted",
            )
            .expect("mutate again");
            let restored =
                restore_source_with_key(&second, None, &services).expect("second restore response");
            assert!(
                restored.accepted,
                "{}: {}",
                restored.status, restored.message
            );
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "agenda"
            );
        });
    }

    #[test]
    fn restore_refuses_wrong_recovery_key_on_clean_profile() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let wrong_key = crate::backup_crypto::generate_key().expect("wrong key");
            let wrong_path = root.join("wrong-recovery.key");
            crate::backup_crypto::export_recovery_key(&wrong_key, &wrong_path)
                .expect("export wrong key");
            fs::remove_file(root.join("config").join("backup-key.dpapi"))
                .expect("remove protected key for clean profile");
            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "current",
            )
            .expect("current data");

            let no_key = restore_source_with_key(&backup, None, &[]).expect("restore response");
            assert!(!no_key.accepted);
            assert_eq!(no_key.status, "Backup verification failed");
            assert!(no_key.message.contains("recovery key"));

            let wrong =
                restore_source_with_key(&backup, Some(&wrong_path), &[]).expect("restore response");
            assert!(!wrong.accepted);
            assert_eq!(wrong.status, "Backup verification failed");
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("current data kept"),
                "current"
            );
        });
    }

    #[test]
    fn backup_recovery_key_restores_on_clean_profile() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");

            let protected =
                fs::read(root.join("config").join("backup-key.dpapi")).expect("protected key");
            let key = crate::backup_crypto::unprotect_key(&protected).expect("unprotect key");
            let recovery_path = root.join("recovery.key");
            crate::backup_crypto::export_recovery_key(&key, &recovery_path)
                .expect("export recovery key");
            fs::remove_file(root.join("config").join("backup-key.dpapi"))
                .expect("remove protected key for clean profile");
            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");

            let runtime_manifest = parse_manifest().expect("runtime manifest");
            let services = target_services(&runtime_manifest, None).expect("services");
            let result = restore_source_with_key(&backup, Some(&recovery_path), &services)
                .expect("restore response");
            assert!(result.accepted, "{}: {}", result.status, result.message);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "agenda"
            );
        });
    }

    #[test]
    fn restore_with_recovery_key_file_uses_backup_id() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(root.join("Data").join("files").join("record.txt"), "agenda")
                .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");
            supervisor_action("backup", None).expect("backup response");
            let backup = latest_backup_dir()
                .expect("latest backup lookup")
                .expect("backup exists");
            let backup_id = backup
                .file_name()
                .expect("backup folder name")
                .to_string_lossy()
                .to_string();

            let protected =
                fs::read(root.join("config").join("backup-key.dpapi")).expect("protected key");
            let key = crate::backup_crypto::unprotect_key(&protected).expect("unprotect key");
            let recovery_path = root.join("recovery.key");
            crate::backup_crypto::export_recovery_key(&key, &recovery_path)
                .expect("export recovery key");
            fs::remove_file(root.join("config").join("backup-key.dpapi"))
                .expect("remove protected key for clean profile");
            fs::write(root.join("Data").join("files").join("record.txt"), "after")
                .expect("mutate data");

            let result = restore_backup_with_recovery_key_file(&backup_id, &recovery_path)
                .expect("restore response");
            assert!(result.accepted, "{}: {}", result.status, result.message);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "agenda"
            );

            let escaped = restore_backup_with_recovery_key_file("..\\outside", &recovery_path)
                .err()
                .expect("backup id cannot escape the backup folder");
            assert!(
                escaped.contains("not an arbitrary path")
                    || escaped.contains("No Townlight backup")
            );
        });
    }

    #[test]
    fn recovery_key_export_refuses_paths_inside_the_profile() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data")).expect("data folder");
            fs::create_dir_all(root.join("config")).expect("config folder");
            let inside_data = root.join("Data").join("recovery.key");
            let inside_backup = root.join("Backups").join("recovery.key");
            assert!(export_recovery_key_file(&inside_data).is_err());
            assert!(export_recovery_key_file(&inside_backup).is_err());

            let outside = root.join("recovery.key");
            export_recovery_key_file(&outside).expect("export outside the profile");
            let contents = fs::read_to_string(&outside).expect("recovery key contents");
            assert!(contents.starts_with(crate::backup_crypto::RECOVERY_HEADER));
        });
    }

    #[test]
    fn recovery_key_file_export_refuses_the_config_folder() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("config")).expect("config folder");
            let inside_config = root.join("config").join("recovery.key");
            let error = export_recovery_key_file(&inside_config)
                .expect_err("config folder must be refused");
            assert!(error.contains("config folder"), "unexpected error: {error}");
            assert!(!inside_config.exists(), "refused export must write nothing");
        });
    }

    #[test]
    fn restore_accepts_old_unencrypted_backup() {
        with_temp_state_dir(|root| {
            let backup = root.join("Backups").join("townlight-manual-backup-1-1");
            fs::create_dir_all(backup.join("Data").join("files")).expect("data folder");
            fs::write(
                backup.join("Data").join("files").join("record.txt"),
                "legacy",
            )
            .expect("legacy data");
            fs::create_dir_all(backup.join("config")).expect("config folder");
            fs::write(backup.join("config").join("city.json"), "{\"legacy\":true}")
                .expect("legacy config");
            fs::write(backup.join("README.txt"), "legacy backup").expect("readme");
            let (files, skipped_files) =
                collect_backup_files_with_skips(&backup).expect("legacy file list");
            let manifest = BackupManifest {
                schema_version: 1,
                version: 1,
                key_id: None,
                manifest_mac: None,
                kind: "manual".to_string(),
                created_unix_seconds: 1,
                source_root: root.display().to_string(),
                data_source: root.join("Data").display().to_string(),
                config_source: root.join("config").display().to_string(),
                backup_root: root.join("Backups").display().to_string(),
                contains_data: true,
                contains_config: true,
                file_count: files.len(),
                files,
                skipped_files,
                database_consistency: None,
            };
            fs::write(
                backup.join("backup-manifest.json"),
                serde_json::to_string_pretty(&manifest).expect("manifest json"),
            )
            .expect("write manifest");

            // The legacy backup carries no version field; parsing defaults to 1.
            let raw: serde_json::Value = serde_json::from_str(
                &fs::read_to_string(backup.join("backup-manifest.json")).expect("manifest"),
            )
            .expect("manifest json");
            assert!(raw
                .get("version")
                .is_some_and(|value| value.as_u64() == Some(1)));

            fs::create_dir_all(root.join("Data").join("files")).expect("live data folder");
            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "current",
            )
            .expect("live data");
            let runtime_manifest = parse_manifest().expect("runtime manifest");
            let services = target_services(&runtime_manifest, None).expect("services");
            let result =
                restore_source_with_key(&backup, None, &services).expect("restore response");
            assert!(result.accepted, "{}: {}", result.status, result.message);
            assert_eq!(
                fs::read_to_string(root.join("Data").join("files").join("record.txt"))
                    .expect("restored data"),
                "legacy"
            );
        });
    }

    #[test]
    fn uninstall_removes_profile_after_final_backup() {
        with_temp_state_dir(|root| {
            fs::create_dir_all(root.join("Data").join("files")).expect("data folder");
            fs::write(
                root.join("Data").join("files").join("record.txt"),
                "official",
            )
            .expect("data file");
            fs::create_dir_all(root.join("config")).expect("config folder");
            fs::write(root.join("config").join("city.json"), "{}").expect("config file");

            let result = supervisor_action("uninstall", None).expect("uninstall response");

            assert!(result.accepted);
            assert!(!root.join("Data").exists());
            assert!(!root.join("config").exists());
            assert!(root
                .join("Backups")
                .read_dir()
                .expect("backups")
                .filter_map(Result::ok)
                .any(|entry| entry
                    .file_name()
                    .to_string_lossy()
                    .contains("final-uninstall")));
        });
    }

    #[test]
    fn open_windows_uninstall_settings_returns_user_handoff() {
        with_temp_state_dir(|_root| {
            let result = supervisor_action("open-windows-uninstall", None)
                .expect("open Windows uninstall response");

            assert!(result.accepted);
            assert_eq!(result.action, "open-windows-uninstall");
            assert_eq!(result.status, "Windows uninstall opened");
            assert!(result.message.contains("Installed apps"));
            assert!(result.next_action.contains("Find Townlight"));
        });
    }
}
