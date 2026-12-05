//! Headless city-host mode: start the local services with no window.
//!
//! `townlight-desktop --headless` is the only argument combination that enters
//! this mode. The window app keeps its normal startup path for every other
//! invocation. Nothing here installs a Windows service; this is the first step
//! toward one.

use std::io::Write;
#[cfg(windows)]
use std::sync::atomic::{AtomicBool, Ordering};
#[cfg(windows)]
use std::time::Duration;

use crate::supervisor::{self, RuntimeHealthItem};

const HEADLESS_FLAG: &str = "--headless";

/// Runtime health items that are not host services.
const NON_SERVICE_HEALTH_IDS: &[&str] = &[
    "desktop-shell",
    "local-data-folder",
    "backup-folder",
    "task-queue-schema",
];

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum StartupMode {
    Window,
    Headless,
}

/// Decide how the process should start. Only the bare `--headless` flag selects
/// headless mode; combining it with any other argument is an error. Without the
/// flag the window app starts as before, even if Tauri passes extra arguments.
pub fn startup_mode<I, S>(args: I) -> Result<StartupMode, String>
where
    I: IntoIterator<Item = S>,
    S: AsRef<str>,
{
    let args: Vec<String> = args
        .into_iter()
        .map(|arg| arg.as_ref().to_string())
        .collect();
    let headless_count = args
        .iter()
        .filter(|arg| arg.as_str() == HEADLESS_FLAG)
        .count();
    if headless_count == 0 {
        return Ok(StartupMode::Window);
    }
    if headless_count == 1 && args.len() == 1 {
        return Ok(StartupMode::Headless);
    }
    Err(format!(
        "The {HEADLESS_FLAG} option cannot be combined with other arguments."
    ))
}

/// Functions the headless run uses. Tests replace them so no service starts.
pub(crate) struct HostHooks {
    pub ready: fn() -> Result<(), String>,
    pub start: fn() -> Result<Vec<RuntimeHealthItem>, String>,
    pub stop: fn() -> Result<(), String>,
    pub wait: fn() -> Result<(), String>,
}

/// Run headless mode and return the process exit code.
pub fn run_headless() -> i32 {
    match run_with(HostHooks {
        ready: ensure_first_run_complete,
        start: start_host_services,
        stop: stop_host_services,
        wait: wait_for_stop_signal,
    }) {
        Ok(()) => 0,
        Err(error) => {
            eprintln!("Headless host stopped: {error}");
            1
        }
    }
}

fn run_with(hooks: HostHooks) -> Result<(), String> {
    (hooks.ready)()?;
    let health = match (hooks.start)() {
        Ok(health) => health,
        Err(error) => {
            // A partial start still leaves processes behind; stop them.
            let _ = (hooks.stop)();
            return Err(error);
        }
    };
    print_service_states(&health);
    println!("Headless city host is running. Press Ctrl+C to stop.");
    let _ = std::io::stdout().flush();
    (hooks.wait)()?;
    println!("Stop requested; stopping city host services.");
    let _ = std::io::stdout().flush();
    (hooks.stop)()
}

/// Headless mode has no window to finish first run in, so it refuses to start.
fn ensure_first_run_complete() -> Result<(), String> {
    let state = crate::first_run::first_run_state(&[])?;
    if state.finished {
        return Ok(());
    }
    Err(
        "Townlight first-run setup is not complete. Open the Townlight window app, finish first run, then start headless mode again."
            .to_string(),
    )
}

fn start_host_services() -> Result<Vec<RuntimeHealthItem>, String> {
    // Same sequence the window app uses on startup: prepare the profile
    // identity, refresh an upgraded Python runtime, then start through the
    // supervisor so Rust and Python agree on folders and environment.
    crate::profile_identity::prepare()?;
    #[cfg(windows)]
    supervisor::refresh_upgraded_python_runtime()?;
    let result = supervisor::supervisor_action("start", None)?;
    if !result.accepted {
        return Err(format!("{} {}", result.message, result.next_action)
            .trim()
            .to_string());
    }
    supervisor::runtime_health()
}

fn stop_host_services() -> Result<(), String> {
    let result = supervisor::supervisor_action("stop", None)?;
    if result.accepted {
        Ok(())
    } else {
        Err(format!("{} {}", result.message, result.next_action)
            .trim()
            .to_string())
    }
}

fn print_service_states(health: &[RuntimeHealthItem]) {
    for item in health {
        if NON_SERVICE_HEALTH_IDS.contains(&item.id.as_str()) {
            continue;
        }
        println!("{}: {} - {}", item.id, item.status, item.message);
    }
    let _ = std::io::stdout().flush();
}

#[cfg(windows)]
static STOP_REQUESTED: AtomicBool = AtomicBool::new(false);

#[cfg(windows)]
fn install_stop_handler() -> Result<(), String> {
    let installed = unsafe { SetConsoleCtrlHandler(Some(console_ctrl_handler), 1) };
    if installed == 0 {
        return Err("Could not install the headless stop handler.".to_string());
    }
    Ok(())
}

#[cfg(windows)]
unsafe extern "system" fn console_ctrl_handler(ctrl_type: u32) -> i32 {
    // CTRL_C, CTRL_BREAK, CTRL_CLOSE, CTRL_LOGOFF, CTRL_SHUTDOWN.
    if matches!(ctrl_type, 0 | 1 | 2 | 5 | 6) {
        STOP_REQUESTED.store(true, Ordering::SeqCst);
        1
    } else {
        0
    }
}

#[cfg(windows)]
#[link(name = "kernel32")]
extern "system" {
    fn SetConsoleCtrlHandler(
        handler: Option<unsafe extern "system" fn(u32) -> i32>,
        add: i32,
    ) -> i32;
}

fn wait_for_stop_signal() -> Result<(), String> {
    #[cfg(windows)]
    {
        install_stop_handler()?;
        while !STOP_REQUESTED.load(Ordering::SeqCst) {
            std::thread::sleep(Duration::from_millis(200));
        }
        Ok(())
    }
    #[cfg(not(windows))]
    {
        Err("Headless host mode needs the Windows console signal handler.".to_string())
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn headless_startup_mode_reads_the_flag() {
        assert_eq!(
            startup_mode(Vec::<String>::new()).unwrap(),
            StartupMode::Window
        );
        assert_eq!(
            startup_mode(["other-arg"]).unwrap(),
            StartupMode::Window,
            "unknown arguments keep the window app's normal startup"
        );
        assert_eq!(
            startup_mode([HEADLESS_FLAG]).unwrap(),
            StartupMode::Headless
        );
    }

    #[test]
    fn headless_startup_mode_rejects_extra_arguments() {
        let error = startup_mode([HEADLESS_FLAG, "extra"]).unwrap_err();
        assert!(error.contains(HEADLESS_FLAG));
    }

    #[test]
    fn headless_missing_first_run_setup_is_an_error() {
        let _guard = crate::first_run::test_env_lock()
            .lock()
            .expect("test env lock");
        let root = std::env::temp_dir().join(format!(
            "townlight-headless-first-run-test-{}",
            std::process::id()
        ));
        let _ = std::fs::remove_dir_all(&root);
        std::env::set_var("TOWNLIGHT_DESKTOP_STATE_DIR", &root);
        let result = ensure_first_run_complete();
        std::env::remove_var("TOWNLIGHT_DESKTOP_STATE_DIR");
        let _ = std::fs::remove_dir_all(&root);

        let error = result.expect_err("missing first run must be an error");
        assert!(error.contains("first-run"), "unexpected error: {error}");
    }

    #[test]
    fn headless_does_not_start_services_when_first_run_is_missing() {
        fn must_not_run() -> Result<Vec<RuntimeHealthItem>, String> {
            panic!("services must not start without first-run setup");
        }
        fn must_not_stop() -> Result<(), String> {
            panic!("services must not stop without first-run setup");
        }
        fn must_not_wait() -> Result<(), String> {
            panic!("headless mode must not wait without first-run setup");
        }
        let error = run_with(HostHooks {
            ready: || Err("Townlight first-run setup is not complete.".to_string()),
            start: must_not_run,
            stop: must_not_stop,
            wait: must_not_wait,
        })
        .unwrap_err();
        assert!(error.contains("first-run"));
    }
}
