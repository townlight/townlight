//! Native byte handling only. Python owns attachment/release eligibility.
use crate::local_paths;
use serde::{Deserialize, Serialize};
use sha2::{Digest, Sha256};
use std::fs::{self, File, OpenOptions};
use std::io::{Read, Write};
use std::path::Path;
use uuid::Uuid;

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "kebab-case")]
pub enum ExportFolder {
    All,
    Records,
    Access,
    Meetings,
    Planning,
    Permitting,
    Inspections,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct OpenExports {
    pub folder: ExportFolder,
}

impl ExportFolder {
    pub fn name(&self) -> &'static str {
        match self {
            Self::All => "all",
            Self::Records => "records",
            Self::Access => "access",
            Self::Meetings => "meetings",
            Self::Planning => "planning",
            Self::Permitting => "permitting",
            Self::Inspections => "inspections",
        }
    }
}

pub fn open_exports(folder: ExportFolder) -> Result<String, String> {
    let mut root =
        std::path::PathBuf::from(local_paths::effective_locations()?.data_root).join("exports");
    if !matches!(folder, ExportFolder::All) {
        root = root.join(folder.name());
    }
    crate::local_shell::open_local_folder(&root)?;
    Ok(format!(
        "Opened local {} exports: {}",
        folder.name(),
        root.display()
    ))
}

#[derive(Serialize)]
pub struct ManagedFileReceipt {
    original_path: String,
    stored_path: String,
    file_name: String,
    sha256: String,
    size_bytes: u64,
}

#[derive(Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ArtifactPlan {
    pub artifact_id: Uuid,
    file_name: String,
    content: String,
    sha256: String,
    created_at_unix_seconds: u64,
}

pub fn write_export(plan: ArtifactPlan) -> Result<String, String> {
    let locations = local_paths::effective_locations()
        .map_err(|_| "Townlight does not know the folder for exports.")?;
    let root = std::path::PathBuf::from(locations.data_root)
        .join("exports")
        .join("records");
    write_export_at(plan, &root)
}

/// A name from the service is not trusted. This gives a plain file name for Windows: no folder, no
/// drive, no hidden direction marks, and no name that Windows keeps for a device.
fn plain_file_name(name: &str) -> String {
    const LONGEST: usize = 100;
    let last = name.rsplit(['/', '\\']).next().unwrap_or_default();
    let clean: String = last
        .chars()
        .filter(|c| {
            !c.is_control()
                && !matches!(c, '\u{200b}'..='\u{200f}' | '\u{202a}'..='\u{202e}' | '\u{2060}'..='\u{2069}' | '\u{feff}')
        })
        .map(|c| if matches!(c, '<' | '>' | ':' | '"' | '|' | '?' | '*') { '_' } else { c })
        .collect();
    let clean = clean.trim_matches(|c: char| c == '.' || c.is_whitespace());
    let (stem, ending) = split_ending(clean);
    let mut stem: String = stem.chars().take(LONGEST).collect();
    stem.truncate(stem.trim_end().len());
    let device = stem
        .split('.')
        .next()
        .unwrap_or_default()
        .trim_end()
        .to_ascii_uppercase();
    let numbered = |kind: &str| {
        device
            .strip_prefix(kind)
            .is_some_and(|rest| rest.chars().count() == 1 && !rest.starts_with('0'))
    };
    if stem.is_empty()
        || matches!(
            device.as_str(),
            "CON" | "PRN" | "AUX" | "NUL" | "CONIN$" | "CONOUT$"
        )
        || numbered("COM")
        || numbered("LPT")
    {
        stem = format!("released copy {stem}").trim_end().to_string();
    }
    format!("{stem}{ending}")
}

/// "plan.txt" is "plan" and ".txt". A very long ending is a part of the name.
fn split_ending(name: &str) -> (&str, &str) {
    match name.rfind('.') {
        Some(at) if at > 0 && name.len() - at <= 17 => name.split_at(at),
        _ => (name, ""),
    }
}

/// A file that comes in parts. Nobody sees it before it is whole, and it replaces no other file.
/// Without `finish` nothing stays.
pub struct NewExport {
    root: std::path::PathBuf,
    part: std::path::PathBuf,
    /// Open until the last byte is written.
    file: Option<File>,
    hash: Sha256,
    size: u64,
}

impl NewExport {
    /// Starts a file in the exports folder of Records.
    pub fn start() -> Result<Self, String> {
        let root = local_paths::effective_locations()
            .map(|locations| std::path::PathBuf::from(locations.data_root))
            .map_err(|_| "Townlight does not know the folder for exports.")?
            .join("exports")
            .join("records");
        fs::create_dir_all(&root)
            .map_err(|e| write_failure("Could not create the Records export folder.", &e))?;
        let part = root.join(format!(".{}.part", Uuid::new_v4()));
        let file = OpenOptions::new()
            .write(true)
            .create_new(true)
            .open(&part)
            .map_err(|e| write_failure("Could not create a new file.", &e))?;
        Ok(Self {
            root,
            part,
            file: Some(file),
            hash: Sha256::new(),
            size: 0,
        })
    }

    pub fn write(&mut self, bytes: &[u8]) -> Result<(), String> {
        self.file
            .as_mut()
            .ok_or("The file is closed.")?
            .write_all(bytes)
            .map_err(|e| write_failure("Could not write the file.", &e))?;
        self.hash.update(bytes);
        self.size += bytes.len() as u64;
        Ok(())
    }

    pub fn size(&self) -> u64 {
        self.size
    }

    pub fn sha256(&self) -> String {
        format!("{:x}", self.hash.clone().finalize())
    }

    /// Gives the whole file its name. If the name is taken, the new file gets a number.
    pub fn finish(self, name: &str) -> Result<std::path::PathBuf, String> {
        self.finish_with(name, |part, target| fs::hard_link(part, target))
    }

    fn finish_with(
        mut self,
        name: &str,
        link: impl Fn(&Path, &Path) -> std::io::Result<()>,
    ) -> Result<std::path::PathBuf, String> {
        if let Some(file) = self.file.take() {
            file.sync_all()
                .map_err(|e| write_failure("Could not finish writing the file.", &e))?;
        }
        let name = plain_file_name(name);
        let (stem, ending) = split_ending(&name);
        for number in 1..1000 {
            let target = self.root.join(if number == 1 {
                name.clone()
            } else {
                format!("{stem} ({number}){ending}")
            });
            // A hard link fails when the name is taken, also when it was taken a moment ago.
            // Some disks know no hard links, for example exFAT. There the file is written under
            // its name, as the other exports are. That also never replaces a file.
            let placed = link(&self.part, &target).or_else(|e| match e.kind() {
                std::io::ErrorKind::AlreadyExists => Err(e),
                _ => copy_to_new(&self.part, &target),
            });
            match placed {
                Ok(()) => return Ok(target),
                Err(e) if e.kind() == std::io::ErrorKind::AlreadyExists => {}
                Err(e) => return Err(write_failure("Could not create a new file.", &e)),
            }
        }
        Err("The folder has too many files with this name.".into())
    }
}

/// Copies a file to a name that is free. Of a copy that is not whole, nothing stays.
fn copy_to_new(source: &Path, target: &Path) -> std::io::Result<()> {
    let mut from = File::open(source)?;
    let mut to = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(target)?;
    let copied = std::io::copy(&mut from, &mut to).and_then(|_| to.sync_all());
    drop(to);
    if copied.is_err() {
        let _ = fs::remove_file(target);
    }
    copied
}

impl Drop for NewExport {
    fn drop(&mut self) {
        self.file = None;
        let _ = fs::remove_file(&self.part);
    }
}

pub fn write_access_export(plan: ArtifactPlan) -> Result<String, String> {
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("access");
    write_export_at(plan, &root)
}

pub fn write_notice_file(name: &str, bytes: &[u8], digest: &str) -> Result<String, String> {
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("notice");
    write_planning_file_at(&root, name, bytes, digest)
}

pub fn write_permitting_file(name: &str, bytes: &[u8], digest: &str) -> Result<String, String> {
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("permitting");
    write_planning_file_at(&root, name, bytes, digest)
}

pub fn write_inspections_file(name: &str, bytes: &[u8], digest: &str) -> Result<String, String> {
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("inspections");
    write_planning_file_at(&root, name, bytes, digest)
}

pub fn write_planning_file(name: &str, bytes: &[u8], digest: &str) -> Result<String, String> {
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("planning");
    write_planning_file_at(&root, name, bytes, digest)
}

fn write_planning_file_at(
    root: &Path,
    name: &str,
    bytes: &[u8],
    digest: &str,
) -> Result<String, String> {
    if name.is_empty()
        || name.len() > 300
        || name.contains(['/', '\\', ':'])
        || ![".json", ".txt", ".md", ".pdf", ".docx", ".zip"]
            .iter()
            .any(|suffix| name.to_lowercase().ends_with(suffix))
        || Path::new(name).file_name().and_then(|p| p.to_str()) != Some(name)
        || bytes.len() > 16 * 1024 * 1024
        || format!("{:x}", Sha256::digest(bytes)) != digest
    {
        return Err("Invalid Planning file or source digest.".into());
    }
    fs::create_dir_all(root).map_err(|_| "Could not create Planning export folder.")?;
    let path = root.join(name);
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|_| "Could not create a new Planning export.")?;
    file.write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(|_| "Could not finish Planning export.")?;
    let stored = fs::read(&path).map_err(|_| "Could not verify Planning export.")?;
    if format!("{:x}", Sha256::digest(&stored)) != digest {
        return Err("Planning export verification failed.".into());
    }
    Ok(path.to_string_lossy().into_owned())
}

#[derive(Serialize)]
pub struct ServiceRequestFileReceipt {
    pub path: String,
    pub sha256: String,
    pub size_bytes: u64,
}

const MAX_SERVICE_REQUEST_BYTES: usize = 64 * 1024 * 1024;

fn is_lower_sha256_hex(value: &str) -> bool {
    value.len() == 64
        && value
            .bytes()
            .all(|byte| byte.is_ascii_digit() || (b'a'..=b'f').contains(&byte))
}

fn is_service_request_export_name(name: &str) -> bool {
    if name.is_empty()
        || name.len() > 255
        || name.contains(['/', '\\', ':'])
        || name.chars().any(char::is_control)
        || Path::new(name).file_name().and_then(|part| part.to_str()) != Some(name)
    {
        return false;
    }
    let Some((stem, extension)) = name.rsplit_once('.') else {
        return false;
    };
    match extension.to_ascii_lowercase().as_str() {
        "zip" => stem
            .strip_prefix("service-request-")
            .and_then(|id| Uuid::parse_str(id).ok())
            .is_some(),
        "png" | "jpg" | "jpeg" | "pdf" | "txt" => stem
            .strip_prefix("attachment-")
            .and_then(|id| Uuid::parse_str(id).ok())
            .is_some(),
        _ => false,
    }
}

pub fn write_service_request_file(
    name: &str,
    bytes: &[u8],
    digest: &str,
) -> Result<ServiceRequestFileReceipt, String> {
    if !is_service_request_export_name(name)
        || bytes.is_empty()
        || bytes.len() > MAX_SERVICE_REQUEST_BYTES
        || !is_lower_sha256_hex(digest)
        || format!("{:x}", Sha256::digest(bytes)) != digest
    {
        return Err("Invalid service request export bytes or file name.".into());
    }
    let root = std::path::PathBuf::from(local_paths::effective_locations()?.data_root)
        .join("exports")
        .join("311")
        .join(uuid::Uuid::new_v4().to_string());
    fs::create_dir_all(&root).map_err(|_| "Could not create the service request export folder.")?;
    let path = root.join(name);
    let mut file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|_| "Could not create a new service request export.")?;
    file.write_all(bytes)
        .and_then(|_| file.sync_all())
        .map_err(|_| "Could not finish the service request export.")?;
    let stored = fs::read(&path).map_err(|_| "Could not verify the service request export.")?;
    let stored_digest = if stored.len() == bytes.len() {
        format!("{:x}", Sha256::digest(&stored))
    } else {
        String::new()
    };
    if stored_digest != digest {
        return Err("Service request export verification failed.".into());
    }
    Ok(ServiceRequestFileReceipt {
        path: path.to_string_lossy().into_owned(),
        sha256: stored_digest,
        size_bytes: stored.len() as u64,
    })
}

/// The step that failed and why, in words that a clerk can act on. Never a path.
fn write_failure(step: &str, error: &std::io::Error) -> String {
    use std::io::ErrorKind;
    let why = match error.kind() {
        ErrorKind::PermissionDenied => "The computer does not allow it.",
        ErrorKind::StorageFull | ErrorKind::QuotaExceeded => "The disk is full.",
        ErrorKind::AlreadyExists => "A file with this name is already there.",
        ErrorKind::ReadOnlyFilesystem => "The disk can only be read.",
        _ => "The folder or the disk cannot be used.",
    };
    format!("{step} {why}")
}

fn write_export_at(plan: ArtifactPlan, root: &Path) -> Result<String, String> {
    if Path::new(&plan.file_name)
        .file_name()
        .and_then(|part| part.to_str())
        != Some(plan.file_name.as_str())
        || plan.file_name.contains(['/', '\\', ':'])
        || !plan.file_name.ends_with(".md")
        || format!("{:x}", Sha256::digest(plan.content.as_bytes())) != plan.sha256
    {
        return Err("Invalid Records export plan.".into());
    }
    fs::create_dir_all(root)
        .map_err(|e| write_failure("Could not create the Records export folder.", &e))?;
    let path = root.join(&plan.file_name);
    // Exclusive creation protects existing artifacts; no overwrite or cleanup
    // of historical output on any failure, including unknown finalization.
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&path)
        .map_err(|e| write_failure("Could not create a new Records export.", &e))?;
    output
        .write_all(plan.content.as_bytes())
        .and_then(|_| output.sync_all())
        .map_err(|e| write_failure("Could not finish writing the Records export.", &e))?;
    let manifest_path = path.with_file_name(format!("{}.manifest.json", plan.file_name));
    let manifest = serde_json::json!({"schema_version":1, "export_file":plan.file_name,
        "export_path":path.to_string_lossy(), "format":"markdown", "size_bytes":plan.content.len(),
        "sha256":plan.sha256, "created_at_unix_seconds":plan.created_at_unix_seconds,
        "generated_by":"Townlight Windows Local"});
    let mut manifest_file = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(manifest_path)
        .map_err(|e| write_failure("Could not create the Records integrity manifest.", &e))?;
    manifest_file
        .write_all(
            serde_json::to_string_pretty(&manifest)
                .map_err(|_| "Invalid manifest.")?
                .as_bytes(),
        )
        .and_then(|_| manifest_file.sync_all())
        .map_err(|e| write_failure("Could not finish the Records integrity manifest.", &e))?;
    Ok(path.to_string_lossy().into())
}

pub fn stage(source: &str, title: &str, note: &str) -> Result<ManagedFileReceipt, String> {
    stage_module(source, title, note, "records")
}

pub fn stage_meetings(source: &str) -> Result<ManagedFileReceipt, String> {
    if !Path::new(source.trim()).is_file() {
        return Err("Select an existing Meetings source file; no placeholder was created.".into());
    }
    stage_module(source, "Meetings packet source", "", "meetings")
}

fn stage_module(
    source: &str,
    title: &str,
    note: &str,
    module: &str,
) -> Result<ManagedFileReceipt, String> {
    let source = source.trim();
    if source.is_empty() {
        return Err("Enter a local file path or reference before saving.".into());
    }
    let root = local_paths::effective_locations()
        .map(|locations| std::path::PathBuf::from(locations.data_root))?
        .join("files")
        .join(module)
        .join("staged");
    fs::create_dir_all(&root).map_err(|_| "Could not create the Records evidence folder.")?;
    let original = Path::new(source);
    let file_name = original
        .file_name()
        .map(|name| name.to_string_lossy().to_string())
        .unwrap_or_else(|| "records-reference".into());
    let extension = original
        .extension()
        .and_then(|value| value.to_str())
        .filter(|value| value.len() <= 16 && value.chars().all(|c| c.is_ascii_alphanumeric()))
        .unwrap_or("bin");
    let exists = original.is_file();
    let destination = root.join(format!(
        "{}.{}",
        Uuid::new_v4(),
        if exists { extension } else { "txt" }
    ));
    let mut output = OpenOptions::new()
        .write(true)
        .create_new(true)
        .open(&destination)
        .map_err(|_| "Could not create the staged Records file.")?;
    let mut hash = Sha256::new();
    let mut size = 0u64;
    if exists {
        let mut input =
            File::open(original).map_err(|_| "Could not open the selected Records file.")?;
        let mut buffer = [0u8; 64 * 1024];
        loop {
            let count = input
                .read(&mut buffer)
                .map_err(|_| "Could not read the selected Records file.")?;
            if count == 0 {
                break;
            }
            size += count as u64;
            if size > i32::MAX as u64 {
                return Err("The selected file exceeds supported document storage size.".into());
            }
            output
                .write_all(&buffer[..count])
                .map_err(|_| "Could not preserve the selected Records file.")?;
            hash.update(&buffer[..count]);
        }
    } else {
        // Preserve the accepted typed-reference behavior; do not pretend the
        // marker is the contents of the unreadable original file.
        let marker = format!("Townlight local file reference\n\nTitle: {title}\nTyped path or reference: {source}\nCitation or note: {note}\n\nThe typed path was not readable when this workflow was saved, so Townlight preserved this local reference marker instead of discarding the workflow evidence.\n");
        output
            .write_all(marker.as_bytes())
            .map_err(|_| "Could not preserve the Records reference.")?;
        hash.update(marker.as_bytes());
        size = marker.len() as u64;
    }
    output
        .sync_all()
        .map_err(|_| "Could not finish preserving the Records file.")?;
    // On a subsequent API failure retain the staged file for reconciliation;
    // never delete prior evidence or silently claim that metadata was accepted.
    Ok(ManagedFileReceipt {
        original_path: source.into(),
        stored_path: destination.to_string_lossy().into(),
        file_name: if exists {
            file_name
        } else {
            format!("{file_name} (typed reference marker)")
        },
        sha256: format!("{:x}", hash.finalize()),
        size_bytes: size,
    })
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn planning_export_checks_exact_bytes_paths_and_exclusive_creation() {
        let root = std::env::temp_dir().join(format!("planning-export-{}", Uuid::new_v4()));
        let content = b"{\"reviewed\":true}";
        let digest = format!("{:x}", Sha256::digest(content));
        assert!(write_planning_file_at(&root, "../outside.json", content, &digest).is_err());
        assert!(write_planning_file_at(&root, "source.exe", content, &digest).is_err());
        assert!(write_planning_file_at(&root, "source.json", b"changed", &digest).is_err());
        let path = write_planning_file_at(&root, "source.json", content, &digest).unwrap();
        assert_eq!(fs::read(path).unwrap(), content);
        assert!(write_planning_file_at(&root, "source.json", content, &digest).is_err());
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn export_verifies_hash_confines_path_and_never_overwrites() {
        let root = std::env::temp_dir().join(format!("townlight-export-test-{}", Uuid::new_v4()));
        let make_plan = |name: &str| ArtifactPlan {
            artifact_id: Uuid::new_v4(),
            file_name: name.into(),
            content: "Synthetic approved response".into(),
            sha256: format!("{:x}", Sha256::digest(b"Synthetic approved response")),
            created_at_unix_seconds: 1000,
        };
        assert!(write_export_at(make_plan("../outside.md"), &root).is_err());
        let mut bad = make_plan("bad.md");
        bad.sha256 = "0".repeat(64);
        assert!(write_export_at(bad, &root).is_err());
        let path = write_export_at(make_plan("response.md"), &root).unwrap();
        assert_eq!(
            fs::read_to_string(&path).unwrap(),
            "Synthetic approved response"
        );
        assert!(write_export_at(make_plan("response.md"), &root).is_err());
        let manifest: serde_json::Value = serde_json::from_str(
            &fs::read_to_string(root.join("response.md.manifest.json")).unwrap(),
        )
        .unwrap();
        assert_eq!(manifest["size_bytes"], 27);
        assert_eq!(manifest["sha256"], make_plan("response.md").sha256);
        fs::remove_file(root.join("response.md.manifest.json")).unwrap();
        fs::remove_file(path).unwrap();
        fs::remove_dir(root).unwrap();
    }

    #[test]
    fn export_says_why_the_file_cannot_be_written() {
        let plan = || ArtifactPlan {
            artifact_id: Uuid::new_v4(),
            file_name: "response.md".into(),
            content: "Made up".into(),
            sha256: format!("{:x}", Sha256::digest(b"Made up")),
            created_at_unix_seconds: 1000,
        };
        let root = std::env::temp_dir().join(format!("townlight-export-why-{}", Uuid::new_v4()));
        write_export_at(plan(), &root).unwrap();
        assert_eq!(
            write_export_at(plan(), &root).unwrap_err(),
            "Could not create a new Records export. A file with this name is already there."
        );
        // A file stands where the folder must be.
        let blocked = root.join("response.md").join("records");
        assert!(write_export_at(plan(), &blocked)
            .unwrap_err()
            .starts_with("Could not create the Records export folder. "));
        for (kind, words) in [
            (
                std::io::ErrorKind::PermissionDenied,
                "The computer does not allow it.",
            ),
            (std::io::ErrorKind::StorageFull, "The disk is full."),
        ] {
            assert!(write_failure("Made up.", &kind.into()).ends_with(words));
        }
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn a_disk_without_hard_links_gets_the_whole_file_and_replaces_nothing() {
        let root = std::env::temp_dir().join(format!("townlight-no-links-{}", Uuid::new_v4()));
        fs::create_dir_all(&root).unwrap();
        fs::write(root.join("plan.txt"), b"older file").unwrap();
        let part = root.join(".made-up.part");
        let mut file = NewExport {
            root: root.clone(),
            part: part.clone(),
            file: Some(File::create(&part).unwrap()),
            hash: Sha256::new(),
            size: 0,
        };
        file.write(b"made-up words").unwrap();
        let saved = file
            .finish_with("plan.txt", |_, _| {
                Err(std::io::ErrorKind::Unsupported.into())
            })
            .unwrap();
        assert_eq!(saved, root.join("plan (2).txt"));
        assert_eq!(fs::read(&saved).unwrap(), b"made-up words");
        assert_eq!(fs::read(root.join("plan.txt")).unwrap(), b"older file");
        assert_eq!(fs::read_dir(&root).unwrap().count(), 2);
        fs::remove_dir_all(root).unwrap();
    }

    #[test]
    fn a_name_from_the_service_becomes_a_plain_file_name() {
        for (name, plain) in [
            ("road plan 2020.pdf", "road plan 2020.pdf"),
            ("../../etc/passwd", "passwd"),
            ("..\\..\\Startup\\run.bat", "run.bat"),
            ("C:plan.txt", "C_plan.txt"),
            ("plan.txt:hidden", "plan.txt_hidden"),
            ("plan\u{202e}fdp.exe", "planfdp.exe"),
            ("plan.txt. . ", "plan.txt"),
            ("..", "released copy"),
            ("", "released copy"),
            ("NUL.txt", "released copy NUL.txt"),
            ("com1", "released copy com1"),
            ("community.txt", "community.txt"),
            ("Übersicht.txt", "Übersicht.txt"),
        ] {
            assert_eq!(plain_file_name(name), plain, "{name:?}");
        }
        let long = plain_file_name(&format!("{}.pdf", "ü".repeat(400)));
        assert_eq!(long.chars().count(), 104);
        assert!(long.ends_with("ü.pdf"));
    }

    #[test]
    fn service_request_export_names_are_confined_and_exclusive() {
        let request_id = Uuid::new_v4();
        let attachment_id = Uuid::new_v4();
        assert!(is_service_request_export_name(&format!(
            "service-request-{request_id}.zip"
        )));
        assert!(is_service_request_export_name(&format!(
            "attachment-{attachment_id}.pdf"
        )));
        assert!(!is_service_request_export_name("../service-request-x.zip"));
        assert!(!is_service_request_export_name(&format!(
            "service-request-{request_id}.exe"
        )));
        assert!(!is_service_request_export_name(&format!(
            "attachment-not-a-uuid.png"
        )));
        assert!(!is_lower_sha256_hex(&"A".repeat(64)));
    }
}
