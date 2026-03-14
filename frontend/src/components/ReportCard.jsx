const STATUS = {
  passed:  { bg: "linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%)", border: "#86efac", text: "#15803d", dot: "#10b981", badge: "#dcfce7", badgeText: "#10b981", label: "Verified"      },
  flagged: { bg: "linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)", border: "#fcd34d", text: "#92400e", dot: "#f59e0b", badge: "#fef3c7", badgeText: "#d97706", label: "Needs Review"  },
  failed:  { bg: "linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)", border: "#fca5a5", text: "#991b1b", dot: "#ef4444", badge: "#fee2e2", badgeText: "#dc2626", label: "Not Verified"  },
  pending: { bg: "linear-gradient(135deg, #f8fafc 0%, #f1f5f9 100%)", border: "#cbd5e1", text: "#475569", dot: "#94a3b8", badge: "#f1f5f9", badgeText: "#64748b", label: "Pending"       },
};

const DOC_ICONS = {
  aadhaar: "🪪", pan: "💳", income_certificate: "📜",
  domicile: "🏠", caste_certificate: "📋", unknown: "📄",
};

export default function ReportCard({ report, onClick }) {
  const s   = STATUS[report.overall_status] || STATUS.pending;
  const pct = Math.round((report.match_ratio || 0) * 100);
  const icon = DOC_ICONS[report.document_type] || "📄";
  const ts  = report.created_at
    ? new Date(report.created_at).toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })
    : "—";

  return (
    <button onClick={onClick} style={{
      width: "100%", textAlign: "left",
      background: "white", border: `1.5px solid ${s.border}`,
      borderRadius: 14, padding: "16px 18px",
      display: "flex", alignItems: "center", gap: 16,
      cursor: "pointer", transition: "all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1)",
      boxShadow: "0 2px 8px rgba(0,0,0,0.06)",
    }}
    onMouseEnter={e => { 
      e.currentTarget.style.borderColor = s.dot;
      e.currentTarget.style.boxShadow = `0 8px 24px ${s.dot}20`;
      e.currentTarget.style.transform = "translateY(-2px)";
    }}
    onMouseLeave={e => { 
      e.currentTarget.style.borderColor = s.border;
      e.currentTarget.style.boxShadow = "0 2px 8px rgba(0,0,0,0.06)";
      e.currentTarget.style.transform = "translateY(0)";
    }}
    >

      {/* Icon */}
      <div style={{ fontSize: 26, width: 36, textAlign: "center", flexShrink: 0 }}>{icon}</div>

      {/* Details */}
      <div style={{ flex: 1, minWidth: 0 }}>
        <div style={{ display: "flex", alignItems: "center", gap: 8, flexWrap: "wrap" }}>
          <p style={{ fontSize: 14, fontWeight: 600, color: "#111", textTransform: "capitalize" }}>
            {report.document_type?.replace(/_/g, " ")}
          </p>
          <span style={{
            fontSize: 11, padding: "2px 8px", borderRadius: 20,
            background: s.badge, color: s.badgeText, fontWeight: 600,
          }}>
            {s.label}
          </span>
        </div>
        <p style={{ fontSize: 12, color: "#9ca3af", marginTop: 2 }}>
          {report.application_id} · {ts}
        </p>
      </div>

      {/* Accuracy bar */}
      <div style={{ flexShrink: 0, textAlign: "right", minWidth: 72 }}>
        <p style={{ fontSize: 11, color: "#9ca3af", marginBottom: 4 }}>Accuracy</p>
        <div style={{ height: 4, width: 60, background: "#f3f4f6", borderRadius: 4, overflow: "hidden", marginLeft: "auto" }}>
          <div style={{
            height: "100%", borderRadius: 4,
            background: pct >= 85 ? "#16a34a" : pct >= 60 ? "#d97706" : "#dc2626",
            width: `${pct}%`, transition: "width 0.3s ease",
          }} />
        </div>
        <p style={{ fontSize: 12, fontWeight: 600, marginTop: 4, color: pct >= 85 ? "#16a34a" : pct >= 60 ? "#d97706" : "#dc2626" }}>
          {pct}%
        </p>
      </div>

      <span style={{ color: "#d1d5db", fontSize: 18, flexShrink: 0 }}>›</span>
    </button>
  );
}
