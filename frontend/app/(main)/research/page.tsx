'use client'

import { useEffect, useState } from 'react'
import { api } from '../../../src/lib/api'
import { useAuth } from '../../../src/context/AuthContext'
import ProtectedRoute from '../../../src/components/auth/ProtectedRoute'
import {
  FileText,
  UploadCloud,
  Layers,
  Send,
  Plus,
  RefreshCw,
  Eye,
  CheckCircle,
  XCircle,
  AlertCircle,
  Edit2,
  GraduationCap,
  X
} from 'lucide-react'
import toast, { Toaster } from 'react-hot-toast'

interface SubmissionItem {
  id: string
  title: string
  abstract?: string
  content_type: string
  status: string
  publication_year?: number
  created_at: string
  file_path?: string
  thumbnail_path?: string
  original_filename?: string
  tags?: string[]
}

interface CommentItem {
  decision: string
  comments: string
  reviewed_at: string
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'

export default function ResearchPage() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<'submit' | 'list'>('list')
  const [submissions, setSubmissions] = useState<SubmissionItem[]>([])
  const [loading, setLoading] = useState(true)

  // Submission Form States
  const [submitting, setSubmitting] = useState(false)
  const [editingId, setEditingId] = useState<string | null>(null)
  const [form, setForm] = useState({
    title: '',
    abstract: '',
    content_type: 'research_paper',
    language: 'en',
    publication_year: new Date().getFullYear().toString(),
    tags: '',
  })
  
  // File Upload State
  const [file, setFile] = useState<File | null>(null)
  const [uploadedPath, setUploadedPath] = useState('')
  const [uploading, setUploading] = useState(false)
  const [originalFilename, setOriginalFilename] = useState('')

  // Comments State
  const [commentsItem, setCommentsItem] = useState<SubmissionItem | null>(null)
  const [commentsList, setCommentsList] = useState<CommentItem[]>([])
  const [loadingComments, setLoadingComments] = useState(false)

  // ─────────────────────────────────────
  // EFFECTS
  // ─────────────────────────────────────

  useEffect(() => {
    fetchSubmissions()
  }, [])

  const fetchSubmissions = async () => {
    try {
      setLoading(true)
      const res = await api.get('/admin/content')
      setSubmissions(res.data?.items || [])
    } catch (err) {
      console.error('Failed to fetch submissions')
    } finally {
      setLoading(false)
    }
  }

  // ─────────────────────────────────────
  // FILE UPLOAD HANDLER
  // ─────────────────────────────────────

  const uploadFile = async (contentId: string): Promise<boolean> => {
    if (!file) return true
    
    const formData = new FormData()
    formData.append('content_id', contentId)
    formData.append('file', file)

    try {
      setUploading(true)
      await api.post('/files/upload', formData, {
        headers: { 'Content-Type': 'multipart/form-data' }
      })
      toast.success('Document file uploaded successfully.')
      return true
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'File upload failed.')
      return false
    } finally {
      setUploading(false)
    }
  }

  // ─────────────────────────────────────
  // DRAFT CREATION & SUBMISSION
  // ─────────────────────────────────────

  const handleFormSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!form.title) {
      toast.error('Title is required.')
      return
    }

    try {
      setSubmitting(true)
      let contentId = editingId

      const payload = {
        title: form.title,
        abstract: form.abstract,
        content_type: form.content_type,
        language: form.language,
        publication_year: parseInt(form.publication_year || '2026'),
        tags: form.tags.split(',').map(t => t.trim()).filter(Boolean),
        metadata: {}
      }

      if (editingId) {
        // Update draft
        await api.patch(`/admin/content/${editingId}`, payload)
        toast.success('Draft metadata updated.')
      } else {
        // Create draft
        const res = await api.post('/admin/content', payload)
        contentId = res.data.id
        toast.success('Draft content initialized.')
      }

      if (contentId) {
        // Upload file
        const fileSuccess = await uploadFile(contentId)
        if (!fileSuccess) return

        // Auto submit for review if not editing
        if (!editingId) {
          await api.post(`/admin/content/${contentId}/submit`)
          toast.success('Submission finalized & pushed to review consensus queue.')
        }
      }

      // Reset
      setForm({
        title: '',
        abstract: '',
        content_type: 'research_paper',
        language: 'en',
        publication_year: new Date().getFullYear().toString(),
        tags: '',
      })
      setFile(null)
      setEditingId(null)
      setUploadedPath('')
      setActiveTab('list')
      fetchSubmissions()
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Submission failed.')
    } finally {
      setSubmitting(false)
    }
  }

  const handleEdit = (item: SubmissionItem) => {
    setEditingId(item.id)
    setForm({
      title: item.title,
      abstract: item.abstract || '',
      content_type: item.content_type,
      language: 'en',
      publication_year: (item.publication_year || new Date().getFullYear()).toString(),
      tags: item.tags?.join(', ') || '',
    })
    setUploadedPath(item.file_path || '')
    setOriginalFilename(item.original_filename || '')
    setActiveTab('submit')
  }

  const handleDirectSubmitForReview = async (id: string) => {
    try {
      setLoading(true)
      await api.post(`/admin/content/${id}/submit`)
      toast.success('Content submitted for review successfully.')
      fetchSubmissions()
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to submit content.')
    } finally {
      setLoading(false)
    }
  }

  const fetchComments = async (item: SubmissionItem) => {
    try {
      setLoadingComments(true)
      setCommentsItem(item)
      const res = await api.get(`/review/${item.id}/comments`)
      setCommentsList(res.data?.comments || [])
    } catch (err) {
      toast.error('Failed to retrieve feedback.')
    } finally {
      setLoadingComments(false)
    }
  }

  return (
    <ProtectedRoute>
      <main className="min-h-screen bg-[#f5f7fb] text-[#17376b] font-sans p-6 md:p-12 relative overflow-hidden">
        <Toaster position="top-right" />
        
        {/* Decorative Grid overlay */}
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#dbe4f0_1px,transparent_1px),linear-gradient(to_bottom,#dbe4f0_1px,transparent_1px)] bg-[size:4rem_4rem] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)] opacity-30 pointer-events-none" />
        
        {/* Header */}
        <header className="flex flex-col md:flex-row md:items-center justify-between gap-6 mb-12 relative z-10 border-b border-[#e2e8f2] pb-6">
          <div>
            <div className="flex items-center gap-2 text-[#10b981] text-sm font-semibold tracking-wider uppercase mb-1">
              <GraduationCap size={16} />
              Researcher Portal
            </div>
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-[#10233f]">
              My <span className="text-[#3b82f6]">Submissions</span>
            </h1>
          </div>

          <div className="flex bg-[#eef2f7] border border-[#e2e8f2] rounded-xl p-1 relative z-10">
            <button
              onClick={() => {
                setActiveTab('list')
                setEditingId(null)
              }}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all ${activeTab === 'list' ? 'bg-[#10b981] text-white shadow-md' : 'text-[#64748b] hover:text-[#10233f]'}`}
            >
              <FileText size={14} /> Submissions
            </button>
            <button
              onClick={() => setActiveTab('submit')}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all ${activeTab === 'submit' ? 'bg-[#10b981] text-white shadow-md' : 'text-[#64748b] hover:text-[#10233f]'}`}
            >
              <Plus size={14} /> {editingId ? 'Edit Draft' : 'New Upload'}
            </button>
          </div>
        </header>

        {/* Tab 1: Submit Form */}
        {activeTab === 'submit' && (
          <div className="max-w-3xl mx-auto relative z-10">
            <form onSubmit={handleFormSubmit} className="bg-white border border-[#e2e8f2] rounded-2xl p-6 md:p-8 shadow-xl space-y-6">
              <h2 className="text-xl font-bold text-[#10233f] flex items-center gap-2 border-b border-[#e2e8f2] pb-4">
                <FileText className="text-[#10b981]" /> {editingId ? 'Edit Draft Details' : 'Submit New Publication'}
              </h2>

              <div className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1">Title *</label>
                  <input
                    type="text"
                    required
                    value={form.title}
                    onChange={e => setForm(prev => ({ ...prev, title: e.target.value }))}
                    placeholder="Enter full title of publication..."
                    className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1">Abstract / Description</label>
                  <textarea
                    rows={6}
                    value={form.abstract}
                    onChange={e => setForm(prev => ({ ...prev, abstract: e.target.value }))}
                    placeholder="Provide a detailed abstract or content summary..."
                    className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                  />
                </div>

                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Content Type</label>
                    <select
                      value={form.content_type}
                      onChange={e => setForm(prev => ({ ...prev, content_type: e.target.value }))}
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    >
                      <option value="research_paper">Research Paper</option>
                      <option value="journal">Journal</option>
                      <option value="brochure">Brochure</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Language</label>
                    <select
                      value={form.language}
                      onChange={e => setForm(prev => ({ ...prev, language: e.target.value }))}
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    >
                      <option value="en">English</option>
                      <option value="ne">Nepali</option>
                      <option value="both">Both</option>
                    </select>
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Publication Year</label>
                    <input
                      type="number"
                      value={form.publication_year}
                      onChange={e => setForm(prev => ({ ...prev, publication_year: e.target.value }))}
                      placeholder="2026"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1">Tags (comma separated)</label>
                  <input
                    type="text"
                    value={form.tags}
                    onChange={e => setForm(prev => ({ ...prev, tags: e.target.value }))}
                    placeholder="e.g. climate-change, churia-watershed, soil-conservation"
                    className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                  />
                </div>

                {/* File Dropzone */}
                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1.5">Attach PDF / Document *</label>
                  <div className="border border-dashed border-[#e2e8f2] hover:border-[#10b981] bg-[#f8fafc] rounded-xl p-8 text-center cursor-pointer transition-colors relative">
                    <input
                      type="file"
                      accept=".pdf,.docx"
                      onChange={e => setFile(e.target.files?.[0] || null)}
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                      disabled={uploading}
                    />
                    <div className="flex flex-col items-center justify-center">
                      <UploadCloud size={32} className="text-[#8494ac] mb-2" />
                      {file ? (
                        <p className="text-xs text-[#10b981] font-semibold">Ready to upload: {file.name}</p>
                      ) : uploadedPath ? (
                        <p className="text-xs text-blue-700 font-semibold">Existing file: {originalFilename || uploadedPath.split('/').pop()}</p>
                      ) : (
                        <>
                          <p className="text-xs text-[#45566f]">Click to choose a file or drag & drop document here</p>
                          <p className="text-[10px] text-[#8494ac] mt-1">PDF or DOCX accepted. Maximum size: 50MB.</p>
                        </>
                      )}
                    </div>
                  </div>
                </div>
              </div>

              <div className="flex justify-end gap-3 border-t border-[#e2e8f2] pt-4">
                <button
                  type="button"
                  onClick={() => {
                    setActiveTab('list')
                    setEditingId(null)
                  }}
                  className="px-6 py-2.5 bg-gray-900 hover:bg-gray-800 text-[#45566f] font-semibold rounded-xl text-xs uppercase"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={submitting || uploading}
                  className="px-6 py-2.5 bg-[#10b981] hover:bg-[#0c9063] disabled:bg-emerald-50/20 disabled:text-[#8494ac] disabled:cursor-not-allowed text-[#10233f] font-bold rounded-xl text-xs uppercase tracking-wider flex items-center gap-1.5"
                >
                  <Send size={14} />
                  {submitting ? 'Processing...' : editingId ? 'Update Draft' : 'Upload & Submit'}
                </button>
              </div>
            </form>
          </div>
        )}

        {/* Tab 2: Submissions Queue */}
        {activeTab === 'list' && (
          <div className="space-y-6 relative z-10">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold text-[#10233f]">My Publication Log</h2>
              <button 
                onClick={fetchSubmissions}
                className="p-2 hover:bg-white rounded-lg border border-[#173822] transition-colors"
                title="Refresh submissions"
              >
                <RefreshCw size={16} className="text-[#10b981]" />
              </button>
            </div>

            {loading ? (
              <div className="flex justify-center items-center h-48 bg-[#f8fafc] rounded-2xl border border-[#e2e8f2]">
                <div className="animate-spin rounded-full h-7 w-7 border-t border-[#10b981]" />
              </div>
            ) : submissions.length === 0 ? (
              <div className="flex flex-col items-center justify-center p-12 h-64 text-center bg-[#f8fafc] rounded-2xl border border-[#e2e8f2]">
                <FileText size={44} className="text-[#45566f] mb-3" />
                <p className="text-[#64748b] font-medium">You haven't uploaded any publications yet.</p>
                <p className="text-xs text-[#8494ac] mt-1">Submit your first research paper or brochure using the tab in the top right.</p>
              </div>
            ) : (
              <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-[#e2e8f2] text-[#64748b] font-bold uppercase tracking-widest bg-[#f8fafc]">
                        <th className="p-4">Title / Type</th>
                        <th className="p-4">Created At</th>
                        <th className="p-4">Document</th>
                        <th className="p-4">Status</th>
                        <th className="p-4 text-center">Actions</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#0e2417]">
                      {submissions.map(item => (
                        <tr key={item.id} className="hover:bg-white transition-colors">
                          <td className="p-4 font-semibold text-[#10233f]">
                            <div>{item.title}</div>
                            <div className="text-[10px] text-[#64748b] font-normal mt-0.5 capitalize">
                              {item.content_type.replace('_', ' ')} · {item.publication_year || 'N/A'}
                            </div>
                          </td>
                          <td className="p-4 text-[#64748b] font-mono">
                            {new Date(item.created_at).toLocaleDateString()}
                          </td>
                          <td className="p-4">
                            {item.file_path ? (
                              <a
                                href={`${API_URL}${item.file_path}`}
                                target="_blank"
                                rel="noreferrer"
                                className="text-blue-700 hover:text-blue-700 font-semibold underline flex items-center gap-1"
                              >
                                <FileText size={13} /> View PDF
                              </a>
                            ) : (
                              <span className="text-red-500 font-medium">No document</span>
                            )}
                          </td>
                          <td className="p-4">
                            <span className={`px-2 py-0.5 rounded-full text-[9px] font-bold uppercase ${
                              item.status === 'published' ? 'bg-emerald-50 text-[#10b981] border border-[#10b981]/30' :
                              item.status === 'rejected' ? 'bg-red-50/20 text-red-500 border border-red-500/20' :
                              item.status === 'revision_requested' ? 'bg-amber-50/20 text-amber-500 border border-amber-500/20' :
                              item.status === 'draft' ? 'bg-gray-800 text-[#64748b] border border-gray-700' :
                              'bg-blue-50/20 text-blue-700 border border-blue-400/20'
                            }`}>
                              {item.status.replace('_', ' ')}
                            </span>
                          </td>
                          <td className="p-4">
                            <div className="flex items-center justify-center gap-2">
                              {/* Edit draft or revision requests */}
                              {(item.status === 'draft' || item.status === 'revision_requested') && (
                                <>
                                  <button
                                    onClick={() => handleEdit(item)}
                                    className="bg-emerald-800 hover:bg-emerald-700 text-white p-1.5 rounded-lg transition-colors flex items-center gap-1 text-[10px] font-semibold"
                                    title="Edit Metadata"
                                  >
                                    <Edit2 size={12} /> Edit
                                  </button>
                                  <button
                                    onClick={() => handleDirectSubmitForReview(item.id)}
                                    className="bg-blue-600 hover:bg-blue-500 text-white p-1.5 rounded-lg transition-colors flex items-center gap-1 text-[10px] font-semibold"
                                    title="Submit for review"
                                  >
                                    <Send size={12} /> Submit
                                  </button>
                                </>
                              )}

                              {/* Feedback / Review Comments */}
                              {(item.status === 'revision_requested' || item.status === 'rejected' || item.status === 'under_review' || item.status === 'published') && (
                                <button
                                  onClick={() => fetchComments(item)}
                                  className="bg-emerald-50 hover:bg-[#153422] border border-[#1b3d28] text-[#45566f] p-1.5 rounded-lg transition-colors flex items-center gap-1 text-[10px] font-semibold"
                                  title="View reviewer comments"
                                >
                                  <Eye size={12} /> Feedback
                                </button>
                              )}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        )}

        {/* Review Comments / Feedback Dialog */}
        {commentsItem && (
          <div className="fixed inset-0 z-50 bg-black/85 backdrop-blur-sm flex items-center justify-center p-4 animate-in fade-in duration-200">
            <div className="bg-white border border-[#e2e8f2] rounded-2xl max-w-lg w-full p-6 shadow-2xl relative">
              <button 
                onClick={() => {
                  setCommentsItem(null)
                  setCommentsList([])
                }}
                className="absolute top-4 right-4 text-[#64748b] hover:text-[#10233f]"
              >
                <X size={18} />
              </button>

              <h3 className="text-lg font-bold text-[#10233f] mb-1">Review Feedback</h3>
              <p className="text-xs text-[#64748b] truncate mb-4">{commentsItem.title}</p>

              <div className="space-y-4 max-h-[300px] overflow-y-auto pr-1">
                {loadingComments ? (
                  <div className="h-24 flex items-center justify-center">
                    <div className="animate-spin rounded-full h-5 w-5 border-t border-[#10b981]" />
                  </div>
                ) : commentsList.length === 0 ? (
                  <div className="text-center p-6 text-[#8494ac] text-xs">No feedback submitted yet. Status is {commentsItem.status.replace('_', ' ')}.</div>
                ) : (
                  commentsList.map((c, i) => (
                    <div key={i} className="bg-[#f8fafc] border border-[#e2e8f2] rounded-xl p-4 space-y-2">
                      <div className="flex justify-between items-center">
                        <span className={`px-2 py-0.5 rounded text-[9px] font-bold uppercase ${
                          c.decision === 'approved' ? 'bg-emerald-50 text-[#10b981] border border-[#10b981]/20' :
                          c.decision === 'rejected' ? 'bg-red-50/20 text-red-500 border border-red-500/20' :
                          'bg-amber-50/20 text-amber-500 border border-amber-500/20'
                        }`}>
                          {c.decision.replace('_', ' ')}
                        </span>
                        <span className="text-[10px] text-[#8494ac] font-mono">
                          {new Date(c.reviewed_at).toLocaleDateString()}
                        </span>
                      </div>
                      <p className="text-xs text-[#45566f] leading-relaxed italic bg-[#f8fafc] p-2.5 rounded-lg border border-[#e2e8f2]">
                        "{c.comments || 'No comments left.'}"
                      </p>
                    </div>
                  ))
                )}
              </div>

              <div className="flex pt-4 justify-end">
                <button
                  onClick={() => {
                    setCommentsItem(null)
                    setCommentsList([])
                  }}
                  className="px-5 py-2 bg-[#10b981] hover:bg-[#0c9063] text-white font-bold rounded-xl text-xs uppercase"
                >
                  Close
                </button>
              </div>
            </div>
          </div>
        )}
      </main>
    </ProtectedRoute>
  )
}
