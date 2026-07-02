'use client'

// ThumbnailPreview.tsx
// ─────────────────────────────────────────────────────────
// Loaded via next/dynamic with { ssr: false } — never runs
// on the server, so pdfjs-dist is safe to import here.
//
// Pass a `src` URL from your backend. File type is detected
// automatically from the URL extension:
//   .pdf           → renders first page via pdfjs-dist
//   .jpg/.png/etc  → renders as <img>
//   null / unknown → shows placeholder
// ─────────────────────────────────────────────────────────

import { useEffect, useRef, useState } from 'react'
import { ImageOff, FileText, Loader2 } from 'lucide-react'

const IMAGE_EXTENSIONS = [
  'jpg', 'jpeg', 'png', 'gif', 'webp', 'svg', 'avif', 'tiff', 'bmp',
]

// Only render PDFs we serve ourselves (the /storage mount). Downloading and
// rendering a full EXTERNAL cross-origin PDF per card would be very slow (and
// usually CORS-blocked), so those fall back to a lightweight placeholder.
function isOwnStorage(src: string): boolean {
  if (src.startsWith('/storage/')) return true
  try {
    return new URL(src, window.location.origin).pathname.startsWith('/storage/')
  } catch {
    return false
  }
}

function detectFileType(src: string | null): 'pdf' | 'image' | 'none' {
  if (!src) return 'none'

  // Strip query params before checking extension
  const clean = src.split('?')[0].split('#')[0]
  const ext = clean.split('.').pop()?.toLowerCase() ?? ''

  if (ext === 'pdf') return isOwnStorage(src) ? 'pdf' : 'none'
  if (IMAGE_EXTENSIONS.includes(ext)) return 'image'

  // Fallback: try to guess from content-type hints in the URL path
  if (src.includes('/pdf/') || src.includes('type=pdf')) {
    return isOwnStorage(src) ? 'pdf' : 'none'
  }
  if (src.includes('/image/') || src.includes('type=image')) return 'image'

  return 'none'
}

export interface ThumbnailPreviewProps {
  /** Full URL returned by your backend — null while loading */
  src: string | null
  alt?: string
  free?: boolean
}

export default function ThumbnailPreview({
  src,
  alt = 'Dataset preview',
  free,
}: ThumbnailPreviewProps) {
  const type = detectFileType(src)
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const [pdfStatus, setPdfStatus] = useState<
    'idle' | 'loading' | 'done' | 'error'
  >('idle')

  /* ── Re-run PDF render whenever src changes ─────────── */
  useEffect(() => {
    if (type !== 'pdf' || !src) return
    let cancelled = false
    setPdfStatus('loading')

    ;(async () => {
      try {
        const pdfjsLib = await import('pdfjs-dist')
        pdfjsLib.GlobalWorkerOptions.workerSrc =
          `https://cdnjs.cloudflare.com/ajax/libs/pdf.js/${pdfjsLib.version}/pdf.worker.min.mjs`

        const pdf = await pdfjsLib.getDocument(src).promise
        if (cancelled) return

        const page = await pdf.getPage(1)
        if (cancelled || !canvasRef.current) return

        // Scale to fill thumbnail width nicely
        const viewport = page.getViewport({ scale: 1.5 })
        const canvas = canvasRef.current
        canvas.width = viewport.width
        canvas.height = viewport.height

        await page.render({
          canvasContext: canvas.getContext('2d')!,
          viewport,
        }).promise

        if (!cancelled) setPdfStatus('done')
      } catch {
        if (!cancelled) setPdfStatus('error')
      }
    })()

    return () => { cancelled = true }
  }, [src, type])

  const FreeBadge = free ? (
    <div className="dataset-free-badge">Free</div>
  ) : null

  /* ── Image ────────────────────────────────────────────── */
  if (type === 'image' && src) {
    return (
      <div className="dataset-thumbnail">
        <img src={src} alt={alt} className="dataset-thumb-img" />
        {FreeBadge}
      </div>
    )
  }

  /* ── PDF ──────────────────────────────────────────────── */
  if (type === 'pdf' && src) {
    return (
      <div className="dataset-thumbnail dataset-thumbnail--pdf">
        {/* Canvas is always mounted so the ref is available for rendering */}
        <canvas
          ref={canvasRef}
          className="dataset-thumb-canvas"
          style={{ display: pdfStatus === 'done' ? 'block' : 'none' }}
        />

        {pdfStatus === 'loading' && (
          <div className="dataset-thumb-placeholder">
            <Loader2 size={24} className="dataset-thumb-spin" />
            <span>Rendering PDF…</span>
          </div>
        )}

        {(pdfStatus === 'idle' || pdfStatus === 'error') && (
          <div className="dataset-thumb-placeholder">
            <FileText size={28} />
            <span>{pdfStatus === 'error' ? 'Preview unavailable' : 'PDF'}</span>
          </div>
        )}

        {pdfStatus === 'done' && (
          <div className="dataset-pdf-badge">PDF</div>
        )}

        {FreeBadge}
      </div>
    )
  }

  /* ── No src / unrecognised type ───────────────────────── */
  return (
    <div className="dataset-thumbnail">
      <div className="dataset-thumb-placeholder">
        <ImageOff size={28} />
        <span>No preview</span>
      </div>
      {FreeBadge}
    </div>
  )
}