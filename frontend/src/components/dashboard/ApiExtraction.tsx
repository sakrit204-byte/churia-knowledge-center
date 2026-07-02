'use client'

import { useEffect, useState } from 'react'
import { Plus, Radar, Trash2, RefreshCw, Loader2, Link2, KeyRound, Copy, Check, BookOpen, ExternalLink, ListChecks, Play } from 'lucide-react'

import { api } from '../../lib/api'
import { fmtDate } from '../../lib/review'

const API_BASE = process.env.NEXT_PUBLIC_API_URL || ''

interface ApiKey {
  id: string
  name: string
  key_prefix: string
  is_active: boolean
  last_used_at?: string | null
  created_at: string
}

interface ImportSource {
  id: string
  name: string
  url: string
  is_active: boolean
  created_at: string
  last_run_at?: string | null
  last_status?: string | null
  last_error?: string | null
  last_result?: Record<string, number> | null
}

/**
 * API Extraction (RAG) — superadmin registers external API/URL sources; the
 * ingestion engine only "roams" a source when Roam is pressed.
 */
export default function ApiExtraction() {
  const [sources, setSources] = useState<ImportSource[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const [form, setForm] = useState({ name: '', url: '', headers: '' })
  const [running, setRunning] = useState<Record<string, boolean>>({})

  // API keys
  const [keys, setKeys] = useState<ApiKey[]>([])
  const [keyName, setKeyName] = useState('')
  const [issued, setIssued] = useState<{ name: string; api_key: string } | null>(null)
  const [copied, setCopied] = useState(false)

  const loadKeys = async () => {
    try { const r = await api.get('/admin/api-keys'); setKeys(r.data?.items ?? []) } catch { /* super only */ }
  }
  const issueKey = async () => {
    if (keyName.trim().length < 2) { setMsg({ kind: 'error', text: 'Give the key a name (which site it is for).' }); return }
    try {
      const r = await api.post('/admin/api-keys', { name: keyName.trim() })
      setIssued({ name: r.data.name, api_key: r.data.api_key }); setKeyName(''); setCopied(false); loadKeys()
    } catch (e: any) { setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not issue key.' }) }
  }
  const revokeKey = async (id: string) => {
    if (!window.confirm('Revoke this key? The partner site will lose access immediately.')) return
    try { await api.delete(`/admin/api-keys/${id}`); loadKeys() } catch { /* ignore */ }
  }

  // Scraping / document discovery
  const [runs, setRuns] = useState<any[]>([])
  const [modelInfo, setModelInfo] = useState<{ model: string; model_enabled: boolean } | null>(null)
  const [scraping, setScraping] = useState(false)
  const anyRunning = runs.some((r) => r.status === 'running')

  const loadRuns = async () => {
    try {
      const r = await api.get('/admin/scrape/runs')
      setRuns(r.data?.items ?? [])
      setModelInfo({ model: r.data?.model, model_enabled: r.data?.model_enabled })
    } catch { /* super only */ }
  }
  const startScrape = async () => {
    try {
      setScraping(true)
      await api.post('/admin/scrape/run')
      setMsg({ kind: 'ok', text: 'Scraping started — the model loads for this run and unloads when it finishes. The table updates automatically.' })
      loadRuns()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not start scraping.' })
    } finally { setScraping(false) }
  }

  const load = async () => {
    try {
      setBusy(true)
      const res = await api.get('/imports/sources')
      setSources(res.data ?? [])
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not load sources (super admin only).' })
    } finally {
      setBusy(false)
    }
  }

  useEffect(() => { load(); loadKeys(); loadRuns() }, [])

  // Auto-refresh the runs table while a scrape is in progress.
  useEffect(() => {
    if (!anyRunning) return
    const t = setInterval(loadRuns, 5000)
    return () => clearInterval(t)
  }, [anyRunning])

  const add = async () => {
    if (!form.name.trim() || !/^https?:\/\//.test(form.url.trim())) {
      setMsg({ kind: 'error', text: 'Provide a name and a valid http(s) URL.' })
      return
    }
    let headers: Record<string, string> = {}
    if (form.headers.trim()) {
      try {
        headers = JSON.parse(form.headers)
      } catch {
        setMsg({ kind: 'error', text: 'Headers must be valid JSON, e.g. {"Authorization":"Bearer …"}.' })
        return
      }
    }
    try {
      setBusy(true)
      await api.post('/imports/sources', { name: form.name.trim(), url: form.url.trim(), headers })
      setForm({ name: '', url: '', headers: '' })
      setMsg({ kind: 'ok', text: 'Source registered. Press Roam to extract.' })
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not add source.' })
    } finally {
      setBusy(false)
    }
  }

  const roam = async (id: string) => {
    try {
      setRunning((r) => ({ ...r, [id]: true }))
      setMsg(null)
      await api.post(`/imports/sources/${id}/run`)
      setMsg({ kind: 'ok', text: 'Roam started — the RAG tool is extracting PDFs from this API in the background. Refresh for results.' })
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not start roam.' })
    } finally {
      setRunning((r) => ({ ...r, [id]: false }))
    }
  }

  const del = async (id: string) => {
    try {
      setBusy(true)
      await api.delete(`/imports/sources/${id}`)
      load()
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Could not delete.' })
    } finally {
      setBusy(false)
    }
  }

  const statusBadge = (s?: string | null) => {
    if (s === 'success') return 'badge-published'
    if (s === 'failed') return 'badge-rejected'
    if (s === 'running') return 'badge-review'
    return 'badge-draft'
  }

  return (
    <div>
      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      {/* ── Data API & keys — share data directly with partner sites ── */}
      <div className="dash-panel" style={{ marginTop: 16 }}>
        <h2><KeyRound size={18} style={{ display: 'inline', marginRight: 8 }} /> Data API &amp; Keys — share data directly</h2>
        <p className="dash-subtitle" style={{ marginBottom: 12 }}>
          Partner websites pull our published documents straight from the data API — no scraping, no RAG tool needed.
          Issue a key per partner (only its prefix is shown again); they send it as <code>X-API-Key</code> to{' '}
          <code>{API_BASE}/data/documents</code>.
        </p>
        <div style={{ display: 'flex', gap: 10, flexWrap: 'wrap', marginBottom: 14 }}>
          <a className="btn btn-ghost" href={`${API_BASE}/data/onboarding`} target="_blank" rel="noopener noreferrer"><ListChecks size={14} /> Access Onboarding &amp; Prerequisites</a>
          <a className="btn btn-ghost" href={`${API_BASE}/data/guide`} target="_blank" rel="noopener noreferrer"><BookOpen size={14} /> Our API Users Guide</a>
          <a className="btn btn-ghost" href={`${API_BASE}/data/documents?limit=5`} target="_blank" rel="noopener noreferrer"><ExternalLink size={14} /> Example response</a>
        </div>

        <div className="dash-note" style={{ marginBottom: 14 }}>
          <strong>Before you issue a key:</strong> the partner must complete the onboarding steps —
          verified organisation + institutional email, a stated use case, secure server-side key storage,
          and acceptance of the terms. See the <strong>Access Onboarding &amp; Prerequisites</strong> checklist above.
          Once verified, issue a <em>named</em> key per partner below, share it once, and revoke anytime to cut access.
        </div>

        <div className="field-row" style={{ alignItems: 'flex-end' }}>
          <div className="field" style={{ flex: 1 }}>
            <label>Partner / site name</label>
            <input value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="e.g. Provincial Forest Portal" />
          </div>
          <button className="btn btn-primary" onClick={issueKey}><KeyRound size={15} /> Issue key</button>
        </div>

        {issued && (
          <div className="dash-note warn" style={{ marginTop: 12 }}>
            <div style={{ fontWeight: 700, marginBottom: 6 }}>Key for “{issued.name}” — copy it now, it is shown only once:</div>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <code style={{ flex: 1, wordBreak: 'break-all', background: 'rgba(0,0,0,0.25)', padding: '8px 10px', borderRadius: 8 }}>{issued.api_key}</code>
              <button className="btn btn-ghost" onClick={() => { navigator.clipboard?.writeText(issued.api_key); setCopied(true) }}>
                {copied ? <><Check size={14} /> Copied</> : <><Copy size={14} /> Copy</>}
              </button>
            </div>
          </div>
        )}

        {keys.length > 0 && (
          <div style={{ marginTop: 14 }}>
            {keys.map((k) => (
              <div key={k.id} className="dash-card" style={{ marginBottom: 8, opacity: k.is_active ? 1 : 0.55 }}>
                <div className="dash-card-head">
                  <div>
                    <div className="dash-card-title">{k.name} {!k.is_active && <span className="badge badge-rejected">revoked</span>}</div>
                    <div className="dash-card-meta" style={{ marginTop: 4 }}>
                      <code>{k.key_prefix}…</code>
                      <span>Last used {k.last_used_at ? fmtDate(k.last_used_at) : 'never'}</span>
                    </div>
                  </div>
                  {k.is_active && <button className="btn btn-reject" onClick={() => revokeKey(k.id)}><Trash2 size={14} /> Revoke</button>}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* ── Document discovery / scraping ── */}
      <div className="dash-panel" style={{ marginTop: 16 }}>
        <h2><Radar size={18} style={{ display: 'inline', marginRight: 8 }} /> Document Discovery — start scraping</h2>
        <p className="dash-subtitle" style={{ marginBottom: 12 }}>
          Crawls the government sources + sitemaps, classifies Chure relevance with the local model, and imports new documents.
          The model loads only for this run and unloads when it finishes{modelInfo?.model ? ` (${modelInfo.model})` : ''}.
          {modelInfo && !modelInfo.model_enabled && ' The model is currently disabled — classification uses the keyword heuristic.'}
        </p>
        <div style={{ display: 'flex', gap: 10, marginBottom: 16, flexWrap: 'wrap' }}>
          <button className="btn btn-primary" onClick={startScrape} disabled={scraping || anyRunning}>
            <Play size={15} /> {anyRunning ? 'Run in progress…' : scraping ? 'Starting…' : 'Start scraping / Update now'}
          </button>
          <button className="btn btn-ghost" onClick={loadRuns}><RefreshCw size={14} /> Refresh</button>
        </div>
        <div style={{ fontSize: 13, fontWeight: 600, color: '#45566f', margin: '2px 2px 8px' }}>Last updates</div>
        {runs.length === 0 ? (
          <div className="dash-state">No scrape runs yet.</div>
        ) : (
          <div style={{ overflowX: 'auto' }}>
            <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 13 }}>
              <thead>
                <tr style={{ textAlign: 'left', color: '#64748b' }}>
                  <th style={{ padding: '6px 8px' }}>Status</th>
                  <th style={{ padding: '6px 8px' }}>Started</th>
                  <th style={{ padding: '6px 8px' }}>Finished</th>
                  <th style={{ padding: '6px 8px' }}>Result</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((r) => (
                  <tr key={r.id} style={{ borderTop: '1px solid #e2e8f2' }}>
                    <td style={{ padding: '8px' }}>
                      <span className={`badge ${r.status === 'success' ? 'badge-published' : r.status === 'failed' ? 'badge-rejected' : 'badge-review'}`}>{r.status}</span>
                    </td>
                    <td style={{ padding: '8px' }}>{fmtDate(r.started_at)}</td>
                    <td style={{ padding: '8px' }}>{r.finished_at ? fmtDate(r.finished_at) : '—'}</td>
                    <td style={{ padding: '8px', color: '#45566f' }}>
                      {r.status === 'success' && r.stats
                        ? `${r.stats.chure ?? 0} imported · ${r.stats.found ?? 0} found · ${r.stats.new ?? 0} new`
                        : r.status === 'failed'
                        ? (r.error || 'failed').slice(0, 70)
                        : 'running…'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Add source */}
      <div className="dash-panel" style={{ marginTop: 16 }}>
        <h2><Plus size={18} style={{ display: 'inline', marginRight: 8 }} /> Register API / URL source</h2>
        <p className="dash-subtitle" style={{ marginBottom: 14 }}>
          The RAG tool roams a source only when you press <strong>Roam</strong>. It extracts every PDF (JSON or HTML),
          classifies Chure relevance, and imports the relevant ones — improving coverage beyond web scraping.
        </p>
        <div className="field-row">
          <div className="field">
            <label>Name</label>
            <input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="e.g. FRTC Documents API" />
          </div>
          <div className="field">
            <label>URL (http/https)</label>
            <input value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} placeholder="https://example.gov.np/api/documents" />
          </div>
        </div>
        <div className="field">
          <label>Optional headers (JSON) — stored securely, never shown again</label>
          <textarea value={form.headers} onChange={(e) => setForm({ ...form, headers: e.target.value })} placeholder='{"Authorization": "Bearer …"}' />
        </div>
        <button className="btn btn-primary" onClick={add} disabled={busy}><Plus size={15} /> Add source</button>
      </div>

      {/* Sources list */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', margin: '4px 2px 14px' }}>
        <h2 style={{ fontSize: 16, fontWeight: 600 }}>Registered sources</h2>
        <button className="btn btn-ghost" onClick={load} disabled={busy}><RefreshCw size={14} /> Refresh</button>
      </div>

      {busy && sources.length === 0 ? (
        <div className="dash-state"><Loader2 /> Loading…</div>
      ) : sources.length === 0 ? (
        <div className="dash-state">No API sources yet. Add one above.</div>
      ) : (
        <div className="dash-grid">
          {sources.map((s) => (
            <div key={s.id} className="dash-card">
              <div className="dash-card-head">
                <div>
                  <div className="dash-card-title">{s.name}</div>
                  <div className="dash-card-meta" style={{ marginTop: 6 }}>
                    <span style={{ display: 'inline-flex', gap: 4, alignItems: 'center' }}><Link2 size={13} /> {s.url}</span>
                  </div>
                </div>
                <span className={`badge ${statusBadge(s.last_status)}`}>{s.last_status || 'never run'}</span>
              </div>

              {s.last_result && (
                <div className="dash-card-meta" style={{ marginTop: 10 }}>
                  <span>Found: {s.last_result.found ?? 0}</span>
                  <span>Imported: {s.last_result.imported ?? 0}</span>
                  <span>Filtered: {s.last_result.filtered ?? 0}</span>
                  <span>Last run: {fmtDate(s.last_run_at)}</span>
                </div>
              )}
              {s.last_error && <div className="dash-note error">{s.last_error}</div>}

              <div className="dash-card-actions">
                <button className="btn btn-primary" onClick={() => roam(s.id)} disabled={!!running[s.id]}>
                  <Radar size={15} /> {running[s.id] ? 'Roaming…' : 'Roam'}
                </button>
                <button className="btn btn-reject" onClick={() => del(s.id)} disabled={busy}>
                  <Trash2 size={15} /> Delete
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
