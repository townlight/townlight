// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors

//! Backup encryption.
//!
//! Every new backup encrypts each file with AES-256-GCM under a random
//! 32-byte backup key. The key lives next to the config wrapped with Windows
//! DPAPI (local-machine scope), so a restore on the same host can unlock it
//! without a prompt. The admin can export the raw key as a recovery key file
//! and use it to restore on a clean PC. A wrong key or a changed backup fails
//! the GCM tag check and is refused.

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
    let protected = unsafe { std::slice::from_raw_parts(output.pbData, output.cbData as usize) }
        .to_vec();
    unsafe {
        windows::Win32::Foundation::LocalFree(Some(windows::Win32::Foundation::HLOCAL(
            output.pbData as *mut core::ffi::c_void,
        )));
    }
    Ok(protected)
}

/// Writes a key to a byte buffer encrypted with Windows DPAPI.
#[cfg(not(windows))]
pub fn protect_key(_key: &BackupKey) -> Result<Vec<u8>, String> {
    Err(
        "Backup key protection is not supported on this platform; Windows DPAPI is required."
            .to_string(),
    )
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
        CryptUnprotectData(
            &mut input,
            None,
            None,
            None,
            None,
            0,
            &mut output,
        )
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

/// Unwraps a DPAPI-protected key buffer back to the raw key.
#[cfg(not(windows))]
pub fn unprotect_key(_protected: &[u8]) -> Result<BackupKey, String> {
    Err(
        "Backup key protection is not supported on this platform; Windows DPAPI is required."
            .to_string(),
    )
}

fn cipher(key: &BackupKey) -> Result<Aes256Gcm, String> {
    Aes256Gcm::new_from_slice(key)
        .map_err(|error| format!("Could not initialize AES-256-GCM: {error}"))
}

/// Encrypts `plaintext`, returning magic + nonce + ciphertext.
pub fn encrypt_bytes(key: &BackupKey, plaintext: &[u8]) -> Result<Vec<u8>, String> {
    let nonce_bytes = random_bytes(NONCE_LEN)?;
    let nonce = Nonce::from_slice(&nonce_bytes);
    let ciphertext = cipher(key)?
        .encrypt(
            nonce,
            Payload {
                msg: plaintext,
                aad: FILE_MAGIC,
            },
        )
        .map_err(|_| "Could not encrypt a backup file.".to_string())?;
    let mut out = Vec::with_capacity(FILE_MAGIC.len() + NONCE_LEN + ciphertext.len());
    out.extend_from_slice(FILE_MAGIC);
    out.extend_from_slice(&nonce_bytes);
    out.extend_from_slice(&ciphertext);
    Ok(out)
}

/// Decrypts magic + nonce + ciphertext produced by [`encrypt_bytes`].
pub fn decrypt_bytes(key: &BackupKey, data: &[u8]) -> Result<Vec<u8>, String> {
    if data.len() < FILE_MAGIC.len() + NONCE_LEN || &data[..FILE_MAGIC.len()] != FILE_MAGIC {
        return Err("This backup file is not in the encrypted backup format.".to_string());
    }
    let nonce = Nonce::from_slice(&data[FILE_MAGIC.len()..FILE_MAGIC.len() + NONCE_LEN]);
    cipher(key)?
        .decrypt(
            nonce,
            Payload {
                msg: &data[FILE_MAGIC.len() + NONCE_LEN..],
                aad: FILE_MAGIC,
            },
        )
        .map_err(|_| {
            "Backup decryption failed: the backup was changed or the key is wrong.".to_string()
        })
}

/// Encrypts a file in place.
pub fn encrypt_file(key: &BackupKey, path: &Path) -> Result<(), String> {
    let plaintext = fs::read(path)
        .map_err(|error| format!("Could not read {} for encryption: {error}", path.display()))?;
    let ciphertext = encrypt_bytes(key, &plaintext)?;
    fs::write(path, ciphertext)
        .map_err(|error| format!("Could not write {} after encryption: {error}", path.display()))
}

/// Decrypts a file to a new path.
pub fn decrypt_file(key: &BackupKey, source: &Path, destination: &Path) -> Result<(), String> {
    let ciphertext = fs::read(source)
        .map_err(|error| format!("Could not read {} for decryption: {error}", source.display()))?;
    let plaintext = decrypt_bytes(key, &ciphertext)?;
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
            return Err("The recovery key file's key id does not match its key material.".to_string());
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
        let dir = std::env::temp_dir().join(format!("townlight-backup-crypto-{}", std::process::id()));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        let source = dir.join("plain.txt");
        let restored = dir.join("restored.txt");
        fs::write(&source, b"agenda packet").expect("write");

        encrypt_file(&key, &source).expect("encrypt");
        assert_ne!(fs::read(&source).expect("ciphertext"), b"agenda packet");
        decrypt_file(&key, &source, &restored).expect("decrypt");
        assert_eq!(fs::read(&restored).expect("plaintext"), b"agenda packet");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_crypto_refuses_a_wrong_key() {
        let key = generate_key().expect("key");
        let wrong = generate_key().expect("wrong key");
        let ciphertext = encrypt_bytes(&key, b"records").expect("encrypt");
        let error = decrypt_bytes(&wrong, &ciphertext).expect_err("wrong key must fail");
        assert!(error.contains("key is wrong"));
    }

    #[test]
    fn backup_crypto_refuses_one_changed_byte() {
        let key = generate_key().expect("key");
        let mut ciphertext = encrypt_bytes(&key, b"records").expect("encrypt");
        let last = ciphertext.len() - 1;
        ciphertext[last] ^= 0x01;
        decrypt_bytes(&key, &ciphertext).expect_err("changed byte must fail");
    }

    #[test]
    fn backup_crypto_exports_and_imports_a_recovery_key() {
        let key = generate_key().expect("key");
        let dir = std::env::temp_dir().join(format!(
            "townlight-backup-recovery-{}",
            std::process::id()
        ));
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
}
