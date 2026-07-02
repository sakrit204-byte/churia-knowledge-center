'use client'

import '../../../../src/styles/dashboard.css'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import { RefreshCw, ShieldAlert, ExternalLink, Loader2, Zap, FileStack, Radar, Users, Images, Upload } from 'lucide-react'

import { api } from '../../../../src/lib/api'
import { useAuth } from '../../../../src/context/AuthContext'
import ApiExtraction from '../../../../src/components/dashboard/ApiExtraction'
import UsersManagement from '../../../../src/components/dashboard/UsersManagement'
import EventsManagement from '../../../../src/components/dashboard/EventsManagement'
import ManualUpload from '../../../../src/components/dashboard/ManualUpload'
import {
  AdminContentItem,
  FilterKey,
  STATUS_FILTERS,
  statusBadge,
  fmtDate,
} from '../../../../src/lib/review'

const BYPASSABLE = ['submitted', 'under_review', 'revision_requested']

export default function AdminDashboard() {
  const { user, loading, role } = useAuth()
  const router = useRouter()

  const [items, setItems] = useState<AdminContentItem[]>([])
  const [busy, setBusy] = useState(false)
  const [filter, setFilter] = useState<FilterKey>('accepted')
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)

  // bypass modal state
  const [bypassTarget, setBypassTarget] = useState<AdminContentItem | null>(null)
  const [reason, setReason] = useState('')
  const [confirm, setConfirm] = useState('')

  const [tab, setTab] = useState<'journals' | 'api' | 'users' | 'events' | 'upload'>('journals')
  const isSuper = role === 'superadmin'

  useEffect(() => {
    if (loading) return
    if (!user) { router.push('/login'); return }
    if (role !== 'operator' && role !== 'superadmin') router.push('/dashboard')
  }, [loading, user, role, router])

  const load = async () => {
    try {
      setBusy(true)
      const res = await api.get('/admin/content', { params: { limit: 200 } })
      setItems(res.data?.items ?? [])
    } catch {
      setMsg({ kind: 'error', text: 'Could not load journals.' })
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => {
    if (user) load()
  }, [user])

  const filtered = useMemo(() => {
    const f = STATUS_FILTERS.find((x) => x.key === filter)
    if (!f?.status) return items
    return items.filter((i) => i.status === f.status)
  }, [items, filter])

  const openBypass = (it: AdminContentItem) => {
    setBypassTarget(it)
    setReason('')
    setConfirm('')
  }

  const doBypass = async () => {
    if (!bypassTarget) return
    if (reason.trim().length < 20) {
      setMsg({ kind: 'error', text: 'Reason must be at least 20 characters (it is shown to the reviewers).' })
      return
    }
    try {
      setBusy(true)
      await api.post(`/admin/content/${bypassTarget.id}/bypass`, {
        reason: reason.trim(),
        confirmation: confirm.trim().toUpperCase(),
      })
      setMsg({ kind: 'ok', text: 'Bypass applied and published. All reviewers have been notified.' })
      setBypassTarget(null)
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || e?.response?.data?.message || 'Bypass failed.' })
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="dash"><Loader2 /> Loading…</div>

  return (
    <div className="dash">
      <div className="dash-header">
        <div>
          <div className="dash-eyebrow">{isSuper ? 'Super Admin' : 'Operator'}</div>
          <h1 className="dash-title">Researcher Journals</h1>
          <p className="dash-subtitle">Oversee every submission. {isSuper ? 'Bypass the panel when necessary (max 4/day) — a reason is required and reviewers are notified.' : 'Monitor the review pipeline.'}</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={busy}><RefreshCw size={15} /> Refresh</button>
      </div>

      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      {/* Tabs */}
      <div className="dash-filters" style={{ marginBottom: 22 }}>
        <button className={`dash-filter ${tab === 'journals' ? 'active' : ''}`} onClick={() => setTab('journals')}>
          <FileStack size={14} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} /> Researcher Journals
        </button>
        <button className={`dash-filter ${tab === 'events' ? 'active' : ''}`} onClick={() => setTab('events')}>
          <Images size={14} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} /> Events &amp; Media
        </button>
        <button className={`dash-filter ${tab === 'upload' ? 'active' : ''}`} onClick={() => setTab('upload')}>
          <Upload size={14} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} /> Add Document
        </button>
        {isSuper && (
          <button className={`dash-filter ${tab === 'api' ? 'active' : ''}`} onClick={() => setTab('api')}>
            <Radar size={14} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} /> API Extraction (RAG)
          </button>
        )}
        {isSuper && (
          <button className={`dash-filter ${tab === 'users' ? 'active' : ''}`} onClick={() => setTab('users')}>
            <Users size={14} style={{ display: 'inline', marginRight: 6, verticalAlign: '-2px' }} /> Users &amp; Reviewers
          </button>
        )}
      </div>

      {tab === 'api' && isSuper && <ApiExtraction />}
      {tab === 'users' && isSuper && <UsersManagement />}
      {tab === 'events' && <EventsManagement />}
      {tab === 'upload' && <ManualUpload />}

      {tab === 'journals' && (<>
      <div className="dash-filters">
        {STATUS_FILTERS.map((f) => (
          <button key={f.key} className={`dash-filter ${filter === f.key ? 'active' : ''}`} onClick={() => setFilter(f.key)}>
            {f.label}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="dash-state">No journals in this view.</div>
      ) : (
        <div className="dash-grid">
          {filtered.map((it) => {
            const b = statusBadge(it.status)
            return (
              <div key={it.id} className="dash-card">
                <div className="dash-card-head">
                  <div className="dash-card-title">{it.title}</div>
                  <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                    {it.bypass_review && <span className="badge badge-bypass">BYPASSED</span>}
                    <span className={`badge ${b.cls}`}>{b.label}</span>
                  </div>
                </div>
                {it.abstract && <p className="dash-card-abstract">{it.abstract}</p>}
                <div className="dash-card-meta">
                  <span>{it.content_type?.replace(/_/g, ' ')}</span>
                  <span>Updated {fmtDate(it.updated_at || it.created_at)}</span>
                  {it.file_url && (
                    <a href={it.file_url} target="_blank" rel="noopener noreferrer" style={{ color: '#60a5fa', display: 'inline-flex', gap: 4, alignItems: 'center' }}>
                      <ExternalLink size={13} /> Open
                    </a>
                  )}
                </div>

                {it.bypass_review && it.bypass_reason && (
                  <div className="dash-note warn"><strong>Bypass reason:</strong> {it.bypass_reason}</div>
                )}

                {BYPASSABLE.includes(it.status) && (
                  <div className="dash-card-actions">
                    <button className="btn btn-danger" onClick={() => openBypass(it)} disabled={busy}>
                      <Zap size={15} /> Bypass panel
                    </button>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
      </>)}

      {/* ── Dedicated bypass flow ── */}
      {bypassTarget && (
        <div className="modal-overlay" onClick={() => setBypassTarget(null)}>
          <div className="modal" onClick={(e) => e.stopPropagation()}>
            <h3 style={{ display: 'flex', gap: 8, alignItems: 'center' }}><ShieldAlert size={20} color="#e879f9" /> Bypass the reviewer panel</h3>
            <p className="dash-subtitle" style={{ marginBottom: 16 }}>“{bypassTarget.title}”</p>

            <div className="dash-note warn">
              This publishes the document immediately without the 3-reviewer consensus.
              Your reason is <strong>shown to all reviewers</strong> and they are notified instantly.
              {isSuper && ' Super admins may bypass at most 4 times per day.'}
            </div>

            <div className="field" style={{ marginTop: 16 }}>
              <label>Reason (min 20 chars — visible to reviewers)</label>
              <textarea value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Why is this bypass necessary?" />
            </div>
            <div className="field">
              <label>Type CONFIRM to proceed</label>
              <input value={confirm} onChange={(e) => setConfirm(e.target.value)} placeholder="CONFIRM" />
            </div>

            <div className="dash-card-actions">
              <button className="btn btn-danger" onClick={doBypass} disabled={busy || confirm.trim().toUpperCase() !== 'CONFIRM'}>
                <Zap size={15} /> {busy ? 'Applying…' : 'Confirm bypass'}
              </button>
              <button className="btn btn-ghost" onClick={() => setBypassTarget(null)} disabled={busy}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
