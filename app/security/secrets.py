"""Secure API key and credential storage using environment variables, Windows DPAPI, or Fernet."""

from __future__ import annotations

import base64
import ctypes
import ctypes.wintypes
import json
import os
import sys
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

from app.core.exceptions import AuthenticationError


def mask_secret(value: str | None) -> str:
    """Return a redacted representation safe for logs and UI status displays."""
    if not value:
        return "<not-set>"
    if len(value) <= 8:
        return "*" * len(value)
    return f"{value[:4]}...{value[-4:]}"


class _DataBlob(ctypes.Structure):
    _fields_ = [
        ("cbData", ctypes.wintypes.DWORD),
        ("pbData", ctypes.POINTER(ctypes.c_byte)),
    ]


def _dpapi_protect(plaintext: bytes) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("DPAPI is only available on Windows.")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(plaintext, len(plaintext))
    in_blob = _DataBlob(len(plaintext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DataBlob()
    if not crypt32.CryptProtectData(
        ctypes.byref(in_blob),
        "JARVIS_SECRET_VAULT",
        None,
        None,
        None,
        0x01,  # CRYPTPROTECT_UI_FORBIDDEN
        ctypes.byref(out_blob),
    ):
        raise OSError("Windows DPAPI CryptProtectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


def _dpapi_unprotect(ciphertext: bytes) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("DPAPI is only available on Windows.")
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    in_buf = ctypes.create_string_buffer(ciphertext, len(ciphertext))
    in_blob = _DataBlob(len(ciphertext), ctypes.cast(in_buf, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DataBlob()
    if not crypt32.CryptUnprotectData(
        ctypes.byref(in_blob),
        None,
        None,
        None,
        None,
        0x01,  # CRYPTPROTECT_UI_FORBIDDEN
        ctypes.byref(out_blob),
    ):
        raise OSError("Windows DPAPI CryptUnprotectData failed.")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)


class SecretManager:
    """Manages API keys without storing plain-text secrets in source or settings files.

    Precedence on read:
    1. Environment variables (including .env loaded at startup)
    2. Encrypted local vault (`data/secrets/vault.json`) protected with Windows DPAPI
       (or PBKDF2+Fernet if `JARVIS_VAULT_PASSPHRASE` is explicitly provided).
    """

    def __init__(self, vault_path: Path, passphrase: str | None = None) -> None:
        self._vault_path = vault_path
        self._passphrase = passphrase or os.environ.get("JARVIS_VAULT_PASSPHRASE")

    @property
    def vault_path(self) -> Path:
        return self._vault_path

    def _derive_fernet(self, salt: bytes) -> Fernet:
        if not self._passphrase:
            raise AuthenticationError("Vault passphrase is required when DPAPI is unavailable.")
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=480_000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(self._passphrase.encode("utf-8")))
        return Fernet(key)

    def _read_vault(self) -> dict[str, str]:
        if not self._vault_path.exists():
            return {}
        try:
            envelope = json.loads(self._vault_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise AuthenticationError(f"Failed to read secret vault: {exc}") from exc

        mode = envelope.get("mode")
        payload_b64 = envelope.get("payload", "")
        raw_bytes = base64.b64decode(payload_b64.encode("ascii"))

        if mode == "dpapi":
            try:
                decrypted = _dpapi_unprotect(raw_bytes)
            except OSError as exc:
                raise AuthenticationError(f"Failed to decrypt DPAPI vault: {exc}") from exc
        elif mode == "fernet":
            salt = base64.b64decode(envelope["salt"].encode("ascii"))
            try:
                decrypted = self._derive_fernet(salt).decrypt(raw_bytes)
            except InvalidToken as exc:
                raise AuthenticationError("Invalid vault passphrase.") from exc
        else:
            raise AuthenticationError(f"Unsupported vault encryption mode: {mode}")

        data = json.loads(decrypted.decode("utf-8"))
        return {str(k): str(v) for k, v in data.items()}

    def _write_vault(self, secrets: dict[str, str]) -> None:
        self._vault_path.parent.mkdir(parents=True, exist_ok=True)
        plaintext = json.dumps(secrets, ensure_ascii=False).encode("utf-8")

        if sys.platform == "win32" and not self._passphrase:
            encrypted = _dpapi_protect(plaintext)
            envelope = {
                "version": 1,
                "mode": "dpapi",
                "payload": base64.b64encode(encrypted).decode("ascii"),
            }
        else:
            salt = os.urandom(16)
            token = self._derive_fernet(salt).encrypt(plaintext)
            envelope = {
                "version": 1,
                "mode": "fernet",
                "salt": base64.b64encode(salt).decode("ascii"),
                "payload": base64.b64encode(token).decode("ascii"),
            }

        self._vault_path.write_text(json.dumps(envelope, indent=2), encoding="utf-8")

    def get_secret(self, name: str, *, env_aliases: tuple[str, ...] = ()) -> str | None:
        """Retrieve a secret from environment variables or the encrypted vault."""
        for key in (name, *env_aliases):
            env_val = os.environ.get(key)
            if env_val and env_val.strip():
                return env_val.strip()
        vault = self._read_vault()
        val = vault.get(name)
        return val.strip() if val else None

    def set_secret(self, name: str, value: str) -> None:
        """Encrypt and persist a secret in the local vault."""
        cleaned = value.strip()
        if not cleaned:
            raise AuthenticationError(f"Cannot store empty secret for '{name}'.")
        vault = self._read_vault()
        vault[name] = cleaned
        self._write_vault(vault)

    def delete_secret(self, name: str) -> bool:
        """Delete a secret from the local vault."""
        vault = self._read_vault()
        if name not in vault:
            return False
        del vault[name]
        self._write_vault(vault)
        return True

    def list_keys(self) -> list[str]:
        """List key names stored in the local encrypted vault (never returns values)."""
        return sorted(self._read_vault().keys())
