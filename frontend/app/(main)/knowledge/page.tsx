'use client'

import '../../../src/styles/knowledge.css'

import {
  useEffect,
  useMemo,
  useState,
} from 'react'

import { api } from '../../../src/lib/api'
import { useAuth } from '../../../src/context/AuthContext'

import {
  Search,
  FileText,
  Calendar,
  Building2,
  GraduationCap,
  Eye,
  Download,
} from 'lucide-react'

const API_URL =
  process.env.NEXT_PUBLIC_API_URL ||
  'http://127.0.0.1:8000'

interface ContentItem {
  id: string
  title: string
  abstract?: string
  publication_year?: number
  source_type?: string
  tags?: string[]
  created_at?: string
  thumbnail_path?: string
  file_path?: string
  original_filename?: string
  content_type?: string
  import_source?: string
}

export default function KnowledgePage() {
  const { user } = useAuth()

  // ─────────────────────────────────────
  // STATES
  // ─────────────────────────────────────

  const [items, setItems] =
    useState<ContentItem[]>([])

  const [loading, setLoading] =
    useState(true)

  const [search, setSearch] =
    useState('')

  const [sourceFilter, setSourceFilter] =
    useState<
      'all' |
      'government' |
      'researcher'
    >('all')

  const [typeFilter, setTypeFilter] =
    useState<
      'all' |
      'journal' |
      'brochure' |
      'research'
    >('all')

  // ─────────────────────────────────────
  // FETCH CONTENT
  // ─────────────────────────────────────

  useEffect(() => {
    fetchContent()
  }, [])

  const fetchContent = async () => {
    try {
      setLoading(true)
      const response = await api.get('/content')
      const backendItems = response.data?.items || []
      setItems(backendItems)
    } catch (error) {
      console.error(
        'Failed to fetch content:',
        error
      )
      setItems([])
    } finally {
      setLoading(false)
    }
  }

  // ─────────────────────────────────────
  // FILTER FUNCTION
  // ─────────────────────────────────────

  const applyFilters = (
    item: ContentItem
  ) => {
    // GOVERNMENT FILTER
    if (
      sourceFilter ===
      'government'
    ) {
      const isGovernment =
        item.tags?.includes(
          'Government'
        )

      if (!isGovernment) {
        return false
      }
    }

    // RESEARCHER FILTER
    if (
      sourceFilter ===
      'researcher'
    ) {
      const isResearcher =
        !item.tags?.includes(
          'Government'
        )

      if (!isResearcher) {
        return false
      }
    }

    // TYPE FILTER
    if (typeFilter !== 'all') {
      const contentType =
        item.content_type
          ?.toLowerCase()

      const tagMatch =
        item.tags?.some((tag) =>
          tag
            .toLowerCase()
            .includes(typeFilter)
        )

      if (
        contentType !== typeFilter &&
        !tagMatch
      ) {
        return false
      }
    }

    return true
  }

  // ─────────────────────────────────────
  // SMART SEARCH + FILTER
  // ─────────────────────────────────────

  const filteredItems = useMemo(() => {
    return items.filter((item) => {
      const query =
        search
          .toLowerCase()
          .trim()

      // NO SEARCH
      if (!query) {
        return applyFilters(item)
      }

      // SEARCHABLE TEXT
      const searchableText = [
        item.title || '',
        item.abstract || '',
        item.content_type || '',
        ...(item.tags || []),
      ].join(' ').toLowerCase()

      // QUERY WORDS
      const queryWords =
        query.split(/\s+/)

      let score = 0

      queryWords.forEach((word) => {
        // TITLE BOOST
        if (
          item.title
            ?.toLowerCase()
            .includes(word)
        ) {
          score += 15
        }

        // ABSTRACT BOOST
        if (
          item.abstract
            ?.toLowerCase()
            .includes(word)
        ) {
          score += 8
        }

        // TAG BOOST
        if (
          item.tags?.some((tag) =>
            tag
              .toLowerCase()
              .includes(word)
          )
        ) {
          score += 10
        }

        // CONTENT TYPE BOOST
        if (
          item.content_type
            ?.toLowerCase()
            .includes(word)
        ) {
          score += 6
        }

        // GENERAL TEXT
        if (
          searchableText.includes(word)
        ) {
          score += 2
        }
      })

      const matchesSearch =
        score > 0

      if (!matchesSearch) {
        return false
      }

      return applyFilters(item)
    })
  }, [
    items,
    search,
    sourceFilter,
    typeFilter,
  ])

  // VIEW FILE
  const handleView = (item: ContentItem) => {
    if (item.file_path) {
      // Increment view count in background
      api.post(`/content/${item.id}/view`).catch(() => {})
      window.open(`${API_URL}${item.file_path}`, '_blank')
    }
  }

  // DOWNLOAD FILE
  const handleDownload = async (item: ContentItem) => {
    if (item.file_path) {
      try {
        await api.post(`/content/${item.id}/download`)
        window.open(`${API_URL}${item.file_path}`, '_blank')
      } catch (err) {
        console.error('Failed to trigger download:', err)
      }
    }
  }

  // ─────────────────────────────────────
  // UI
  // ─────────────────────────────────────

  return (
    <main className="knowledge-page">

      {/* HERO */}
      <section className="knowledge-hero">
        <div className="knowledge-hero-inner">
          <div className="knowledge-pill">
            <FileText size={16} />
            Chure Region Knowledge Repository
          </div>
          <h1 className="knowledge-title">
            Knowledge Repository
          </h1>
          <p className="knowledge-subtitle">
            Explore governmental publications,
            climate intelligence reports,
            biodiversity studies,
            GIS datasets,
            river restoration plans,
            scientific journals,
            and researcher submissions
            from Nepal’s Chure landscape.
          </p>
        </div>
      </section>

      {/* CONTROLS */}
      <section className="knowledge-controls">
        <div className="knowledge-controls-inner">

          {/* SEARCH */}
          <div className="knowledge-search">
            <Search
              size={18}
              className="knowledge-search-icon"
            />
            <input
              type="text"
              placeholder="Search by title, abstract, climate topic, GIS, biodiversity, river systems..."
              value={search}
              onChange={(e) =>
                setSearch(
                  e.target.value
                )
              }
            />
          </div>

          {/* FILTERS */}
          <div className="knowledge-filters-wrapper">

            {/* SOURCE FILTER */}
            <div className="knowledge-filters">
              <button
                onClick={() =>
                  setSourceFilter(
                    'all'
                  )
                }
                className={`knowledge-filter-btn ${
                  sourceFilter === 'all'
                    ? 'active'
                    : ''
                }`}
              >
                All
              </button>

              <button
                onClick={() =>
                  setSourceFilter(
                    'government'
                  )
                }
                className={`knowledge-filter-btn ${
                  sourceFilter ===
                  'government'
                    ? 'active'
                    : ''
                }`}
              >
                <Building2 size={16} />
                Government
              </button>

              <button
                onClick={() =>
                  setSourceFilter(
                    'researcher'
                  )
                }
                className={`knowledge-filter-btn ${
                  sourceFilter ===
                  'researcher'
                    ? 'active'
                    : ''
                }`}
              >
                <GraduationCap size={16} />
                Researcher
              </button>
            </div>

            {/* TYPE FILTER */}
            <div className="knowledge-filters secondary">
              <button
                onClick={() =>
                  setTypeFilter(
                    'all'
                  )
                }
                className={`knowledge-filter-btn ${
                  typeFilter === 'all'
                    ? 'active'
                    : ''
                }`}
              >
                All Types
              </button>

              <button
                onClick={() =>
                  setTypeFilter(
                    'journal'
                  )
                }
                className={`knowledge-filter-btn ${
                  typeFilter ===
                  'journal'
                    ? 'active'
                    : ''
                }`}
              >
                Journals
              </button>

              <button
                onClick={() =>
                  setTypeFilter(
                    'brochure'
                  )
                }
                className={`knowledge-filter-btn ${
                  typeFilter ===
                  'brochure'
                    ? 'active'
                    : ''
                }`}
              >
                Brochures
              </button>

              <button
                onClick={() =>
                  setTypeFilter(
                    'research'
                  )
                }
                className={`knowledge-filter-btn ${
                  typeFilter ===
                  'research'
                    ? 'active'
                    : ''
                }`}
              >
                Research Papers
              </button>
            </div>

          </div>
        </div>
      </section>

      {/* CONTENT */}
      <section className="knowledge-content">

        {loading ? (
          <div className="knowledge-loader">
            <div className="knowledge-spinner" />
          </div>
        ) : filteredItems.length === 0 ? (
          <div className="knowledge-empty">
            <FileText size={52} />
            <h3>
              No Publications Found
            </h3>
            <p>
              No matching content exists
              in the repository.
            </p>
          </div>
        ) : (
          <div className="knowledge-grid">
            {filteredItems.map((item) => (
              <article
                key={item.id}
                className="knowledge-card"
              >

                {/* PREVIEW */}
                <div className="knowledge-pdf-preview">
                  {item.thumbnail_path ? (
                    <img
                      src={`${API_URL}${item.thumbnail_path}`}
                      alt={item.title}
                      className="knowledge-pdf-thumbnail"
                    />
                  ) : (
                    <div className="knowledge-pdf-page">
                      <div className="knowledge-pdf-header" />
                      <div className="knowledge-pdf-line long" />
                      <div className="knowledge-pdf-line medium" />
                      <div className="knowledge-pdf-line short" />
                      <div className="knowledge-pdf-image" />
                      <div className="knowledge-pdf-line long" />
                      <div className="knowledge-pdf-line medium" />
                      <div className="knowledge-pdf-line short" />
                    </div>
                  )}

                  <div className="knowledge-pdf-floating">
                    <FileText size={28} />
                    <span>
                      PDF
                    </span>
                  </div>
                </div>

                {/* BODY */}
                <div className="knowledge-card-body">

                  {/* META */}
                  <div className="knowledge-card-meta">
                    <div className="knowledge-card-badge">
                      {item.tags?.includes(
                        'Government'
                      )
                        ? 'Government'
                        : 'Research'}
                    </div>

                    <div className="knowledge-card-year">
                      <Calendar size={15} />
                      {item.publication_year ||
                        'N/A'}
                    </div>
                  </div>

                  {/* TITLE */}
                  <h2 className="knowledge-card-title">
                    {item.title ||
                      'Untitled'}
                  </h2>

                  {/* ABSTRACT */}
                  <p className="knowledge-card-description">
                    {item.abstract ||
                      'No abstract available.'}
                  </p>

                  {/* TAGS */}
                  <div className="knowledge-tags">
                    {item.tags?.map((tag) => (
                      <div
                        key={tag}
                        className="knowledge-tag"
                      >
                        {tag}
                      </div>
                    ))}
                  </div>

                  {/* ACTIONS */}
                  <div className="knowledge-card-actions">
                    <button
                      onClick={() => handleView(item)}
                      className="knowledge-view-btn"
                      disabled={!item.file_path}
                    >
                      <Eye size={16} />
                      View
                    </button>

                    <button
                      onClick={() => handleDownload(item)}
                      className="knowledge-download-btn"
                      disabled={!item.file_path}
                    >
                      <Download size={16} />
                      Download
                    </button>
                  </div>

                </div>

              </article>
            ))}
          </div>
        )}

      </section>

    </main>
  )
}