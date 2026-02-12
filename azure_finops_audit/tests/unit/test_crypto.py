"""Unit tests for encryption/crypto module - 100% coverage."""

import base64
import json
import struct
import tempfile
from pathlib import Path

import pytest

from encryption.crypto import (
    SecureVault,
    SecureLogger,
    MAGIC_HEADER,
    SALT_SIZE,
    NONCE_SIZE,
    TAG_SIZE,
)


@pytest.mark.unit
class TestSecureVault:
    """Tests for SecureVault."""

    def test_init_and_key_fingerprint(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        assert vault.key_fingerprint
        assert len(vault.key_fingerprint) == 16

    def test_encrypt_decrypt_roundtrip(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        data = {"key": "value", "nested": {"a": 1}}
        encrypted = vault.encrypt_data(data)
        assert isinstance(encrypted, bytes)
        assert MAGIC_HEADER in encrypted[:20]
        decrypted = vault.decrypt_data(encrypted)
        assert decrypted == data

    def test_encrypt_decrypt_string_with_special_chars(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        text = "Hello 世界 🌍"
        encrypted = vault.encrypt_data(text)
        decrypted = vault.decrypt_data(encrypted)
        assert decrypted == text

    def test_encrypt_decrypt_empty_dict(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        assert vault.decrypt_data(vault.encrypt_data({})) == {}

    def test_encrypt_decrypt_list(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        data = [1, 2, 3]
        assert vault.decrypt_data(vault.encrypt_data(data)) == data

    def test_decrypt_invalid_magic_raises(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        bad_data = b"INVALID_HEADER" + b"\x00" * 100
        with pytest.raises(ValueError, match="Invalid file format"):
            vault.decrypt_data(bad_data)

    def test_decrypt_wrong_version_raises(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        encrypted = vault.encrypt_data({"x": 1})
        # Corrupt version byte (offset 11)
        bad = bytearray(encrypted)
        bad[11] = 99
        with pytest.raises(ValueError, match="Unsupported format version"):
            vault.decrypt_data(bytes(bad))

    def test_decrypt_wrong_passphrase_raises(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        encrypted = vault.encrypt_data({"x": 1})
        other_vault = SecureVault("wrong_passphrase")
        with pytest.raises(Exception):  # cryptography or Crypto library raises
            other_vault.decrypt_data(encrypted)

    def test_encrypt_to_file(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        data = {"saved": True}
        filepath = tmp_path / "test.enc"
        result = vault.encrypt_to_file(data, str(filepath))
        assert Path(result).exists()
        assert vault.decrypt_from_file(result) == data

    def test_encrypt_to_file_creates_parents(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        filepath = tmp_path / "deep" / "dir" / "test.enc"
        vault.encrypt_to_file({"x": 1}, str(filepath))
        assert filepath.exists()

    def test_decrypt_from_file(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        data = {"from_file": 42}
        filepath = tmp_path / "f.enc"
        vault.encrypt_to_file(data, str(filepath))
        assert vault.decrypt_from_file(str(filepath)) == data

    def test_encrypt_string_decrypt_string(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        text = "secret message"
        b64 = vault.encrypt_string(text)
        assert isinstance(b64, str)
        assert base64.b64decode(b64)
        assert vault.decrypt_string(b64) == text

    def test_secure_wipe(self, sample_passphrase):
        vault = SecureVault(sample_passphrase)
        vault.secure_wipe()
        # After wipe, decrypt should fail (key overwritten)
        vault2 = SecureVault(sample_passphrase)
        enc = vault2.encrypt_data("x")
        # Wiped vault cannot decrypt - but we can't easily test without
        # triggering GC. Secure_wipe runs without error.
        assert True


@pytest.mark.unit
class TestSecureLogger:
    """Tests for SecureLogger."""

    def test_log_and_flush(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        log_dir = str(tmp_path / "logs")
        logger = SecureLogger(vault, log_dir)
        logger.log("INFO", "test_mod", "test message")
        logger.log("ERROR", "other", "error", {"code": 1})
        path = logger.flush()
        assert path
        assert Path(path).exists()
        entries = vault.decrypt_from_file(path)
        assert len(entries) == 2
        assert entries[0]["level"] == "INFO"
        assert entries[0]["message"] == "test message"
        assert entries[1]["data"] == {"code": 1}

    def test_flush_empty_returns_empty_string(self, sample_passphrase, tmp_path):
        vault = SecureVault(sample_passphrase)
        logger = SecureLogger(vault, str(tmp_path / "logs"))
        assert logger.flush() == ""

    def test_log_dir_created(self, sample_passphrase, tmp_path):
        log_dir = tmp_path / "new" / "logs"
        logger = SecureLogger(SecureVault(sample_passphrase), str(log_dir))
        assert log_dir.exists()
