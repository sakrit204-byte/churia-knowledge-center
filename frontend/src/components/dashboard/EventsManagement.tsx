'use client'

// Admin management for the public Events gallery: create events (single or
// collection), upload photos/videos, and delete media/events.

import { useEffect, useRef, useState } from 'react'
import { api } from '../../lib/api'
import { Plus, Upload, Trash2, Loader2, Film, Package, Image as ImageIcon } from 'lucide-react'

type Media = { id: string; media_type: string; thumbnail_url: string | null; original_filename: string | null }
type Ev = { id: string; title: string; description: string; kind: string; media_count: number; media: Media[] }

export default function EventsManagement() {
  const [events, setEvents] = useState<Ev[]>([])
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [kind, setKind] = useState<'single' | 'collection'>('collection')
  const [uploadingFor, setUploadingFor] = useState<string | null>(null)
  const fileRefs = useRef<Record<string, HTMLInputElement | null>>({})

  const load = async () => {
    try { const r = await api.get('/events', { params: { limit: 100 } }); setEvents(r.data?.items ?? []) }
    catch { setMsg({ kind: 'error', text: 'Could not load events.' }) }
  }
  useEffect(() => { load() }, [])

  const create = async () => {
    if (title.trim().length < 3) { setMsg({ kind: 'error', text: 'Title must be at least 3 characters.' }); return }
    try {
      setBusy(true)
      const fd = new FormData()
      fd.append('title', title.trim()); fd.append('description', description.trim()); fd.append('kind', kind)
      await api.post('/admin/events', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      setTitle(''); setDescription(''); setMsg({ kind: 'ok', text: 'Event created — now add photos/videos below.' })
      load()
    } catch (e: any) { setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Create failed.' }) }
    finally { setBusy(false) }
  }

  const upload = async (eventId: string, files: FileList | null) => {
    if (!files || !files.length) return
    setUploadingFor(eventId)
    try {
      for (const f of Array.from(files)) {
        const fd = new FormData(); fd.append('file', f)
        await api.post(`/admin/events/${eventId}/media`, fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      }
      setMsg({ kind: 'ok', text: 'Media uploaded.' }); load()
    } catch (e: any) { setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Upload failed (check file size/type).' }) }
    finally { setUploadingFor(null) }
  }

  const delMedia = async (id: string) => { try { await api.delete(`/admin/events/media/${id}`); load() } catch { /* ignore */ } }
  const delEvent = async (id: string) => {
    if (!window.confirm('Delete this event and all its media?')) return
    try { await api.delete(`/admin/events/${id}`); load() } catch { /* ignore */ }
  }

  const thumb: React.CSSProperties = { position: 'relative', width: 66, height: 66, borderRadius: 8, overflow: 'hidden', background: '#0f1f38' }
  const thumbImg: React.CSSProperties = { width: '100%', height: '100%', objectFit: 'cover' }
  const thumbDel: React.CSSProperties = { position: 'absolute', top: 3, right: 3, width: 20, height: 20, borderRadius: 6, border: 'none', background: 'rgba(200,16,46,0.9)', color: '#fff', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center' }
  const vidPh: React.CSSProperties = { width: '100%', height: '100%', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#9fb8e0' }

  return (
    <div>
      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      {/* Create */}
      <div className="dash-card" style={{ marginBottom: 20 }}>
        <div className="dash-card-title" style={{ marginBottom: 12 }}>Create an event</div>
        <div className="field"><label>Title</label>
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Plantation drive — Bagmati corridor" />
        </div>
        <div className="field"><label>Description</label>
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Shown beside the media in the popup." />
        </div>
        <div className="field"><label>Type</label>
          <select value={kind} onChange={(e) => setKind(e.target.value as any)}>
            <option value="collection">Collection — multiple photos / videos</option>
            <option value="single">Single photo / video</option>
          </select>
        </div>
        <button className="btn btn-primary" onClick={create} disabled={busy}><Plus size={15} /> Create event</button>
      </div>

      {/* Existing events */}
      {events.length === 0 ? (
        <div className="dash-state">No events yet. Create one above.</div>
      ) : events.map((ev) => (
        <div key={ev.id} className="dash-card" style={{ marginBottom: 14 }}>
          <div className="dash-card-head">
            <div className="dash-card-title">{ev.title}</div>
            <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
              <span className="badge">
                {ev.kind === 'collection' ? <><Package size={12} style={{ verticalAlign: '-2px' }} /> Collection</> : 'Single'} · {ev.media_count}
              </span>
              <button className="btn btn-ghost" onClick={() => delEvent(ev.id)}><Trash2 size={14} /> Delete</button>
            </div>
          </div>
          {ev.description && <p className="dash-card-abstract">{ev.description}</p>}

          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', margin: '10px 0' }}>
            {ev.media.map((m) => (
              <div key={m.id} style={thumb}>
                {m.thumbnail_url ? <img src={m.thumbnail_url} alt="" style={thumbImg} /> : <div style={vidPh}><Film size={18} /></div>}
                <button style={thumbDel} onClick={() => delMedia(m.id)} title="Remove"><Trash2 size={11} /></button>
              </div>
            ))}
            {ev.media.length === 0 && <span className="dash-subtitle" style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}><ImageIcon size={14} /> No media yet.</span>}
          </div>

          <input
            ref={(el) => { fileRefs.current[ev.id] = el }}
            type="file" accept="image/*,video/*" multiple style={{ display: 'none' }}
            onChange={(e) => upload(ev.id, e.target.files)}
          />
          <button className="btn btn-ghost" onClick={() => fileRefs.current[ev.id]?.click()} disabled={uploadingFor === ev.id}>
            {uploadingFor === ev.id
              ? <><Loader2 size={14} style={{ animation: 'evspin 0.9s linear infinite' }} /> Uploading…</>
              : <><Upload size={14} /> Add photos / videos</>}
          </button>
        </div>
      ))}
    </div>
  )
}
