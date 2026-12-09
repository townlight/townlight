// SPDX-License-Identifier: Apache-2.0
// Copyright (c) The CivicSuite Authors

//! Backup encryption.
//!
//! Every new backup encrypts each file with AES-256-GCM under a random
//! 32-byte backup key. Files are written in fixed-size chunks with the STREAM
//! construction (`TLENC003`), so a large database or model file is encrypted
//! and restored without ever being held whole in memory; a truncated file or a
//! reordered chunk fails the chunk tag. Each file's GCM additional data binds
//! the file magic, the key id, and the file's backup-relative path, so a
//! ciphertext moved to a different path no longer decrypts. The backup manifest carries an
//! HMAC-SHA256 tag keyed by a separate MAC key derived from the backup key
//! under a fixed label (not the file-encryption key use), so the manifest's
//! version, key id, and file list are authenticated. The key lives next to the
//! config: on Windows it is wrapped with DPAPI (local-machine scope), and on
//! Linux it is kept in a 0600 key file that only the Townlight service user can
//! read. Either way a restore on the same host can unlock it without a prompt.
//! The admin can export the raw key as a recovery key file and use it to
//! restore on a clean PC. A wrong key or a changed backup fails the GCM tag or
//! manifest MAC check and is refused.

use aes_gcm::aead::generic_array::GenericArray;
use aes_gcm::aead::stream::{DecryptorBE32, EncryptorBE32};
use aes_gcm::aead::{Aead, KeyInit, Payload};
use aes_gcm::{Aes256Gcm, Nonce};
use base64::Engine;
use sha2::{Digest, Sha256};
use std::fs::{self, File};
use std::io::{self, BufReader, BufWriter, Read, Write};
use std::path::{Path, PathBuf};
use std::time::Duration;

/// Length of the raw backup key in bytes.
pub const KEY_LEN: usize = 32;
/// Length of the AES-GCM nonce in bytes.
pub const NONCE_LEN: usize = 12;
/// Magic prefix of a chunked encrypted backup file. New backup files written
/// by [`encrypt_file`] use this format.
pub const FILE_MAGIC: &[u8; 8] = b"TLENC003";
/// Magic prefix of an older whole-buffer encrypted backup file, still written
/// by [`encrypt_bytes`] for tests and still readable.
pub const LEGACY_FILE_MAGIC: &[u8; 8] = b"TLENC002";
/// Length of the random nonce prefix used by the STREAM construction (the
/// remaining 5 bytes of the AES-GCM nonce carry the chunk counter and the
/// last-chunk flag).
pub const STREAM_NONCE_PREFIX_LEN: usize = 7;
/// Plaintext bytes per chunk in a chunked encrypted backup file (1 MiB).
pub const STREAM_CHUNK_SIZE: usize = 1024 * 1024;
/// AES-GCM authentication tag length in bytes.
const TAG_LEN: usize = 16;
/// Fixed header of a chunked encrypted file: magic + nonce prefix + chunk size.
const STREAM_HEADER_LEN: usize = FILE_MAGIC.len() + STREAM_NONCE_PREFIX_LEN + 4;
/// Marker in the name of the temp file written while encrypting or decrypting.
const TEMP_MARKER: &str = ".tlenc-tmp-";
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
fn file_aad_for(magic: &[u8; 8], key: &BackupKey, relative_path: &str) -> Vec<u8> {
    let mut aad = Vec::with_capacity(magic.len() + 16 + relative_path.len());
    aad.extend_from_slice(magic);
    aad.extend_from_slice(key_id(key).as_bytes());
    aad.extend_from_slice(relative_path.as_bytes());
    aad
}

/// GCM additional data for a whole-buffer (`TLENC002`) backup file.
fn file_aad(key: &BackupKey, relative_path: &str) -> Vec<u8> {
    file_aad_for(LEGACY_FILE_MAGIC, key, relative_path)
}

fn cipher(key: &BackupKey) -> Result<Aes256Gcm, String> {
    Aes256Gcm::new_from_slice(key)
        .map_err(|error| format!("Could not initialize AES-256-GCM: {error}"))
}

/// Encrypts `plaintext`, returning magic + nonce + ciphertext. `relative_path`
/// is the file's backup-relative path (normalized with `/`) and is bound into
/// the GCM additional data. This whole-buffer format (`TLENC002`) is kept for
/// old backups and tests; new backup files use the chunked `TLENC003` format
/// written by [`encrypt_file`].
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
    let mut out = Vec::with_capacity(LEGACY_FILE_MAGIC.len() + NONCE_LEN + ciphertext.len());
    out.extend_from_slice(LEGACY_FILE_MAGIC);
    out.extend_from_slice(&nonce_bytes);
    out.extend_from_slice(&ciphertext);
    Ok(out)
}

/// Decrypts a whole encrypted backup file buffer for a file at
/// `relative_path`. Understands both the chunked `TLENC003` format written by
/// [`encrypt_file`] and the older whole-buffer `TLENC002` format written by
/// [`encrypt_bytes`]. A ciphertext moved to another path fails the tag.
pub fn decrypt_bytes(key: &BackupKey, relative_path: &str, data: &[u8]) -> Result<Vec<u8>, String> {
    if data.len() < LEGACY_FILE_MAGIC.len() {
        return Err("This backup file is not in the encrypted backup format.".to_string());
    }
    if &data[..FILE_MAGIC.len()] == FILE_MAGIC {
        let mut plaintext = Vec::new();
        decrypt_stream(
            key,
            relative_path,
            &mut &data[FILE_MAGIC.len()..],
            &mut plaintext,
            (data.len() - FILE_MAGIC.len()) as u64,
        )?;
        return Ok(plaintext);
    }
    if data.len() < LEGACY_FILE_MAGIC.len() + NONCE_LEN
        || &data[..LEGACY_FILE_MAGIC.len()] != LEGACY_FILE_MAGIC
    {
        return Err("This backup file is not in the encrypted backup format.".to_string());
    }
    let nonce =
        Nonce::from_slice(&data[LEGACY_FILE_MAGIC.len()..LEGACY_FILE_MAGIC.len() + NONCE_LEN]);
    let aad = file_aad(key, relative_path);
    cipher(key)?
        .decrypt(
            nonce,
            Payload {
                msg: &data[LEGACY_FILE_MAGIC.len() + NONCE_LEN..],
                aad: &aad,
            },
        )
        .map_err(|_| {
            "Backup decryption failed: the backup was changed or the key is wrong.".to_string()
        })
}

/// Builds a temp file path beside `path`. The temp file lives in the same
/// folder so the final rename stays on one filesystem.
fn temp_path(path: &Path) -> Result<PathBuf, String> {
    let name = path
        .file_name()
        .and_then(|name| name.to_str())
        .ok_or_else(|| format!("Could not build a temp name for {}.", path.display()))?;
    let suffix = hex(&random_bytes(8)?);
    Ok(path.with_file_name(format!("{name}{TEMP_MARKER}{suffix}")))
}

/// Tries a replace this many times on Windows before returning the error.
#[cfg(windows)]
const REPLACE_ATTEMPTS: u32 = 10;
/// First backoff between replace attempts on Windows.
#[cfg(windows)]
const REPLACE_INITIAL_DELAY: Duration = Duration::from_millis(50);
/// Longest backoff between replace attempts on Windows.
#[cfg(windows)]
const REPLACE_MAX_DELAY: Duration = Duration::from_millis(1000);

/// True for the two errors Windows reports while another process still holds
/// the destination open: "Access is denied" (5) and a sharing violation (32).
fn is_transient_replace_error(error: &io::Error) -> bool {
    error.kind() == io::ErrorKind::PermissionDenied
        || matches!(error.raw_os_error(), Some(5) | Some(32))
}

/// Replaces `dest` with `temp`, retrying the rename while Windows holds the
/// destination open right after it is written (antivirus or the search indexer
/// usually release it within a fraction of a second). Any other error, or the
/// last attempt, is returned exactly as the rename reported it.
fn replace_file_with(
    attempts: u32,
    initial_delay: Duration,
    max_delay: Duration,
    rename: &mut dyn FnMut(&Path, &Path) -> io::Result<()>,
    temp: &Path,
    dest: &Path,
) -> io::Result<()> {
    let mut delay = initial_delay;
    let mut remaining = attempts.max(1);
    loop {
        remaining -= 1;
        match rename(temp, dest) {
            Ok(()) => return Ok(()),
            Err(error) if remaining > 0 && is_transient_replace_error(&error) => {
                std::thread::sleep(delay);
                delay = (delay * 2).min(max_delay);
            }
            Err(error) => return Err(error),
        }
    }
}

/// Clears the Windows read-only attribute on `path` when it is set. The backup
/// copy inherits the source file's attributes through `fs::copy`, and Windows
/// refuses to replace a read-only destination with ERROR_ACCESS_DENIED. This
/// only ever runs on the copy inside the backup folder, never on the live file.
#[cfg(windows)]
fn clear_readonly_attribute(path: &Path) -> io::Result<()> {
    let mut permissions = fs::metadata(path)?.permissions();
    if permissions.readonly() {
        permissions.set_readonly(false);
        fs::set_permissions(path, permissions)?;
    }
    Ok(())
}

/// Replaces `dest` with `temp`. Windows retries the transient hold-open errors
/// with bounded backoff; every other host tries the rename once.
fn replace_file(temp: &Path, dest: &Path) -> io::Result<()> {
    #[cfg(windows)]
    {
        replace_file_with(
            REPLACE_ATTEMPTS,
            REPLACE_INITIAL_DELAY,
            REPLACE_MAX_DELAY,
            &mut |from, to| fs::rename(from, to),
            temp,
            dest,
        )
    }
    #[cfg(not(windows))]
    {
        replace_file_with(
            1,
            Duration::from_millis(50),
            Duration::from_millis(1000),
            &mut |from, to| fs::rename(from, to),
            temp,
            dest,
        )
    }
}

/// Reads until `buffer` is full or the reader ends, returning the bytes read.
fn fill_buffer(reader: &mut impl Read, buffer: &mut [u8]) -> Result<usize, String> {
    let mut filled = 0;
    while filled < buffer.len() {
        match reader.read(&mut buffer[filled..]) {
            Ok(0) => break,
            Ok(count) => filled += count,
            Err(error) if error.kind() == std::io::ErrorKind::Interrupted => continue,
            Err(error) => return Err(format!("Could not read a backup file: {error}")),
        }
    }
    Ok(filled)
}

fn stream_encrypt_error() -> String {
    "Could not encrypt a backup file.".to_string()
}

fn stream_decrypt_error() -> String {
    "Backup decryption failed: the backup was changed or the key is wrong.".to_string()
}

/// Writes `reader` to `writer` in the chunked `TLENC003` format, holding at
/// most one chunk in memory.
fn encrypt_stream(
    key: &BackupKey,
    relative_path: &str,
    reader: &mut impl Read,
    writer: &mut impl Write,
) -> Result<(), String> {
    let nonce_prefix = random_bytes(STREAM_NONCE_PREFIX_LEN)?;
    let aad = file_aad_for(FILE_MAGIC, key, relative_path);
    writer
        .write_all(FILE_MAGIC)
        .and_then(|()| writer.write_all(&nonce_prefix))
        .and_then(|()| writer.write_all(&(STREAM_CHUNK_SIZE as u32).to_be_bytes()))
        .map_err(|error| format!("Could not write an encrypted backup file: {error}"))?;
    let mut encryptor = EncryptorBE32::<Aes256Gcm>::new(
        GenericArray::from_slice(key),
        GenericArray::from_slice(&nonce_prefix),
    );
    // One extra byte tells a full chunk from the last chunk without a second
    // read pass.
    let mut buffer = vec![0_u8; STREAM_CHUNK_SIZE + 1];
    let mut filled = fill_buffer(reader, &mut buffer)?;
    loop {
        if filled <= STREAM_CHUNK_SIZE {
            let sealed = encryptor
                .encrypt_last(Payload {
                    msg: &buffer[..filled],
                    aad: &aad,
                })
                .map_err(|_| stream_encrypt_error())?;
            writer
                .write_all(&sealed)
                .map_err(|error| format!("Could not write an encrypted backup file: {error}"))?;
            return Ok(());
        }
        let sealed = encryptor
            .encrypt_next(Payload {
                msg: &buffer[..STREAM_CHUNK_SIZE],
                aad: &aad,
            })
            .map_err(|_| stream_encrypt_error())?;
        writer
            .write_all(&sealed)
            .map_err(|error| format!("Could not write an encrypted backup file: {error}"))?;
        buffer[0] = buffer[STREAM_CHUNK_SIZE];
        filled = 1 + fill_buffer(reader, &mut buffer[1..])?;
    }
}

/// Decrypts the rest of a chunked `TLENC003` file (the magic was already read)
/// into `writer`, holding at most one chunk in memory.
fn decrypt_stream(
    key: &BackupKey,
    relative_path: &str,
    reader: &mut impl Read,
    writer: &mut impl Write,
    remaining: u64,
) -> Result<(), String> {
    let mut header = [0_u8; STREAM_NONCE_PREFIX_LEN + 4];
    if remaining < header.len() as u64 {
        return Err(stream_decrypt_error());
    }
    reader
        .read_exact(&mut header)
        .map_err(|_| stream_decrypt_error())?;
    let nonce_prefix = &header[..STREAM_NONCE_PREFIX_LEN];
    let chunk_size =
        u32::from_be_bytes(header[STREAM_NONCE_PREFIX_LEN..].try_into().unwrap()) as usize;
    if chunk_size == 0 {
        return Err(stream_decrypt_error());
    }
    let aad = file_aad_for(FILE_MAGIC, key, relative_path);
    let mut decryptor = DecryptorBE32::<Aes256Gcm>::new(
        GenericArray::from_slice(key),
        GenericArray::from_slice(nonce_prefix),
    );
    let mut remaining = remaining - header.len() as u64;
    if remaining == 0 {
        return Err(stream_decrypt_error());
    }
    let mut buffer = vec![0_u8; chunk_size + TAG_LEN];
    while remaining > (chunk_size + TAG_LEN) as u64 {
        reader
            .read_exact(&mut buffer)
            .map_err(|_| stream_decrypt_error())?;
        let plaintext = decryptor
            .decrypt_next(Payload {
                msg: &buffer[..],
                aad: &aad,
            })
            .map_err(|_| stream_decrypt_error())?;
        writer
            .write_all(&plaintext)
            .map_err(|error| format!("Could not write a decrypted backup file: {error}"))?;
        remaining -= (chunk_size + TAG_LEN) as u64;
    }
    let last_len = remaining as usize;
    if last_len < TAG_LEN {
        return Err(stream_decrypt_error());
    }
    reader
        .read_exact(&mut buffer[..last_len])
        .map_err(|_| stream_decrypt_error())?;
    let plaintext = decryptor
        .decrypt_last(Payload {
            msg: &buffer[..last_len],
            aad: &aad,
        })
        .map_err(|_| stream_decrypt_error())?;
    writer
        .write_all(&plaintext)
        .map_err(|error| format!("Could not write a decrypted backup file: {error}"))
}

/// Replaces `path` with its encrypted form, binding it to `relative_path`.
/// The file is streamed in [`STREAM_CHUNK_SIZE`] chunks through a temp file in
/// the same folder, so a whole file is never held in memory.
pub fn encrypt_file(key: &BackupKey, relative_path: &str, path: &Path) -> Result<(), String> {
    let reader = File::open(path)
        .map_err(|error| format!("Could not read {} for encryption: {error}", path.display()))?;
    let mut reader = BufReader::with_capacity(STREAM_CHUNK_SIZE, reader);
    let temp = temp_path(path)?;
    let written = (|| -> Result<(), String> {
        let file = File::create(&temp).map_err(|error| {
            format!(
                "Could not write {} after encryption: {error}",
                path.display()
            )
        })?;
        let mut writer = BufWriter::new(file);
        encrypt_stream(key, relative_path, &mut reader, &mut writer)?;
        writer.flush().map_err(|error| {
            format!(
                "Could not write {} after encryption: {error}",
                path.display()
            )
        })?;
        writer.get_ref().sync_all().map_err(|error| {
            format!(
                "Could not write {} after encryption: {error}",
                path.display()
            )
        })
    })();
    if let Err(error) = written {
        let _ = fs::remove_file(&temp);
        return Err(error);
    }
    // Close the source before replacing it so the rename works on every host.
    drop(reader);
    // A read-only live file (Records activation marks city-work.json read-only)
    // is copied with that attribute, and Windows refuses to replace it.
    #[cfg(windows)]
    if let Err(error) = clear_readonly_attribute(path) {
        let _ = fs::remove_file(&temp);
        return Err(format!(
            "Could not replace {} after encryption: {error}",
            path.display()
        ));
    }
    replace_file(&temp, path).map_err(|error| {
        let _ = fs::remove_file(&temp);
        format!(
            "Could not replace {} after encryption: {error}",
            path.display()
        )
    })
}

/// Decrypts a file to a new path, requiring it to live at `relative_path`.
/// Chunked `TLENC003` files stream through a temp file beside `destination`;
/// old whole-buffer `TLENC002` files take the direct path. A failure leaves no
/// partial `destination`.
pub fn decrypt_file(
    key: &BackupKey,
    relative_path: &str,
    source: &Path,
    destination: &Path,
) -> Result<(), String> {
    let file = File::open(source).map_err(|error| {
        format!(
            "Could not read {} for decryption: {error}",
            source.display()
        )
    })?;
    let total_len = file
        .metadata()
        .map_err(|error| {
            format!(
                "Could not read {} for decryption: {error}",
                source.display()
            )
        })?
        .len();
    let mut reader = BufReader::with_capacity(STREAM_CHUNK_SIZE, file);
    if total_len < FILE_MAGIC.len() as u64 {
        return Err("This backup file is not in the encrypted backup format.".to_string());
    }
    let mut magic = [0_u8; 8];
    reader
        .read_exact(&mut magic)
        .map_err(|_| "This backup file is not in the encrypted backup format.".to_string())?;
    if &magic == LEGACY_FILE_MAGIC {
        let mut rest = Vec::new();
        reader.read_to_end(&mut rest).map_err(|error| {
            format!(
                "Could not read {} for decryption: {error}",
                source.display()
            )
        })?;
        let mut ciphertext = Vec::with_capacity(magic.len() + rest.len());
        ciphertext.extend_from_slice(&magic);
        ciphertext.extend_from_slice(&rest);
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
    } else if &magic == FILE_MAGIC {
        if let Some(parent) = destination.parent() {
            fs::create_dir_all(parent)
                .map_err(|error| format!("Could not create {}: {error}", parent.display()))?;
        }
        let temp = temp_path(destination)?;
        let written = (|| -> Result<(), String> {
            let out = File::create(&temp).map_err(|error| {
                format!(
                    "Could not write decrypted file {}: {error}",
                    destination.display()
                )
            })?;
            let mut writer = BufWriter::new(out);
            decrypt_stream(
                key,
                relative_path,
                &mut reader,
                &mut writer,
                total_len - FILE_MAGIC.len() as u64,
            )?;
            writer.flush().map_err(|error| {
                format!(
                    "Could not write decrypted file {}: {error}",
                    destination.display()
                )
            })?;
            writer.get_ref().sync_all().map_err(|error| {
                format!(
                    "Could not write decrypted file {}: {error}",
                    destination.display()
                )
            })
        })();
        if let Err(error) = written {
            let _ = fs::remove_file(&temp);
            return Err(error);
        }
        replace_file(&temp, destination).map_err(|error| {
            let _ = fs::remove_file(&temp);
            format!(
                "Could not write decrypted file {}: {error}",
                destination.display()
            )
        })
    } else {
        Err("This backup file is not in the encrypted backup format.".to_string())
    }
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

    /// Records activation marks the live `city-work.json` read-only. The backup
    /// copy inherits that attribute, so `encrypt_file` must still replace it.
    #[cfg(windows)]
    #[test]
    fn backup_crypto_encrypts_a_read_only_backup_copy() {
        let key = generate_key().expect("key");
        let dir = std::env::temp_dir().join(format!(
            "townlight-backup-crypto-readonly-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        let live = dir.join("city-work.json");
        let copy = dir.join("backup").join("city-work.json");
        fs::create_dir_all(copy.parent().expect("copy parent")).expect("backup dir");
        fs::write(&live, br#"{"schema_version":1}"#).expect("write live");
        let mut permissions = fs::metadata(&live).expect("live metadata").permissions();
        permissions.set_readonly(true);
        fs::set_permissions(&live, permissions).expect("mark live read-only");

        // The backup's copy step inherits the read-only attribute.
        fs::copy(&live, &copy).expect("copy");
        assert!(
            fs::metadata(&copy)
                .expect("copy metadata")
                .permissions()
                .readonly(),
            "the copied file must start read-only to reproduce the failure"
        );

        encrypt_file(&key, "Data/workflows/city-work.json", &copy).expect("encrypt read-only copy");
        assert!(
            !fs::metadata(&copy)
                .expect("copy metadata")
                .permissions()
                .readonly(),
            "the encrypted backup copy must no longer be read-only"
        );
        let restored = dir.join("restored.json");
        decrypt_file(&key, "Data/workflows/city-work.json", &copy, &restored).expect("decrypt");
        assert_eq!(
            fs::read(&restored).expect("plaintext"),
            br#"{"schema_version":1}"#
        );

        let mut permissions = fs::metadata(&live).expect("live metadata").permissions();
        permissions.set_readonly(false);
        fs::set_permissions(&live, permissions).expect("clear live read-only");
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

    #[test]
    fn backup_crypto_replace_retries_a_transient_hold_open() {
        let mut calls = 0;
        let mut rename = |_from: &Path, _to: &Path| {
            calls += 1;
            if calls <= 2 {
                Err(io::Error::from_raw_os_error(32))
            } else {
                Ok(())
            }
        };
        let result = replace_file_with(
            10,
            Duration::from_millis(1),
            Duration::from_millis(4),
            &mut rename,
            Path::new("temp"),
            Path::new("dest"),
        );
        assert!(result.is_ok());
        assert_eq!(calls, 3);
    }

    #[test]
    fn backup_crypto_replace_returns_the_error_after_the_limit() {
        let mut calls = 0;
        let mut rename = |_from: &Path, _to: &Path| {
            calls += 1;
            Err(io::Error::from_raw_os_error(5))
        };
        let error = replace_file_with(
            3,
            Duration::from_millis(1),
            Duration::from_millis(4),
            &mut rename,
            Path::new("temp"),
            Path::new("dest"),
        )
        .expect_err("persistent hold-open must fail");
        assert_eq!(error.raw_os_error(), Some(5));
        assert_eq!(calls, 3);
    }

    #[test]
    fn backup_crypto_replace_does_not_retry_other_errors() {
        let mut calls = 0;
        let mut rename = |_from: &Path, _to: &Path| {
            calls += 1;
            Err(io::Error::from(io::ErrorKind::NotFound))
        };
        let error = replace_file_with(
            10,
            Duration::from_millis(1),
            Duration::from_millis(4),
            &mut rename,
            Path::new("temp"),
            Path::new("dest"),
        )
        .expect_err("missing temp must fail");
        assert_eq!(error.kind(), io::ErrorKind::NotFound);
        assert_eq!(calls, 1);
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

    fn stream_test_dir(name: &str) -> PathBuf {
        let dir = std::env::temp_dir().join(format!(
            "townlight-backup-stream-{name}-{}",
            std::process::id()
        ));
        let _ = fs::remove_dir_all(&dir);
        fs::create_dir_all(&dir).expect("dir");
        dir
    }

    fn pattern_bytes(len: usize) -> Vec<u8> {
        (0..len).map(|index| (index % 251) as u8).collect()
    }

    fn temp_entries(dir: &Path) -> Vec<String> {
        fs::read_dir(dir)
            .expect("read dir")
            .map(|entry| {
                entry
                    .expect("entry")
                    .file_name()
                    .to_string_lossy()
                    .into_owned()
            })
            .filter(|name| name.contains(TEMP_MARKER))
            .collect()
    }

    fn assert_stream_failure(
        key: &BackupKey,
        relative_path: &str,
        bytes: &[u8],
        dir: &Path,
        tag: &str,
    ) {
        let source = dir.join(format!("{tag}-cipher.bin"));
        let destination = dir.join(format!("{tag}-restored.bin"));
        fs::write(&source, bytes).expect("write ciphertext");
        let error = decrypt_file(key, relative_path, &source, &destination)
            .expect_err("a damaged stream backup must fail");
        assert!(
            error.contains("changed or the key is wrong"),
            "unexpected error: {error}"
        );
        assert!(
            !destination.exists(),
            "a partial destination was left behind"
        );
        let leftovers = temp_entries(dir);
        assert!(
            leftovers.is_empty(),
            "temp files left behind: {leftovers:?}"
        );
    }

    /// Writes and encrypts a file of exactly two chunks, returning its bytes.
    fn encrypted_two_chunk_file(key: &BackupKey, dir: &Path, name: &str) -> Vec<u8> {
        let path = dir.join(name);
        fs::write(&path, pattern_bytes(STREAM_CHUNK_SIZE * 2)).expect("write");
        encrypt_file(key, name, &path).expect("encrypt");
        fs::read(&path).expect("read")
    }

    #[test]
    fn backup_stream_round_trips_sizes() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("sizes");
        let sizes = [
            0,
            1,
            STREAM_CHUNK_SIZE,
            STREAM_CHUNK_SIZE + 1,
            STREAM_CHUNK_SIZE * 7 / 2,
        ];
        for (index, size) in sizes.iter().enumerate() {
            let data = pattern_bytes(*size);
            let name = format!("file-{index}.bin");
            let source = dir.join(&name);
            let restored = dir.join(format!("restored-{index}.bin"));
            fs::write(&source, &data).expect("write");
            encrypt_file(&key, &name, &source).expect("encrypt");
            let ciphertext = fs::read(&source).expect("ciphertext");
            assert_eq!(&ciphertext[..FILE_MAGIC.len()], FILE_MAGIC);
            assert_ne!(&ciphertext[..], &data[..]);
            decrypt_file(&key, &name, &source, &restored).expect("decrypt");
            assert_eq!(fs::read(&restored).expect("plaintext"), data);
            assert!(
                temp_entries(&dir).is_empty(),
                "temp files left behind after a {size}-byte round trip"
            );
        }
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_decrypts_a_tlenc002_file() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("legacy");
        let data = b"legacy whole-buffer backup".repeat(500);
        let ciphertext = encrypt_bytes(&key, "Old/data.bin", &data).expect("encrypt");
        assert_eq!(&ciphertext[..LEGACY_FILE_MAGIC.len()], LEGACY_FILE_MAGIC);
        let source = dir.join("legacy.bin");
        let destination = dir.join("legacy-restored.bin");
        fs::write(&source, &ciphertext).expect("write");
        decrypt_file(&key, "Old/data.bin", &source, &destination).expect("decrypt");
        assert_eq!(fs::read(&destination).expect("plaintext"), data);
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_refuses_a_truncated_file() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("truncated");
        let bytes = encrypted_two_chunk_file(&key, &dir, "large.bin");
        let chunk_len = STREAM_CHUNK_SIZE + TAG_LEN;
        assert_eq!(bytes.len(), STREAM_HEADER_LEN + 2 * chunk_len);
        // Drop the last chunk but keep the full first one.
        let mut truncated = bytes.clone();
        truncated.truncate(STREAM_HEADER_LEN + chunk_len);
        assert_stream_failure(&key, "large.bin", &truncated, &dir, "truncated");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_refuses_a_flipped_byte_in_chunk_two() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("flipped");
        let mut bytes = encrypted_two_chunk_file(&key, &dir, "large.bin");
        let second_chunk = STREAM_HEADER_LEN + (STREAM_CHUNK_SIZE + TAG_LEN);
        bytes[second_chunk + 3] ^= 0x01;
        assert_stream_failure(&key, "large.bin", &bytes, &dir, "flipped");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_refuses_swapped_chunks() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("swapped");
        let mut bytes = encrypted_two_chunk_file(&key, &dir, "large.bin");
        let chunk_len = STREAM_CHUNK_SIZE + TAG_LEN;
        let first = bytes[STREAM_HEADER_LEN..STREAM_HEADER_LEN + chunk_len].to_vec();
        let second =
            bytes[STREAM_HEADER_LEN + chunk_len..STREAM_HEADER_LEN + 2 * chunk_len].to_vec();
        bytes[STREAM_HEADER_LEN..STREAM_HEADER_LEN + chunk_len].copy_from_slice(&second);
        bytes[STREAM_HEADER_LEN + chunk_len..STREAM_HEADER_LEN + 2 * chunk_len]
            .copy_from_slice(&first);
        assert_stream_failure(&key, "large.bin", &bytes, &dir, "swapped");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_refuses_a_different_relative_path() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("moved");
        let bytes = encrypted_two_chunk_file(&key, &dir, "large.bin");
        assert_stream_failure(&key, "elsewhere/large.bin", &bytes, &dir, "moved");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_refuses_a_wrong_key() {
        let key = generate_key().expect("key");
        let wrong = generate_key().expect("wrong key");
        let dir = stream_test_dir("wrong-key");
        let bytes = encrypted_two_chunk_file(&key, &dir, "large.bin");
        assert_stream_failure(&wrong, "large.bin", &bytes, &dir, "wrong-key");
        let _ = fs::remove_dir_all(&dir);
    }

    #[test]
    fn backup_stream_leaves_no_temp_file_after_success_or_failure() {
        let key = generate_key().expect("key");
        let dir = stream_test_dir("temp-cleanup");
        let source = dir.join("data.bin");
        let destination = dir.join("restored.bin");
        fs::write(&source, pattern_bytes(STREAM_CHUNK_SIZE + 7)).expect("write");
        assert!(temp_entries(&dir).is_empty());

        encrypt_file(&key, "data.bin", &source).expect("encrypt");
        assert!(
            temp_entries(&dir).is_empty(),
            "encryption left a temp file: {:?}",
            temp_entries(&dir)
        );

        decrypt_file(&key, "data.bin", &source, &destination).expect("decrypt");
        assert!(
            temp_entries(&dir).is_empty(),
            "decryption left a temp file: {:?}",
            temp_entries(&dir)
        );

        let wrong = generate_key().expect("wrong key");
        let failed = dir.join("failed.bin");
        decrypt_file(&wrong, "data.bin", &source, &failed).expect_err("wrong key must fail");
        assert!(!failed.exists(), "a partial destination was left behind");
        assert!(
            temp_entries(&dir).is_empty(),
            "a failed decryption left a temp file: {:?}",
            temp_entries(&dir)
        );
        let _ = fs::remove_dir_all(&dir);
    }
}
