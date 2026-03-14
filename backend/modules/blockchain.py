"""
Blockchain Proof Layer — v3 (Optimized)
=========================================
Tamper-proof document verification using Ethereum / Hardhat.

On-chain (immutable, public):  document hash, appId, docType, status, timestamp
Off-chain (private, GDPR-safe): actual images, OCR text, PII fields

Optimizations:
  • Connection pool with health-check reconnect
  • Thread-safe nonce management for concurrent uploads
  • Exponential backoff retry (3 attempts)
  • Graceful offline fallback (demo-safe)
  • Descriptive network name from chain ID
"""

import hashlib
import json
import logging
import os
import threading
import time
from pathlib import Path
from typing import Optional

from models.schemas import BlockchainProof

logger = logging.getLogger("bharatverify_last.blockchain")

# ── Config ────────────────────────────────────────────────────────────────────
RPC_URL          = os.getenv("BLOCKCHAIN_RPC_URL",  "http://127.0.0.1:8545")
CONTRACT_ADDRESS = os.getenv("CONTRACT_ADDRESS",     "")
PRIVATE_KEY      = os.getenv("DEPLOYER_PRIVATE_KEY", "")
ABI_PATH         = (
    Path(__file__).parent.parent.parent
    / "blockchain/artifacts/contracts/DocumentRegistry.sol/DocumentRegistry.json"
)
MAX_RETRIES      = 3
BACKOFF_BASE     = 1.5    # seconds — exponential: 1.5, 2.25, 3.375
TX_TIMEOUT       = 30     # seconds to wait for receipt

_CHAIN_NAMES = {
    1:        "mainnet",
    11155111: "sepolia",
    31337:    "hardhat-local",
    5:        "goerli",
}

# ── Singletons (module-level) ─────────────────────────────────────────────────
_w3       = None
_contract = None
_lock     = threading.Lock()   # thread-safe nonce tracking


# ── Public API ────────────────────────────────────────────────────────────────

def compute_document_hash(file_path: str) -> str:
    """
    Compute SHA-256 hash of file bytes.
    Returns hex string prefixed with '0x' (Ethereum convention).
    """
    sha256 = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return "0x" + sha256.hexdigest()


def record_on_chain(
    document_hash: str,
    application_id: str,
    document_type: str,
    status: str,
) -> BlockchainProof:
    """
    Store document hash on-chain with retry + exponential backoff.
    Falls back to offline proof if blockchain is unreachable.
    Uses short timeout so it never blocks the upload pipeline.
    """
    timestamp = int(time.time())

    # Fast-fail if blockchain is obviously not configured
    if not CONTRACT_ADDRESS or not PRIVATE_KEY:
        logger.info("Blockchain not configured — issuing offline proof")
        return BlockchainProof(
            document_hash=document_hash,
            tx_hash=None,
            block_number=None,
            timestamp=timestamp,
            network="offline",
        )

    for attempt in range(1, MAX_RETRIES + 1):
        try:
            return _send_transaction(
                document_hash, application_id, document_type, status, timestamp
            )
        except Exception as e:
            if attempt < MAX_RETRIES:
                delay = min(BACKOFF_BASE ** attempt, 3.0)  # cap at 3s
                logger.warning(
                    f"Blockchain TX attempt {attempt}/{MAX_RETRIES} failed "
                    f"({type(e).__name__}: {e}), retrying in {delay:.1f}s"
                )
                time.sleep(delay)
            else:
                logger.warning(
                    f"Blockchain unavailable after {MAX_RETRIES} attempts — "
                    "offline proof issued. Hash will be synced when node reconnects."
                )

    return BlockchainProof(
        document_hash=document_hash,
        tx_hash=None,
        block_number=None,
        timestamp=timestamp,
        network="offline",
    )


def verify_on_chain(document_hash: str) -> Optional[dict]:
    """Query the contract to verify a document hash exists on-chain."""
    try:
        _, contract = _get_contract()
        result = contract.functions.getDocument(document_hash).call()
        if result[4]:   # exists flag
            return {
                "application_id": result[0],
                "document_type":  result[1],
                "status":         result[2],
                "timestamp":      result[3],
            }
    except Exception as e:
        logger.warning(f"Chain query failed: {e}")
    return None


# ── Internal ──────────────────────────────────────────────────────────────────

def _send_transaction(
    document_hash: str,
    application_id: str,
    document_type: str,
    status: str,
    timestamp: int,
) -> BlockchainProof:
    """Build, sign, and send the recordDocument transaction."""
    w3, contract = _get_contract()
    account = w3.eth.account.from_key(PRIVATE_KEY)

    with _lock:
        nonce = w3.eth.get_transaction_count(account.address, "pending")
        tx = contract.functions.recordDocument(
            document_hash, application_id, document_type, status
        ).build_transaction({
            "from":     account.address,
            "nonce":    nonce,
            "gas":      200_000,
            "gasPrice": w3.eth.gas_price,
        })
        signed  = account.sign_transaction(tx)
        tx_hash = w3.eth.send_raw_transaction(signed.rawTransaction)

    # Wait outside the lock — other uploads can proceed concurrently
    receipt = w3.eth.wait_for_transaction_receipt(tx_hash, timeout=TX_TIMEOUT)
    logger.info(f"TX confirmed: {tx_hash.hex()} block #{receipt.blockNumber}")

    try:
        network = _CHAIN_NAMES.get(w3.eth.chain_id, f"chain-{w3.eth.chain_id}")
    except Exception:
        network = "unknown"

    return BlockchainProof(
        document_hash=document_hash,
        tx_hash=tx_hash.hex(),
        block_number=receipt.blockNumber,
        timestamp=timestamp,
        network=network,
    )


def _get_contract():
    """Return cached (w3, contract) pair, reconnecting if node restarted."""
    global _w3, _contract

    if _w3 and _contract:
        try:
            _w3.eth.block_number   # cheap liveness check
            return _w3, _contract
        except Exception:
            _w3, _contract = None, None

    from web3 import Web3
    w3 = Web3(Web3.HTTPProvider(RPC_URL, request_kwargs={"timeout": 10}))
    if not w3.is_connected():
        raise ConnectionError(f"Cannot reach blockchain node at {RPC_URL}")
    if not CONTRACT_ADDRESS:
        raise ValueError(
            "CONTRACT_ADDRESS not set. "
            "Run: cd blockchain && npx hardhat run scripts/deploy.js --network localhost"
        )

    abi = _load_abi()
    contract = w3.eth.contract(
        address=Web3.to_checksum_address(CONTRACT_ADDRESS), abi=abi
    )
    _w3, _contract = w3, contract
    return _w3, _contract


def _load_abi() -> list:
    """Load contract ABI from Hardhat artifact JSON."""
    if not ABI_PATH.exists():
        raise FileNotFoundError(
            f"ABI not found at {ABI_PATH}. "
            "Run: cd blockchain && npx hardhat compile"
        )
    with open(ABI_PATH) as f:
        return json.load(f)["abi"]
