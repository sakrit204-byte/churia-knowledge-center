'use client'

// ExploreDatasetsSection.tsx
// ─────────────────────────────────────────────────────────
// Dynamic journals / papers / brochures explorer
// Connected to backend API
// ─────────────────────────────────────────────────────────

import { useState, useEffect } from 'react'
import dynamic from 'next/dynamic'
import { motion, AnimatePresence } from 'framer-motion'
import Link from 'next/link'

import {
  ArrowUpRight,
  Download,
  Map,
  ImageOff,
  Loader2,
  FileText,
  BookOpen,
  ScrollText,
} from 'lucide-react'

import '../../styles/datasets.css'

// ─────────────────────────────────────────────────────────
// Client-only thumbnail renderer
// ─────────────────────────────────────────────────────────

const ThumbnailPreview = dynamic(
  () => import('./ThumbnailPreview'),
  {
    ssr: false,
    loading: () => (
      <div className="dataset-thumbnail">
        <div className="dataset-thumb-placeholder">
          <Loader2 size={28} className="dataset-thumb-spin" />
        </div>
      </div>
    ),
  }
)

// ─────────────────────────────────────────────────────────
// TYPES
// ─────────────────────────────────────────────────────────

type DatasetFilter = 'journals' | 'papers' | 'brochures'

export interface BackendDataset {
  id: string
  category: string
  title: string
  description: string
  created_at: string
  updated_at: string
  is_free: boolean
  file_url: string | null
  document_type: DatasetFilter
}

// ─────────────────────────────────────────────────────────
// FILTERS
// ─────────────────────────────────────────────────────────

const FILTERS: {
  label: string
  value: DatasetFilter
  icon: React.ReactNode
}[] = [
  {
    label: 'Journals',
    value: 'journals',
    icon: <BookOpen size={16} />,
  },
  {
    label: 'Research Papers',
    value: 'papers',
    icon: <FileText size={16} />,
  },
  {
    label: 'Brochures',
    value: 'brochures',
    icon: <ScrollText size={16} />,
  },
]

// ─────────────────────────────────────────────────────────
// HELPERS
// ─────────────────────────────────────────────────────────

function formatDate(raw: string): string {
  if (!raw) return '—'

  const d = new Date(raw)

  if (isNaN(d.getTime())) return raw

  return d.toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
  })
}

// ─────────────────────────────────────────────────────────
// COMPONENT
// ─────────────────────────────────────────────────────────

export function ExploreDatasetsSection() {
  const [filter, setFilter] =
    useState<DatasetFilter>('journals')

  const [datasets, setDatasets] =
    useState<BackendDataset[]>([])

  const [loading, setLoading] =
    useState(true)

  const [error, setError] =
    useState<string | null>(null)

  // ───────────────────────────────────────────────────────
  // FETCH FROM BACKEND
  // ───────────────────────────────────────────────────────

  useEffect(() => {
    let cancelled = false

    setLoading(true)
    setError(null)

    fetch(`/api/datasets?type=${filter}`)
      .then((res) => {
        if (!res.ok)
          throw new Error(`HTTP ${res.status}`)

        return res.json()
      })
      .then((json) => {
        if (cancelled) return

        const list: BackendDataset[] =
          Array.isArray(json)
            ? json
            : json.data ?? []

        setDatasets(list)
      })
      .catch((err) => {
        if (!cancelled)
          setError(err.message)
      })
      .finally(() => {
        if (!cancelled)
          setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [filter])

  // ───────────────────────────────────────────────────────
  // UI
  // ───────────────────────────────────────────────────────

  return (
    <section className="datasets-section">

      {/* Background Grid */}
      <div className="datasets-map-grid" />

      <div className="datasets-container">

        {/* ─────────────────────────────────────────────── */}
        {/* HERO */}
        {/* ─────────────────────────────────────────────── */}

        <motion.div
          initial={{ opacity: 0, y: 40 }}
          whileInView={{ opacity: 1, y: 0 }}
          viewport={{ once: true }}
          transition={{ duration: 0.9 }}
          className="datasets-hero"
        >
          <div className="datasets-section-tag">
            SECTION 03
          </div>

          <div className="datasets-heading-grid">

            <h2 className="datasets-heading">
              Research
              <br />
              <span>Library</span>
            </h2>

            <div className="datasets-intro-panel">
              Access peer-reviewed journals,
              environmental research papers,
              GIS documentation, policy reports,
              conservation brochures, and
              institutional publications related
              to Nepal's Chure and Terai ecosystems.
            </div>

          </div>
        </motion.div>

        {/* ─────────────────────────────────────────────── */}
        {/* FILTERS */}
        {/* ─────────────────────────────────────────────── */}

        <div className="datasets-filters">
          {FILTERS.map((f) => (
            <button
              key={f.value}
              onClick={() => setFilter(f.value)}
              className={
                filter === f.value
                  ? 'ds-filter active'
                  : 'ds-filter'
              }
            >
              {f.icon}
              {f.label}
            </button>
          ))}
        </div>

        {/* ─────────────────────────────────────────────── */}
        {/* LOADING */}
        {/* ─────────────────────────────────────────────── */}

        {loading && (
          <div className="datasets-state">
            <Loader2
              size={30}
              className="dataset-thumb-spin"
            />
            <span>Loading publications...</span>
          </div>
        )}

        {/* ─────────────────────────────────────────────── */}
        {/* ERROR */}
        {/* ─────────────────────────────────────────────── */}

        {!loading && error && (
          <div className="datasets-state datasets-state--error">
            <ImageOff size={30} />
            <span>
              Failed to load publications.
            </span>
          </div>
        )}

        {/* ─────────────────────────────────────────────── */}
        {/* EMPTY */}
        {/* ─────────────────────────────────────────────── */}

        {!loading &&
          !error &&
          datasets.length === 0 && (
            <div className="datasets-state">
              <ImageOff size={30} />
              <span>
                No documents available.
              </span>
            </div>
          )}

        {/* ─────────────────────────────────────────────── */}
        {/* CARDS */}
        {/* ─────────────────────────────────────────────── */}

        {!loading &&
          !error &&
          datasets.length > 0 && (

            <AnimatePresence mode="popLayout">

              <div className="datasets-grid">

                {datasets.map((ds, i) => (

                  <motion.article
                    key={ds.id}
                    initial={{
                      opacity: 0,
                      y: 32,
                    }}
                    whileInView={{
                      opacity: 1,
                      y: 0,
                    }}
                    viewport={{ once: true }}
                    transition={{
                      duration: 0.6,
                      delay: i * 0.08,
                    }}
                    className="dataset-card"
                  >

                    {/* Thumbnail */}
                    <ThumbnailPreview
                      src={ds.file_url}
                      alt={ds.title}
                      free={ds.is_free}
                    />

                    {/* Content */}
                    <div className="dataset-body">

                      <div className="dataset-category">
                        {ds.category}
                      </div>

                      <h3 className="dataset-title">
                        {ds.title}
                      </h3>

                      <p className="dataset-description">
                        {ds.description}
                      </p>

                      <div className="dataset-meta">

                        <div className="dataset-meta-item">
                          <span className="dataset-meta-label">
                            Published
                          </span>

                          <span className="dataset-meta-value">
                            {formatDate(ds.created_at)}
                          </span>
                        </div>

                        <div className="dataset-meta-item">
                          <span className="dataset-meta-label">
                            Updated
                          </span>

                          <span className="dataset-meta-value">
                            {formatDate(ds.updated_at)}
                          </span>
                        </div>

                      </div>

                    </div>

                    {/* Actions */}
                    <div className="dataset-actions">

                      <a
                        href={`/datasets/${ds.id}/download`}
                        className="ds-btn-primary"
                      >
                        <Download size={15} />
                        Download
                      </a>

                      <Link
                        href={`/datasets/${ds.id}`}
                        className="ds-btn-secondary"
                      >
                        <ArrowUpRight size={15} />
                        Open
                      </Link>

                    </div>

                  </motion.article>

                ))}

              </div>

            </AnimatePresence>

          )}

        {/* ─────────────────────────────────────────────── */}
        {/* FOOTER */}
        {/* ─────────────────────────────────────────────── */}

        <motion.div
          initial={{ opacity: 0, y: 20 }}
          whileInView={{
            opacity: 1,
            y: 0,
          }}
          viewport={{ once: true }}
          transition={{ duration: 0.7 }}
          className="datasets-footer"
        >
          <Link
            href="/knowledge"
            className="datasets-see-all"
          >
            Explore Full Research Archive
            <ArrowUpRight size={16} />
          </Link>
        </motion.div>

      </div>
    </section>
  )
}