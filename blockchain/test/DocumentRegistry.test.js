const { expect }  = require("chai");
const { ethers }  = require("hardhat");

describe("DocumentRegistry", function () {
  let registry, owner, recorder, stranger;

  beforeEach(async () => {
    [owner, recorder, stranger] = await ethers.getSigners();
    const Factory = await ethers.getContractFactory("DocumentRegistry");
    registry = await Factory.deploy();
    await registry.waitForDeployment();
  });

  // ─── Access control ────────────────────────────────────────────────────

  it("Owner is set on deploy", async () => {
    expect(await registry.owner()).to.equal(owner.address);
  });

  it("Owner can add a recorder", async () => {
    await registry.addRecorder(recorder.address);
    expect(await registry.authorisedRecorders(recorder.address)).to.be.true;
  });

  it("Stranger cannot record documents", async () => {
    await expect(
      registry.connect(stranger).recordDocument("0xabc", "APP-001", "aadhaar", "passed")
    ).to.be.revertedWith("Not authorised recorder");
  });

  // ─── Recording ─────────────────────────────────────────────────────────

  it("Owner can record a document", async () => {
    const hash = "0x" + "a".repeat(64);
    await expect(
      registry.recordDocument(hash, "APP-001", "aadhaar", "passed")
    ).to.emit(registry, "DocumentRecorded");
  });

  it("Cannot record the same hash twice", async () => {
    const hash = "0x" + "b".repeat(64);
    await registry.recordDocument(hash, "APP-001", "aadhaar", "passed");
    await expect(
      registry.recordDocument(hash, "APP-001", "aadhaar", "passed")
    ).to.be.revertedWith("Document hash already recorded");
  });

  it("Records correct metadata", async () => {
    const hash = "0x" + "c".repeat(64);
    await registry.recordDocument(hash, "APP-002", "pan", "flagged");
    const [appId, docType, status, ts, exists] = await registry.getDocument(hash);
    expect(appId).to.equal("APP-002");
    expect(docType).to.equal("pan");
    expect(status).to.equal("flagged");
    expect(exists).to.be.true;
    expect(ts).to.be.gt(0);
  });

  // ─── Non-existent ──────────────────────────────────────────────────────

  it("Returns exists=false for unknown hash", async () => {
    const [, , , , exists] = await registry.getDocument("0x" + "f".repeat(64));
    expect(exists).to.be.false;
  });

  // ─── Application index ─────────────────────────────────────────────────

  it("Indexes documents by applicationId", async () => {
    await registry.recordDocument("0x" + "d".repeat(64), "APP-003", "aadhaar", "passed");
    await registry.recordDocument("0x" + "e".repeat(64), "APP-003", "pan",     "passed");

    const docs = await registry.getApplicationDocs("APP-003");
    expect(docs.length).to.equal(2);
  });

  // ─── Officer review ────────────────────────────────────────────────────

  it("Officer can write review decision on-chain", async () => {
    const hash = "0x" + "a1".repeat(32);
    await registry.recordDocument(hash, "APP-004", "aadhaar", "passed");
    await expect(
      registry.reviewDocument(hash, "approved")
    ).to.emit(registry, "DocumentReviewed");

    const record = await registry.getFullRecord(hash);
    expect(record.officerDecision).to.equal("approved");
  });
});
