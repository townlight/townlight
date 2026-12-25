# Townlight data store inventory

One table of every place the Townlight desktop runtime keeps data. Rows cite the code
that builds the path. The `desktop/runtime/python-services/tests/test_store_inventory.py`
test fails when a `*.sqlite3` name appears in `townlight_runtime/*.py` but not here, or
when this table names a SQLite store the code no longer has.

Decision C: PostgreSQL is the store for all new data. The listed SQLite side stores are
frozen; Library, Elections, Utilities and Safety move to PostgreSQL in Phase 2 (S2).

Backup today is a cold copy with a SHA-256 manifest made by `desktop/src-tauri/src/supervisor.rs`
(`create_backup_with_options`, `verified_backup_manifest`, `restore_action`). It is not
encrypted and there is no off-host copy.

| store | kind | owner module | path (as the code builds it) | in the backup | encrypted | plan status |
|---|---|---|---|---|---|---|
| PostgreSQL database `townlight`, schema `public` (townlight_core / townlight_records / townlight_notice tables) | PostgreSQL schema | townlight_core / townlight_records / townlight_notice | `Data/postgres` cluster, database `townlight` on `127.0.0.1:15432` (`desktop/src-tauri/src/supervisor.rs:30-32`, `:1992`); migrations run without a schema, so tables land in `public` (`desktop/runtime/python-services/townlight_runtime/townlight_records_alembic/alembic/versions/001_initial.py:31`) | yes, cold copy after verified clean shutdown (`supervisor.rs:1708-1734`, `:1759-1765`, `:1847-1850`) | no | stays |
| PostgreSQL schema `townlight_access` | PostgreSQL schema | townlight_access | `schema="townlight_access"` (`desktop/runtime/python-services/townlight_runtime/access_bridge.py:38`) | yes, cold copy (`supervisor.rs:1708-1734`) | no | stays |
| PostgreSQL schema `townlight_code` | PostgreSQL schema | townlight_code | `sa.MetaData(schema="townlight_code")` (`desktop/runtime/python-services/townlight_runtime/code_meetings.py:23`) | yes, cold copy (`supervisor.rs:1708-1734`) | no | stays |
| PostgreSQL schema `townlight_meetings` | PostgreSQL schema | townlight_meetings | `schema="townlight_meetings"` (`desktop/runtime/python-services/townlight_runtime/municipal_staff.py:35`) | yes, cold copy (`supervisor.rs:1708-1734`) | no | stays |
| `utilities.sqlite3` | SQLite file | townlight_runtime (Utilities workpapers) | `<data_root>/utilities.sqlite3`, where `data_root` is `TOWNLIGHT_DATA_DIR` or `<profile_root>/Data` (`desktop/runtime/python-services/townlight_runtime/department_workpapers.py:24`, `:120`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | moves in S2 |
| `library.sqlite3` | SQLite file | townlight_runtime (Library workpapers) | `<data_root>/library.sqlite3` (`desktop/runtime/python-services/townlight_runtime/department_workpapers.py:25`, `:124`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | moves in S2 |
| `elections.sqlite3` | SQLite file | townlight_runtime (Elections workpapers) | `<data_root>/elections.sqlite3` (`desktop/runtime/python-services/townlight_runtime/department_workpapers.py:36`, `:208`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | moves in S2 |
| `safety.sqlite3` | SQLite file | townlight_runtime (Safety D20 workpapers) | `<data_root>/safety.sqlite3` (`desktop/runtime/python-services/townlight_runtime/department_workpapers.py:37`, `:215`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | moves in S2 |
| `queue.sqlite3` | SQLite file | townlight_runtime (portal publisher queue) | `<profile_root>/publisher/queue.sqlite3` (`desktop/runtime/python-services/townlight_runtime/publisher_queue.py:28`, `:32`) | yes, under `Data` only if the profile root is the data root; a profile-root publisher folder is outside the copied `Data`/`config` dirs (`supervisor.rs:1759-1773`) | no | frozen |
| `shared-staff-operations.sqlite3` | SQLite file | townlight_runtime (shared staff operations) | `<profile_root>/config/shared-staff-operations.sqlite3` (`desktop/runtime/python-services/townlight_runtime/shared_operations.py:36`) | yes, `config` is copied (`supervisor.rs:1766-1772`) | no | frozen |
| Local document storage folder `Data/files` | file folder | townlight_runtime (storage service) | `TOWNLIGHT_FILE_STORAGE_DIR`, else `<data_root>/files` (`desktop/runtime/python-services/townlight_runtime/storage.py:11-18`; created at `supervisor.rs:3046`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | stays |
| Export folder `Data/exports` | file folder | desktop (domain files) | `<data_root>/exports` (`desktop/src-tauri/src/domain_files.rs:44`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | stays |
| Model cache `Data/models` | file folder | desktop (model runtime) | `<data_root>/models/ollama` (`supervisor.rs:3055`) | yes, unless the backup skips the model cache (`supervisor.rs:1802`) | no | stays |
| Log folder `Data/logs` | file folder | desktop (supervisor) | `<data_root>/logs` (`supervisor.rs:3044`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | stays |
| Workflow state `Data/workflows/city-work.json` | file folder | desktop (workflows) | `<data_root>/workflows/city-work.json` (`supervisor.rs:3745`) | yes, `Data` is copied (`supervisor.rs:1759-1765`) | no | stays |
| PostgreSQL cluster folder `Data/postgres` | file folder | desktop (supervisor) | `<data_root>/postgres` (`supervisor.rs:1992`, created at `:3051`) | yes, cold copy after verified clean shutdown (`supervisor.rs:1708-1734`) | no | stays |
| Station folder `Data/station` (holds Station's own database) | file folder | townlight_station (started by the runtime) | `<data_root>/station`, passed as `--data-root` to `townlight_station.cli` (`supervisor.rs:484-499`) | no, skipped (`supervisor.rs:1801`) | no | stays |
| Config `config/locations.json` | config or secret | desktop (local paths) | `<install_root>/config/locations.json` (`desktop/src-tauri/src/local_paths.rs:33`) | yes, `config` is copied (`supervisor.rs:1766-1772`) | no | stays |
| Config `config/station.json` | config or secret | desktop (supervisor) | `<install_root>/config/station.json` (`supervisor.rs:484`) | yes, `config` is copied (`supervisor.rs:1766-1772`) | no | stays |
| Config `config/runtime-state.json` | config or secret | desktop (supervisor) | `<install_root>/config/runtime-state.json` (`supervisor.rs:654`) | yes, `config` is copied (`supervisor.rs:1766-1772`) | no | stays |
| Config `config/<profile>-activation.json` | config or secret | desktop (supervisor) | `<install_root>/config/<profile>-activation.json` (`supervisor.rs:311`) | yes, `config` is copied (`supervisor.rs:1766-1772`) | no | stays |
| Secret `config/secrets/postgres-password.txt` | config or secret | desktop (supervisor) | `<install_root>/config/secrets/postgres-password.txt` (`supervisor.rs:449`) | no, `config/secrets` is skipped (`supervisor.rs:1797-1798`) | no | stays |
| Secret `config/secrets/townlight_access-trusted-write-token.txt` | config or secret | desktop (supervisor) | `<install_root>/config/secrets/townlight_access-trusted-write-token.txt` (`supervisor.rs:453`) | no, `config/secrets` is skipped (`supervisor.rs:1797-1798`) | no | stays |
| Secret `config/secrets/jwt_secret.txt` | config or secret | townlight_runtime (services) | `<profile_root>/config/secrets/jwt_secret.txt` (`desktop/runtime/python-services/townlight_runtime/services.py:90`) | no, `config/secrets` is skipped (`supervisor.rs:1797-1798`) | no | stays |
| Secret `config/secrets/first_admin_password.txt` | config or secret | townlight_runtime (services) | `<profile_root>/config/secrets/first_admin_password.txt` (`desktop/runtime/python-services/townlight_runtime/services.py:91-94`) | no, `config/secrets` is skipped (`supervisor.rs:1797-1798`) | no | stays |
| Secret `config/secrets/encryption_key.txt` | config or secret | townlight_runtime (services) | `<profile_root>/config/secrets/encryption_key.txt` (`desktop/runtime/python-services/townlight_runtime/services.py:95`) | no, `config/secrets` is skipped (`supervisor.rs:1797-1798`) | no | stays |
| Publisher credential file | config or secret | townlight_runtime (publisher queue) | absolute path from `TOWNLIGHT_PORTAL_PUBLISHER_TOKEN_FILE` (`desktop/runtime/python-services/townlight_runtime/publisher_queue.py:200`) | no, it lives outside `Data`/`config` unless an operator places it there | no | stays |
