// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

/**
 * @title  DocumentRegistry
 * @notice Tamper-proof on-chain registry for government document verification.
 *
 * What is stored ON-CHAIN (public, immutable):
 *   • SHA-256 hash of the compressed document file
 *   • Application ID (opaque string — no PII)
 *   • Document type string
 *   • Verification status
 *   • Block timestamp
 *   • Officer address (if reviewed)
 *
 * What is stored OFF-CHAIN (private):
 *   • Actual document images / scans
 *   • OCR text, extracted fields, PII
 *
 * Design decisions:
 *   • Minimal gas cost — one SSTORE per document
 *   • Owner-gated writes (only the trusted backend address can record)
 *   • Public reads — citizens can independently verify their document hash
 *   • Events for off-chain indexing (The Graph, custom indexer)
 */
contract DocumentRegistry {

    // ─── Access control ────────────────────────────────────────────────────
    address public owner;
    mapping(address => bool) public authorisedRecorders;

    modifier onlyOwner() {
        require(msg.sender == owner, "Not owner");
        _;
    }

    modifier onlyAuthorised() {
        require(
            authorisedRecorders[msg.sender] || msg.sender == owner,
            "Not authorised recorder"
        );
        _;
    }

    // ─── Data structures ───────────────────────────────────────────────────
    struct DocumentRecord {
        string  applicationId;   // opaque application reference
        string  documentType;    // "aadhaar" | "pan" | etc.
        string  status;          // "passed" | "failed" | "flagged"
        uint256 timestamp;       // block.timestamp at recording
        address recordedBy;      // backend wallet address
        bool    exists;
        // Officer review (written in a second TX)
        string  officerDecision; // "approved" | "rejected" | ""
        address officerAddress;
        uint256 reviewedAt;
    }

    // documentHash → record
    mapping(bytes32 => DocumentRecord) private _records;

    // applicationId → list of document hashes (for cross-validation lookup)
    mapping(string => bytes32[]) private _applicationDocs;

    // ─── Events ────────────────────────────────────────────────────────────
    event DocumentRecorded(
        bytes32 indexed documentHash,
        string          applicationId,
        string          documentType,
        string          status,
        uint256         timestamp
    );

    event DocumentReviewed(
        bytes32 indexed documentHash,
        address indexed officer,
        string          decision,
        uint256         reviewedAt
    );

    event RecorderAdded(address indexed recorder);
    event RecorderRemoved(address indexed recorder);

    // ─── Constructor ───────────────────────────────────────────────────────
    constructor() {
        owner = msg.sender;
        authorisedRecorders[msg.sender] = true;
    }

    // ─── Write functions ───────────────────────────────────────────────────

    /**
     * @notice Record a document hash on-chain.
     * @param  documentHash  Hex string of SHA-256 hash, e.g. "0xabc123..."
     * @param  applicationId Opaque application ID from the portal
     * @param  documentType  Document category string
     * @param  status        AI verification result
     */
    function recordDocument(
        string calldata documentHash,
        string calldata applicationId,
        string calldata documentType,
        string calldata status
    ) external onlyAuthorised {
        bytes32 key = keccak256(bytes(documentHash));
        require(!_records[key].exists, "Document hash already recorded");

        _records[key] = DocumentRecord({
            applicationId:  applicationId,
            documentType:   documentType,
            status:         status,
            timestamp:      block.timestamp,
            recordedBy:     msg.sender,
            exists:         true,
            officerDecision:"",
            officerAddress: address(0),
            reviewedAt:     0
        });

        _applicationDocs[applicationId].push(key);

        emit DocumentRecorded(key, applicationId, documentType, status, block.timestamp);
    }

    /**
     * @notice Officer writes their final decision on-chain.
     */
    function reviewDocument(
        string calldata documentHash,
        string calldata decision
    ) external onlyAuthorised {
        bytes32 key = keccak256(bytes(documentHash));
        require(_records[key].exists, "Document not found");

        _records[key].officerDecision = decision;
        _records[key].officerAddress  = msg.sender;
        _records[key].reviewedAt      = block.timestamp;

        emit DocumentReviewed(key, msg.sender, decision, block.timestamp);
    }

    // ─── Read functions ────────────────────────────────────────────────────

    /**
     * @notice Retrieve a document record. Returns exists=false if not found.
     */
    function getDocument(string calldata documentHash)
        external
        view
        returns (
            string  memory applicationId,
            string  memory documentType,
            string  memory status,
            uint256        timestamp,
            bool           exists
        )
    {
        bytes32 key = keccak256(bytes(documentHash));
        DocumentRecord storage rec = _records[key];
        return (rec.applicationId, rec.documentType, rec.status, rec.timestamp, rec.exists);
    }

    /**
     * @notice Return all document hashes for an application.
     * Allows cross-validation: "does this app have an Aadhaar uploaded?"
     */
    function getApplicationDocs(string calldata applicationId)
        external
        view
        returns (bytes32[] memory)
    {
        return _applicationDocs[applicationId];
    }

    /**
     * @notice Get the full record including officer review.
     */
    function getFullRecord(string calldata documentHash)
        external
        view
        returns (DocumentRecord memory)
    {
        bytes32 key = keccak256(bytes(documentHash));
        return _records[key];
    }

    // ─── Admin ────────────────────────────────────────────────────────────

    function addRecorder(address recorder) external onlyOwner {
        authorisedRecorders[recorder] = true;
        emit RecorderAdded(recorder);
    }

    function removeRecorder(address recorder) external onlyOwner {
        authorisedRecorders[recorder] = false;
        emit RecorderRemoved(recorder);
    }

    function transferOwnership(address newOwner) external onlyOwner {
        require(newOwner != address(0), "Zero address");
        owner = newOwner;
    }
}
