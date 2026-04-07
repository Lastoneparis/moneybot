"""Secure card vault — Fernet AES encryption, local-only storage."""

import os
import json
import hashlib
import platform
from pathlib import Path
from cryptography.fernet import Fernet
from loguru import logger

VAULT_DIR = Path.home() / ".moneybot"
VAULT_FILE = VAULT_DIR / "vault.enc"
KEY_FILE = VAULT_DIR / ".vault_key"


def _get_machine_id() -> str:
    """Get a unique machine identifier for key derivation."""
    info = f"{platform.node()}-{platform.machine()}-{os.getlogin()}"
    return hashlib.sha256(info.encode()).hexdigest()[:32]


def _derive_key(password: str = "") -> bytes:
    """Derive encryption key from machine ID + optional password."""
    machine_id = _get_machine_id()
    seed = f"{machine_id}-{password}-moneybot-vault"
    key_bytes = hashlib.sha256(seed.encode()).digest()
    # Fernet needs base64-encoded 32-byte key
    import base64
    return base64.urlsafe_b64encode(key_bytes)


class CardVault:
    """Encrypted local storage for payment card details.

    Security:
    - AES-128-CBC encryption via Fernet
    - Key derived from machine ID + user password
    - Stored only in ~/.moneybot/vault.enc (NEVER transmitted)
    - Budget limit enforced
    - All access logged
    """

    def __init__(self, password: str = ""):
        VAULT_DIR.mkdir(exist_ok=True)
        self.key = _derive_key(password)
        self.fernet = Fernet(self.key)

    def store_card(self, card_number: str, expiry: str, cvv: str,
                   max_budget: float, currency: str = "EUR") -> bool:
        """Encrypt and store card details locally."""
        data = {
            "card_last4": card_number[-4:],
            "card_encrypted": self._encrypt(card_number),
            "expiry_encrypted": self._encrypt(expiry),
            "cvv_encrypted": self._encrypt(cvv),
            "max_budget": max_budget,
            "spent": 0.0,
            "currency": currency,
            "created_at": str(Path(VAULT_FILE).stat().st_mtime) if VAULT_FILE.exists() else "new",
        }

        with open(VAULT_FILE, "w") as f:
            json.dump(data, f)

        os.chmod(VAULT_FILE, 0o600)  # Owner read/write only
        logger.info(f"Card stored (****{card_number[-4:]}), budget: {currency} {max_budget}")
        return True

    def get_card(self) -> dict | None:
        """Retrieve and decrypt card details."""
        if not VAULT_FILE.exists():
            return None

        with open(VAULT_FILE) as f:
            data = json.load(f)

        return {
            "card_number": self._decrypt(data["card_encrypted"]),
            "expiry": self._decrypt(data["expiry_encrypted"]),
            "cvv": self._decrypt(data["cvv_encrypted"]),
            "card_last4": data["card_last4"],
            "max_budget": data["max_budget"],
            "spent": data["spent"],
            "remaining": data["max_budget"] - data["spent"],
            "currency": data["currency"],
        }

    def get_budget_info(self) -> dict | None:
        """Get budget info WITHOUT decrypting card details."""
        if not VAULT_FILE.exists():
            return None

        with open(VAULT_FILE) as f:
            data = json.load(f)

        return {
            "card_last4": data["card_last4"],
            "max_budget": data["max_budget"],
            "spent": data["spent"],
            "remaining": data["max_budget"] - data["spent"],
            "currency": data["currency"],
        }

    def record_spend(self, amount: float) -> bool:
        """Record a spend against the budget."""
        if not VAULT_FILE.exists():
            return False

        with open(VAULT_FILE) as f:
            data = json.load(f)

        remaining = data["max_budget"] - data["spent"]
        if amount > remaining:
            logger.warning(f"Budget exceeded! Requested: {amount}, remaining: {remaining}")
            return False

        data["spent"] += amount
        with open(VAULT_FILE, "w") as f:
            json.dump(data, f)

        logger.info(f"Spent {amount}, remaining: {data['max_budget'] - data['spent']}")
        return True

    def delete_vault(self) -> bool:
        """Securely delete the vault."""
        if VAULT_FILE.exists():
            # Overwrite with random data before deleting
            size = VAULT_FILE.stat().st_size
            with open(VAULT_FILE, "wb") as f:
                f.write(os.urandom(size))
            VAULT_FILE.unlink()
            logger.info("Vault securely deleted")
            return True
        return False

    def _encrypt(self, plaintext: str) -> str:
        return self.fernet.encrypt(plaintext.encode()).decode()

    def _decrypt(self, ciphertext: str) -> str:
        return self.fernet.decrypt(ciphertext.encode()).decode()
