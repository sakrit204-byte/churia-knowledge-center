'use client'

// Manual document upload for operators/superadmins. Accepts PDF, image, or DOCX
// (DOCX auto-converts to PDF on the server); always published under the
// Government filter with the chosen document type.

import { useRef, useState } from 'react'
import { api } from '../../lib/api'
import { Upload, Loader2, FileText } from 'lucide-react'

const TYPES = [
  { v: 'brochure', l: 'Brochure' },
  { v: 'journal', l: 'Journal' },
  { v: 'research_paper', l: 'Research Paper' },
  { v: 'notice', l: 'Notice' },
]

export default function ManualUpload() {
  const [title, setTitle] = useState('')
  const [contentType, setContentType] = useState('brochure')
  const [abstract, setAbstract] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [busy, setBusy] = useState(false)
  const [msg, setMsg] = useState<{ kind: string; text: string } | null>(null)
  const fileRef = useRef<HTMLInputElement | null>(null)

  const submit = async () => {
    if (!file) { setMsg({ kind: 'error', text: 'Choose a PDF, image, or DOCX file.' }); return }
    if (title.trim().length < 3) { setMsg({ kind: 'error', text: 'Title must be at least 3 characters.' }); return }
    try {
      setBusy(true); setMsg(null)
      const fd = new FormData()
      fd.append('file', file)
      fd.append('title', title.trim())
      fd.append('content_type', contentType)
      fd.append('abstract', abstract.trim())
      const r = await api.post('/admin/content/manual', fd, { headers: { 'Content-Type': 'multipart/form-data' } })
      const conv = r.data?.metadata?.converted_from_docx ? ' — DOCX was converted to PDF.' : ''
      setMsg({ kind: 'ok', text: `Uploaded and published under the Government filter.${conv}` })
      setTitle(''); setAbstract(''); setFile(null)
      if (fileRef.current) fileRef.current.value = ''
    } catch (e: any) {
      setMsg({ kind: 'error', text: e?.response?.data?.detail || 'Upload failed (check file type/size).' })
    } finally { setBusy(false) }
  }

  return (
    <div className="dash-panel" style={{ maxWidth: 700 }}>
      <h2><Upload size={18} style={{ display: 'inline', marginRight: 8 }} /> Manual document upload</h2>
      <p className="dash-subtitle" style={{ marginBottom: 14 }}>
        Upload a <strong>PDF, image, or DOCX</strong> (DOCX is auto-converted to PDF). It is published immediately under the
        <strong> Government</strong> filter with the document type you select.
      </p>

      {msg && <div className={`dash-note ${msg.kind}`}>{msg.text}</div>}

      <div className="field">
        <label>Title</label>
        <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Document title" />
      </div>
      <div className="field">
        <label>Document type (filter tag)</label>
        <select value={contentType} onChange={(e) => setContentType(e.target.value)}>
          {TYPES.map((t) => <option key={t.v} value={t.v}>{t.l}</option>)}
        </select>
      </div>
      <div className="field">
        <label>Abstract (optional)</label>
        <textarea value={abstract} onChange={(e) => setAbstract(e.target.value)} placeholder="Short description…" />
      </div>
      <div className="field">
        <label>File — PDF, image, or DOCX</label>
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,image/*,application/pdf,application/vnd.openxmlformats-officedocument.wordprocessingml.document"
          onChange={(e) => setFile(e.target.files?.[0] || null)}
        />
        {file && (
          <div className="dash-subtitle" style={{ marginTop: 6, display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <FileText size={13} /> {file.name} ({(file.size / 1024 / 1024).toFixed(1)} MB)
          </div>
        )}
      </div>

      <button className="btn btn-primary" onClick={submit} disabled={busy}>
        {busy ? <><Loader2 size={15} style={{ animation: 'evspin 0.9s linear infinite' }} /> Uploading…</> : <><Upload size={15} /> Upload &amp; publish</>}
      </button>
    </div>
  )
}
