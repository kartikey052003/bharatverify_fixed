import { useState, useRef, useCallback, useEffect } from "react";
import { uploadDocument } from "../services/api";

const DOC_TYPES = [
  { value: "auto", label: "Auto Detect" },
  { value: "aadhaar", label:"Aadhaar Card" },
  { value: "pan", label: "PAN Card" },
  { value: "income_certificate", label: "Income Certificate" },
  { value: "domicile", label: "Domicile Certificate" },
  { value: "caste_certificate", label: "Caste Certificate" },
];

const STEPS = [
  "Compressing document…",
  "Reading text from image…",
  "Extracting details…",
  "Verifying information…",
  "Creating secure record…",
  "Generating report…",
];

const STATUS = {
  passed: { bg: "#f0fdf4", border: "#bbf7d0", text: "#15803d", badge: "#dcfce7", badgeText: "#16a34a", icon: "✓", label: "Verified" },
  flagged: { bg: "#fffbeb", border: "#fde68a", text: "#92400e", badge: "#fef3c7", badgeText: "#d97706", icon: "⚠", label: "Needs Review" },
  failed: { bg: "#fef2f2", border: "#fecaca", text: "#991b1b", badge: "#fee2e2", badgeText: "#dc2626", icon: "✗", label: "Not Verified" },
};

export default function UploadPortal() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState(null);
  const [drag, setDrag] = useState(false);
  const [loading, setLoading] = useState(false);
  const [step, setStep] = useState(0);
  const [uploadPct, setUploadPct] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState(null);
  const [form, setForm] = useState({
    applicationId: "",
    documentTypeHint: "auto",
    applicantName: "",
    applicantDob: "",
    applicantFather: "",
    applicantState: "",
    applicantDistrict: "",
  });
  const fileRef = useRef(null);
  const timerRef = useRef(null);

  useEffect(() => {
    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const pickFile = (f) => {
    if (!f) return;
    setFile(f);
    setError(null);
    setResult(null);
    if (f.type.startsWith("image/")) {
      const r = new FileReader();
      r.onload = (e) => setPreview(e.target.result);
      r.readAsDataURL(f);
    } else {
      setPreview(null);
    }
  };

  const onDrop = useCallback((e) => {
    e.preventDefault();
    setDrag(false);
    pickFile(e.dataTransfer.files[0]);
  }, []);

  const startSteps = () => {
    let i = 0;
    if (timerRef.current) clearInterval(timerRef.current);
    timerRef.current = setInterval(() => {
      i += 1;
      if (i >= STEPS.length - 1) {
        clearInterval(timerRef.current);
        timerRef.current = null;
      }
      setStep(Math.min(i, STEPS.length - 1));
    }, 1800);
  };

  const stopSteps = () => {
    if (timerRef.current) {
      clearInterval(timerRef.current);
      timerRef.current = null;
    }
  };

  const submit = async (e) => {
    e.preventDefault();
    if (!file) return setError("Please select a document to upload.");
    if (!form.applicationId.trim()) return setError("Application ID is required.");

    setLoading(true);
    setError(null);
    setResult(null);
    setStep(0);
    setUploadPct(0);
    startSteps();

    try {
      const data = await uploadDocument(file, form, (pct) => setUploadPct(pct));
      stopSteps();
      setResult(data);
    } catch (err) {
      stopSteps();
      const raw = err?.detail || err?.message || err?.error || "";
      if (raw.includes("fetch") || raw.includes("Network")) {
        setError("Cannot reach the server. Please make sure the backend is running.");
      } else if (raw.includes("PDF")) {
        setError("Could not read this PDF. Try uploading as JPG or PNG instead.");
      } else {
        setError(raw || "Something went wrong. Please try again.");
      }
    } finally {
      setLoading(false);
    }
  };

  const reset = () => {
    setFile(null);
    setPreview(null);
    setResult(null);
    setError(null);
    setStep(0);
    setUploadPct(0);
  };

  const S = result && STATUS[result.status];

  return (
    <div style={{ maxWidth: 520, margin: "0 auto", padding: "0 20px" }}>
      <div style={{ textAlign: "center", marginBottom: 36 }}>
        <span
          style={{
            display: "inline-flex",
            alignItems: "center",
            gap: 7,
            background: "linear-gradient(135deg, #fff5ed 0%, #fef3c7 100%)",
            border: "1.5px solid #f97316",
            borderRadius: 24,
            padding: "6px 16px",
            fontSize: 12,
            color: "#b45309",
            fontWeight: 600,
            marginBottom: 14,
          }}
        >
          <span
            style={{
              width: 7,
              height: 7,
              background: "#f97316",
              borderRadius: "50%",
              display: "inline-block",
            }}
          />
          Upload & Verify Now
        </span>
        <h1
          style={{
            fontSize: 28,
            fontWeight: 800,
            color: "#0f172a",
            letterSpacing: "-0.6px",
            marginTop: 8,
          }}
        >
          Secure Document Upload
        </h1>
        <p
          style={{
            fontSize: 15,
            color: "#64748b",
            marginTop: 8,
            maxWidth: 480,
            margin: "12px auto 0",
          }}
        >
          Fast, secure AI-powered verification with encrypted blockchain proof
        </p>
      </div>

      {!result && (
        <form onSubmit={submit}>
          <Card>
            <div style={{ marginBottom: 16 }}>
              <Label required>Application ID</Label>
              <Input
                placeholder="e.g. APP-2024-00142"
                value={form.applicationId}
                onChange={(v) => setForm((f) => ({ ...f, applicationId: v }))}
              />
            </div>

            <div style={{ marginBottom: 20 }}>
              <Label>Document Type</Label>
              <select
                value={form.documentTypeHint}
                onChange={(e) =>
                  setForm((f) => ({ ...f, documentTypeHint: e.target.value }))
                }
                style={{
                  width: "100%",
                  padding: "9px 12px",
                  border: "1.5px solid #e5e7eb",
                  borderRadius: 8,
                  fontSize: 14,
                  outline: "none",
                  transition: "border 0.15s",
                  background: "white",
                }}
              >
                {DOC_TYPES.map((d) => (
                  <option key={d.value} value={d.value}>
                    {d.label}
                  </option>
                ))}
              </select>
            </div>

            <details style={{ marginBottom: 20 }}>
              <summary
                style={{
                  fontSize: 13,
                  color: "#888",
                  cursor: "pointer",
                  userSelect: "none",
                  padding: "8px 0",
                }}
              >
                + Add applicant details{" "}
                <span style={{ color: "#bbb" }}>(improves accuracy)</span>
              </summary>
              <div
                style={{
                  display: "grid",
                  gridTemplateColumns: "1fr 1fr",
                  gap: 10,
                  marginTop: 12,
                }}
              >
                {[
                  ["applicantName", "Full Name", "text"],
                  ["applicantDob", "Date of Birth", "date"],
                  ["applicantFather", "Father's Name", "text"],
                  ["applicantState", "State", "text"],
                  ["applicantDistrict", "District", "text"],
                ].map(([k, lbl, t]) => (
                  <div key={k}>
                    <Label style={{ fontSize: 11 }}>{lbl}</Label>
                    <Input
                      type={t}
                      placeholder={lbl}
                      value={form[k]}
                      onChange={(v) =>
                        setForm((f) => ({ ...f, [k]: v }))
                      }
                      style={{ fontSize: 12, padding: "7px 10px" }}
                    />
                  </div>
                ))}
              </div>
            </details>

            <div
              onClick={() => fileRef.current.click()}
              onDrop={onDrop}
              onDragOver={(e) => {
                e.preventDefault();
                setDrag(true);
              }}
              onDragLeave={() => setDrag(false)}
              style={{
                border: `2.5px dashed ${
                  drag ? "#FF6B35" : file ? "#10b981" : "#cbd5e1"
                }`,
                borderRadius: 16,
                padding: 32,
                textAlign: "center",
                cursor: "pointer",
                background: drag ? "#fff7ed" : file ? "#f0fdf4" : "#f8fafc",
                transition: "all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1)",
                transform: drag ? "scale(1.02)" : "scale(1)",
              }}
            >
              <input
                ref={fileRef}
                type="file"
                accept="image/*,application/pdf"
                style={{ display: "none" }}
                onChange={(e) => pickFile(e.target.files[0])}
              />

              {preview ? (
                <div>
                  <img
                    src={preview}
                    alt="preview"
                    style={{
                      maxHeight: 120,
                      borderRadius: 8,
                      boxShadow: "0 2px 8px rgba(0,0,0,0.1)",
                      marginBottom: 8,
                    }}
                  />
                  <p style={{ fontSize: 12, color: "#6b7280" }}>
                    {file.name} · {(file.size / 1024).toFixed(0)} KB
                  </p>
                  <p style={{ fontSize: 11, color: "#f97316", marginTop: 4 }}>
                    Click to change
                  </p>
                </div>
              ) : file ? (
                <div>
                  <div style={{ fontSize: 32, marginBottom: 6 }}>📄</div>
                  <p style={{ fontWeight: 600, color: "#374151", fontSize: 14 }}>
                    {file.name}
                  </p>
                  <p style={{ fontSize: 12, color: "#9ca3af", marginTop: 2 }}>
                    {(file.size / 1024).toFixed(0)} KB · Click to change
                  </p>
                </div>
              ) : (
                <div>
                  <div style={{ fontSize: 36, marginBottom: 8 }}>📁</div>
                  <p
                    style={{
                      fontWeight: 600,
                      color: "#374151",
                      fontSize: 15,
                    }}
                  >
                    Drop your document here
                  </p>
                  <p style={{ fontSize: 12, color: "#9ca3af", marginTop: 4 }}>
                    JPG · PNG · PDF · up to 20 MB
                  </p>
                </div>
              )}
            </div>

            {loading && (
              <div style={{ marginTop: 16 }}>
                <div
                  style={{
                    display: "flex",
                    justifyContent: "space-between",
                    marginBottom: 6,
                  }}
                >
                  <span style={{ fontSize: 13, color: "#6b7280" }}>
                    {STEPS[Math.min(step, STEPS.length - 1)]}
                  </span>
                  <span style={{ fontSize: 12, color: "#9ca3af" }}>
                    Step {step + 1}/{STEPS.length}
                  </span>
                </div>
                <div
                  style={{
                    height: 4,
                    background: "#f3f4f6",
                    borderRadius: 4,
                    overflow: "hidden",
                  }}
                >
                  <div
                    style={{
                      height: "100%",
                      borderRadius: 4,
                      background: "linear-gradient(90deg, #f97316, #fb923c)",
                      width: `${((step + 1) / STEPS.length) * 100}%`,
                      transition: "width 0.5s ease",
                    }}
                  />
                </div>
              </div>
            )}

            {error && (
              <div
                style={{
                  marginTop: 12,
                  padding: "10px 14px",
                  background: "#fef2f2",
                  border: "1px solid #fecaca",
                  borderRadius: 8,
                  fontSize: 13,
                  color: "#b91c1c",
                }}
              >
                ⚠ {error}
              </div>
            )}

            <button
              type="submit"
              disabled={loading || !file}
              style={{
                marginTop: 20,
                width: "100%",
                padding: "14px 16px",
                background:
                  loading || !file
                    ? "#f1f5f9"
                    : "linear-gradient(135deg, #FF6B35 0%, #FF8C42 100%)",
                color: loading || !file ? "#94a3b8" : "white",
                border: "none",
                borderRadius: 12,
                fontSize: 15,
                fontWeight: 700,
                cursor: loading || !file ? "not-allowed" : "pointer",
                transition: "all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1)",
                boxShadow:
                  loading || !file
                    ? "none"
                    : "0 8px 24px rgba(255,107,53,0.35)",
              }}
              onMouseEnter={(e) => {
                if (!loading && file) {
                  e.target.style.transform = "scale(1.02)";
                  e.target.style.boxShadow = "0 12px 32px rgba(255,107,53,0.45)";
                }
              }}
              onMouseLeave={(e) => {
                e.target.style.transform = "scale(1)";
                e.target.style.boxShadow = "0 8px 24px rgba(255,107,53,0.35)";
              }}
            >
              {loading ? "Verifying…" : "Verify Document"}
            </button>
          </Card>
        </form>
      )}

      {result && S && (
        <div>
          <Card style={{ background: S.bg, border: `1.5px solid ${S.border}` }}>
            <div
              style={{
                fontSize: 32,
                textAlign: "center",
                color: S.text,
                marginBottom: 12,
              }}
            >
              {S.icon}
            </div>
            <h2
              style={{
                fontSize: 16,
                fontWeight: 700,
                textAlign: "center",
                color: S.text,
                marginBottom: 8,
              }}
            >
              {S.label}
            </h2>
            <p
              style={{
                fontSize: 13,
                color: S.text,
                textAlign: "center",
                marginBottom: 16,
              }}
            >
              {result.message || "Document has been processed."}
            </p>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "1fr 1fr",
                gap: 10,
                marginBottom: 16,
              }}
            >
              <div
                style={{
                  background: "white",
                  border: "1px solid #f3f4f6",
                  borderRadius: 12,
                  padding: "12px 10px",
                  textAlign: "center",
                }}
              >
                <p style={{ fontSize: 11, color: "#9ca3af", marginBottom: 4 }}>
                  Confidence
                </p>
                <p
                  style={{
                    fontSize: 18,
                    fontWeight: 700,
                    color: result.accuracy >= 0.9 ? "#16a34a" : "#d97706",
                  }}
                >
                  {(result.accuracy * 100).toFixed(0)}%
                </p>
              </div>
              <div
                style={{
                  background: "white",
                  border: "1px solid #f3f4f6",
                  borderRadius: 12,
                  padding: "12px 10px",
                  textAlign: "center",
                }}
              >
                <p style={{ fontSize: 11, color: "#9ca3af", marginBottom: 4 }}>
                  Document Type
                </p>
                <p style={{ fontSize: 16, fontWeight: 700, color: "#374151" }}>
                  {result.detected_type || "Unknown"}
                </p>
              </div>
            </div>

            {result.extracted_data && (
              <div style={{ marginBottom: 16 }}>
                <p
                  style={{
                    fontSize: 12,
                    fontWeight: 600,
                    color: "#374151",
                    marginBottom: 8,
                  }}
                >
                  Extracted Data
                </p>
                <div style={{ background: "white", borderRadius: 8, padding: 12 }}>
                  {Object.entries(result.extracted_data).map(([key, value]) => (
                    <div
                      key={key}
                      style={{
                        fontSize: 12,
                        display: "flex",
                        justifyContent: "space-between",
                        paddingBottom: 6,
                        borderBottom: "1px solid #f3f4f6",
                      }}
                    >
                      <span style={{ color: "#6b7280", textTransform: "capitalize" }}>
                        {key.replace(/_/g, " ")}
                      </span>
                      <span style={{ fontWeight: 600, color: "#374151" }}>
                        {value}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div
              style={{ display: "flex", gap: 10 }}
            >
              <button
                onClick={reset}
                style={{
                  flex: 1,
                  padding: "12px 16px",
                  background: "white",
                  color: S.text,
                  border: `1.5px solid ${S.border}`,
                  borderRadius: 10,
                  fontSize: 14,
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                Upload Another
              </button>
              <button
                style={{
                  flex: 1,
                  padding: "12px 16px",
                  background: "linear-gradient(135deg, #FF6B35 0%, #FF8C42 100%)",
                  color: "white",
                  border: "none",
                  borderRadius: 10,
                  fontSize: 14,
                  fontWeight: 600,
                  cursor: "pointer",
                }}
              >
                Download Report
              </button>
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}

function Card({ children, style = {} }) {
  return (
    <div
      style={{
        background: "white",
        borderRadius: 16,
        padding: 24,
        boxShadow: "0 4px 20px rgba(0,0,0,0.08), 0 2px 8px rgba(0,0,0,0.04)",
        border: "1px solid rgba(0,0,0,0.06)",
        backdropFilter: "blur(10px)",
        ...style,
      }}
    >
      {children}
    </div>
  );
}

function Label({ children, required, style = {} }) {
  return (
    <label
      style={{
        display: "block",
        fontSize: 13,
        fontWeight: 500,
        color: "#374151",
        marginBottom: 6,
        ...style,
      }}
    >
      {children} {required && <span style={{ color: "#ef4444" }}>*</span>}
    </label>
  );
}

function Input({ value, onChange, type = "text", placeholder, style = {} }) {
  return (
    <input
      type={type}
      placeholder={placeholder}
      value={value}
      onChange={(e) => onChange(e.target.value)}
      style={{
        width: "100%",
        padding: "9px 12px",
        border: "1.5px solid #e5e7eb",
        borderRadius: 8,
        fontSize: 14,
        outline: "none",
        transition: "border 0.15s",
        ...style,
      }}
      onFocus={(e) => (e.target.style.borderColor = "#f97316")}
      onBlur={(e) => (e.target.style.borderColor = "#e5e7eb")}
    />
  );
}
