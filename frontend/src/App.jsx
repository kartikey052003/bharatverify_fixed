import { useState, useEffect } from "react";
import UploadPortal from "./components/UploadPortal";
import OfficerDashboard from "./components/OfficerDashboard";

export default function App() {
  const [tab, setTab] = useState("citizen");
  const [online, setOnline] = useState(false);

  useEffect(() => {
    fetch("/api/health")
      .then(r => r.ok && setOnline(true))
      .catch(() => setOnline(false));
  }, []);

  return (
    <div style={{ minHeight: "100vh", background: "#fafafa", fontFamily: "'Segoe UI', sans-serif" }}>
      {/* Header */}
      <header style={{
        background: "white",
        borderBottom: "1px solid #e0e0e0",
        position: "sticky",
        top: 0,
        zIndex: 50,
        boxShadow: "0 1px 3px rgba(0,0,0,0.08)"
      }}>
        <div style={{ maxWidth: 1200, margin: "0 auto", padding: "12px 24px", display: "flex", alignItems: "center", justifyContent: "space-between" }}>
          {/* Logo */}
          <div style={{ display: "flex", alignItems: "center", gap: 12 }}>
            <div style={{
              width: 40,
              height: 40,
              borderRadius: 8,
              background: "linear-gradient(135deg, #FF6B35 0%, #FF8C42 100%)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              color: "white",
              fontSize: 20,
              fontWeight: "bold"
            }}>🪪</div>
            <div>
              <div style={{ fontSize: 16, fontWeight: 700, color: "#1a1a1a" }}>BharatVerify</div>
              <div style={{ fontSize: 11, color: "#888", marginTop: -2 }}>Document Verification</div>
            </div>
          </div>

          {/* Tabs */}
          <div style={{ display: "flex", gap: 8 }}>
            {[
              { id: "citizen", label: "Upload", icon: "📄" },
              { id: "officer", label: "Review", icon: "✓" }
            ].map(t => (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                style={{
                  padding: "8px 16px",
                  borderRadius: 6,
                  border: "none",
                  background: tab === t.id ? "linear-gradient(135deg, #FF6B35 0%, #FF8C42 100%)" : "transparent",
                  color: tab === t.id ? "white" : "#666",
                  fontSize: 13,
                  fontWeight: tab === t.id ? 600 : 500,
                  cursor: "pointer",
                  transition: "all 0.2s"
                }}
              >
                <span style={{ marginRight: 6 }}>{t.icon}</span>{t.label}
              </button>
            ))}
          </div>

          {/* Status */}
          <div style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12, color: online ? "#10b981" : "#f59e0b" }}>
            <div style={{
              width: 6,
              height: 6,
              borderRadius: "50%",
              background: online ? "#10b981" : "#f59e0b"
            }} />
            {online ? "Online" : "Offline"}
          </div>
        </div>
      </header>

      {/* Content */}
      <main style={{ maxWidth: 1200, margin: "0 auto", padding: "32px 24px" }}>
        {tab === "citizen" && <UploadPortal />}
        {tab === "officer" && <OfficerDashboard />}
      </main>

      {/* Footer */}
      <footer style={{
        borderTop: "1px solid #e0e0e0",
        padding: "20px 24px",
        textAlign: "center",
        marginTop: 40,
        background: "white",
        color: "#888",
        fontSize: 12
      }}>
        BharatVerify © 2024 · Secure Document Verification
      </footer>
    </div>
  );
}
