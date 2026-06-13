"use client";

import React, { useState, useEffect, useRef } from "react";
import { useRouter } from "next/navigation";
import { useAuth, UserRole } from "@/context/AuthContext";
import { Check, X, AlertTriangle, Clock, Lock, Unlock, HelpCircle, FileText } from "lucide-react";

// Helper to format ticking seconds to HH:MM:SS
const formatTime = (totalSeconds: number) => {
  const hrs = Math.floor(totalSeconds / 3600);
  const mins = Math.floor((totalSeconds % 3600) / 60);
  const secs = totalSeconds % 60;
  return [
    hrs.toString().padStart(2, "0"),
    mins.toString().padStart(2, "0"),
    secs.toString().padStart(2, "0"),
  ].join(":");
};

export default function ReviewQueue() {
  const router = useRouter();
  const { user, api } = useAuth();

  const [queue, setQueue] = useState<any[]>([]);
  const [bypassStatus, setBypassStatus] = useState<any>(null);
  
  // Ticking countdown states
  const [timeUntilUnlock, setTimeUntilUnlock] = useState(0);
  const [timeRemaining, setTimeRemaining] = useState(0);
  
  const [loading, setLoading] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Voting modals state
  const [activeDecisionId, setActiveDecisionId] = useState<string | null>(null);
  const [voteType, setVoteType] = useState<"approved" | "rejected">("approved");
  const [voteComments, setVoteComments] = useState("");
  const [voteLoading, setVoteLoading] = useState(false);

  // Bypass modals state
  const [activeBypassId, setActiveBypassId] = useState<string | null>(null);
  const [bypassReason, setBypassReason] = useState("");
  const [bypassLoading, setBypassLoading] = useState(false);

  // References for count down loop
  const timerRef = useRef<NodeJS.Timeout | null>(null);

  // Authorization Check
  const isReviewer = user && [UserRole.REVIEWER, UserRole.SUPERADMIN].includes(user.role);
  const isOperator = user && [UserRole.OPERATOR, UserRole.SUPERADMIN].includes(user.role);

  const fetchQueueData = async () => {
    try {
      // Fetch queue
      const queueResp = await api.get("/review/queue");
      setQueue(queueResp.data);

      // Fetch bypass status
      const statusResp = await api.get("/review/bypass-status");
      setBypassStatus(statusResp.data);
      setTimeUntilUnlock(statusResp.data.time_until_unlock_seconds);
      setTimeRemaining(statusResp.data.time_remaining_seconds);
    } catch (err) {
      console.error(err);
      setErrorMsg("Failed to synchronize with the review queue database.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (!user) {
      router.push("/login");
      return;
    }

    if (!isReviewer && !isOperator) {
      // Will render Access Denied message
      setLoading(false);
      return;
    }

    fetchQueueData();
  }, [user]);

  // Countdown timer loop
  useEffect(() => {
    timerRef.current = setInterval(() => {
      setTimeUntilUnlock((prev) => {
        if (prev <= 1) {
          // Trigger refresh when timer runs out
          fetchQueueData();
          return 0;
        }
        return prev - 1;
      });

      setTimeRemaining((prev) => {
        if (prev <= 1) {
          fetchQueueData();
          return 0;
        }
        return prev - 1;
      });
    }, 1000);

    return () => {
      if (timerRef.current) clearInterval(timerRef.current);
    };
  }, []);

  const handleVoteSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeDecisionId) return;
    setVoteLoading(true);

    try {
      await api.post(`/review/${activeDecisionId}/decision`, {
        decision: voteType,
        comments: voteComments || null,
      });
      setActiveDecisionId(null);
      setVoteComments("");
      fetchQueueData();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to submit decision.");
    } finally {
      setVoteLoading(false);
    }
  };

  const handleBypassSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeBypassId) return;
    if (bypassReason.length < 10) {
      alert("Please provide a bypass reason of at least 10 characters.");
      return;
    }
    setBypassLoading(true);

    try {
      await api.post(`/review/${activeBypassId}/bypass`, {
        bypass_reason: bypassReason,
      });
      setActiveBypassId(null);
      setBypassReason("");
      fetchQueueData();
    } catch (err: any) {
      alert(err.response?.data?.detail || "Failed to execute bypass publishing.");
    } finally {
      setBypassLoading(false);
    }
  };

  if (!user) return null;

  if (!isReviewer && !isOperator) {
    return (
      <main className="page-offset" style={{ minHeight: "100vh", display: "flex", justifyContent: "center", alignItems: "center", padding: "24px" }}>
        <div className="glass-card error-card" style={{ maxWidth: "500px", padding: "40px", textAlign: "center" }}>
          <AlertTriangle size={64} style={{ color: "var(--accent-crimson)", marginBottom: "20px" }} />
          <h2 style={{ fontSize: "24px", fontWeight: 700, marginBottom: "12px" }}>Access Denied</h2>
          <p style={{ color: "var(--text-muted)", lineHeight: 1.6, marginBottom: "24px" }}>
            This panel is locked and reserved for certified Reviewers and System Operators. 
            Please sign in using an authorized officer profile.
          </p>
          <button onClick={() => router.push("/login")} className="btn-primary">Go to Login Portal</button>
        </div>
      </main>
    );
  }

  return (
    <main className="page-offset" style={{ minHeight: "100vh", padding: "40px 24px 80px 24px" }}>
      <div style={{ maxWidth: "1280px", margin: "0 auto" }}>
        
        {/* Header Section */}
        <div style={{ display: "flex", flexWrap: "wrap", justifyContent: "space-between", alignItems: "center", gap: "24px", marginBottom: "32px" }}>
          <div>
            <h2 style={{ fontSize: "28px", fontWeight: 800 }}>Consensus Review Queue</h2>
            <p style={{ color: "var(--text-muted)" }}>Vote on drafts or override reviews under authorized conditions.</p>
          </div>

          {/* Time Lock Bypass Widget */}
          {bypassStatus && (
            <div className={`glass-card time-lock-widget ${bypassStatus.is_unlocked ? "unlocked" : "locked"}`}>
              {bypassStatus.is_unlocked ? (
                <>
                  <Unlock size={24} style={{ color: "var(--primary)" }} />
                  <div>
                    <span style={{ fontSize: "11px", textTransform: "uppercase", fontWeight: 700, color: "var(--primary)", display: "block" }}>
                      Bypass Window Active
                    </span>
                    <span style={{ fontSize: "18px", fontWeight: 800 }}>
                      {formatTime(timeRemaining)}
                    </span>
                  </div>
                </>
              ) : (
                <>
                  <Lock size={24} style={{ color: "var(--accent-gold)" }} />
                  <div>
                    <span style={{ fontSize: "11px", textTransform: "uppercase", fontWeight: 700, color: "var(--accent-gold)", display: "block" }}>
                      Bypass Window Locked
                    </span>
                    <span style={{ fontSize: "13px", color: "var(--text-muted)", display: "block" }}>
                      Unlocks in {formatTime(timeUntilUnlock)}
                    </span>
                  </div>
                </>
              )}
            </div>
          )}
        </div>

        {/* Queue listing */}
        {loading ? (
          <div style={{ display: "flex", justifyContent: "center", padding: "80px 0" }}>
            <div className="spinner"></div>
          </div>
        ) : errorMsg ? (
          <div className="error-alert">
            <span>{errorMsg}</span>
          </div>
        ) : queue.length === 0 ? (
          <div className="glass-card empty-state">
            <Check size={48} style={{ color: "var(--primary)", marginBottom: "16px" }} />
            <h3>Review Queue Empty</h3>
            <p>All submitted publication drafts have reached consensus and are published or rejected.</p>
          </div>
        ) : (
          <div style={{ display: "flex", flexDirection: "column", gap: "24px" }}>
            {queue.map((item) => {
              // Check if user has already voted
              const userVote = item.decisions.find((d: any) => d.reviewer_id === user.id);
              const alreadyVoted = userVote && userVote.decision !== "pending";

              return (
                <article key={item.id} className="glass-card queue-card">
                  <div className="queue-card-grid">
                    
                    {/* Draft Info */}
                    <div className="draft-details">
                      <span className={`badge badge-review`}>
                        {item.content_type.replace("_", " ")} • {item.publication_year}
                      </span>
                      <h3 style={{ fontSize: "20px", fontWeight: 700, margin: "12px 0 8px 0" }}>{item.title}</h3>
                      <p style={{ color: "var(--text-muted)", fontSize: "14px", lineHeight: 1.5, marginBottom: "16px" }}>{item.abstract}</p>
                      
                      <div style={{ display: "flex", gap: "16px", fontSize: "12px", color: "var(--text-muted)" }}>
                        <span>Submitter: {item.submitter_name || "Publisher"}</span>
                        <span>•</span>
                        <span>Date: {new Date(item.submitted_at).toLocaleDateString()}</span>
                      </div>
                    </div>

                    {/* Decision Slots & Controls */}
                    <div className="decision-panel">
                      <h4 style={{ fontSize: "12px", textTransform: "uppercase", color: "var(--text-muted)", fontWeight: 700, marginBottom: "12px" }}>
                        Reviewer Votes ({item.votes_cast}/3 Slots filled)
                      </h4>

                      <div style={{ display: "flex", flexDirection: "column", gap: "8px", marginBottom: "20px" }}>
                        {item.decisions.map((dec: any, idx: number) => (
                          <div key={idx} className="vote-slot-row">
                            <span style={{ fontSize: "13px", fontWeight: 500 }}>{dec.reviewer_name}</span>
                            {dec.decision === "approved" ? (
                              <span style={{ fontSize: "11px", color: "var(--primary)", display: "flex", alignItems: "center", gap: "4px" }}>
                                <Check size={14} /> Approved
                              </span>
                            ) : dec.decision === "rejected" ? (
                              <span style={{ fontSize: "11px", color: "var(--accent-crimson)", display: "flex", alignItems: "center", gap: "4px" }}>
                                <X size={14} /> Rejected
                              </span>
                            ) : (
                              <span style={{ fontSize: "11px", color: "var(--text-muted)" }}>Pending</span>
                            )}
                          </div>
                        ))}
                      </div>

                      {/* Control buttons */}
                      <div style={{ display: "flex", gap: "10px", marginTop: "auto" }}>
                        {isReviewer && (
                          <button
                            disabled={alreadyVoted}
                            onClick={() => setActiveDecisionId(item.id)}
                            className="btn-primary"
                            style={{ flex: 1, padding: "8px 12px", fontSize: "13px" }}
                          >
                            {alreadyVoted ? "Vote Cast" : "Cast Vote"}
                          </button>
                        )}

                        {isOperator && (
                          <button
                            disabled={!bypassStatus?.is_unlocked}
                            onClick={() => setActiveBypassId(item.id)}
                            className="btn-secondary"
                            style={{ 
                              flex: 1, 
                              padding: "8px 12px", 
                              fontSize: "13px", 
                              borderColor: bypassStatus?.is_unlocked ? "var(--accent-gold)" : "rgba(255,255,255,0.08)",
                              color: bypassStatus?.is_unlocked ? "var(--accent-gold)" : "var(--text-muted)"
                            }}
                          >
                            Bypass Review
                          </button>
                        )}
                      </div>
                    </div>

                  </div>
                </article>
              );
            })}
          </div>
        )}

        {/* ── Vote Submission Modal ── */}
        {activeDecisionId && (
          <div className="modal-backdrop">
            <div className="glass-card modal-card">
              <h3 style={{ fontSize: "20px", fontWeight: 700, marginBottom: "16px" }}>Cast Consensus Decision</h3>
              <form onSubmit={handleVoteSubmit} style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
                
                <div style={{ display: "flex", gap: "16px" }}>
                  <label className={`vote-radio-label ${voteType === "approved" ? "active-approve" : ""}`}>
                    <input 
                      type="radio" 
                      name="decision" 
                      value="approved" 
                      checked={voteType === "approved"}
                      onChange={() => setVoteType("approved")}
                      style={{ display: "none" }}
                    />
                    <Check size={16} />
                    Approve Draft
                  </label>

                  <label className={`vote-radio-label ${voteType === "rejected" ? "active-reject" : ""}`}>
                    <input 
                      type="radio" 
                      name="decision" 
                      value="rejected" 
                      checked={voteType === "rejected"}
                      onChange={() => setVoteType("rejected")}
                      style={{ display: "none" }}
                    />
                    <X size={16} />
                    Reject Draft
                  </label>
                </div>

                <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                  <label style={{ fontSize: "12px", color: "var(--text-muted)" }}>Comments / Rationale</label>
                  <textarea
                    required
                    className="glass-input"
                    rows={4}
                    value={voteComments}
                    onChange={(e) => setVoteComments(e.target.value)}
                    placeholder="Provide detailed feedback or observations..."
                  />
                </div>

                <div style={{ display: "flex", gap: "12px", justifyContent: "flex-end", marginTop: "10px" }}>
                  <button type="button" onClick={() => setActiveDecisionId(null)} className="btn-secondary">Cancel</button>
                  <button type="submit" className="btn-primary" disabled={voteLoading}>
                    {voteLoading ? "Submitting..." : "Submit Vote"}
                  </button>
                </div>

              </form>
            </div>
          </div>
        )}

        {/* ── Operator Bypass Modal ── */}
        {activeBypassId && (
          <div className="modal-backdrop">
            <div className="glass-card modal-card">
              <h3 style={{ fontSize: "20px", fontWeight: 700, marginBottom: "8px", color: "var(--accent-gold)" }}>
                Emergency Consensus Bypass
              </h3>
              <p style={{ fontSize: "13px", color: "var(--text-muted)", marginBottom: "20px" }}>
                By bypassing review, you will publish this draft immediately. Bypasses are audited.
              </p>
              
              <form onSubmit={handleBypassSubmit} style={{ display: "flex", flexDirection: "column", gap: "18px" }}>
                
                <div style={{ display: "flex", flexDirection: "column", gap: "6px" }}>
                  <label style={{ fontSize: "12px", color: "var(--text-muted)" }}>Justification Reason (min. 10 chars)</label>
                  <textarea
                    required
                    minLength={10}
                    className="glass-input"
                    rows={4}
                    value={bypassReason}
                    onChange={(e) => setBypassReason(e.target.value)}
                    placeholder="e.g. Government bulletin pre-approved by the Board Chair for urgent public release."
                  />
                </div>

                <div style={{ display: "flex", gap: "12px", justifyContent: "flex-end", marginTop: "10px" }}>
                  <button type="button" onClick={() => setActiveBypassId(null)} className="btn-secondary">Cancel</button>
                  <button type="submit" className="btn-primary" disabled={bypassLoading} style={{ backgroundColor: "var(--accent-gold)" }}>
                    {bypassLoading ? "Bypassing..." : "Force Publish Now"}
                  </button>
                </div>

              </form>
            </div>
          </div>
        )}

      </div>

      <style jsx>{`
        .time-lock-widget {
          display: flex;
          align-items: center;
          gap: 16px;
          padding: 12px 24px;
          background: rgba(8, 20, 12, 0.75);
        }
        .time-lock-widget.unlocked {
          border-color: var(--primary);
          box-shadow: 0 0 15px var(--primary-glow);
        }
        .time-lock-widget.locked {
          border-color: var(--accent-gold);
        }

        .queue-card {
          padding: 28px;
          background: rgba(7, 18, 10, 0.6);
        }
        .queue-card-grid {
          display: grid;
          grid-template-columns: 2fr 1fr;
          gap: 40px;
        }
        @media (max-width: 768px) {
          .queue-card-grid {
            grid-template-columns: 1fr;
          }
        }
        
        .decision-panel {
          border-left: 1px solid var(--border-glass);
          padding-left: 40px;
          display: flex;
          flex-direction: column;
        }
        @media (max-width: 768px) {
          .decision-panel {
            border-left: none;
            padding-left: 0;
            padding-top: 24px;
            border-top: 1px solid var(--border-glass);
          }
        }

        .vote-slot-row {
          display: flex;
          justify-content: space-between;
          padding: 8px 12px;
          background: rgba(0, 0, 0, 0.3);
          border-radius: 6px;
          border: 1px solid var(--border-glass);
        }

        /* Modal styling */
        .modal-backdrop {
          position: fixed;
          top: 0;
          left: 0;
          right: 0;
          bottom: 0;
          background: rgba(0, 0, 0, 0.7);
          backdrop-filter: blur(4px);
          display: flex;
          align-items: center;
          justify-content: center;
          z-index: 1100;
          padding: 24px;
        }
        .modal-card {
          width: 100%;
          max-width: 500px;
          padding: 32px;
          background: rgba(8, 20, 12, 0.95);
        }

        .vote-radio-label {
          flex: 1;
          display: flex;
          align-items: center;
          justify-content: center;
          gap: 8px;
          padding: 12px;
          border: 1px solid var(--border-glass);
          border-radius: 8px;
          cursor: pointer;
          font-weight: 600;
          font-size: 14px;
          color: var(--text-muted);
          transition: all 0.2s ease;
        }
        .vote-radio-label:hover {
          background: rgba(255,255,255,0.02);
        }
        .vote-radio-label.active-approve {
          border-color: var(--primary);
          color: var(--primary);
          background: rgba(16, 185, 129, 0.05);
        }
        .vote-radio-label.active-reject {
          border-color: var(--accent-crimson);
          color: var(--accent-crimson);
          background: rgba(239, 68, 68, 0.05);
        }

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
        .empty-state {
          display: flex;
          flex-direction: column;
          align-items: center;
          padding: 60px 20px;
          text-align: center;
          background: rgba(7, 18, 10, 0.4);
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
