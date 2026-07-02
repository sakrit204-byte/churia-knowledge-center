// Shared types + helpers for the review/publication workflow dashboards.

export type FilterKey = 'accepted' | 'rejected' | 'revision' | 'all'

// The 4 filters requested — default is "accepted".
export const STATUS_FILTERS: { key: FilterKey; label: string; status: string | null }[] = [
  { key: 'accepted', label: 'Accepted', status: 'published' },
  { key: 'rejected', label: 'Rejected', status: 'rejected' },
  { key: 'revision', label: 'Under Revision', status: 'revision_requested' },
  { key: 'all', label: 'All', status: null },
]

export function statusBadge(status: string): { cls: string; label: string } {
  switch (status) {
    case 'published':
      return { cls: 'badge-published', label: 'Accepted' }
    case 'rejected':
      return { cls: 'badge-rejected', label: 'Rejected' }
    case 'revision_requested':
      return { cls: 'badge-revision', label: 'Under Revision' }
    case 'submitted':
    case 'under_review':
      return { cls: 'badge-review', label: 'Under Review' }
    case 'draft':
      return { cls: 'badge-draft', label: 'Draft' }
    default:
      return { cls: 'badge-draft', label: status.replace(/_/g, ' ') }
  }
}

export interface AdminContentItem {
  id: string
  title: string
  abstract?: string | null
  content_type: string
  status: string
  bypass_review?: boolean
  bypassed_by?: string | null
  bypass_reason?: string | null
  file_url?: string | null
  thumbnail_url?: string | null
  created_at?: string
  updated_at?: string
  submitted_at?: string | null
  publication_year?: number | null
}

export interface ReviewComment {
  decision: string
  comments?: string | null
  reviewed_at?: string | null
  reviewer_id?: string
}

export function fmtDate(raw?: string | null): string {
  if (!raw) return '—'
  const d = new Date(raw)
  if (isNaN(d.getTime())) return '—'
  return d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}
