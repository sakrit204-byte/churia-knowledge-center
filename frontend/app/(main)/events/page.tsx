'use client'

// Public Events gallery — visible to everyone, no login. Each event is a single
// photo/video or a collection browsed in a modal (media on the left, details on
// the right) with single-item and whole-collection (ZIP) downloads.

import { useCallback, useEffect, useState } from 'react'
import { api } from '../../../src/lib/api'
import {
  X, ChevronLeft, ChevronRight, Download, Package, Image as ImageIcon,
  Film, Calendar, Loader2,
} from 'lucide-react'
import '../../../src/styles/events.css'

const API = process.env.NEXT_PUBLIC_API_URL || ''

type Media = {
  id: string
  media_type: 'photo' | 'video'
  file_url: string | null
  thumbnail_url: string | null
  caption: string
  original_filename: string | null
}
type EventItem = {
  id: string
  title: string
  description: string
  kind: 'single' | 'collection'
  cover_url: string | null
  media_count: number
  media: Media[]
  created_at: string
}

function fmtDate(s: string) {
  try { return new Date(s).toLocaleDateString(undefined, { year: 'numeric', month: 'short', day: 'numeric' }) }
  catch { return '' }
}

export default function EventsPage() {
  const [events, setEvents] = useState<EventItem[]>([])
  const [loading, setLoading] = useState(true)
  const [active, setActive] = useState<EventItem | null>(null)
  const [idx, setIdx] = useState(0)

  useEffect(() => {
    api.get('/events', { params: { limit: 48 } })
      .then((r) => setEvents(r.data?.items ?? []))
      .catch(() => setEvents([]))
      .finally(() => setLoading(false))
  }, [])

  const open = async (ev: EventItem) => {
    setIdx(0)
    try {
      const r = await api.get(`/events/${ev.id}`)
      setActive(r.data)
    } catch {
      setActive(ev)
    }
  }
  const close = useCallback(() => setActive(null), [])

  const media = active?.media ?? []
  const cur = media[idx]
  const isCollection = (active?.kind === 'collection') || media.length > 1

  const go = useCallback((delta: number) => {
    setIdx((i) => {
      const n = media.length
      if (!n) return 0
      return (i + delta + n) % n
    })
  }, [media.length])

  useEffect(() => {
    if (!active) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') close()
      else if (e.key === 'ArrowRight') go(1)
      else if (e.key === 'ArrowLeft') go(-1)
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [active, go, close])

  return (
    <main className="ev-page">
      <header className="ev-head">
        <div className="ev-eyebrow">Government of Nepal · MoFE</div>
        <h1>Events &amp; Media</h1>
        <p>Photos and videos from the Churia / BRCRN programme — field activities, plantation drives, workshops and community events.</p>
      </header>

      {loading ? (
        <div className="ev-state"><Loader2 className="ev-spin" size={26} /> Loading events…</div>
      ) : events.length === 0 ? (
        <div className="ev-state"><ImageIcon size={26} /> No events published yet.</div>
      ) : (
        <div className="ev-grid">
          {events.map((ev) => (
            <button key={ev.id} className="ev-card" onClick={() => open(ev)}>
              <div className="ev-card-cover">
                {ev.cover_url ? (
                  <img src={ev.cover_url} alt={ev.title} loading="lazy" />
                ) : (
                  <div className="ev-card-ph"><ImageIcon size={28} /></div>
                )}
                <span className="ev-card-badge">
                  {ev.kind === 'collection' ? <><Package size={13} /> {ev.media_count}</> : <><Film size={13} /> 1</>}
                </span>
              </div>
              <div className="ev-card-body">
                <div className="ev-card-title">{ev.title}</div>
                <div className="ev-card-date"><Calendar size={12} /> {fmtDate(ev.created_at)}</div>
              </div>
            </button>
          ))}
        </div>
      )}

      {active && (
        <div className="ev-modal-backdrop" onClick={close}>
          <div className="ev-modal" onClick={(e) => e.stopPropagation()}>
            <button className="ev-close" onClick={close} aria-label="Close"><X size={20} /></button>

            {/* LEFT — media viewer */}
            <div className="ev-viewer">
              {cur ? (
                cur.media_type === 'video' ? (
                  <video key={cur.id} src={cur.file_url || undefined} controls autoPlay className="ev-media" />
                ) : (
                  <img key={cur.id} src={cur.file_url || undefined} alt={cur.caption || active.title} className="ev-media" />
                )
              ) : (
                <div className="ev-card-ph"><ImageIcon size={40} /></div>
              )}

              {media.length > 1 && (
                <>
                  <button className="ev-nav ev-prev" onClick={() => go(-1)} aria-label="Previous"><ChevronLeft size={22} /></button>
                  <button className="ev-nav ev-next" onClick={() => go(1)} aria-label="Next"><ChevronRight size={22} /></button>
                </>
              )}

              {media.length > 1 && (
                <div className="ev-bubbles">
                  {media.map((m, i) => (
                    <button
                      key={m.id}
                      className={`ev-bubble ${i === idx ? 'active' : ''}`}
                      onClick={() => setIdx(i)}
                    >
                      {m.thumbnail_url ? (
                        <img src={m.thumbnail_url} alt="" loading="lazy" />
                      ) : (
                        <span className="ev-bubble-vid"><Film size={14} /></span>
                      )}
                    </button>
                  ))}
                </div>
              )}
            </div>

            {/* RIGHT — details + downloads */}
            <aside className="ev-info">
              <div className="ev-info-scroll">
                <span className="ev-kind">{isCollection ? 'Collection' : (cur?.media_type === 'video' ? 'Video' : 'Photo')}</span>
                <h2>{active.title}</h2>
                <div className="ev-info-date"><Calendar size={13} /> {fmtDate(active.created_at)}</div>
                {active.description && <p className="ev-desc">{active.description}</p>}
                {cur?.caption && <p className="ev-caption">{cur.caption}</p>}
                {media.length > 1 && <div className="ev-counter">{idx + 1} / {media.length}</div>}
              </div>

              <div className="ev-downloads">
                {cur && (
                  <a className="ev-dl" href={`${API}/events/media/${cur.id}/download`}>
                    <Download size={16} /> Download this {cur.media_type}
                  </a>
                )}
                {isCollection && (
                  <a className="ev-dl primary" href={`${API}/events/${active.id}/download`}>
                    <Package size={16} /> Download collection (ZIP)
                  </a>
                )}
              </div>
            </aside>
          </div>
        </div>
      )}
    </main>
  )
}
