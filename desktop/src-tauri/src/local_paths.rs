use serde::{Deserialize, Serialize};
use std::env;
use std::fs;
use std::path::{Component, Path, PathBuf};

#[derive(Deserialize, Serialize, Clone, Debug, Eq, PartialEq)]
pub struct LocalLocations {
    pub install_root: String,
    pub data_root: String,
    pub backup_root: String,
}

fn windows_path_string(path: PathBuf) -> String {
    path.to_string_lossy().replace('/', "\\")
}

/// Name of the environment variable an operator can set to choose the data root.
const DATA_ROOT_ENV: &str = "TOWNLIGHT_DATA_ROOT";

/// The path of the city host settings file an operator can write instead of
/// (or in addition to) the environment variable.
fn host_config_path() -> Option<PathBuf> {
    env::var("ProgramData")
        .ok()
        .filter(|value| !value.trim().is_empty())
        .map(|base| PathBuf::from(base).join("Townlight").join("host.json"))
}

/// Read `%ProgramData%\Townlight\host.json`.
///
/// Returns `None` when the file does not exist, `Some(Err(..))` when the file
/// exists but could not be read, and `Some(Ok(text))` when it was read. The
/// three cases stay distinct so a broken settings file is reported instead of
/// being silently ignored.
fn read_host_config() -> Option<Result<String, String>> {
    let path = host_config_path()?;
    match fs::read_to_string(&path) {
        Ok(text) => Some(Ok(text)),
        Err(error) if error.kind() == std::io::ErrorKind::NotFound => None,
        Err(error) => Some(Err(format!(
            "Could not read the city host settings file {}: {error}",
            path.display()
        ))),
    }
}

#[derive(Deserialize)]
struct HostConfig {
    data_root: String,
}

/// Validate an operator-supplied root and normalize it to a Windows path.
fn validate_operator_root(source: &str, value: &str) -> Result<PathBuf, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(format!(
            "{source} is empty. Set it to an absolute local path, for example C:\\TownlightData."
        ));
    }
    let path = Path::new(trimmed);
    if !path.is_absolute() && !looks_like_absolute_windows_path(trimmed) {
        return Err(format!(
            "{source} must be an absolute local path, but was {trimmed:?}."
        ));
    }
    if path
        .components()
        .any(|component| matches!(component, Component::ParentDir))
    {
        return Err(format!(
            "{source} cannot contain parent-folder traversal (\"..\"), but was {trimmed:?}."
        ));
    }
    Ok(PathBuf::from(trimmed.replace('/', "\\")))
}

/// Choose the Townlight data root. Order of choice:
///
/// 1. The environment variable `TOWNLIGHT_DATA_ROOT`, if it is set and not empty.
/// 2. The file `%ProgramData%\Townlight\host.json` with `{"data_root": "<absolute path>"}`,
///    if it exists.
/// 3. `default` — today's `%LOCALAPPDATA%` location — when nothing is set.
///
/// A relative path, a path containing `..`, an empty value, or an unreadable or
/// malformed `host.json` is an error with a message explaining what is wrong.
/// It is never a silent fallback to the default.
///
/// `host_json` mirrors [`read_host_config`]: `None` means the file is absent,
/// `Some(Err(message))` means it exists but could not be read, and
/// `Some(Ok(text))` carries its contents.
pub fn resolve_data_root(
    env_value: Option<&str>,
    host_json: Option<Result<String, String>>,
    default: &Path,
) -> Result<PathBuf, String> {
    if let Some(value) = env_value {
        if !value.trim().is_empty() {
            return validate_operator_root("The TOWNLIGHT_DATA_ROOT setting", value);
        }
    }

    match host_json {
        None => Ok(default.to_path_buf()),
        Some(Err(message)) => Err(message),
        Some(Ok(text)) => {
            let config: HostConfig = serde_json::from_str(&text).map_err(|error| {
                format!(
                    "Could not parse the city host settings file %ProgramData%\\Townlight\\host.json: {error}"
                )
            })?;
            validate_operator_root(
                "The data_root in the city host settings file",
                &config.data_root,
            )
        }
    }
}

/// Today's default root: `TOWNLIGHT_DESKTOP_STATE_DIR` if set (used by tests and
/// the dev harness), otherwise `%LOCALAPPDATA%\CivicSuite`.
fn default_root() -> PathBuf {
    env::var("TOWNLIGHT_DESKTOP_STATE_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|_| {
            env::var("LOCALAPPDATA")
                .map(PathBuf::from)
                .unwrap_or_else(|_| PathBuf::from("{local_app_data}"))
                .join("CivicSuite")
        })
}

/// The Townlight root directory.
///
/// Resolves in the order documented on [`resolve_data_root`]. A misconfigured
/// `TOWNLIGHT_DATA_ROOT` or `host.json` stops startup with a clear message
/// rather than quietly using the default, so an operator notices the mistake.
pub fn townlight_root() -> PathBuf {
    let env_value = env::var(DATA_ROOT_ENV).ok();
    resolve_data_root(env_value.as_deref(), read_host_config(), &default_root())
        .unwrap_or_else(|message| panic!("Townlight data root is misconfigured: {message}"))
}

pub fn config_dir() -> PathBuf {
    townlight_root().join("config")
}

fn locations_path() -> PathBuf {
    config_dir().join("locations.json")
}

pub fn default_locations() -> LocalLocations {
    let root = townlight_root();
    let backup_root = env::var("TOWNLIGHT_BACKUP_DIR")
        .map(PathBuf::from)
        .unwrap_or_else(|_| {
            if env::var("TOWNLIGHT_DESKTOP_STATE_DIR").is_ok() {
                root.join("Backups")
            } else {
                env::var("USERPROFILE")
                    .map(PathBuf::from)
                    .unwrap_or_else(|_| PathBuf::from("{documents}"))
                    .join("Documents")
                    .join("Townlight Backups")
            }
        });
    LocalLocations {
        install_root: windows_path_string(root.clone()),
        data_root: windows_path_string(root.join("Data")),
        backup_root: windows_path_string(backup_root),
    }
}

fn read_saved_locations() -> Result<Option<LocalLocations>, String> {
    let path = locations_path();
    if !path.is_file() {
        return Ok(None);
    }
    let contents = fs::read_to_string(&path)
        .map_err(|error| format!("Could not read local location settings: {error}"))?;
    serde_json::from_str(&contents)
        .map(Some)
        .map_err(|error| format!("Could not parse local location settings: {error}"))
}

pub fn effective_locations() -> Result<LocalLocations, String> {
    Ok(read_saved_locations()?.unwrap_or_else(default_locations))
}

fn looks_like_absolute_windows_path(value: &str) -> bool {
    let bytes = value.as_bytes();
    bytes.len() >= 3
        && bytes[1] == b':'
        && (bytes[2] == b'\\' || bytes[2] == b'/')
        && bytes[0].is_ascii_alphabetic()
}

fn validate_location_path(label: &str, value: &str) -> Result<String, String> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(format!("{label} is required."));
    }
    let path = Path::new(trimmed);
    if !path.is_absolute() && !looks_like_absolute_windows_path(trimmed) {
        return Err(format!("{label} must be an absolute local path."));
    }
    if path
        .components()
        .any(|component| matches!(component, Component::ParentDir))
    {
        return Err(format!("{label} cannot contain parent-folder traversal."));
    }
    if looks_like_absolute_windows_path(trimmed) {
        Ok(trimmed.replace('/', "\\"))
    } else {
        Ok(trimmed.to_string())
    }
}

pub fn save_locations(locations: &LocalLocations) -> Result<LocalLocations, String> {
    let normalized = LocalLocations {
        install_root: validate_location_path("Install folder", &locations.install_root)?,
        data_root: validate_location_path("City data folder", &locations.data_root)?,
        backup_root: validate_location_path("Backup folder", &locations.backup_root)?,
    };
    fs::create_dir_all(config_dir())
        .map_err(|error| format!("Could not create local config folder: {error}"))?;
    crate::atomic_io::atomic_write_json(&locations_path(), &normalized)?;
    Ok(normalized)
}

pub fn data_root() -> PathBuf {
    effective_locations()
        .map(|locations| PathBuf::from(locations.data_root))
        .unwrap_or_else(|_| townlight_root().join("Data"))
}

pub fn backup_root() -> PathBuf {
    effective_locations()
        .map(|locations| PathBuf::from(locations.backup_root))
        .unwrap_or_else(|_| default_locations().backup_root.into())
}

#[cfg(test)]
mod tests {
    use super::*;

    fn default_path() -> PathBuf {
        PathBuf::from(r"C:\Users\staff\AppData\Local\CivicSuite")
    }

    #[test]
    fn env_var_wins_over_host_file_and_default() {
        let host = Some(Ok(r#"{"data_root":"C:\\HostData"}"#.to_string()));
        let root = resolve_data_root(Some(r"D:\CityData"), host, &default_path()).unwrap();
        assert_eq!(root, PathBuf::from(r"D:\CityData"));
    }

    #[test]
    fn env_var_wins_over_default() {
        let root = resolve_data_root(Some(r"D:\CityData"), None, &default_path()).unwrap();
        assert_eq!(root, PathBuf::from(r"D:\CityData"));
    }

    #[test]
    fn host_file_used_when_env_var_absent() {
        let host = Some(Ok(r#"{"data_root":"E:\\Townlight\\Data"}"#.to_string()));
        let root = resolve_data_root(None, host, &default_path()).unwrap();
        assert_eq!(root, PathBuf::from(r"E:\Townlight\Data"));
    }

    #[test]
    fn host_file_used_when_env_var_empty() {
        let host = Some(Ok(r#"{"data_root":"E:\\Townlight\\Data"}"#.to_string()));
        let root = resolve_data_root(Some("   "), host, &default_path()).unwrap();
        assert_eq!(root, PathBuf::from(r"E:\Townlight\Data"));
    }

    #[test]
    fn nothing_set_gives_the_old_default() {
        let root = resolve_data_root(None, None, &default_path()).unwrap();
        assert_eq!(root, default_path());
    }

    #[test]
    fn empty_env_var_with_no_host_file_gives_the_old_default() {
        let root = resolve_data_root(Some(""), None, &default_path()).unwrap();
        assert_eq!(root, default_path());
    }

    #[test]
    fn relative_env_path_is_an_error() {
        let error = resolve_data_root(Some("TownlightData"), None, &default_path()).unwrap_err();
        assert!(error.contains("absolute"), "{error}");
    }

    #[test]
    fn parent_traversal_in_env_path_is_an_error() {
        let error =
            resolve_data_root(Some(r"C:\Data\..\Other"), None, &default_path()).unwrap_err();
        assert!(error.contains(".."), "{error}");
    }

    #[test]
    fn relative_host_path_is_an_error() {
        let host = Some(Ok(r#"{"data_root":"relative\\data"}"#.to_string()));
        let error = resolve_data_root(None, host, &default_path()).unwrap_err();
        assert!(error.contains("absolute"), "{error}");
    }

    #[test]
    fn parent_traversal_in_host_path_is_an_error() {
        let host = Some(Ok(r#"{"data_root":"C:\\Data\\..\\Other"}"#.to_string()));
        let error = resolve_data_root(None, host, &default_path()).unwrap_err();
        assert!(error.contains(".."), "{error}");
    }

    #[test]
    fn unreadable_host_file_is_an_error_not_a_fallback() {
        let host = Some(Err(
            "Could not read the city host settings file: denied".to_string()
        ));
        let error = resolve_data_root(None, host, &default_path()).unwrap_err();
        assert!(error.contains("Could not read"), "{error}");
    }

    #[test]
    fn malformed_host_file_is_an_error_not_a_fallback() {
        let host = Some(Ok("not json".to_string()));
        let error = resolve_data_root(None, host, &default_path()).unwrap_err();
        assert!(error.contains("Could not parse"), "{error}");
    }

    #[test]
    fn host_file_without_data_root_is_an_error() {
        let host = Some(Ok("{}".to_string()));
        assert!(resolve_data_root(None, host, &default_path()).is_err());
    }

    #[test]
    fn host_file_with_empty_data_root_is_an_error() {
        let host = Some(Ok(r#"{"data_root":"  "}"#.to_string()));
        assert!(resolve_data_root(None, host, &default_path()).is_err());
    }

    #[test]
    fn a_bad_env_var_does_not_fall_back_to_the_host_file() {
        let host = Some(Ok(r#"{"data_root":"E:\\Townlight\\Data"}"#.to_string()));
        assert!(resolve_data_root(Some("relative"), host, &default_path()).is_err());
    }
}
