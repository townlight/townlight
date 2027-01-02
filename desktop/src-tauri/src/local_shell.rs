use std::env;
use std::fs;
use std::path::{Path, PathBuf};
use std::process::Command;

// Resolve explorer.exe to its absolute path under %SystemRoot% instead of relying
// on PATH lookup (defense-in-depth against PATH hijacking). explorer.exe lives
// directly under the Windows root, not under System32.
#[cfg(windows)]
fn explorer_path() -> PathBuf {
    let system_root = env::var("SystemRoot").unwrap_or_else(|_| "C:\\Windows".to_string());
    PathBuf::from(system_root).join("explorer.exe")
}

#[cfg(not(windows))]
fn explorer_path() -> PathBuf {
    PathBuf::from("explorer.exe")
}

pub(crate) fn open_local_folder(path: &Path) -> Result<(), String> {
    fs::create_dir_all(path)
        .map_err(|error| format!("Could not create folder {}: {error}", path.display()))?;
    if cfg!(test) || env::var("TOWNLIGHT_SUPPRESS_OPEN_FOLDER").ok().as_deref() == Some("1") {
        return Ok(());
    }

    let mut command = if cfg!(target_os = "windows") {
        Command::new(explorer_path())
    } else if cfg!(target_os = "macos") {
        Command::new("open")
    } else {
        Command::new("xdg-open")
    };
    command.arg(path).spawn().map_err(|error| {
        format!(
            "Could not open folder {} from the desktop app: {error}",
            path.display()
        )
    })?;
    Ok(())
}

pub(crate) fn open_windows_uninstall_settings() -> Result<(), String> {
    if cfg!(test) || env::var("TOWNLIGHT_SUPPRESS_OPEN_FOLDER").ok().as_deref() == Some("1") {
        return Ok(());
    }

    if !cfg!(target_os = "windows") {
        return Err(
            "Windows uninstall settings can only be opened from the Windows desktop app."
                .to_string(),
        );
    }

    Command::new(explorer_path())
        .arg("ms-settings:appsfeatures")
        .spawn()
        .map_err(|error| {
            format!("Could not open Windows Installed apps settings from the desktop app: {error}")
        })?;
    Ok(())
}

pub(crate) fn allowed_mail_sign_in_url(url: &str) -> bool {
    if url.is_empty() || url.len() > 4096 {
        return false;
    }
    if url.chars().any(|c| c.is_control() || c.is_whitespace()) {
        return false;
    }
    let Ok(parsed) = reqwest::Url::parse(url) else {
        return false;
    };
    if parsed.scheme() != "https"
        || !parsed.username().is_empty()
        || parsed.password().is_some()
        || parsed.port().is_some()
        || parsed.fragment().is_some()
    {
        return false;
    }
    matches!(
        parsed.host_str(),
        Some("login.microsoftonline.com" | "accounts.google.com")
    )
}

/// Opens the sign-in page in the normal browser. Only the two official sign-in hosts are accepted.
/// The caller must never log the address: it carries the sign-in state and nonce.
pub(crate) fn open_mail_sign_in_url(url: &str) -> Result<(), String> {
    if !allowed_mail_sign_in_url(url) {
        return Err("Townlight can only open Microsoft or Google sign-in pages.".to_string());
    }
    if cfg!(test) || env::var("TOWNLIGHT_SUPPRESS_OPEN_FOLDER").ok().as_deref() == Some("1") {
        return Ok(());
    }
    if !cfg!(target_os = "windows") {
        return Err("Mailbox sign-in can only be opened from the Windows desktop app.".to_string());
    }
    Command::new(explorer_path())
        .arg(url)
        .spawn()
        .map_err(|_| "Townlight could not open the web browser. Try again.".to_string())?;
    Ok(())
}

#[cfg(all(test, windows))]
mod tests {
    use super::*;

    #[test]
    fn explorer_path_is_absolute_under_system_root() {
        // Do not change SystemRoot here. Windows networking needs it, and other
        // tests run at the same time in this process.
        let root = env::var("SystemRoot").expect("Windows sets SystemRoot");
        let path = explorer_path();
        assert!(path.is_absolute());
        assert!(path.starts_with(root));
        assert!(path.ends_with("explorer.exe"));
    }

    #[test]
    fn mail_sign_in_browser_accepts_only_the_two_official_hosts() {
        assert!(allowed_mail_sign_in_url(
            "https://login.microsoftonline.com/common/oauth2/v2.0/authorize?client_id=made-up&state=x"
        ));
        assert!(allowed_mail_sign_in_url(
            "https://accounts.google.com/o/oauth2/v2/auth?client_id=made-up&state=x"
        ));
        for bad in [
            "http://login.microsoftonline.com/common/oauth2/v2.0/authorize",
            "https://login.microsoftonline.com.evil.example/authorize",
            "https://evil.example/login.microsoftonline.com/authorize",
            "https://login.microsoftonline.com@evil.example/authorize",
            "https://accounts.google.com:8443/o/oauth2/v2/auth",
            "https://accounts.google.com.evil.example/o/oauth2/v2/auth",
            "https://login.microsoftonline.com/authorize#fragment",
            "https://login.microsoftonline.com/authorize with space",
            "javascript:alert(1)",
            "file:///C:/Windows/win.ini",
            "",
        ] {
            assert!(!allowed_mail_sign_in_url(bad), "must refuse {bad}");
        }
        assert_eq!(
            open_mail_sign_in_url("https://evil.example/").unwrap_err(),
            "Townlight can only open Microsoft or Google sign-in pages."
        );
        assert!(open_mail_sign_in_url("https://accounts.google.com/o/oauth2/v2/auth").is_ok());
    }
}
