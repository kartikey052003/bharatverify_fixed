# Bharatverify_last
### Intelligent Document Processing & Upload Optimization Engine
**Apuni Sarkar — Bharatverify_last — Government Citizen Services Portal**

> Hackathon Beta · Full-Stack · AI + Blockchain

---

## Problem Statement

Government portals require citizens to upload identity documents (Aadhaar, PAN, Income/Caste/Domicile certificates). Two critical problems exist:

1. **Citizens upload 5MB+ files** — slow uploads, huge storage costs.
2. **Manual verification is slow** — officers visually inspect every document.

---

## What This System Does

| Step | What Happens | Technology |
|------|-------------|------------|
| Upload | Citizen uploads document (any size) | React + FastAPI |
| Compress | Auto-compressed to ≤200 KB, no user action needed | Pillow (JPEG binary search) |
| Preprocess | Deskew, denoise, CLAHE contrast normalisation | OpenCV |
| OCR | Extracts all text even from angled/poor-lit images | EasyOCR + PaddleOCR fallback |
| Extract | Structured fields: name, DOB, Aadhaar No, PAN, address… | Regex + heuristics |
| Validate | Cross-checks extracted fields vs. application metadata | RapidFuzz fuzzy matching |
| Blockchain | SHA-256 hash + status recorded immutably on-chain | Solidity + Hardhat + Web3.py |
| Report | Officer receives full structured verification report | React dashboard |

**What goes on-chain:** document hash, application ID, doc type, status, timestamp.
**What stays off-chain:** actual images, OCR text, PII fields (privacy-first design).

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     CITIZEN                                      │
│              React Upload Portal (port 5173)                    │
│    ┌──────────────────────────────────────────────────────┐     │
│    │  File drop → form metadata → POST /api/upload/document│     │
│    └────────────────────────┬─────────────────────────────┘     │
└─────────────────────────────│───────────────────────────────────┘
                              │ multipart/form-data
┌─────────────────────────────▼───────────────────────────────────┐
│                  FastAPI Backend (port 8000)                     │
│                                                                  │
│  1. Compression Engine     (Pillow — JPEG binary search)        │
│  2. Preprocessing Layer    (OpenCV — deskew, denoise, CLAHE)    │
│  3. OCR Engine             (EasyOCR → PaddleOCR fallback)       │
│  4. Field Extractor        (Regex patterns per doc type)        │
│  5. Cross-Validation       (RapidFuzz fuzzy matching)           │
│  6. Blockchain Proof       (Web3.py → Hardhat node)             │
│  7. Report Generator       (Pydantic → JSON)                    │
└──────────────────────┬──────────────────────────────────────────┘
                       │ Web3 JSON-RPC
┌──────────────────────▼──────────────────────────────────────────┐
│              Hardhat Local Node / Sepolia Testnet               │
│         DocumentRegistry.sol (Solidity 0.8.24)                  │
│   stores: hash, appId, docType, status, timestamp               │
└─────────────────────────────────────────────────────────────────┘
                       │ officer reads reports
┌──────────────────────▼──────────────────────────────────────────┐
│              Officer Dashboard (React, same app)                │
│   - Verification queue with status badges                       │
│   - Full report: extracted fields + confidence scores           │
│   - Blockchain hash verification button                         │
│   - Approve / Reject with notes                                 │
└─────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```
bharatverify_last/
├── frontend/
│   ├── src/
│   │   ├── components/
│   │   │   ├── UploadPortal.jsx      ← Citizen upload UI + drag & drop
│   │   │   ├── OfficerDashboard.jsx  ← Verification queue + stats
│   │   │   ├── ReportCard.jsx        ← Single report row in queue
│   │   │   └── ReportDetail.jsx      ← Full report + officer review
│   │   ├── services/
│   │   │   └── api.js                ← All API calls (single source of truth)
│   │   ├── App.jsx                   ← Tab navigation (Citizen / Officer)
│   │   ├── main.jsx                  ← React entry point
│   │   └── index.css                 ← Tailwind + custom keyframes
│   ├── index.html
│   ├── vite.config.js
│   ├── tailwind.config.js
│   └── package.json
│
├── backend/
│   ├── main.py                       ← FastAPI app, CORS, middleware, routers
│   ├── routers/
│   │   ├── upload.py                 ← POST /api/upload/document — full pipeline
│   │   └── verification.py          ← Officer dashboard API endpoints
│   ├── modules/
│   │   ├── compression.py            ← Pillow JPEG binary-search compression
│   │   ├── preprocessing.py          ← OpenCV deskew / denoise / CLAHE
│   │   ├── ocr_engine.py             ← EasyOCR + PaddleOCR fallback
│   │   ├── field_extractor.py        ← Regex field extraction per doc type
│   │   ├── validator.py              ← RapidFuzz cross-validation engine
│   │   └── blockchain.py             ← Web3.py → Hardhat/Sepolia
│   └── models/
│       └── schemas.py                ← All Pydantic schemas (shared contracts)
│
├── blockchain/
│   ├── contracts/
│   │   └── DocumentRegistry.sol      ← Tamper-proof hash registry
│   ├── scripts/
│   │   └── deploy.js                 ← Hardhat deployment script
│   ├── test/
│   │   └── DocumentRegistry.test.js  ← Hardhat/Chai unit tests
│   ├── hardhat.config.js
│   └── package.json
│
├── uploads/                          ← Runtime document storage (gitignored)
├── requirements.txt                  ← Python dependencies
├── .env.example                      ← Environment variable template
└── README.md
```

---

## Team Split — Who Works on What

| Teammate | Module | Files |
|----------|--------|-------|
| **A — Backend / AI** | Compression + Preprocessing + OCR | `modules/compression.py`, `modules/preprocessing.py`, `modules/ocr_engine.py` |
| **B — Backend / Validation** | Field extraction + Validation + Schemas | `modules/field_extractor.py`, `modules/validator.py`, `models/schemas.py` |
| **C — Frontend** | Citizen portal + Officer dashboard | `frontend/src/components/*`, `frontend/src/services/api.js` |
| **D — Blockchain** | Smart contract + deploy + Web3 integration | `blockchain/contracts/*`, `blockchain/scripts/*`, `modules/blockchain.py` |
| **E — Integration** | FastAPI routers + pipeline wiring | `backend/routers/*`, `backend/main.py` |

All modules communicate through `models/schemas.py` — teammates never break each other's contracts.

---

## Local Setup (Run Everything in 4 Terminals)

### Prerequisites
- Node.js 20+
- Python 3.10+
- Git

---

### Terminal 1 — Blockchain Node

```bash
cd blockchain
npm install
npx hardhat node
# Leave this running. Note the private keys printed — copy Account #0 key to .env
```

### Terminal 2 — Deploy Smart Contract

```bash
# In a new terminal (blockchain node must be running)
cd blockchain
npx hardhat run scripts/deploy.js --network localhost

# Output:
#   Contract deployed at: 0x5FbDB2315678afecb367f032d93F642f64180aa3
#   Deploy info written to deployed.json

# Copy the address — add to .env:
#   CONTRACT_ADDRESS=0x5FbDB2315678afecb367f032d93F642f64180aa3
```

### Terminal 3 — Python Backend

```bash
# From project root
cp .env.example .env
# Edit .env — paste CONTRACT_ADDRESS and DEPLOYER_PRIVATE_KEY

python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt

cd backend
uvicorn main:app --reload --port 8000
# API docs: http://localhost:8000/api/docs
```

### Terminal 4 — React Frontend

```bash
cd frontend
npm install
npm run dev
# Open: http://localhost:5173
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/upload/document` | Upload + full pipeline → returns VerificationReport |
| `GET`  | `/api/upload/status/{doc_id}` | Get report by document ID |
| `GET`  | `/api/verification/reports` | List all reports (officer queue) |
| `GET`  | `/api/verification/report/{id}` | Get full report for one document |
| `POST` | `/api/verification/report/{id}/review` | Officer submits approve/reject |
| `GET`  | `/api/verification/blockchain/{hash}` | Verify hash on-chain |
| `GET`  | `/api/verification/stats` | Dashboard statistics |
| `GET`  | `/api/health` | Health check |

---

## Smart Contract — Key Functions

```solidity
// Record a document hash (called by backend after processing)
recordDocument(string hash, string appId, string docType, string status)

// Officer writes final decision on-chain
reviewDocument(string hash, string decision)

// Anyone can verify a document hash
getDocument(string hash) → (appId, docType, status, timestamp, exists)

// Get all docs for an application
getApplicationDocs(string appId) → bytes32[]
```

---

## Deploy Smart Contract to Sepolia Testnet

```bash
# 1. Get Sepolia ETH from faucet: https://sepoliafaucet.com

# 2. Add to .env:
SEPOLIA_RPC_URL=https://sepolia.infura.io/v3/YOUR_KEY
DEPLOYER_PRIVATE_KEY=your_real_private_key

# 3. Deploy
cd blockchain
npx hardhat run scripts/deploy.js --network sepolia

# 4. Update backend .env with new CONTRACT_ADDRESS
```

---

## How Blockchain Is Used (Correctly)

**What we store on-chain:**
```
documentHash  = SHA-256("compressed_aadhaar_abc123.jpg")
applicationId = "APP-2024-00142"
documentType  = "aadhaar"
status        = "passed"
timestamp     = block.timestamp
```

**What we keep off-chain:**
- The actual image file (privacy)
- OCR extracted text (PII)
- Citizen personal data

**Why this matters:** Any officer or citizen can independently verify a document has not been tampered with — just recompute the hash and query the contract. The blockchain doesn't store any personal data, making it GDPR-compatible.

---

## Running Contract Tests

```bash
cd blockchain
npx hardhat test
# ✓ 8 tests pass — access control, recording, dedup, reviews, indexing
```

---

## Environment Variables Reference

| Variable | Where Used | Description |
|----------|-----------|-------------|
| `BLOCKCHAIN_RPC_URL` | backend | Hardhat node or Infura URL |
| `CONTRACT_ADDRESS` | backend | Deployed DocumentRegistry address |
| `DEPLOYER_PRIVATE_KEY` | backend | Wallet that signs transactions |
| `SEPOLIA_RPC_URL` | blockchain deploy | Infura/Alchemy Sepolia endpoint |
| `VITE_API_URL` | frontend | Backend URL (only if not using Vite proxy) |

---

## Notes for Judges

- **OCR works offline** — EasyOCR downloads models on first run (~400 MB), then works fully local.
- **Blockchain falls back gracefully** — if the Hardhat node is not running, the system stores an "offline" proof and continues. The full pipeline still works.
- **No API keys required** — entire system runs locally with free tooling.
- **Compression is automatic** — citizen uploads a 6 MB photo; it silently becomes 180 KB before OCR. Zero extra steps.
- **Deskew is robust** — tested up to ±25° rotation, common in phone-scanned documents.
