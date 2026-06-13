"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { useAuth, UserRole } from "@/context/AuthContext";
import { FileUp, FileText, CheckCircle, AlertCircle, Trash2, ArrowRight } from "lucide-react";

export default function SubmitResearch() {
  const router = useRouter();
  const { user, api } = useAuth();

  // Form states
  const [title, setTitle] = useState("");
  const [abstract, setAbstract] = useState("");
  const [contentType, setContentType] = useState("research_paper");
  const [pubYear, setPubYear] = useState(new Date().getFullYear().toString());
  const [tags, setTags] = useState("");

  // File Upload states
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const [uploadedDetails, setUploadedDetails] = useState<{
    file_path: string;
    thumbnail_path: string | null;
    original_filename: string;
    file_size_bytes: number;
  } | null>(null);
  const [uploadError, setUploadError] = useState<string | null>(null);

  // Submission states
  const [submitting, setSubmitting] = useState(false);
  const [submitSuccess, setSubmitSuccess] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const isPublisher = user && [UserRole.PUBLISHER, UserRole.OPERATOR, UserRole.SUPERADMIN].includes(user.role);

  useEffect(() => {
    if (!user) {
      router.push("/login");
      return;
    }
    if (!isPublisher) {
      // Access Denied rendered below
      return;
    }
  }, [user]);

  const handleFileChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) {
      setSelectedFile(file);
      setUploadError(null);
      setUploadedDetails(null);
    }
  };

  const handleFileUpload = async () => {
    if (!selectedFile) return;
    setUploadProgress(10);
    setUploadError(null);

    const formData = new FormData();
    formData.append("file", selectedFile);

    try {
      setUploadProgress(40);
      const resp = await api.post("/files/upload", formData, {
        headers: {
          "Content-Type": "multipart/form-data",
        },
      });
      setUploadProgress(100);
      setUploadedDetails(resp.data);
    } catch (err: any) {
      setUploadProgress(null);
      setSelectedFile(null);
      setUploadError(
        err.response?.data?.detail || "Upload validation failed. Verify file type/signature."
      );
    }
  };

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!uploadedDetails) {
      alert("Please select and upload a valid PDF document first.");
      return;
    }
    setSubmitting(true);
    setErrorMsg(null);

    try {
      await api.post("/content/", null, {
        params: {
          title,
          abstract,
          content_type: contentType,
          file_path: uploadedDetails.file_path,
          thumbnail_path: uploadedDetails.thumbnail_path || undefined,
          publication_year: parseInt(pubYear),
          tags: tags.split(",").map(t => t.trim()).filter(Boolean),
          file_size_bytes: uploadedDetails.file_size_bytes,
          original_filename: uploadedDetails.original_filename
        }
      });
      setSubmitSuccess(true);
    } catch (err: any) {
      setErrorMsg(err.response?.data?.detail || "Failed to submit metadata details.");
    } finally {
      setSubmitting(false);
    }
  };

  const resetForm = () => {
    setTitle("");
    setAbstract("");
    setContentType("research_paper");
    setPubYear(new Date().getFullYear().toString());
    setTags("");
    setSelectedFile(null);
    setUploadProgress(null);
    setUploadedDetails(null);
    setSubmitSuccess(false);
  };

  if (!user) return null;

  if (!isPublisher) {
    return (
      <main className="page-offset" style={{ minHeight: "100vh", display: "flex", justifyContent: "center", alignItems: "center", padding: "24px" }}>
        <div className="glass-card error-card" style={{ maxWidth: "500px", padding: "40px", textAlign: "center" }}>
          <AlertCircle size={64} style={{ color: "var(--accent-crimson)", marginBottom: "20px" }} />
          <h2 style={{ fontSize: "24px", fontWeight: 700, marginBottom: "12px" }}>Access Restricted</h2>
          <p style={{ color: "var(--text-muted)", lineHeight: 1.6, marginBottom: "24px" }}>
            Only certified Publishers and Officers can submit new publications to the Churia database. 
            Please sign in using an authorized account.
          </p>
          <button onClick={() => router.push("/login")} className="btn-primary">Go to Login Portal</button>
        </div>
      </main>
    );
  }

  if (submitSuccess) {
    return (
      <main className="page-offset" style={{ minHeight: "100vh", display: "flex", justifyContent: "center", alignItems: "center", padding: "24px" }}>
        <div className="glass-card success-card" style={{ maxWidth: "500px", padding: "40px", textAlign: "center" }}>
          <CheckCircle size={64} style={{ color: "var(--primary)", marginBottom: "20px" }} />
          <h2 style={{ fontSize: "24px", fontWeight: 700, marginBottom: "12px" }}>Submission Received</h2>
          <p style={{ color: "var(--text-muted)", lineHeight: 1.6, marginBottom: "28px" }}>
            The publication metadata and file have been successfully queued for consensus review. 
            Three reviewers have been assigned to evaluate this document.
          </p>
          <div style={{ display: "flex", gap: "12px", justifyContent: "center" }}>
            <button onClick={resetForm} className="btn-secondary">Submit Another</button>
            <button onClick={() => router.push("/knowledge")} className="btn-primary">
              Go to Library
              <ArrowRight size={16} />
            </button>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="page-offset" style={{ minHeight: "100vh", padding: "40px 24px 80px 24px" }}>
      <div style={{ maxWidth: "800px", margin: "0 auto" }}>
        
        {/* Title */}
        <div style={{ marginBottom: "32px" }}>
          <h2 style={{ fontSize: "28px", fontWeight: 800 }}>Submit a Research Publication</h2>
          <p style={{ color: "var(--text-muted)" }}>Publish new research papers, journals, or booklets to the public database.</p>
        </div>

        {errorMsg && (
          <div className="error-alert" style={{ marginBottom: "24px" }}>
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Submission Layout Grid */}
        <div style={{ display: "flex", flexDirection: "column", gap: "30px" }}>
          
          {/* Step 1: Upload Document File */}
          <div className="glass-card upload-section">
            <h3 style={{ fontSize: "16px", fontWeight: 700, marginBottom: "16px", textTransform: "uppercase", color: "var(--primary)", letterSpacing: "0.05em" }}>
              Step 1: Document File Upload
            </h3>

            {!uploadedDetails ? (
              <div style={{ display: "flex", flexDirection: "column", gap: "16px" }}>
                
                {/* Drag and Drop Selector box */}
                <label className="drag-drop-zone">
                  <input type="file" accept=".pdf" onChange={handleFileChange} style={{ display: "none" }} />
                  <FileUp size={40} style={{ color: "var(--text-muted)", marginBottom: "12px" }} />
                  {selectedFile ? (
                    <div>
                      <span style={{ fontWeight: 600, color: "var(--text-main)" }}>{selectedFile.name}</span>
                      <span style={{ display: "block", fontSize: "12px", color: "var(--text-muted)", marginTop: "4px" }}>
                        {(selectedFile.size / 1024 / 1024).toFixed(2)} MB • Ready to validate
                      </span>
                    </div>
                  ) : (
                    <div>
                      <span style={{ fontWeight: 600, color: "var(--primary)" }}>Select PDF document</span>
                      <span style={{ display: "block", fontSize: "12px", color: "var(--text-muted)", marginTop: "4px" }}>
                        Maximum upload size: 50MB. Safe magic bytes scan applied.
                      </span>
                    </div>
                  )}
                </label>

                {uploadError && (
                  <div style={{ display: "flex", gap: "8px", background: "rgba(239, 68, 68, 0.1)", border: "1px solid rgba(239, 68, 68, 0.2)", borderRadius: "8px", padding: "12px 16px", color: "var(--accent-crimson)", fontSize: "13px" }}>
                    <AlertCircle size={18} style={{ flexShrink: 0 }} />
                    <span>{uploadError}</span>
                  </div>
                )}

                {selectedFile && !uploadProgress && (
                  <button onClick={handleFileUpload} className="btn-primary" style={{ justifyContent: "center" }}>
                    Validate and Secure Upload
                  </button>
                )}

                {uploadProgress && (
                  <div className="progress-container">
                    <div className="progress-bar" style={{ width: `${uploadProgress}%` }}></div>
                    <span className="progress-text">Uploading and extracting thumbnail...</span>
                  </div>
                )}

              </div>
            ) : (
              <div className="upload-success-indicator">
                <FileText size={24} style={{ color: "var(--primary)" }} />
                <div style={{ flexGrow: 1 }}>
                  <span style={{ display: "block", fontWeight: 600, fontSize: "14px" }}>
                    {uploadedDetails.original_filename}
                  </span>
                  <span style={{ display: "block", fontSize: "12px", color: "var(--text-muted)" }}>
                    {(uploadedDetails.file_size_bytes / 1024).toFixed(0)} KB • Scan Passed • Thumbnail Generated
                  </span>
                </div>
                <button 
                  onClick={() => { setSelectedFile(null); setUploadedDetails(null); setUploadProgress(null); }}
                  className="btn-secondary delete-btn"
                >
                  <Trash2 size={16} />
                </button>
              </div>
            )}
          </div>

          {/* Step 2: Publication Metadata */}
          <div className="glass-card form-section">
            <h3 style={{ fontSize: "16px", fontWeight: 700, marginBottom: "20px", textTransform: "uppercase", color: "var(--primary)", letterSpacing: "0.05em" }}>
              Step 2: Publication Metadata
            </h3>

            <form onSubmit={handleFormSubmit} style={{ display: "flex", flexDirection: "column", gap: "20px" }}>
              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                <label className="form-label">Publication Title</label>
                <input
                  required
                  type="text"
                  className="glass-input"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="e.g. Soil Conservation Measures in Siwalik Sub-catchment Areas"
                />
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                <label className="form-label">Abstract / Executive Summary</label>
                <textarea
                  required
                  className="glass-input"
                  rows={5}
                  value={abstract}
                  onChange={(e) => setAbstract(e.target.value)}
                  placeholder="Provide a detailed summary describing the scope, methodology, and key conservation findings..."
                />
              </div>

              <div className="form-row">
                <div style={{ display: "flex", flexDirection: "column", gap: "6px", flex: 1 }}>
                  <label className="form-label">Content Type</label>
                  <select 
                    className="glass-input"
                    value={contentType}
                    onChange={(e) => setContentType(e.target.value)}
                  >
                    <option value="research_paper">Research Paper</option>
                    <option value="journal">Journal</option>
                    <option value="brochure">Brochure</option>
                  </select>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "6px", flex: 1 }}>
                  <label className="form-label">Publication Year</label>
                  <input
                    required
                    type="number"
                    className="glass-input"
                    value={pubYear}
                    onChange={(e) => setPubYear(e.target.value)}
                    placeholder="2026"
                  />
                </div>
              </div>

              <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                <label className="form-label">Metadata Tags (Comma-separated)</label>
                <input
                  type="text"
                  className="glass-input"
                  value={tags}
                  onChange={(e) => setTags(e.target.value)}
                  placeholder="Churia, Reforestation, Soil Erosion, Catchment Management"
                />
              </div>

              <button 
                type="submit" 
                className="btn-primary" 
                disabled={submitting || !uploadedDetails}
                style={{ width: "100%", justifyContent: "center", marginTop: "12px", opacity: (!uploadedDetails) ? 0.6 : 1 }}
              >
                {submitting ? "Submitting Publication..." : "Queue Draft for Reviewer Consensus"}
              </button>
            </form>
          </div>

        </div>

      </div>

      <style jsx>{`
        .drag-drop-zone {
          border: 2px dashed var(--border-glass);
          border-radius: 12px;
          padding: 40px 20px;
          text-align: center;
          cursor: pointer;
          display: flex;
          flex-direction: column;
          align-items: center;
          background: rgba(0, 0, 0, 0.2);
          transition: all 0.2s ease;
        }
        .drag-drop-zone:hover {
          border-color: var(--primary);
          background: rgba(16, 185, 129, 0.03);
        }
        
        .upload-section {
          padding: 28px;
          background: rgba(7, 18, 10, 0.5);
        }

        .progress-container {
          position: relative;
          height: 36px;
          background: rgba(0, 0, 0, 0.4);
          border-radius: 6px;
          overflow: hidden;
          display: flex;
          align-items: center;
        }
        .progress-bar {
          height: 100%;
          background: var(--primary-glow);
          border-right: 2px solid var(--primary);
          transition: width 0.3s ease;
        }
        .progress-text {
          position: absolute;
          width: 100%;
          text-align: center;
          font-size: 12px;
          font-weight: 600;
          color: var(--text-main);
          z-index: 2;
        }

        .upload-success-indicator {
          display: flex;
          align-items: center;
          gap: 16px;
          padding: 16px;
          background: rgba(16, 185, 129, 0.08);
          border: 1px solid rgba(16, 185, 129, 0.2);
          border-radius: 8px;
        }
        .delete-btn {
          padding: 8px;
          border-color: rgba(239, 68, 68, 0.2);
          color: var(--accent-crimson);
        }
        .delete-btn:hover {
          background-color: rgba(239, 68, 68, 0.08);
          border-color: var(--accent-crimson);
        }

        .form-section {
          padding: 28px;
          background: rgba(7, 18, 10, 0.5);
        }
        .form-label {
          font-size: 11px;
          font-weight: 600;
          color: var(--text-muted);
          text-transform: uppercase;
        }
        .form-row {
          display: flex;
          gap: 20px;
        }
        @media (max-width: 576px) {
          .form-row {
            flex-direction: column;
          }
        }
      `}</style>
    </main>
  );
}
