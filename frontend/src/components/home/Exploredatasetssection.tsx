'use client'

// Compact 5-column "Research Library" — server-rendered PDF first-page
// screenshots (light: no client-side pdfjs), stacked-pages effect + page count.

import { useState, useEffect } from 'react'
import { motion } from 'framer-motion'
import Link from 'next/link'
import {
  FileText, BookOpen, ScrollText, Bell, LayoutGrid,
  ArrowUpRight, Loader2, ImageOff,
} from 'lucide-react'

import { api } from '../../lib/api'
import '../../styles/datasets2.css'

type Filter = 'all' | 'journals' | 'papers' | 'brochures' | 'notices'

const FILTERS: { key: Filter; label: string; icon: React.ReactNode; type: string | null }[] = [
  { key: 'all', label: 'All', icon: <LayoutGrid size={15} />, type: null },
  { key: 'journals', label: 'Journals', icon: <BookOpen size={15} />, type: 'journal' },
  { key: 'papers', label: 'Papers', icon: <FileText size={15} />, type: 'research_paper' },
  { key: 'brochures', label: 'Brochures', icon: <ScrollText size={15} />, type: 'brochure' },
  { key: 'notices', label: 'Notices', icon: <Bell size={15} />, type: 'notice' },
]

interface Item {
  id: string
  title: string
  content_type: string
  published_at?: string | null
  thumbnail_url?: string | null
  file_url?: string | null
  metadata?: { page_count?: number }
}

export function ExploreDatasetsSection() {
  const [filter, setFilter] = useState<Filter>('all')
  const [items, setItems] = useState<Item[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)
    const f = FILTERS.find((x) => x.key === filter)
    api
      .get('/content', {
        params: {
          ...(f?.type ? { content_type: f.type } : {}),
          limit: 30,
          sort_by: 'published_at',
          sort_dir: 'desc',
        },
      })
      .then((res) => { if (!cancelled) setItems(res.data?.items ?? []) })
      .catch((e) => { if (!cancelled) setError(e?.message || 'failed') })
      .finally(() => { if (!cancelled) setLoading(false) })
    return () => { cancelled = true }
  }, [filter])

  return (
    <section className="ds2">
      <div className="ds2-container">
        <div className="ds2-head">
          <div>
            <div className="ds2-tag">SECTION 02</div>
            <h2 className="ds2-title">Research Library</h2>
          </div>
          <Link href="/knowledge" className="ds2-all">Full archive <ArrowUpRight size={15} /></Link>
        </div>

        <div className="ds2-filters">
          {FILTERS.map((f) => (
            <button
              key={f.key}
              className={`ds2-filter ${filter === f.key ? 'active' : ''}`}
              onClick={() => setFilter(f.key)}
            >
              {f.icon}{f.label}
            </button>
          ))}
        </div>

        {loading ? (
          <div className="ds2-state"><Loader2 className="ds2-spin" size={26} /> Loading…</div>
        ) : error ? (
          <div className="ds2-state"><ImageOff size={26} /> Failed to load.</div>
        ) : items.length === 0 ? (
          <div className="ds2-state"><ImageOff size={26} /> No documents in this view.</div>
        ) : (
          <div className="ds2-grid">
            {items.map((it, i) => (
              <motion.a
                key={it.id}
                href={it.file_url ?? undefined}
                target="_blank"
                rel="noopener noreferrer"
                initial={{ opacity: 0, y: 16 }}
                whileInView={{ opacity: 1, y: 0 }}
                viewport={{ once: true }}
                transition={{ duration: 0.4, delay: (i % 10) * 0.03 }}
                className="ds2-card"
              >
                <div className="ds2-stack">
                  <span className="ds2-page ds2-page-3" />
                  <span className="ds2-page ds2-page-2" />
                  <div className="ds2-thumb">
                    {it.thumbnail_url ? (
                      <img src={it.thumbnail_url} alt={it.title} loading="lazy" />
                    ) : (
                      <div className="ds2-thumb-ph"><FileText size={26} /></div>
                    )}
                  </div>
                  {it.metadata?.page_count ? (
                    <span className="ds2-pages">{it.metadata.page_count}p</span>
                  ) : null}
                </div>
                <div className="ds2-type">{it.content_type?.replace('_', ' ')}</div>
                <div className="ds2-name">{it.title}</div>
              </motion.a>
            ))}
          </div>
        )}
      </div>
    </section>
  )
}
