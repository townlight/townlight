// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors

//! Backup encryption.
//!
//! Every new backup encrypts each file with AES-256-GCM under a random
//! 32-byte backup key. Each file's GCM additional data binds the file magic,
//! the key id, and the file's backup-relative path, so a ciphertext moved to a
//! different path no longer decrypts. The backup manifest carries an
//! HMAC-SHA256 tag keyed by a separate MAC key derived from the backup key
//! under a fixed label (not the file-encryption key use), so the manifest's
//! version, key id, and file list are authenticated. The key lives next to the
//! config: on Windows it is wrapped with DPAPI (local-machine scope), and on
//! Linux it is kept in a 0600 key file that only the Townlight service user can
//! read. Either way a restore on the same host can unlock it without a prompt.
//! The admin can export the raw key as a recovery key file and use it to
//! restore on a clean PC. A wrong key or a changed backup fails the GCM tag or
//! manifest MAC check and is refused.

use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::{Aes256Gcm, Nonce};
use base64::Engine;
use sha2::{Digest, Sha256};
use std::fs;
use std::path::Path;

/// Length of the raw backup key in bytes.
pub const KEY_LEN: usize = 32;
/// Length of the AES-GCM nonce in bytes.
pub const NONCE_LEN: usize = 12;
/// Magic prefix of an encrypted backup file.
pub const FILE_MAGIC: &[u8; 8] = b"TLENC002";
/// Header of a recovery key file.
pub const RECOVERY_HEADER: &str = "TOWNLIGHT-RECOVERY-KEY-V1";
/// Magic prefix of the local key file used on non-Windows hosts.
pub const LOCAL_KEY_MAGIC: &[u8; 8] = b"TLKEY001";
/// Fixed label used to derive the manifest MAC key from the backup key.
const MANIFEST_MAC_LABEL: &[u8] = b"TOWNLIGHT-BACKUP-MANIFEST-MAC-V1";

/// A raw 32-byte backup key.
pub type BackupKey = [u8; KEY_LEN];

fn random_bytes(length: usize) -> Result<Vec<u8>, String> {
    let mut bytes = vec![0_u8; length];
    getrandom::getrandom(&mut bytes)
        .map_err(|error| format!("Could not generate secure random bytes: {error}"))?;
    Ok(bytes)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|byte| format!("{byte:02x}")).collect()
}

/// Generates a fresh random backup key.
pub fn generate_key() -> Result<BackupKey, String> {
    let bytes = random_bytes(KEY_LEN)?;
    let mut key = [0_u8; KEY_LEN];
    key.copy_from_slice(&bytes);
    Ok(key)
}

/// The public id of a key: the first 8 bytes of its SHA-256, hex encoded.
pub fn key_id(key: &BackupKey) -> String {
    let digest = Sha256::digest(key);
    hex(&digest[..8])
}

/// Writes a key to a byte buffer encrypted with Windows DPAPI.
#[cfg(windows)]
pub fn protect_key(key: &BackupKey) -> Result<Vec<u8>, String> {
    use windows::core::PCWSTR;
    use windows::Win32::Security::Cryptography::{
        CryptProtectData, CRYPTPROTECT_LOCAL_MACHINE, CRYPT_INTEGER_BLOB,
    };

    let mut input = CRYPT_INTEGER_BLOB {
        cbData: KEY_LEN as u32,
        pbData: key.as_ptr() as *mut u8,
    };
    let mut output = CRYPT_INTEGER_BLOB::default();
    unsafe {
        CryptProtectData(
            &mut input,
            PCWSTR::null(),
            None,
            None,
            None,
            CRYPTPROTECT_LOCAL_MACHINE,
            &mut output,
        )
        .map_err(|error| format!("Could not protect the backup key with DPAPI: {error}"))?;
    }
    if output.pbData.is_null() || output.cbData == 0 {
        return Err("Could not protect the backup key with DPAPI: empty result".to_string());
    }
    let protected =
        unsafe { std::slice::from_raw_parts(output.pbData, output.cbData as usize) }.to_vec();
    unsafe {
        windows::Win32::Foundation::LocalFree(Some(windows::Win32::Foundation::HLOCAL(
            output.pbData as *mut core::ffi::c_void,
        )));
    }
    Ok(protected)
}

/// Wraps the key for the local key file on non-Windows hosts. The raw key is
/// not encrypted here; the protection is the 0600 file mode that only the
/// Townlight service user can read.
#[cfg(not(windows))]
pub fn protect_key(key: &BackupKey) -> Result<Vec<u8>, String> {
    Ok(wrap_local_key(key))
}

/// Unwraps a DPAPI-protected key buffer back to the raw key.
#[cfg(windows)]
pub fn unprotect_key(protected: &[u8]) -> Result<BackupKey, String> {
    use windows::Win32::Security::Cryptography::{CryptUnprotectData, CRYPT_INTEGER_BLOB};

    let mut input = CRYPT_INTEGER_BLOB {
        cbData: protected.len() as u32,
        pbData: protected.as_ptr() as *mut u8,
    };
    let mut output = CRYPT_INTEGER_BLOB::default();
    unsafe {
        CryptUnprotectData(&mut input, None, None, None, None, 0, &mut output)
            .map_err(|error| format!("Could not unlock the DPAPI-protected backup key: {error}"))?;
    }
    if output.pbData.is_null() || output.cbData as usize != KEY_LEN {
        unsafe {
            if !output.pbData.is_null() {
                windows::Win32::Foundation::LocalFree(Some(windows::Win32::Foundation::HLOCAL(
                    output.pbData as *mut core::ffi::c_void,
                )));
            }
        }
        return Err("The protected backup key has an unexpected length.".to_string());
    }
    let mut key = [0_u8; KEY_LEN];
    unsafe {
        std::ptr::copy_nonoverlapping(output.pbData, key.as_mut_ptr(), KEY_LEN);
        windows::Win32::Foundation::LocalFree(Some(windows::Win32::Foundation::HLOCAL(
            output.pbData as *mut core::ffi::c_void,
        )));
    }
    Ok(key)
}

/// Reads the raw key back from the non-Windows local key file format.
#[cfg(not(windows))]
pub fn unprotect_key(protected: &[u8]) -> Result<BackupKey, String> {
    unwrap_local_key(protected)
}

/// Restricts a key file so only the current user, SYSTEM and the
/// Administrators group can read or write it. Run right after a key file is
/// written. On Windows this rewrites the file's ACL with `icacls`, removing
/// inherited entries; SYSTEM and Administrators are named by SID so the rule
/// works on any Windows language. On non-Windows hosts this does nothing: the
/// Unix key file is already 0600.
#[cfg(windows)]
pub fn restrict_to_owner(path: &Path) -> Result<(), String> {
    let user = std::env::var("USERNAME")
        .map_err(|_| "Could not read USERNAME to restrict the backup key file.".to_string())?;
    let domain = std::env::var("USERDOMAIN").unwrap_or_default();
    let account = if domain.is_empty() {
        user
    } else {
        format!("{domain}\\{user}")
    };
    let output = std::process::Command::new("icacls")
        .arg(path)
        .arg("/inheritance:r")
        .arg("/grant:r")
        .arg(format!("{account}:F"))
        .arg("*S-1-5-18:F")
        .arg("*S-1-5-32-544:F")
        .output()
        .map_err(|error| format!("Could not run icacls on {}: {error}", path.display()))?;
    if !output.status.success() {
        return Err(format!(
            "Could not restrict {} to the owner: {}",
            path.display(),
            String::from_utf8_lossy(&output.stderr).trim()
        ));
    }
    Ok(())
}

/// Non-Windows hosts keep the key file at 0600, so there is nothing to do.
#[cfg(not(windows))]
pub fn restrict_to_owner(_path: &Path) -> Result<(), String> {
    Ok(())
}

/// Wraps a key in the local key file format: the [`LOCAL_KEY_MAGIC`] prefix
/// followed by the 32 raw key bytes. Built the same way on every platform so
/// the format is testable on Windows.
pub fn wrap_local_key(key: &BackupKey) -> Vec<u8> {
    let mut wrapped = Vec::with_capacity(LOCAL_KEY_MAGIC.len() + KEY_LEN);
    wrapped.extend_from_slice(LOCAL_KEY_MAGIC);
    wrapped.extend_from_slice(key);
    wrapped
}

/// Unwraps a local key file buffer back to the raw key, checking the magic
/// prefix and the exact length.
pub fn unwrap_local_key(bytes: &[u8]) -> Result<BackupKey, String> {
    if bytes.len() != LOCAL_KEY_MAGIC.len() + KEY_LEN {
        return Err(format!(
            "The backup key file has an unexpected length ({} bytes; expected {}).",
            bytes.len(),
            LOCAL_KEY_MAGIC.len() + KEY_LEN
        ));
    }
    if &bytes[..LOCAL_KEY_MAGIC.len()] != LOCAL_KEY_MAGIC {
        return Err("The backup key file has an unrecognized format.".to_string());
    }
    let mut key = [0_u8; KEY_LEN];
    key.copy_from_slice(&bytes[LOCAL_KEY_MAGIC.len()..]);
    Ok(key)
}

/// HMAC-SHA256 built from the `sha2` crate (there is no separate `hmac`
/// dependency in `Cargo.toml`). Standard RFC 2104 construction with a 64-byte
/// block size.
fn hmac_sha256(key: &[u8], message: &[u8]) -> [u8; 32] {
    const BLOCK_LEN: usize = 64;
    let mut key_block = [0_u8; BLOCK_LEN];
    if key.len() > BLOCK_LEN {
        let digest = Sha256::digest(key);
        key_block[..digest.len()].copy_from_slice(&digest);
    } else {
        key_block[..key.len()].copy_from_slice(key);
    }
    let mut inner_pad = [0x36_u8; BLOCK_LEN];
    let mut outer_pad = [0x5c_u8; BLOCK_LEN];
    for index in 0..BLOCK_LEN {
        inner_pad[index] ^= key_block[index];
        outer_pad[index] ^= key_block[index];
    }
    let mut inner = Sha256::new();
    inner.update(inner_pad);
    inner.update(message);
    let inner = inner.finalize();
    let mut outer = Sha256::new();
    outer.update(outer_pad);
    outer.update(inner);
    let digest = outer.finalize();
    let mut tag = [0_u8; 32];
    tag.copy_from_slice(&digest);
    tag
}

/// Derives the manifest MAC key from the backup key under a fixed label, so the
/// manifest check never reuses the AES-GCM key directly.
pub fn derive_manifest_mac_key(key: &BackupKey) -> [u8; 32] {
    hmac_sha256(key, MANIFEST_MAC_LABEL)
}

/// HMAC-SHA256 tag over the manifest bytes (which exclude the tag itself).
pub fn manifest_tag(key: &BackupKey, manifest_bytes: &[u8]) -> String {
    hex(&hmac_sha256(&derive_manifest_mac_key(key), manifest_bytes))
}

/// Compares two hex tags without short-circuiting on the first difference.
pub fn tags_match(left: &str, right: &str) -> bool {
    let left = left.as_bytes();
    let right = right.as_bytes();
    if left.len() != right.len() {
        return false;
    }
    let mut difference = 0_u8;
    for (a, b) in left.iter().zip(right.iter()) {
        difference |= a ^ b;
    }
    difference == 0
}

/// GCM additional data for a file: magic + key id + backup-relative path.
/// Binding the path means a ciphertext moved to another path fails the tag.
fn file_aad(key: &BackupKey, relative_path: &str) -> Vec<u8> {
    let mut aad = Vec::with_capacity(FILE_MAGIC.len() + 16 + relative_path.len());
    aad.extend_from_slice(FILE_MAGIC);
    aad.extend_from_slice(key_id(key).as_bytes());
    aad.extend_from_slice(relative_path.as_bytes());
    aad
}

fn cipher(key: &BackupKey) -> Result<Aes256Gcm, String> {
    Aes256Gcm::new_from_slice(key)
        .map_err(|error| format!("Could not initialize AES-256-GCM: {error}"))
}

/// Encrypts `plaintext`, returning magic + nonce + ciphertext. `relative_path`
/// is the file's backup-relative path (normalized with `/`) and is bound into
/// the GCM additional data.
pub fn encrypt_bytes(
    key: &BackupKey,
    relative_path: &str,
    plaintext: &[u8],
) -> Result<Vec<u8>, String> {
    let nonce_bytes = random_bytes(NONCE_LEN)?;
    let nonce = Nonce::from_slice(&nonce_bytes);
    let aad = file_aad(key, relative_path);
    let ciphertext = cipher(key)?
        .encrypt(
            nonce,
            Payload {
                msg: plaintext,
                aad: &aad,
            },
        )
        .map_err(|_| "Could not encrypt a backup file.".to_string())?;
    let mut out = Vec::with_capacity(FILE_MAGIC.len() + NONCE_LEN + ciphertext.len());
    out.extend_from_slice(FILE_MAGIC);
    out.extend_from_slice(&nonce_bytes);
    out.extend_from_slice(&ciphertext);
    Ok(out)
}

/// Decrypts magic + nonce + ciphertext produced by [`encrypt_bytes`] for a file
/// at `relative_path`. A ciphertext moved to another path fails the tag.
pub fn decrypt_bytes(key: &BackupKey, relative_path: &str, data: &[u8]) -> Result<Vec<u8>, String> {
    if data.len() < FILE_MAGIC.len() + NONCE_LEN || &data[..FILE_MAGIC.len()] != FILE_MAGIC {
        return Err("This backup file is not in the encrypted backup format.".to_string());
    }
    let nonce = Nonce::from_slice(&data[FILE_MAGIC.len()..FILE_MAGIC.len() + NONCE_LEN]);
    let aad = file_aad(key, relative_path);
    cipher(key)?
        .decrypt(
            nonce,
            Payload {
                msg: &data[FILE_MAGIC.len() + NONCE_LEN..],
                aad: &aad,
            },
        )
        .map_err(|_| {
            "Backup decryption failed: the backup was changed or the key is wrong.".to_string()
        })
}

/// Encrypts a file in place, binding it to `relative_path`.
pub fn encrypt_file(key: &BackupKey, relative_path: &str, path: &Path) -> Result<(), String> {
    let plaintext = fs::read(path)
        .map_err(|error| format!("Could not read {} for encryption: {error}", path.display()))?;
    let ciphertext = encrypt_bytes(key, relative_path, &plaintext)?;
    fs::write(path, ciphertext).map_err(|error| {
        format!(
            "Could not write {} after encryption: {error}",
            path.display()
        )
    })
}

/// Decrypts a file to a new path, requiring it to live at `relative_path`.
pub fn decrypt_file(
    key: &BackupKey,
    relative_path: &str,
    source: &Path,
    destination: &Path,
) -> Result<(), String> {
    let ciphertext = fs::read(source).map_err(|error| {
        format!(
            "Could not read {} for decryption: {error}",
            source.display()
        )
    })?;
    let plaintext = decrypt_bytes(key, relative_path, &ciphertext)?;
    if let Some(parent) = destination.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    fs::write(destination, plaintext).map_err(|error| {
        format!(
            "Could not write decrypted file {}: {error}",
            destination.display()
        )
    })
}

/// Writes the raw key to a recovery key file the admin keeps somewhere safe.
pub fn export_recovery_key(key: &BackupKey, path: &Path) -> Result<(), String> {
    let engine = base64::engine::general_purpose::STANDARD;
    let contents = format!(
        "{RECOVERY_HEADER}\nkey_id: {}\n{}\n",
        key_id(key),
        engine.encode(key)
    );
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent)
            .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
    }
    fs::write(path, contents)
        .map_err(|error| format!("Could not write recovery key {}: {error}", path.display()))
}

/// Reads a recovery key file, returning the raw key and its id.
pub fn import_recovery_key(path: &Path) -> Result<(BackupKey, String), String> {
    let contents = fs::read_to_string(path)
        .map_err(|error| format!("Could not read recovery key {}: {error}", path.display()))?;
    let mut lines = contents.lines();
    let header = lines.next().unwrap_or("").trim();
    if header != RECOVERY_HEADER {
        return Err("This file is not a Townlight recovery key file.".to_string());
    }
    let mut recorded_id: Option<String> = None;
    let mut encoded: Option<&str> = None;
    for line in lines {
        let line = line.trim();
        if line.is_empty() {
            continue;
        }
        if let Some(id) = line.strip_prefix("key_id:") {
            recorded_id = Some(id.trim().to_string());
        } else if encoded.is_none() {
            encoded = Some(line);
        }
    }
    let encoded = encoded.ok_or("The recovery key file has no key material.")?;
    let decoded = base64::engine::general_purpose::STANDARD
        .decode(encoded)
        .map_err(|_| "The recovery key file has invalid key material.".to_string())?;
    if decoded.len() != KEY_LEN {
        return Err("The recovery key file does not hold a 32-byte key.".to_string());
    }
    let mut key = [0_u8; KEY_LEN];
    key.copy_from_slice(&decoded);
    let actual_id = key_id(&key);
    if let Some(recorded) = recorded_id {
        if recorded != actual_id {
            return Err(
                "The recovery key file's key id does not match its key material.".to_string(),
            );
        }
    }
    Ok((key, actual_id))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn backup_crypto_round_trips_a_file() {
        let key = generate_key().expect("key");
        let dir =
            std::env::temp_dir().join(format!("townlight-backup-crypto-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        let source = dir.join("plain.txt");
        let restored = dir.join("restored.txt");
        fs::write(&source, b"agenda packet").expect("write");

        encrypt_file(&key, "plain.txt", &source).expect("encrypt");
        assert_ne!(fs::read(&source).expect("ciphertext"), b"agenda packet");
        decrypt_file(&key, "plain.txt", &source, &restored).expect("decrypt");
        assert_eq!(fs::read(&restored).expect("plaintext"), b"agenda packet");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_crypto_refuses_a_wrong_key() {
        let key = generate_key().expect("key");
        let wrong = generate_key().expect("wrong key");
        let ciphertext = encrypt_bytes(&key, "Data/records.txt", b"records").expect("encrypt");
        let error = decrypt_bytes(&wrong, "Data/records.txt", &ciphertext)
            .expect_err("wrong key must fail");
        assert!(error.contains("key is wrong"));
    }

    #[test]
    fn backup_crypto_refuses_one_changed_byte() {
        let key = generate_key().expect("key");
        let mut ciphertext = encrypt_bytes(&key, "Data/records.txt", b"records").expect("encrypt");
        let last = ciphertext.len() - 1;
        ciphertext[last] ^= 0x01;
        decrypt_bytes(&key, "Data/records.txt", &ciphertext).expect_err("changed byte must fail");
    }

    #[test]
    fn backup_crypto_refuses_a_ciphertext_moved_to_another_path() {
        let key = generate_key().expect("key");
        let ciphertext = encrypt_bytes(&key, "Data/records.txt", b"records").expect("encrypt");
        decrypt_bytes(&key, "Data/records.txt", &ciphertext).expect("unchanged path");
        let error =
            decrypt_bytes(&key, "Data/agenda.txt", &ciphertext).expect_err("moved file must fail");
        assert!(error.contains("changed or the key is wrong"));
    }

    #[test]
    fn backup_crypto_manifest_tag_is_keyed_and_label_separated() {
        let key = generate_key().expect("key");
        let other = generate_key().expect("other key");
        let manifest = b"{\"version\":3}";
        let tag = manifest_tag(&key, manifest);
        assert!(tags_match(&tag, &manifest_tag(&key, manifest)));
        assert!(!tags_match(&tag, &manifest_tag(&other, manifest)));
        assert_ne!(derive_manifest_mac_key(&key), key);
    }

    #[test]
    fn backup_crypto_exports_and_imports_a_recovery_key() {
        let key = generate_key().expect("key");
        let dir =
            std::env::temp_dir().join(format!("townlight-backup-recovery-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        let path = dir.join("recovery.key");
        export_recovery_key(&key, &path).expect("export");
        let (imported, id) = import_recovery_key(&path).expect("import");
        assert_eq!(imported, key);
        assert_eq!(id, key_id(&key));
        let _ = fs::remove_dir_all(&dir);
    }

    #[cfg(windows)]
    #[test]
    fn backup_crypto_protects_and_unprotects_a_key() {
        let key = generate_key().expect("key");
        let protected = protect_key(&key).expect("protect");
        assert_ne!(protected, key);
        assert_eq!(unprotect_key(&protected).expect("unprotect"), key);
    }

    #[cfg(windows)]
    #[test]
    fn restricted_backup_key_file_grants_only_owner_system_and_admins() {
        let dir = std::env::temp_dir().join(format!(
            "townlight-backup-key-file-acl-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        let path = dir.join("backup-key.dpapi");
        fs::write(&path, b"fixture").expect("write");

        restrict_to_owner(&path).expect("restrict");

        let output = std::process::Command::new("icacls")
            .arg(&path)
            .output()
            .expect("run icacls");
        let text = String::from_utf8_lossy(&output.stdout).to_string();
        assert!(
            output.status.success(),
            "icacls failed: {}",
            String::from_utf8_lossy(&output.stderr)
        );
        // Matched by name: icacls prints resolved account names, so the
        // SYSTEM entry ("NT AUTHORITY\SYSTEM") stands in for S-1-5-18.
        assert!(
            text.contains("NT AUTHORITY\\SYSTEM"),
            "no SYSTEM entry: {text}"
        );
        assert!(
            text.contains("BUILTIN\\Administrators"),
            "no Administrators entry: {text}"
        );
        let upper = text.to_uppercase();
        assert!(
            !upper.contains("BUILTIN\\USERS"),
            "Users entry present: {text}"
        );
        assert!(
            !upper.contains("EVERYONE"),
            "Everyone entry present: {text}"
        );

        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_key_wrap_round_trips() {
        let key = generate_key().expect("key");
        let wrapped = wrap_local_key(&key);
        assert_eq!(&wrapped[..LOCAL_KEY_MAGIC.len()], LOCAL_KEY_MAGIC);
        assert_eq!(wrapped.len(), LOCAL_KEY_MAGIC.len() + KEY_LEN);
        assert_eq!(unwrap_local_key(&wrapped).expect("unwrap"), key);
    }

    #[test]
    fn backup_key_wrap_rejects_wrong_magic() {
        let key = generate_key().expect("key");
        let mut wrapped = wrap_local_key(&key);
        wrapped[0] ^= 0xff;
        let error = unwrap_local_key(&wrapped).expect_err("wrong magic must fail");
        assert!(error.contains("unrecognized format"));
    }

    #[test]
    fn backup_key_wrap_rejects_short_buffer() {
        let key = generate_key().expect("key");
        let wrapped = wrap_local_key(&key);
        let short = &wrapped[..wrapped.len() - 1];
        let error = unwrap_local_key(short).expect_err("short buffer must fail");
        assert!(error.contains("unexpected length"));
    }

    #[test]
    fn backup_key_wrap_rejects_long_buffer() {
        let key = generate_key().expect("key");
        let mut wrapped = wrap_local_key(&key);
        wrapped.push(0);
        let error = unwrap_local_key(&wrapped).expect_err("long buffer must fail");
        assert!(error.contains("unexpected length"));
    }
}
