'use client'

import '../../../../src/styles/dashboard.css'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { Check, X, RefreshCw, ExternalLink, Loader2, ShieldAlert } from 'lucide-react'

import { api } from '../../../../src/lib/api'
import { useAuth } from '../../../../src/context/AuthContext'
import { AdminContentItem, fmtDate } from '../../../../src/lib/review'

export default function ReviewerDashboard() {
  const { user, loading, role } = useAuth()
  const router = useRouter()

  const [items, setItems] = useState<AdminContentItem[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const [remark, setRemark] = useState<Record<string, string>>({})

  useEffect(() => {
    if (loading) return
    if (!user) { router.push('/login'); return }
    if (role !== 'reviewer' && role !== 'superadmin') router.push('/dashboard')
  }, [loading, user, role, router])

  const load = async () => {
    try {
      setBusy(true)
      const res = await api.get('/review/queue', { params: { limit: 100 } })
      setItems(res.data?.items ?? [])
    } catch {
      setMsg({ kind: 'error', text: 'Could not load the review queue.' })
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (user) load()
  }, [user])

  const decide = async (id: string, decision: 'approved' | 'rejected' | 'revision_requested') => {
    const comments = (remark[id] || '').trim()
    if ((decision === 'rejected' || decision === 'revision_requested') && comments.length < 10) {
      setMsg({ kind: 'error', text: 'Please write remarks (min 10 characters) when rejecting or requesting revision.' })
      return
    }
    try {
      setBusy(true)
      setMsg(null)
      await api.post(`/review/${id}/decide`, { decision, comments: comments || null })
      const label = decision === 'approved' ? 'accepted' : decision === 'rejected' ? 'rejected' : 'sent for revision'
      setMsg({ kind: 'ok', text: `Decision recorded — ${label}.` })
      setRemark((r) => ({ ...r, [id]: '' }))
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || e?.response?.data?.message || 'Could not submit decision.' })
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="dash"><Loader2 /> Loading…</div>

  return (
    <div className="dash">
      <div className="dash-header">
        <div>
          <div className="dash-eyebrow">Reviewer Panel</div>
          <h1 className="dash-title">Review Queue</h1>
          <p className="dash-subtitle">Accept, reject, or request a revision. All three reviewers must accept to publish.</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={busy}><RefreshCw size={15} /> Refresh</button>
      </div>

      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      {items.length === 0 ? (
        <div className="dash-state">Your review queue is empty. 🎉</div>
      ) : (
        <div className="dash-grid">
          {items.map((it) => (
            <div key={it.id} className="dash-card">
              <div className="dash-card-head">
                <div className="dash-card-title">{it.title}</div>
                <span className="badge badge-review">Awaiting your review</span>
              </div>
              {it.abstract && <p className="dash-card-abstract">{it.abstract}</p>}
              <div className="dash-card-meta">
                <span>{it.content_type?.replace(/_/g, ' ')}</span>
                <span>Submitted {fmtDate(it.submitted_at || it.created_at)}</span>
                {it.file_url && (
                  <a href={it.file_url} target="_blank" rel="noopener noreferrer" style={{ color: '#60a5fa', display: 'inline-flex', gap: 4, alignItems: 'center' }}>
                    <ExternalLink size={13} /> Open document
                  </a>
                )}
              </div>

              {it.bypass_review && (
                <div className="dash-note warn" style={{ display: 'flex', gap: 8 }}>
                  <ShieldAlert size={16} />
                  <span><strong>Bypassed.</strong> {it.bypass_reason || 'No reason provided.'}</span>
                </div>
              )}

              <div className="field" style={{ marginTop: 14 }}>
                <label>Remarks / suggestions (required to reject or request revision)</label>
                <textarea
                  value={remark[it.id] || ''}
                  onChange={(e) => setRemark((r) => ({ ...r, [it.id]: e.target.value }))}
                  placeholder="Your feedback for the researcher…"
                />
              </div>

              <div className="dash-card-actions">
                <button className="btn btn-approve" onClick={() => decide(it.id, 'approved')} disabled={busy}><Check size={15} /> Accept</button>
                <button className="btn btn-revise" onClick={() => decide(it.id, 'revision_requested')} disabled={busy}><RefreshCw size={15} /> Revise</button>
                <button className="btn btn-reject" onClick={() => decide(it.id, 'rejected')} disabled={busy}><X size={15} /> Reject</button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
