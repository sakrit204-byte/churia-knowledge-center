"use client";

import React, { useState, useEffect } from "react";
import { api } from "@/context/AuthContext";
import { Search, Download, FileText, Database, ShieldAlert, Award, Calendar } from "lucide-react";

// Helper to format local backend storage URLs
const formatStorageUrl = (path: string | null) => {
  if (!path) return "/placeholder-thumb.jpg";
  if (path.startsWith("http")) return path;
  const cleanPath = path.replace(/\\/g, "/");
  return `http://127.0.0.1:8000/${cleanPath}`;
};

export default function KnowledgeLibrary() {
  const [publications, setPublications] = useState<any[]>([]);
  const [stats, setStats] = useState({
    total_publications: 0,
    active_reviews: 0,
    nfis_syncs: 0,
  });
  
  // Filters state
  const [searchQuery, setSearchQuery] = useState("");
  const [contentType, setContentType] = useState("");
  const [selectedYear, setSelectedYear] = useState("");
  
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // 1. Fetch library items and statistics
  const fetchLibraryData = async () => {
    setLoading(true);
    setErrorMsg(null);
    try {
      // Fetch stats
      const statsResp = await api.get("/content/stats");
      setStats(statsResp.data);

      // Build filter params
      const params: any = {};
      if (searchQuery) params.query = searchQuery;
      if (contentType) params.content_type = contentType;
      if (selectedYear) params.year = parseInt(selectedYear);

      // Fetch publications
      const contentResp = await api.get("/content", { params });
      setPublications(contentResp.data);
    } catch (err: any) {
      console.error(err);
      setErrorMsg("Failed to synchronize with the publication database.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchLibraryData();
  }, [searchQuery, contentType, selectedYear]);

  const handleDownload = async (id: string, filePath: string) => {
    try {
      await api.post(`/content/${id}/download`);
      const url = formatStorageUrl(filePath);
      window.open(url, "_blank");
      
      // Update statistics locally
      setPublications(prev => 
        prev.map(p => p.id === id ? { ...p, download_count: p.download_count + 1 } : p)
      );
    } catch (err) {
      console.error("Failed to register download action", err);
      const url = formatStorageUrl(filePath);
      window.open(url, "_blank");
    }
  };

  return (
    <main className="page-offset" style={{ minHeight: "100vh", paddingBottom: "80px" }}>
      {/* ── Redesigned Premium Hero Status Section ── */}
      <section className="hero-banner">
        <div className="hero-grid">
          <div className="hero-text-content">
            <span className="hero-tag">Official Knowledge Repository</span>
            <h2 className="hero-title">Churia Ecosystem & Conservation Hub</h2>
            <p className="hero-description">
              Access scientific papers, forest inventories, policy briefs, and operational guides 
              concerning the Siwalik-Churia range in Nepal.
            </p>
          </div>

          {/* Interactive Stat Rings */}
          <div className="stats-dashboard">
            <div className="stat-ring-container glow-emerald">
              <div className="ring-pulse"></div>
              <div className="stat-ring-content">
                <FileText size={24} className="stat-icon" />
                <span className="stat-value">{stats.total_publications}</span>
                <span className="stat-label">Publications</span>
              </div>
            </div>

            <div className="stat-ring-container glow-blue">
              <div className="ring-pulse pulse-blue"></div>
              <div className="stat-ring-content">
                <ShieldAlert size={24} className="stat-icon icon-blue" />
                <span className="stat-value">{stats.active_reviews}</span>
                <span className="stat-label">In Review</span>
              </div>
            </div>

            <div className="stat-ring-container glow-gold">
              <div className="ring-pulse pulse-gold"></div>
              <div className="stat-ring-content">
                <Database size={24} className="stat-icon icon-gold" />
                <span className="stat-value">{stats.nfis_syncs}</span>
                <span className="stat-label">NFIS Syncs</span>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* ── Filters and Listing Container ── */}
      <section style={{ maxWidth: "1280px", margin: "40px auto 0 auto", padding: "0 24px" }}>
        {/* Filter Bar */}
        <div className="glass-card filter-bar">
          <div className="search-input-wrapper">
            <Search size={18} className="search-icon" />
            <input 
              type="text" 
              placeholder="Search publications by title or abstract keyword..." 
              className="glass-input search-box"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
          </div>

          <div className="dropdowns-wrapper">
            <select 
              className="glass-input select-dropdown"
              value={contentType}
              onChange={(e) => setContentType(e.target.value)}
            >
              <option value="">All Types</option>
              <option value="research_paper">Research Paper</option>
              <option value="journal">Journal</option>
              <option value="brochure">Brochure</option>
            </select>

            <select 
              className="glass-input select-dropdown"
              value={selectedYear}
              onChange={(e) => setSelectedYear(e.target.value)}
            >
              <option value="">Any Year</option>
              <option value="2026">2026</option>
              <option value="2025">2025</option>
              <option value="2024">2024</option>
              <option value="2023">2023</option>
            </select>
          </div>
        </div>

        {/* Error State */}
        {errorMsg && (
          <div className="error-alert">
            <span>{errorMsg}</span>
            <button onClick={fetchLibraryData} className="btn-secondary" style={{ padding: "4px 12px" }}>Retry</button>
          </div>
        )}

        {/* Loading Spinner */}
        {loading && publications.length === 0 ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "80px 0" }}>
            <div className="spinner"></div>
          </div>
        ) : publications.length === 0 ? (
          <div className="glass-card empty-state">
            <Database size={48} style={{ color: "var(--text-muted)", marginBottom: "16px" }} />
            <h3>No publications found</h3>
            <p>Modify search keywords or select different filters.</p>
          </div>
        ) : (
          /* Cards Grid */
          <div className="library-grid">
            {publications.map((pub) => (
              <article key={pub.id} className="glass-card pub-card">
                {/* PDF First Page Preview Thumbnail */}
                <div className="thumb-container">
                  {pub.thumbnail_path ? (
                    <img 
                      src={formatStorageUrl(pub.thumbnail_path)} 
                      alt={pub.title} 
                      className="thumb-img"
                    />
                  ) : (
                    <div className="thumb-fallback">
                      <FileText size={48} style={{ color: "rgba(16, 185, 129, 0.4)" }} />
                    </div>
                  )}
                  <span className={`type-badge badge-${pub.content_type}`}>
                    {pub.content_type.replace("_", " ")}
                  </span>
                </div>

                {/* Card Content */}
                <div className="pub-info">
                  <div style={{ display: "flex", alignItems: "center", gap: "8px", marginBottom: "8px", fontSize: "12px", color: "var(--text-muted)" }}>
                    <Calendar size={14} />
                    <span>{pub.publication_year || "2025"}</span>
                    <span>•</span>
                    <span>Downloads: {pub.download_count}</span>
                  </div>
                  
                  <h3 className="pub-title" title={pub.title}>
                    {pub.title}
                  </h3>
                  
                  <p className="pub-abstract">
                    {pub.abstract || "No description abstract provided for this research paper."}
                  </p>

                  <div className="pub-footer">
                    <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>
                      Submitted by: {pub.submitter_name || "System Importer"}
                    </span>
                    <button 
                      onClick={() => handleDownload(pub.id, pub.file_path)} 
                      className="btn-primary download-btn"
                    >
                      <Download size={14} />
                      Open PDF
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      <style jsx>{`
        .hero-banner {
          background: linear-gradient(135deg, rgba(7, 18, 10, 0.95) 0%, rgba(5, 45, 25, 0.8) 100%);
          border-bottom: 1px solid var(--border-glass);
          padding: 60px 24px;
        }
        .hero-grid {
          max-width: 1280px;
          margin: 0 auto;
          display: grid;
          grid-template-columns: 1fr 1fr;
          gap: 40px;
          align-items: center;
        }
        @media (max-width: 768px) {
          .hero-grid {
            grid-template-columns: 1fr;
          }
        }
        .hero-tag {
          font-size: 11px;
          font-weight: 700;
          color: var(--primary);
          text-transform: uppercase;
          letter-spacing: 0.1em;
          display: block;
          margin-bottom: 12px;
        }
        .hero-title {
          font-size: 38px;
          font-weight: 800;
          line-height: 1.15;
          letter-spacing: -0.03em;
          margin-bottom: 16px;
          background: linear-gradient(to right, #ffffff, #9ca3af);
          -webkit-background-clip: text;
          -webkit-text-fill-color: transparent;
        }
        .hero-description {
          font-size: 16px;
          color: var(--text-muted);
          line-height: 1.6;
        }
        .stats-dashboard {
          display: flex;
          justify-content: flex-end;
          gap: 24px;
        }
        @media (max-width: 768px) {
          .stats-dashboard {
            justify-content: center;
          }
        }
        .stat-ring-container {
          position: relative;
          width: 110px;
          height: 110px;
          border-radius: 50%;
          background: rgba(13, 27, 18, 0.8);
          border: 2px solid var(--border-glass);
          display: flex;
          align-items: center;
          justify-content: center;
          transition: all 0.3s ease;
        }
        .stat-ring-container:hover {
          transform: scale(1.05);
        }
        .ring-pulse {
          position: absolute;
          width: 100%;
          height: 100%;
          border-radius: 50%;
          border: 2px solid var(--primary);
          opacity: 0.2;
          animation: ring-scale 2.5s infinite ease-out;
        }
        .ring-pulse.pulse-blue {
          border-color: var(--accent-blue);
        }
        .ring-pulse.pulse-gold {
          border-color: var(--accent-gold);
        }
        @keyframes ring-scale {
          0% { transform: scale(1); opacity: 0.3; }
          100% { transform: scale(1.25); opacity: 0; }
        }
        .glow-emerald { border-color: rgba(16, 185, 129, 0.4); box-shadow: 0 0 15px rgba(16, 185, 129, 0.05); }
        .glow-blue { border-color: rgba(59, 130, 246, 0.4); box-shadow: 0 0 15px rgba(59, 130, 246, 0.05); }
        .glow-gold { border-color: rgba(245, 158, 11, 0.4); box-shadow: 0 0 15px rgba(245, 158, 11, 0.05); }
        .stat-ring-content {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 2px;
          z-index: 2;
        }
        .stat-icon {
          color: var(--primary);
          margin-bottom: 2px;
        }
        .stat-icon.icon-blue { color: var(--accent-blue); }
        .stat-icon.icon-gold { color: var(--accent-gold); }
        .stat-value {
          font-size: 20px;
          font-weight: 800;
          color: var(--text-main);
        }
        .stat-label {
          font-size: 10px;
          color: var(--text-muted);
          text-transform: uppercase;
          font-weight: 600;
        }
        
        /* Filters Bar */
        .filter-bar {
          display: flex;
          flex-wrap: wrap;
          gap: 20px;
          padding: 18px 24px;
          align-items: center;
          justify-content: space-between;
          background: rgba(8, 20, 12, 0.6);
        }
        .search-input-wrapper {
          position: relative;
          flex: 1;
          min-width: 300px;
        }
        .search-icon {
          position: absolute;
          left: 14px;
          top: 50%;
          transform: translateY(-50%);
          color: var(--text-muted);
        }
        .search-box {
          width: 100%;
          padding-left: 42px;
        }
        .dropdowns-wrapper {
          display: flex;
          gap: 12px;
        }
        .select-dropdown {
          background: rgba(0, 0, 0, 0.5);
          cursor: pointer;
        }
        .select-dropdown option {
          background-color: var(--bg-deep);
        }

        /* Library Cards Grid */
        .library-grid {
          display: grid;
          grid-template-columns: repeat(auto-fill, minmax(360px, 1fr));
          gap: 30px;
          margin-top: 30px;
        }
        @media (max-width: 480px) {
          .library-grid {
            grid-template-columns: 1fr;
          }
        }
        .pub-card {
          display: flex;
          flex-direction: column;
          height: 100%;
          background: rgba(7, 18, 10, 0.75);
          overflow: hidden;
        }
        .thumb-container {
          height: 160px;
          width: 100%;
          background: rgba(0, 0, 0, 0.4);
          display: flex;
          align-items: center;
          justify-content: center;
          position: relative;
          border-bottom: 1px solid var(--border-glass);
          overflow: hidden;
        }
        .thumb-img {
          width: 100%;
          height: 100%;
          object-fit: cover;
          opacity: 0.85;
          transition: all 0.3s ease;
        }
        .pub-card:hover .thumb-img {
          transform: scale(1.03);
          opacity: 1;
        }
        .thumb-fallback {
          width: 100%;
          height: 100%;
          display: flex;
          align-items: center;
          justify-content: center;
          background: linear-gradient(135deg, rgba(13, 27, 18, 0.4) 0%, rgba(6, 17, 10, 0.7) 100%);
        }
        .type-badge {
          position: absolute;
          top: 12px;
          right: 12px;
          padding: 3px 10px;
          border-radius: 6px;
          font-size: 10px;
          font-weight: 700;
          text-transform: uppercase;
          color: #fff;
          letter-spacing: 0.05em;
        }
        .type-badge.badge-research_paper { background-color: var(--accent-blue); }
        .type-badge.badge-journal { background-color: var(--primary-hover); }
        .type-badge.badge-brochure { background-color: var(--accent-gold); }

        .pub-info {
          padding: 20px;
          display: flex;
          flex-direction: column;
          flex-grow: 1;
        }
        .pub-title {
          font-size: 17px;
          font-weight: 700;
          line-height: 1.35;
          margin-bottom: 10px;
          color: var(--text-main);
          display: -webkit-box;
          -webkit-line-clamp: 2;
          -webkit-box-orient: vertical;
          overflow: hidden;
          height: 46px;
        }
        .pub-abstract {
          font-size: 13.5px;
          color: var(--text-muted);
          line-height: 1.5;
          margin-bottom: 20px;
          display: -webkit-box;
          -webkit-line-clamp: 3;
          -webkit-box-orient: vertical;
          overflow: hidden;
          flex-grow: 1;
        }
        .pub-footer {
          display: flex;
          justify-content: space-between;
          align-items: center;
          border-top: 1px solid var(--border-glass);
          padding-top: 16px;
          margin-top: auto;
        }
        .download-btn {
          padding: 6px 12px;
          font-size: 12px;
        }
        
        /* General styles */
        .spinner {
          width: 32px;
          height: 32px;
          border: 3px solid rgba(16, 185, 129, 0.15);
          border-radius: 50%;
          border-top-color: var(--primary);
          animation: spin 1s ease-in-out infinite;
        }
        @keyframes spin {
          to { transform: rotate(360deg); }
        }
        .error-alert {
          display: flex;
          align-items: center;
          justify-content: space-between;
          background: rgba(239, 68, 68, 0.1);
          border: 1px solid rgba(239, 68, 68, 0.2);
          border-radius: 8px;
          padding: 12px 20px;
          color: var(--accent-crimson);
          font-size: 14px;
          margin-top: 24px;
        }
        .empty-state {
          display: flex;
          flex-direction: column;
          align-items: center;
          padding: 60px 20px;
          text-align: center;
          background: rgba(7, 18, 10, 0.4);
          margin-top: 30px;
        }
        .empty-state h3 {
          font-size: 18px;
          font-weight: 600;
          margin-bottom: 6px;
        }
        .empty-state p {
          font-size: 14px;
          color: var(--text-muted);
        }
      `}</style>
    </main>
  );
}
