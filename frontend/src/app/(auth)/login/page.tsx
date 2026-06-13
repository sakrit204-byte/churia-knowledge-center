"use client";

import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/context/AuthContext";
import { ShieldCheck, Mail, Lock, AlertCircle } from "lucide-react";

export default function LoginPage() {
  const router = useRouter();
  const { login, user } = useAuth();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  // Auto redirect if already logged in
  React.useEffect(() => {
    if (user) {
      router.push("/knowledge");
    }
  }, [user, router]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);

    try {
      await login(email, password);
      router.push("/knowledge");
    } catch (err: any) {
      setErrorMsg(err.message || "Invalid credentials.");
    } finally {
      setLoading(false);
    }
  };

  const fillCredentials = (emailVal: string, passVal: string) => {
    setEmail(emailVal);
    setPassword(passVal);
  };

  return (
    <main className="page-offset" style={{ display: "flex", justifyContent: "center", alignItems: "center", minHeight: "calc(100vh - var(--header-total-height))", padding: "40px 24px" }}>
      <div className="glass-card login-card">
        {/* Card Header */}
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "12px", borderBottom: "1px solid var(--border-glass)", paddingBottom: "24px", marginBottom: "24px" }}>
          <div style={{ width: "60px", height: "60px", borderRadius: "12px", background: "rgba(16, 185, 129, 0.1)", display: "flex", alignItems: "center", justifyCenter: "center", color: "var(--primary)", border: "1px solid rgba(16, 185, 129, 0.2)", display: "flex", justifyContent: "center" }}>
            <ShieldCheck size={36} />
          </div>
          <h2 style={{ fontSize: "22px", fontWeight: 700, color: "var(--text-main)", textAlign: "center" }}>
            Portal Authentication
          </h2>
          <p style={{ fontSize: "13px", color: "var(--text-muted)", textAlign: "center" }}>
            Identify to manage publications, review items, or log inventories.
          </p>
        </div>

        {/* Error Alert */}
        {errorMsg && (
          <div style={{ display: "flex", gap: "8px", background: "rgba(239, 68, 68, 0.1)", border: "1px solid rgba(239, 68, 68, 0.2)", borderRadius: "8px", padding: "12px 16px", color: "var(--accent-crimson)", fontSize: "13px", marginBottom: "20px" }}>
            <AlertCircle size={18} style={{ flexShrink: 0 }} />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Login Form */}
        <form onSubmit={handleSubmit} style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
          <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            <label htmlFor="email" style={{ fontSize: "12px", fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase" }}>
              Email Address
            </label>
            <div style={{ position: "relative" }}>
              <Mail size={16} style={{ position: "absolute", left: "14px", top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)" }} />
              <input
                id="email"
                type="email"
                required
                className="glass-input"
                style={{ width: "100%", paddingLeft: "42px" }}
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                placeholder="officer@brcrn.gov.np"
              />
            </div>
          </div>

          <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
            <label htmlFor="password" style={{ fontSize: "12px", fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase" }}>
              Secret Password
            </label>
            <div style={{ position: "relative" }}>
              <Lock size={16} style={{ position: "absolute", left: "14px", top: "50%", transform: "translateY(-50%)", color: "var(--text-muted)" }} />
              <input
                id="password"
                type="password"
                required
                className="glass-input"
                style={{ width: "100%", paddingLeft: "42px" }}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                placeholder="••••••••"
              />
            </div>
          </div>

          <button type="submit" className="btn-primary" disabled={loading} style={{ width: "100%", justifyContent: "center", marginTop: "8px" }}>
            {loading ? "Authenticating..." : "Establish Secure Session"}
          </button>
        </form>

        {/* Demo Credentials Help Box */}
        <div style={{ marginTop: "28px", borderTop: "1px solid var(--border-glass)", paddingTop: "20px" }}>
          <span style={{ fontSize: "11px", fontWeight: 600, color: "var(--text-muted)", textTransform: "uppercase", display: "block", marginBottom: "10px" }}>
            Role Quick-Fill Tabs (Development)
          </span>
          <div style={{ display: "flex", flexWrap: "wrap", gap: "8px" }}>
            <button 
              type="button"
              className="quick-fill-btn"
              onClick={() => fillCredentials("superadmin@brcrn.gov.np", "BRCRNAdmin@2025!")}
            >
              SuperAdmin
            </button>
            <button 
              type="button"
              className="quick-fill-btn"
              onClick={() => fillCredentials("operator@brcrn.gov.np", "BRCRNOps@2025!")}
            >
              Operator
            </button>
            <button 
              type="button"
              className="quick-fill-btn"
              onClick={() => fillCredentials("reviewer1@brcrn.gov.np", "BRCRNReview@2025!")}
            >
              Reviewer
            </button>
            <button 
              type="button"
              className="quick-fill-btn"
              onClick={() => fillCredentials("publisher1@brcrn.gov.np", "BRCRNPublish@2025!")}
            >
              Publisher
            </button>
          </div>
        </div>
      </div>

      <style jsx>{`
        .login-card {
          width: 100%;
          max-width: 440px;
          padding: 32px;
          background: rgba(8, 20, 12, 0.85);
        }
        .quick-fill-btn {
          background: rgba(255, 255, 255, 0.03);
          border: 1px solid var(--border-glass);
          color: var(--text-muted);
          font-size: 11px;
          padding: 4px 10px;
          border-radius: 6px;
          cursor: pointer;
          transition: all 0.2s ease;
        }
        .quick-fill-btn:hover {
          background: rgba(16, 185, 129, 0.1);
          color: var(--primary);
          border-color: rgba(16, 185, 129, 0.2);
        }
      `}</style>
    </main>
  );
}
