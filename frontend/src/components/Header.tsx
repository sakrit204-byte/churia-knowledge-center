"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth, UserRole } from "@/context/AuthContext";
import { LogOut, BookOpen, Layers, CheckSquare, Upload, ShieldAlert, LogIn } from "lucide-react";

export default function Header() {
  const { user, logout } = useAuth();
  const pathname = usePathname();

  const isPublisher = user && [UserRole.PUBLISHER, UserRole.OPERATOR, UserRole.SUPERADMIN].includes(user.role);
  const isReviewer = user && [UserRole.REVIEWER, UserRole.SUPERADMIN].includes(user.role);
  const isOperator = user && [UserRole.OPERATOR, UserRole.SUPERADMIN].includes(user.role);

  return (
    <header className="glass-header">
      {/* 1. National Coat of Arms & Title Banner (TopBar) */}
      <div 
        style={{ 
          height: "var(--gov-topbar-height)",
          padding: "0 24px",
          display: "flex",
          alignItems: "center",
          gap: "16px",
          borderBottom: "1px solid rgba(255, 255, 255, 0.05)",
          background: "linear-gradient(90deg, rgba(5, 10, 7, 0.9) 0%, rgba(6, 20, 12, 0.9) 100%)",
        }}
      >
        {/* Coat of Arms Symbol (Emoji/SVG mockup representing Nepal emblem) */}
        <div 
          style={{ 
            width: "56px", 
            height: "56px", 
            backgroundColor: "rgba(255, 255, 255, 0.06)", 
            borderRadius: "50%",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: "32px",
            border: "1px solid rgba(16, 185, 129, 0.25)"
          }}
          title="Emblem of Nepal"
        >
          🇳🇵
        </div>
        
        <div style={{ display: "flex", flexDirection: "column", gap: "2px" }}>
          <span style={{ fontSize: "11px", textTransform: "uppercase", letterSpacing: "0.1em", color: "var(--accent-crimson)", fontWeight: 700 }}>
            Government of Nepal
          </span>
          <h1 style={{ fontSize: "19px", fontWeight: 700, color: "var(--text-main)", letterSpacing: "-0.02em" }}>
            President Churia-Terai Madhesh Conservation Development Board
          </h1>
          <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
            Churia Region Conservation Information System (CRCIS)
          </span>
        </div>
        
        {/* Neon Active Ring indicator for server link */}
        <div style={{ marginLeft: "auto", display: "flex", alignItems: "center", gap: "8px" }}>
          <span style={{ width: "8px", height: "8px", borderRadius: "50%", backgroundColor: "var(--primary)", boxShadow: "0 0 10px var(--primary)", display: "inline-block" }}></span>
          <span style={{ fontSize: "11px", textTransform: "uppercase", letterSpacing: "0.05em", color: "var(--primary)", fontWeight: 600 }}>
            System Online
          </span>
        </div>
      </div>

      {/* 2. Main Navigation Bar (MainNav) */}
      <div 
        style={{ 
          height: "var(--gov-mainnav-height)",
          padding: "0 24px",
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          background: "rgba(3, 8, 5, 0.5)"
        }}
      >
        {/* Navigation links */}
        <nav style={{ display: "flex", gap: "8px" }}>
          <Link href="/knowledge" className={`nav-link ${pathname === "/knowledge" ? "active" : ""}`}>
            <BookOpen size={16} />
            Knowledge Library
          </Link>

          <Link href="/gateway" className={`nav-link ${pathname === "/gateway" ? "active" : ""}`}>
            <Layers size={16} />
            Forest Gateway
          </Link>

          {isPublisher && (
            <Link href="/research" className={`nav-link ${pathname === "/research" ? "active" : ""}`}>
              <Upload size={16} />
              Submit Publication
            </Link>
          )}

          {isReviewer && (
            <Link href="/admin/review" className={`nav-link ${pathname === "/admin/review" ? "active" : ""}`}>
              <CheckSquare size={16} />
              Review Queue
            </Link>
          )}
        </nav>

        {/* User context details */}
        <div style={{ display: "flex", alignItems: "center", gap: "16px" }}>
          {user ? (
            <>
              <div style={{ display: "flex", flexDirection: "column", alignItems: "flex-end" }}>
                <span style={{ fontSize: "13px", fontWeight: 600, color: "var(--text-main)" }}>
                  {user.full_name}
                </span>
                <span 
                  style={{ 
                    fontSize: "10px", 
                    textTransform: "uppercase", 
                    fontWeight: 700, 
                    color: user.role === UserRole.SUPERADMIN ? "var(--accent-gold)" : user.role === UserRole.OPERATOR ? "var(--accent-blue)" : "var(--primary)" 
                  }}
                >
                  {user.role} • {user.organization || "Public"}
                </span>
              </div>
              <button onClick={logout} className="btn-secondary" style={{ padding: "6px 12px", fontSize: "12px", gap: "6px" }}>
                <LogOut size={14} />
                Sign Out
              </button>
            </>
          ) : (
            <Link href="/login" className="btn-primary" style={{ padding: "6px 14px", fontSize: "12px", gap: "6px" }}>
              <LogIn size={14} />
              Officer Portal
            </Link>
          )}
        </div>
      </div>

      <style jsx>{`
        .nav-link {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          color: var(--text-muted);
          text-decoration: none;
          font-size: 14px;
          font-weight: 500;
          padding: 8px 16px;
          border-radius: 6px;
          transition: all 0.2s ease;
        }
        .nav-link:hover {
          color: var(--text-main);
          background-color: rgba(255, 255, 255, 0.03);
        }
        .nav-link.active {
          color: var(--primary);
          background-color: rgba(16, 185, 129, 0.08);
          border: 1px solid rgba(16, 185, 129, 0.15);
        }
      `}</style>
    </header>
  );
}
