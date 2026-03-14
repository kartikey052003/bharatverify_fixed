import { useState, useEffect } from "react";
import { fetchReports, fetchStats } from "../services/api";
import ReportCard from "./ReportCard";
import ReportDetail from "./ReportDetail";

const FILTERS = [
  { id: "all",     label: "All"          },
  { id: "pending", label: "Pending"      },
  { id: "passed",  label: "Verified"     },
  { id: "flagged", label: "Needs Review" },
  { id: "failed",  label: "Not Verified" },
];

const STAT_CARDS = [
  { key: "total",   label: "Total Docs",   color: "#0f172a", bg: "linear-gradient(135deg, #f1f5f9 0%, #e2e8f0 100%)" },
  { key: "passed",  label: "Verified",     color: "#10b981", bg: "linear-gradient(135deg, #f0fdf4 0%, #dcfce7 100%)" },
  { key: "flagged", label: "Needs Review", color: "#d97706", bg: "linear-gradient(135deg, #fffbeb 0%, #fef3c7 100%)" },
  { key: "failed",  label: "Not Verified", color: "#ef4444", bg: "linear-gradient(135deg, #fef2f2 0%, #fee2e2 100%)" },
];

export default function OfficerDashboard() {
  const [reports,    setReports]    = useState([]);
  const [stats,      setStats]      = useState({});
  const [filter,     setFilter]     = useState("all");
  const [selected,   setSelected]   = useState(null);
  const [loading,    setLoading]    = useState(true);
  const [error,      setError]      = useState(null);
  const [refresh,    setRefresh]    = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true); setError(null);
    Promise.all([fetchStats(), fetchReports(filter === "all" ? null : filter)])
      .then(([s, r]) => {
        if (!cancelled) { setStats(s); setReports(r.reports || []); }
      })
      .catch(e => { if (!cancelled) setError(e.message || "Could not load data."); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [filter, refresh]);

  if (selected) {
    return <ReportDetail documentId={selected} onBack={() => { setSelected(null); setRefresh(r => r + 1); }} />;
  }

  return (
    <div style={{ maxWidth: 720, margin: "0 auto", padding: "0 20px" }}>

      {/* Header */}
      <div style={{ display: "flex", alignItems: "flex-end", justifyContent: "space-between", marginBottom: 32 }}>
        <div>
          <h1 style={{ fontSize: 28, fontWeight: 800, color: "#0f172a", letterSpacing: "-0.6px" }}>Officer Dashboard</h1>
          <p style={{ fontSize: 14, color: "#64748b", marginTop: 6 }}>Review, verify, and manage citizen document submissions</p>
        </div>
        <button onClick={() => setRefresh(r => r + 1)}
          style={{ 
            display: "flex", alignItems: "center", gap: 7, fontSize: 13, color: "#0f172a", fontWeight: 600,
            background: "white", border: "1.5px solid #e2e8f0", borderRadius: 10, padding: "8px 16px", cursor: "pointer",
            boxShadow: "0 2px 8px rgba(0,0,0,0.08)",
            transition: "all 0.2s ease"
          }}
          onMouseEnter={e => {
            e.currentTarget.style.background = "#f8fafc";
            e.currentTarget.style.boxShadow = "0 4px 12px rgba(0,0,0,0.12)";
          }}
          onMouseLeave={e => {
            e.currentTarget.style.background = "white";
            e.currentTarget.style.boxShadow = "0 2px 8px rgba(0,0,0,0.08)";
          }}
        >
          <span style={{ display: "inline-block", animation: loading ? "spin 1s linear infinite" : "none" }}>↻</span>
          Refresh
        </button>
      </div>

      {/* Stats */}
      <div style={{ display: "grid", gridTemplateColumns: "repeat(4, 1fr)", gap: 14, marginBottom: 32 }}>
        {STAT_CARDS.map(({ key, label, color, bg }) => (
          <button key={key} onClick={() => setFilter(key === "total" ? "all" : key)}
            style={{
              background: bg, border: `1.5px solid ${filter === (key === "total" ? "all" : key) ? color + "40" : "transparent"}`,
              borderRadius: 14, padding: "18px 14px", textAlign: "center",
              cursor: "pointer", transition: "all 0.3s cubic-bezier(0.34, 1.56, 0.64, 1)",
              boxShadow: filter === (key === "total" ? "all" : key) ? `0 4px 16px ${color}20` : "none"
            }}>
            <p style={{ fontSize: 11, color: "#64748b", marginBottom: 6, fontWeight: 500 }}>{label}</p>
            <p style={{ fontSize: 28, fontWeight: 800, color }}>{stats[key] ?? "—"}</p>
          </button>
        ))}
      </div>

      {/* Filter tabs */}
      <div style={{ display: "flex", background: "#f1f5f9", borderRadius: 12, padding: 5, gap: 3, marginBottom: 24, overflowX: "auto" }}>
        {FILTERS.map(f => (
          <button key={f.id} onClick={() => setFilter(f.id)}
            style={{
              padding: "8px 16px", borderRadius: 9, fontSize: 13, fontWeight: filter === f.id ? 700 : 500,
              border: "none", cursor: "pointer", whiteSpace: "nowrap",
              background: filter === f.id ? "white" : "transparent",
              color: filter === f.id ? "#0f172a" : "#64748b",
              boxShadow: filter === f.id ? "0 2px 8px rgba(0,0,0,0.12)" : "none",
              transition: "all 0.2s cubic-bezier(0.34, 1.56, 0.64, 1)",
            }}>
            {f.label}
          </button>
        ))}
      </div>

      {/* Error */}
      {error && (
        <div style={{ background: "#fef2f2", border: "1px solid #fecaca", borderRadius: 10, padding: "12px 16px", fontSize: 13, color: "#b91c1c", marginBottom: 16 }}>
          ⚠ {error} — Is the backend server running?
        </div>
      )}

      {/* List */}
      {loading ? (
        <div style={{ display: "grid", gap: 10 }}>
          {[1,2,3].map(i => (
            <div key={i} style={{ height: 76, background: "#f3f4f6", borderRadius: 12, animation: "shimmer 1.5s ease infinite" }} />
          ))}
        </div>
      ) : reports.length === 0 ? (
        <div style={{ textAlign: "center", padding: "60px 0" }}>
          <div style={{ fontSize: 48, marginBottom: 12 }}>📭</div>
          <p style={{ fontSize: 16, fontWeight: 600, color: "#d1d5db" }}>No documents here</p>
          <p style={{ fontSize: 13, color: "#e5e7eb", marginTop: 6 }}>Upload a document from the Citizen portal to get started</p>
        </div>
      ) : (
        <div style={{ display: "grid", gap: 8 }}>
          {reports.map(r => (
            <ReportCard key={r.document_id} report={r} onClick={() => setSelected(r.document_id)} />
          ))}
        </div>
      )}

      <style>{`
        @keyframes spin { from{transform:rotate(0)} to{transform:rotate(360deg)} }
        @keyframes shimmer { 0%,100%{opacity:0.6} 50%{opacity:1} }
      `}</style>
    </div>
  );
}
