"""
Azure FinOps Audit - Military-Grade Encryption Module
=====================================================
AES-256-GCM encryption with Argon2id key derivation.
All audit data is encrypted at rest. Only the passphrase holder can decrypt.
"""

import os
import json
import base64
import hashlib
import struct
import time
from pathlib import Path
from typing import Any, Optional


# ── Constants ───────────────────────────────────────────────────────────
SALT_SIZE = 32          # 256-bit salt
NONCE_SIZE = 12         # 96-bit nonce for AES-GCM
KEY_SIZE = 32           # 256-bit key
TAG_SIZE = 16           # 128-bit auth tag
ARGON2_TIME = 4         # Argon2 iterations
ARGON2_MEMORY = 256 * 1024  # 256 MB memory cost
ARGON2_PARALLEL = 2     # Parallelism
MAGIC_HEADER = b'AZFINOPS_V1'  # File format magic bytes


def _derive_key_argon2(passphrase: str, salt: bytes) -> bytes:
    """Derive encryption key using Argon2id via hashlib (Python 3.12+) or fallback."""
    try:
        # Python 3.12+ has native argon2
        import argon2
        from argon2.low_level import hash_secret_raw, Type
        key = hash_secret_raw(
            secret=passphrase.encode('utf-8'),
            salt=salt,
            time_cost=ARGON2_TIME,
            memory_cost=ARGON2_MEMORY,
            parallelism=ARGON2_PARALLEL,
            hash_len=KEY_SIZE,
            type=Type.ID
        )
        return key
    except ImportError:
        pass

    # Fallback: PBKDF2-HMAC-SHA512 with 600,000 iterations (OWASP recommended)
    key = hashlib.pbkdf2_hmac(
        'sha512',
        passphrase.encode('utf-8'),
        salt,
        iterations=600_000,
        dklen=KEY_SIZE
    )
    return key


def _aes_gcm_encrypt(key: bytes, plaintext: bytes) -> tuple:
    """AES-256-GCM encryption. Returns (nonce, ciphertext, tag)."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        nonce = os.urandom(NONCE_SIZE)
        aesgcm = AESGCM(key)
        ct_with_tag = aesgcm.encrypt(nonce, plaintext, None)
        # cryptography lib appends tag to ciphertext
        ciphertext = ct_with_tag[:-TAG_SIZE]
        tag = ct_with_tag[-TAG_SIZE:]
        return nonce, ciphertext, tag
    except ImportError:
        # Fallback to PyCryptodome
        from Crypto.Cipher import AES
        nonce = os.urandom(NONCE_SIZE)
        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        ciphertext, tag = cipher.encrypt_and_digest(plaintext)
        return nonce, ciphertext, tag


def _aes_gcm_decrypt(key: bytes, nonce: bytes, ciphertext: bytes, tag: bytes) -> bytes:
    """AES-256-GCM decryption with authentication."""
    try:
        from cryptography.hazmat.primitives.ciphers.aead import AESGCM
        aesgcm = AESGCM(key)
        ct_with_tag = ciphertext + tag
        return aesgcm.decrypt(nonce, ct_with_tag, None)
    except ImportError:
        from Crypto.Cipher import AES
        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        plaintext = cipher.decrypt_and_verify(ciphertext, tag)
        return plaintext


class SecureVault:
    """
    Encrypted storage vault for all audit data.
    
    File Format:
    [MAGIC_HEADER(11)] [VERSION(1)] [SALT(32)] [NONCE(12)] [TAG(16)] [CIPHERTEXT(variable)]
    
    All data is encrypted with AES-256-GCM.
    Key is derived from passphrase using Argon2id (or PBKDF2 fallback).
    """

    def __init__(self, passphrase: str):
        self._passphrase = passphrase
        self._salt = os.urandom(SALT_SIZE)
        self._key = _derive_key_argon2(passphrase, self._salt)
        # Verify key was derived
        self._key_fingerprint = hashlib.sha256(self._key).hexdigest()[:16]

    @property
    def key_fingerprint(self) -> str:
        return self._key_fingerprint

    def encrypt_data(self, data: Any) -> bytes:
        """Encrypt any JSON-serializable data. Returns encrypted bytes."""
        plaintext = json.dumps(data, default=str, ensure_ascii=False).encode('utf-8')
        nonce, ciphertext, tag = _aes_gcm_encrypt(self._key, plaintext)

        # Pack into binary format
        result = bytearray()
        result.extend(MAGIC_HEADER)
        result.extend(struct.pack('B', 1))  # Version 1
        result.extend(self._salt)
        result.extend(nonce)
        result.extend(tag)
        result.extend(ciphertext)
        return bytes(result)

    def decrypt_data(self, encrypted_bytes: bytes) -> Any:
        """Decrypt data. Returns original Python object."""
        offset = 0

        # Verify magic header
        magic = encrypted_bytes[offset:offset + len(MAGIC_HEADER)]
        offset += len(MAGIC_HEADER)
        if magic != MAGIC_HEADER:
            raise ValueError("Invalid file format - not an Azure FinOps encrypted file")

        # Version
        version = struct.unpack('B', encrypted_bytes[offset:offset + 1])[0]
        offset += 1
        if version != 1:
            raise ValueError(f"Unsupported format version: {version}")

        # Extract components
        salt = encrypted_bytes[offset:offset + SALT_SIZE]
        offset += SALT_SIZE
        nonce = encrypted_bytes[offset:offset + NONCE_SIZE]
        offset += NONCE_SIZE
        tag = encrypted_bytes[offset:offset + TAG_SIZE]
        offset += TAG_SIZE
        ciphertext = encrypted_bytes[offset:]

        # Re-derive key from stored salt
        key = _derive_key_argon2(self._passphrase, salt)
        plaintext = _aes_gcm_decrypt(key, nonce, ciphertext, tag)
        return json.loads(plaintext.decode('utf-8'))

    def encrypt_to_file(self, data: Any, filepath: str) -> str:
        """Encrypt data and write to file. Returns filepath."""
        encrypted = self.encrypt_data(data)
        filepath = Path(filepath)
        filepath.parent.mkdir(parents=True, exist_ok=True)
        filepath.write_bytes(encrypted)
        return str(filepath)

    def decrypt_from_file(self, filepath: str) -> Any:
        """Read and decrypt file. Returns original data."""
        encrypted = Path(filepath).read_bytes()
        return self.decrypt_data(encrypted)

    def encrypt_string(self, text: str) -> str:
        """Encrypt a string and return base64-encoded result."""
        encrypted = self.encrypt_data(text)
        return base64.b64encode(encrypted).decode('ascii')

    def decrypt_string(self, b64_text: str) -> str:
        """Decrypt a base64-encoded encrypted string."""
        encrypted = base64.b64decode(b64_text)
        return self.decrypt_data(encrypted)

    def secure_wipe(self):
        """Attempt to wipe key material from memory."""
        if self._key:
            # Overwrite key bytes (best effort in Python)
            key_array = bytearray(self._key)
            for i in range(len(key_array)):
                key_array[i] = 0
            self._key = bytes(key_array)
        self._passphrase = '\x00' * len(self._passphrase)


class SecureLogger:
    """Encrypted audit log. Every action is logged and encrypted."""

    def __init__(self, vault: SecureVault, log_dir: str):
        self._vault = vault
        self._log_dir = Path(log_dir)
        self._log_dir.mkdir(parents=True, exist_ok=True)
        self._entries = []

    def log(self, level: str, module: str, message: str, data: Any = None):
        entry = {
            'timestamp': time.strftime('%Y-%m-%dT%H:%M:%S%z'),
            'level': level,
            'module': module,
            'message': message,
            'data': data
        }
        self._entries.append(entry)

    def flush(self) -> str:
        """Encrypt and write log to file."""
        if not self._entries:
            return ""
        ts = time.strftime('%Y%m%d_%H%M%S')
        filepath = self._log_dir / f'audit_log_{ts}.enc'
        self._vault.encrypt_to_file(self._entries, str(filepath))
        count = len(self._entries)
        self._entries = []
        return str(filepath)
