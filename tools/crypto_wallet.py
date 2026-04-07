"""Crypto Wallet — Auto-create and manage ETH/USDC wallet with secure local keys."""

import os
import json
import hashlib
from pathlib import Path
from loguru import logger

from eth_account import Account
from cryptography.fernet import Fernet
import base64

WALLET_DIR = Path.home() / ".moneybot"
WALLET_FILE = WALLET_DIR / "wallet.enc"


def _derive_key() -> bytes:
    """Derive encryption key from machine identity."""
    import platform
    info = f"{platform.node()}-{platform.machine()}-{os.getlogin()}-moneybot-wallet"
    key_bytes = hashlib.sha256(info.encode()).digest()
    return base64.urlsafe_b64encode(key_bytes)


class CryptoWallet:
    """Self-managed ETH wallet. Private key encrypted locally."""

    def __init__(self):
        WALLET_DIR.mkdir(exist_ok=True)
        self.fernet = Fernet(_derive_key())
        self.address = None
        self._load_or_create()

    def _load_or_create(self):
        """Load existing wallet or create a new one."""
        if WALLET_FILE.exists():
            self._load()
        else:
            self._create()

    def _create(self):
        """Generate a brand new ETH wallet."""
        account = Account.create()
        wallet_data = {
            "address": account.address,
            "private_key_enc": self.fernet.encrypt(account.key.hex().encode()).decode(),
            "created_at": str(Path(WALLET_FILE)),
            "networks": {
                "ethereum": {"rpc": "https://eth.llamarpc.com", "chain_id": 1},
                "polygon": {"rpc": "https://polygon-rpc.com", "chain_id": 137},
                "base": {"rpc": "https://mainnet.base.org", "chain_id": 8453},
                "arbitrum": {"rpc": "https://arb1.arbitrum.io/rpc", "chain_id": 42161},
            },
        }

        with open(WALLET_FILE, "w") as f:
            json.dump(wallet_data, f, indent=2)
        os.chmod(WALLET_FILE, 0o600)

        self.address = account.address
        logger.info(f"New wallet created: {self.address}")

    def _load(self):
        """Load existing wallet."""
        with open(WALLET_FILE) as f:
            data = json.load(f)
        self.address = data["address"]
        logger.info(f"Wallet loaded: {self.address}")

    def get_private_key(self) -> str:
        """Decrypt and return private key (use carefully)."""
        with open(WALLET_FILE) as f:
            data = json.load(f)
        return self.fernet.decrypt(data["private_key_enc"].encode()).decode()

    def get_address(self) -> str:
        return self.address

    def get_info(self) -> dict:
        """Get wallet info without exposing private key."""
        with open(WALLET_FILE) as f:
            data = json.load(f)
        return {
            "address": data["address"],
            "networks": list(data.get("networks", {}).keys()),
            "deposit_address": data["address"],
            "explorer": f"https://etherscan.io/address/{data['address']}",
        }

    async def get_balances(self) -> dict:
        """Check balances across networks."""
        import httpx
        balances = {}

        with open(WALLET_FILE) as f:
            data = json.load(f)

        async with httpx.AsyncClient(timeout=10) as client:
            for network, info in data.get("networks", {}).items():
                try:
                    resp = await client.post(info["rpc"], json={
                        "jsonrpc": "2.0",
                        "method": "eth_getBalance",
                        "params": [self.address, "latest"],
                        "id": 1,
                    })
                    if resp.status_code == 200:
                        result = resp.json().get("result", "0x0")
                        balance_wei = int(result, 16)
                        balance_eth = balance_wei / 1e18
                        balances[network] = {
                            "native": balance_eth,
                            "native_symbol": "ETH" if network != "polygon" else "MATIC",
                        }
                except Exception as e:
                    balances[network] = {"native": 0, "error": str(e)}

        return balances

    def export_for_display(self) -> str:
        """Safe display string."""
        return f"Wallet: {self.address[:6]}...{self.address[-4:]}"
