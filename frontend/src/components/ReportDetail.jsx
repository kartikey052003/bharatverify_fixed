import { useState, useEffect } from "react";
import { fetchReport, submitReview, verifyRecord } from "../services/api";

const STATUS = {
  passed:  { text: "#15803d", bg: "linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%)", border: "#86efac", label: "Verified"      },
  flagged: { text: "#92400e", bg: "linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)", border: "#fcd34d", label: "Needs Review"  },
  failed:  { text: "#991b1b", bg: "linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)", border: "#fca5a5", label: "Not Verified"  },
};

const FIELD_LABELS = {
  name: "Full Name", dob: "Date of Birth", gender: "Gender",
  aadhaar_number: "Aadhaar Number", pan_number: "PAN Number",
  father_name: "Father's Name", annual_income: "Annual Income",
  caste: "Caste Category", district: "District", state: "State",
  pincode: "Pincode", certificate_number: "Certificate No.",
  issue_date: "Issue Date", vid_number: "Virtual ID",
};

export default function ReportDetail({ documentId, onBack }) {
  const [report,    setReport]    = useState(null);
  const [loading,   setLoading]   = useState(true);
  const [error,     setError]     = useState(null);
  const [decision,  setDecision]  = useState("");
  const [notes,     setNotes]     = useState("");
  const [saving,    setSaving]    = useState(false);
  const [done,      setDone]      = useState(false);
  const [verified,  setVerified]  = useState(null);
  const [checking,  setChecking]  = useState(false);

  useEffect(() => {
    fetchReport(documentId)
      .then(d => { setReport(d); setLoading(false); })
      .catch(e => { setError(e.message); setLoading(false); });
  }, [documentId]);

  const submitDecision = async () => {
    if (!decision) return;
    setSaving(true);
    try {
      await submitReview(documentId, { officerId: "OFFICER-001", decision, notes });
      setDone(true);
    } catch (e) { setError(e.message); }
    finally { setSaving(false); }
  };

  const checkRecord = async () => {
    setChecking(true);
    try {
      const d = await verifyRecord(report?.blockchain_proof?.document_hash);
      setVerified(d?.verified ?? false);
    } catch { setVerified(false); }
    finally { setChecking(false); }
  };

  if (loading) return (
    <Shell onBack={onBack}>
      {[1,2,3].map(i => <div key={i} style={{ height: 100, background: "#f3f4f6", borderRadius: 12, marginBottom: 12, animation: "shimmer 1.5s ease infinite" }} />)}
    </Shell>
  );

  if (error && !report) return (
    <Shell onBack={onBack}>
      <div style={{ padding: "12px 16px", background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 10, fontSize: 13, color: "#b91c1c" }}>
        ⚠ {error}
      </div>
    </Shell>
  );

  if (!report) return null;

  const { compression, extraction, validation, blockchain_proof, overall_status } = report;
  const s = STATUS[overall_status] || { text: "#6b7280", bg: "#f9fafb", border: "#e5e7eb", label: "Unknown" };
  const pct = Math.round((validation?.match_ratio || 0) * 100);
  const isFraud = overall_status === "failed" && validation?.match_ratio === 0;

  return (
    <Shell onBack={onBack}>

      {/* Header */}
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: 20, flexWrap: "wrap", gap: 10 }}>
        <div>
          <h2 style={{ fontSize: 20, fontWeight: 700, color: "#111", textTransform: "capitalize" }}>
            {report.document_type?.replace(/_/g, " ")}
          </h2>
          <p style={{ fontSize: 12, color: "#9ca3af", marginTop: 2, fontFamily: "monospace" }}>{report.document_id}</p>
        </div>
        <span style={{ fontSize: 12, fontWeight: 700, padding: "5px 12px", borderRadius: 20, background: s.bg, color: s.text, border: `1px solid ${s.border}` }}>
          {isFraud ? "🚨 Fraud Alert" : s.label}
        </span>
      </div>

      {/* Fraud warning */}
      {isFraud && (
        <div style={{ padding: "12px 16px", background: "#fef2f2", border: "1.5px solid #fca5a5", borderRadius: 10, fontSize: 13, color: "#991b1b", fontWeight: 500, marginBottom: 16 }}>
          ⚠ All details are mismatched. This may be a fraudulent document or the wrong document was submitted.
        </div>
      )}

      {/* Compression info */}
      <Section title="File Processing">
        <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: 10 }}>
          {[
            ["Original Size",  `${compression?.original_size_kb} KB`],
            ["After Compress", `${compression?.compressed_size_kb} KB`],
            ["Size Reduced",   `${compression?.compression_ratio}×`],
          ].map(([l,v]) => (
            <div key={l} style={{ textAlign: "center", padding: "12px 8px", background: "#f9fafb", borderRadius: 8 }}>
              <p style={{ fontSize: 11, color: "#9ca3af", marginBottom: 4 }}>{l}</p>
              <p style={{ fontSize: 16, fontWeight: 700, color: "#111" }}>{v}</p>
            </div>
          ))}
        </div>
      </Section>

      {/* Extracted details */}
      <Section title={`Details Read from Document`}>
        {Object.keys(extraction?.fields || {}).length === 0 ? (
          <p style={{ fontSize: 13, color: "#9ca3af" }}>No details could be extracted.</p>
        ) : (
          <table style={{ width: "100%", borderCollapse: "collapse", fontSize: 14 }}>
            <thead>
              <tr style={{ borderBottom: "1px solid #f3f4f6" }}>
                {["Field", "Value", "Confidence"].map(h => (
                  <th key={h} style={{ textAlign: "left", padding: "6px 0", fontSize: 11, color: "#9ca3af", fontWeight: 500 }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {Object.entries(extraction.fields).map(([k, v]) => (
                <tr key={k} style={{ borderBottom: "1px solid #f9fafb" }}>
                  <td style={{ padding: "9px 0", color: "#6b7280" }}>{FIELD_LABELS[k] || k.replace(/_/g, " ")}</td>
                  <td style={{ padding: "9px 8px", fontWeight: 600, color: "#111", fontFamily: k === "aadhaar_number" ? "monospace" : "inherit" }}>
                    {k === "aadhaar_number" ? v.value.replace(/(\d{4})(\d{4})(\d{4})/, "$1 XXXX $3") : v.value}
                  </td>
                  <td style={{ padding: "9px 0" }}>
                    <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
                      <div style={{ width: 48, height: 4, background: "#f3f4f6", borderRadius: 4, overflow: "hidden" }}>
                        <div style={{ height: "100%", width: `${Math.round(v.confidence*100)}%`, background: v.confidence >= 0.9 ? "#16a34a" : v.confidence >= 0.7 ? "#d97706" : "#dc2626", borderRadius: 4 }} />
                      </div>
                      <span style={{ fontSize: 11, color: "#9ca3af" }}>{Math.round(v.confidence*100)}%</span>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </Section>

      {/* Verification check */}
      <Section title="Verification Check">
        <div style={{ marginBottom: 12 }}>
          <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: 6 }}>
            <span style={{ fontSize: 13, color: "#6b7280" }}>Overall accuracy</span>
            <span style={{ fontSize: 15, fontWeight: 700, color: pct >= 85 ? "#16a34a" : pct >= 60 ? "#d97706" : "#dc2626" }}>
              {pct}%
            </span>
          </div>
          <div style={{ height: 8, background: "#f3f4f6", borderRadius: 4, overflow: "hidden" }}>
            <div style={{ height: "100%", width: `${pct}%`, borderRadius: 4, background: pct >= 85 ? "#16a34a" : pct >= 60 ? "#d97706" : "#dc2626", transition: "width 0.5s ease" }} />
          </div>
          <p style={{ fontSize: 11, color: "#9ca3af", marginTop: 6 }}>
            {validation?.matched_fields}/{validation?.total_fields} details matched with application form
          </p>
        </div>

        {(validation?.field_results || []).filter(f => !f.field.startsWith("completeness:")).map((fr, i) => (
          <div key={i} style={{ display: "flex", alignItems: "center", gap: 10, padding: "7px 0", borderBottom: "1px solid #f9fafb" }}>
            <span style={{ fontSize: 14, color: fr.status === "match" ? "#16a34a" : fr.status === "missing" ? "#9ca3af" : "#dc2626", flexShrink: 0 }}>
              {fr.status === "match" ? "✓" : fr.status === "missing" ? "–" : "✗"}
            </span>
            <span style={{ fontSize: 13, color: "#6b7280", textTransform: "capitalize", flex: 1 }}>
              {FIELD_LABELS[fr.field.split(":").pop()] || fr.field.replace(/[_:]/g, " ")}
            </span>
            <span style={{ fontSize: 13, fontWeight: 600, color: "#111" }}>{fr.extracted || "—"}</span>
          </div>
        ))}
      </Section>

      {/* Tamper-proof record */}
      <Section title="🔒 Tamper-Proof Record">
        <div style={{ background: "#0f172a", borderRadius: 10, padding: 14 }}>
          <p style={{ fontSize: 11, fontFamily: "monospace", color: "#94a3b8", wordBreak: "break-all", lineHeight: 1.7 }}>
            {blockchain_proof?.document_hash}
          </p>
        </div>
        <p style={{ fontSize: 12, color: "#9ca3af", marginTop: 8, lineHeight: 1.5 }}>
          This is the document's unique digital fingerprint. Stored permanently — if the document is altered even slightly, the fingerprint changes and fraud is instantly detected.
        </p>
        <button onClick={checkRecord} disabled={checking}
          style={{ marginTop: 10, fontSize: 12, padding: "6px 14px", border: "1.5px solid #e5e7eb", borderRadius: 8, background: "white", cursor: checking ? "not-allowed" : "pointer", color: "#374151" }}>
          {checking ? "Checking…" : "⛓ Verify This Record"}
        </button>
        {verified !== null && (
          <p style={{ marginTop: 8, fontSize: 12, color: verified ? "#16a34a" : "#dc2626" }}>
            {verified ? "✓ Record verified — document is authentic." : "✗ Record not found — may not be registered yet."}
          </p>
        )}
      </Section>

      {/* Officer Decision */}
      {!done && !report.officer_decision && (
        <Section title="Officer Decision">
          <div style={{ display: "flex", gap: 10, marginBottom: 12 }}>
            {["approved", "rejected"].map(d => (
              <button key={d} onClick={() => setDecision(d)}
                style={{
                  flex: 1, padding: "10px 0", borderRadius: 10,
                  fontWeight: 600, fontSize: 14, cursor: "pointer",
                  border: `2px solid ${decision === d ? (d === "approved" ? "#16a34a" : "#dc2626") : "#e5e7eb"}`,
                  background: decision === d ? (d === "approved" ? "#f0fdf4" : "#fef2f2") : "white",
                  color: decision === d ? (d === "approved" ? "#15803d" : "#991b1b") : "#6b7280",
                  transition: "all 0.15s",
                }}>
                {d === "approved" ? "✓ Approve" : "✗ Reject"}
              </button>
            ))}
          </div>
          <textarea rows={3} placeholder="Add notes (optional)…" value={notes}
            onChange={e => setNotes(e.target.value)}
            style={{ width: "100%", border: "1.5px solid #e5e7eb", borderRadius: 8, padding: "10px 12px", fontSize: 13, resize: "none", outline: "none" }}
          />
          <button onClick={submitDecision} disabled={!decision || saving}
            style={{
              marginTop: 10, width: "100%", padding: "11px",
              background: !decision || saving ? "#f3f4f6" : "linear-gradient(135deg, #f97316, #ea580c)",
              color: !decision || saving ? "#9ca3af" : "white",
              border: "none", borderRadius: 10, fontSize: 14, fontWeight: 600,
              cursor: !decision || saving ? "not-allowed" : "pointer",
            }}>
            {saving ? "Saving…" : "Submit Decision"}
          </button>
          {error && <p style={{ fontSize: 12, color: "#dc2626", marginTop: 8 }}>{error}</p>}
        </Section>
      )}

      {(done || report.officer_decision) && (
        <div style={{ padding: "12px 16px", background: "#f0fdf4", border: "1px solid #bbf7d0", borderRadius: 10, fontSize: 14, color: "#15803d", display: "flex", justifyContent: "space-between", alignItems: "center" }}>
          <span>✓ Decision: <strong>{report.officer_decision || decision}</strong></span>
          {done && <button onClick={onBack} style={{ fontSize: 12, color: "#15803d", background: "none", border: "none", cursor: "pointer", textDecoration: "underline" }}>Back to list</button>}
        </div>
      )}

      <style>{`
        @keyframes shimmer { 0%,100%{opacity:0.6} 50%{opacity:1} }
      `}</style>
    </Shell>
  );
}

function Shell({ onBack, children }) {
  return (
    <div style={{ maxWidth: 640, margin: "0 auto", padding: "0 20px" }}>
      <button onClick={onBack} style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 13, color: "#9ca3af", background: "none", border: "none", cursor: "pointer", marginBottom: 20 }}>
        ← Back to Dashboard
      </button>
      <div>{children}</div>
    </div>
  );
}

function Section({ title, children }) {
  return (
    <div style={{ background: "white", borderRadius: 14, padding: 18, marginBottom: 14, boxShadow: "0 1px 4px rgba(0,0,0,0.05)", border: "1px solid #f3f4f6" }}>
      <p style={{ fontSize: 12, fontWeight: 600, color: "#9ca3af", textTransform: "uppercase", letterSpacing: "0.05em", marginBottom: 14 }}>{title}</p>
      {children}
    </div>
  );
}
