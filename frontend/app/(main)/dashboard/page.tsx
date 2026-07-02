'use client'

import '../../../src/styles/dashboard.css'

import { useEffect, useMemo, useState } from 'react'
import { useRouter } from 'next/navigation'
import { FilePlus2, Upload, RefreshCw, MessageSquare, Loader2 } from 'lucide-react'

import { api } from '../../../src/lib/api'
import { useAuth } from '../../../src/context/AuthContext'
import {
  AdminContentItem,
  FilterKey,
  ReviewComment,
  STATUS_FILTERS,
  statusBadge,
  fmtDate,
} from '../../../src/lib/review'

export default function ResearcherDashboard() {
  const { user, loading } = useAuth()
  const router = useRouter()

  const [items, setItems] = useState<AdminContentItem[]>([])
  const [busy, setBusy] = useState(false)
  const [filter, setFilter] = useState<FilterKey>('accepted')
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)

  // publish form
  const [form, setForm] = useState({ title: '', abstract: '', content_type: 'research_paper', year: '' })
  const [file, setFile] = useState<File | null>(null)

  // per-item remarks + resubmit
  const [remarks, setRemarks] = useState<Record<string, ReviewComment[]>>({})
  const [resubmitFile, setResubmitFile] = useState<Record<string, File | null>>({})

  useEffect(() => {
    if (!loading && !user) router.push('/login')
  }, [loading, user, router])

  const load = async () => {
    try {
      setBusy(true)
      const res = await api.get('/admin/content', { params: { limit: 100 } })
      setItems(res.data?.items ?? [])
    } catch {
      setMsg({ kind: 'error', text: 'Could not load your submissions.' })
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

  const uploadFile = async (contentId: string, f: File) => {
    const fd = new FormData()
    fd.append('content_id', contentId)
    fd.append('file', f)
    await api.post('/files/upload', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
  }

  const publish = async () => {
    if (!form.title.trim() || form.title.trim().length < 3) {
      setMsg({ kind: 'error', text: 'Title must be at least 3 characters.' })
      return
    }
    if (!file) {
      setMsg({ kind: 'error', text: 'Please attach a document file.' })
      return
    }
    try {
      setBusy(true)
      setMsg(null)
      // 1. create draft
      const draft = await api.post('/admin/content', {
        title: form.title.trim(),
        abstract: form.abstract || null,
        content_type: form.content_type,
        author_ids: [],
        tags: [],
        language: 'en',
        publication_year: form.year ? Number(form.year) : null,
        metadata: {},
      })
      const id = draft.data.id
      // 2. upload file, 3. submit for review
      await uploadFile(id, file)
      await api.post(`/admin/content/${id}/submit`)
      setMsg({ kind: 'ok', text: 'Submitted to the reviewer panel. You will be notified of the decision.' })
      setForm({ title: '', abstract: '', content_type: 'research_paper', year: '' })
      setFile(null)
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || e?.response?.data?.message || 'Submission failed.' })
    } finally {
      setBusy(false)
    }
  }

  const loadRemarks = async (id: string) => {
    try {
      const res = await api.get(`/review/${id}/comments`)
      setRemarks((r) => ({ ...r, [id]: res.data?.comments ?? [] }))
    } catch {
      setRemarks((r) => ({ ...r, [id]: [] }))
    }
  }

  const resubmit = async (id: string) => {
    try {
      setBusy(true)
      const f = resubmitFile[id]
      if (f) await uploadFile(id, f)
      await api.post(`/admin/content/${id}/submit`)
      setMsg({ kind: 'ok', text: 'Revision resubmitted to the reviewer panel.' })
      setResubmitFile((r) => ({ ...r, [id]: null }))
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Resubmit failed.' })
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="dash"><Loader2 className="dash-thumb-spin" /> Loading…</div>

  return (
    <div className="dash">
      <div className="dash-header">
        <div>
          <div className="dash-eyebrow">Researcher</div>
          <h1 className="dash-title">My Publications</h1>
          <p className="dash-subtitle">Submit documents to the 3-reviewer panel and track decisions.</p>
        </div>
        <button className="btn btn-ghost" onClick={load} disabled={busy}><RefreshCw size={15} /> Refresh</button>
      </div>

      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      {/* ── Publish form ── */}
      <div className="dash-panel" style={{ marginTop: 16 }}>
        <h2><FilePlus2 size={18} style={{ display: 'inline', marginRight: 8 }} /> New Publication</h2>
        <div className="field">
          <label>Title</label>
          <input value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} placeholder="Document title" />
        </div>
        <div className="field">
          <label>Abstract</label>
          <textarea value={form.abstract} onChange={(e) => setForm({ ...form, abstract: e.target.value })} placeholder="Short description / abstract" />
        </div>
        <div className="field-row">
          <div className="field">
            <label>Type</label>
            <select value={form.content_type} onChange={(e) => setForm({ ...form, content_type: e.target.value })}>
              <option value="research_paper">Research Paper</option>
              <option value="journal">Journal</option>
              <option value="brochure">Brochure</option>
            </select>
          </div>
          <div className="field">
            <label>Publication Year</label>
            <input type="number" value={form.year} onChange={(e) => setForm({ ...form, year: e.target.value })} placeholder="2024" />
          </div>
        </div>
        <div className="field">
          <label>Document file (PDF / DOCX)</label>
          <input type="file" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
        </div>
        <button className="btn btn-primary" onClick={publish} disabled={busy}>
          <Upload size={15} /> {busy ? 'Submitting…' : 'Submit for Review'}
        </button>
      </div>

      {/* ── Filters ── */}
      <div className="dash-filters">
        {STATUS_FILTERS.map((f) => (
          <button key={f.key} className={`dash-filter ${filter === f.key ? 'active' : ''}`} onClick={() => setFilter(f.key)}>
            {f.label}
          </button>
        ))}
      </div>

      {/* ── Submissions ── */}
      {filtered.length === 0 ? (
        <div className="dash-state">No submissions in this view.</div>
      ) : (
        <div className="dash-grid">
          {filtered.map((it) => {
            const b = statusBadge(it.status)
            return (
              <div key={it.id} className="dash-card">
                <div className="dash-card-head">
                  <div className="dash-card-title">{it.title}</div>
                  <span className={`badge ${b.cls}`}>{b.label}</span>
                </div>
                {it.abstract && <p className="dash-card-abstract">{it.abstract}</p>}
                <div className="dash-card-meta">
                  <span>{it.content_type?.replace(/_/g, ' ')}</span>
                  <span>Submitted {fmtDate(it.submitted_at || it.created_at)}</span>
                  {it.bypass_review && <span className="badge badge-bypass">BYPASSED</span>}
                </div>

                <div className="dash-card-actions">
                  <button className="btn btn-ghost" onClick={() => loadRemarks(it.id)}>
                    <MessageSquare size={14} /> Reviewer remarks
                  </button>
                </div>

                {remarks[it.id] && (
                  remarks[it.id].length === 0
                    ? <div className="dash-note">No remarks yet.</div>
                    : remarks[it.id].map((c, i) => (
                        <div key={i} className="remark">
                          <div className="remark-decision">{c.decision?.replace(/_/g, ' ')}</div>
                          <div>{c.comments || '—'}</div>
                        </div>
                      ))
                )}

                {it.status === 'revision_requested' && (
                  <div className="dash-note warn">
                    Revision requested. Upload a corrected file and resubmit:
                    <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap', alignItems: 'center' }}>
                      <input type="file" onChange={(e) => setResubmitFile((r) => ({ ...r, [it.id]: e.target.files?.[0] ?? null }))} />
                      <button className="btn btn-revise" onClick={() => resubmit(it.id)} disabled={busy}>
                        <RefreshCw size={14} /> Resubmit
                      </button>
                    </div>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
