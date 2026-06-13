'use client'

import { useEffect, useState } from 'react'
import { useRouter } from 'next/navigation'
import { api } from '../../../../src/lib/api'
import { useAuth } from '../../../../src/context/AuthContext'
import ProtectedRoute from '../../../../src/components/auth/ProtectedRoute'
import { FileText, Clock, AlertTriangle, CheckCircle, XCircle, ArrowLeft, RefreshCw } from 'lucide-react'
import toast, { Toaster } from 'react-hot-toast'

interface ReviewItem {
  id: string
  title: string
  abstract?: string
  content_type: string
  submitted_by: string
  created_at: string
  file_path?: string
  status: string
}

interface BypassStatus {
  is_active: boolean
  start_time: string
  end_time: string
  time_remaining_seconds: number
  current_time: string
}

export default function ReviewPage() {
  const router = useRouter()
  const { user } = useAuth()
  
  const [queue, setQueue] = useState<ReviewItem[]>([])
  const [loading, setLoading] = useState(true)
  const [selectedItem, setSelectedItem] = useState<ReviewItem | null>(null)
  
  // Decision Form
  const [decision, setDecision] = useState<'approved' | 'rejected' | 'revision_requested' | ''>('')
  const [comments, setComments] = useState('')
  const [submitting, setSubmitting] = useState(false)
  
  // Bypass Status & Timer
  const [bypassStatus, setBypassStatus] = useState<BypassStatus | null>(null)
  const [remainingSeconds, setRemainingSeconds] = useState<number>(0)
  const [showBypassModal, setShowBypassModal] = useState(false)
  const [bypassReason, setBypassReason] = useState('')
  const [bypassConfirmText, setBypassConfirmText] = useState('')

  // ─────────────────────────────────────
  // ACTIONS
  // ─────────────────────────────────────

  useEffect(() => {
    fetchReviewQueue()
    fetchBypassStatus()
  }, [])

  // Decrement bypass countdown timer every second
  useEffect(() => {
    if (remainingSeconds <= 0) return
    const timer = setInterval(() => {
      setRemainingSeconds(prev => {
        if (prev <= 1) {
          fetchBypassStatus() // refresh status when timer hits zero
          return 0
        }
        return prev - 1
      })
    }, 1000)
    return () => clearInterval(timer)
  }, [remainingSeconds])

  const fetchReviewQueue = async () => {
    try {
      setLoading(true)
      const res = await api.get('/review/queue')
      setQueue(res.data?.items || [])
    } catch (err: any) {
      toast.error('Failed to load review queue.')
    } finally {
      setLoading(false)
    }
  }

  const fetchBypassStatus = async () => {
    try {
      const res = await api.get('/review/bypass-status')
      setBypassStatus(res.data)
      setRemainingSeconds(res.data?.time_remaining_seconds || 0)
    } catch (err: any) {
      console.error('Failed to fetch bypass status')
    }
  }

  const formatCountdown = (secs: number) => {
    const hours = Math.floor(secs / 3600)
    const minutes = Math.floor((secs % 3600) / 60)
    const seconds = secs % 60
    return `${hours.toString().padStart(2, '0')}:${minutes.toString().padStart(2, '0')}:${seconds.toString().padStart(2, '0')}`
  }

  const handleSubmitDecision = async () => {
    if (!selectedItem || !decision) return
    
    // Comments check
    if ((decision === 'rejected' || decision === 'revision_requested') && comments.trim().length < 10) {
      toast.error('Comments must be at least 10 characters long.')
      return
    }

    try {
      setSubmitting(true)
      await api.post(`/review/${selectedItem.id}/decide`, {
        decision: decision,
        comments: comments
      })
      toast.success('Review decision submitted successfully.')
      setSelectedItem(null)
      setDecision('')
      setComments('')
      fetchReviewQueue()
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Failed to submit review decision.'
      toast.error(msg)
    } finally {
      setSubmitting(false)
    }
  }

  const handleBypassSubmit = async () => {
    if (!selectedItem) return
    if (bypassConfirmText.trim().toUpperCase() !== 'CONFIRM') {
      toast.error('You must type CONFIRM to activate bypass.')
      return
    }
    if (bypassReason.trim().length < 20) {
      toast.error('Bypass reason must be at least 20 characters long.')
      return
    }

    try {
      setSubmitting(true)
      await api.post(`/admin/content/${selectedItem.id}/bypass`, {
        reason: bypassReason,
        confirmation: bypassConfirmText
      })
      toast.success('Emergency review bypass executed. Content published.')
      setShowBypassModal(false)
      setSelectedItem(null)
      setBypassReason('')
      setBypassConfirmText('')
      fetchReviewQueue()
    } catch (err: any) {
      const msg = err.response?.data?.detail || 'Failed to bypass review.'
      toast.error(msg)
    } finally {
      setSubmitting(false)
    }
  }

  const isOperator = user?.role === 'operator' || user?.role === 'superadmin'

  return (
    <ProtectedRoute>
      <main className="min-h-screen bg-[#070e0a] text-gray-100 font-sans p-6 md:p-12 relative overflow-hidden">
        <Toaster position="top-right" />
        
        {/* Decorative Grid overlays */}
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#0c1a11_1px,transparent_1px),linear-gradient(to_bottom,#0c1a11_1px,transparent_1px)] bg-[size:4rem_4rem] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)] opacity-30 pointer-events-none" />
        
        {/* Header */}
        <header className="flex flex-col md:flex-row md:items-center justify-between gap-6 mb-12 relative z-10 border-b border-[#132c1c] pb-6">
          <div>
            <div className="flex items-center gap-2 text-[#2e6b3e] text-sm font-semibold tracking-wider uppercase mb-1">
              <Clock size={16} />
              Review Consensus Hub
            </div>
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-white">
              Pending <span className="text-[#3b82f6]">Reviews</span>
            </h1>
          </div>

          {/* Countdown timer widget */}
          {bypassStatus && (
            <div className="flex items-center gap-4 bg-[#0a1610] border border-[#173822] rounded-xl px-5 py-4 shadow-lg">
              <div className={`p-2.5 rounded-lg ${bypassStatus.is_active ? 'bg-emerald-950/50 text-[#10b981] animate-pulse' : 'bg-amber-950/45 text-[#f59e0b]'}`}>
                <AlertTriangle size={20} />
              </div>
              <div>
                <div className="text-xs text-gray-400 font-medium">
                  {bypassStatus.is_active ? 'Operator Bypass Active' : 'Bypass Window Opens In'}
                </div>
                <div className="text-2xl font-mono font-bold text-white flex items-center gap-2">
                  {formatCountdown(remainingSeconds)}
                  <span className="text-xs font-semibold text-gray-500 uppercase tracking-widest block">
                    {bypassStatus.is_active ? 'Open' : 'Locked'}
                  </span>
                </div>
              </div>
            </div>
          )}
        </header>

        {/* Content layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 relative z-10">
          {/* List queue */}
          <div className="lg:col-span-7 space-y-6">
            <div className="flex items-center justify-between">
              <h2 className="text-xl font-semibold text-white flex items-center gap-2">
                Queue List
                <span className="bg-[#1b3724] text-[#4ade80] text-xs px-2 py-0.5 rounded-full">
                  {queue.length} items
                </span>
              </h2>
              <button 
                onClick={fetchReviewQueue}
                className="p-2 hover:bg-[#0c1a11] rounded-lg border border-[#173822] transition-colors"
                title="Refresh queue"
              >
                <RefreshCw size={16} className="text-[#2e6b3e]" />
              </button>
            </div>

            {loading ? (
              <div className="flex justify-center items-center h-64 bg-[#09110d] rounded-2xl border border-[#112418]">
                <div className="animate-spin rounded-full h-8 w-8 border-t-2 border-r-2 border-[#2e6b3e]" />
              </div>
            ) : queue.length === 0 ? (
              <div className="flex flex-col items-center justify-center p-12 h-64 text-center bg-[#09110d] rounded-2xl border border-[#112418]">
                <FileText size={40} className="text-gray-600 mb-3" />
                <p className="text-gray-400 font-medium">Your review queue is empty.</p>
                <p className="text-xs text-gray-500 mt-1">Excellent work! All consensus decisions are up to date.</p>
              </div>
            ) : (
              <div className="space-y-4">
                {queue.map(item => (
                  <div 
                    key={item.id}
                    onClick={() => setSelectedItem(item)}
                    className={`p-5 rounded-2xl border transition-all duration-300 cursor-pointer ${selectedItem?.id === item.id ? 'bg-[#0f2418] border-[#2e6b3e] shadow-[0_0_15px_rgba(46,107,62,0.15)]' : 'bg-[#08120d] border-[#13281b] hover:border-[#1e442d] hover:bg-[#0b1710]'}`}
                  >
                    <div className="flex justify-between items-start gap-4">
                      <div>
                        <span className="inline-block text-[10px] uppercase font-bold tracking-wider px-2 py-0.5 rounded bg-[#173822] text-[#4ade80] mb-2">
                          {item.content_type.replace('_', ' ')}
                        </span>
                        <h3 className="text-lg font-semibold text-white mb-1 hover:text-[#4ade80] transition-colors">
                          {item.title}
                        </h3>
                        <p className="text-xs text-gray-400">
                          Submitted on {new Date(item.created_at).toLocaleDateString()}
                        </p>
                      </div>
                      <ChevronRight className="text-gray-500 mt-1 shrink-0" />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Details & Submission Panel */}
          <div className="lg:col-span-5">
            {selectedItem ? (
              <div className="bg-[#08120d] border border-[#132c1c] rounded-2xl p-6 shadow-2xl relative">
                <div className="flex justify-between items-start mb-6">
                  <button 
                    onClick={() => setSelectedItem(null)}
                    className="flex items-center gap-1.5 text-xs text-gray-400 hover:text-white transition-colors"
                  >
                    <ArrowLeft size={14} /> Back
                  </button>
                  {isOperator && bypassStatus?.is_active && (
                    <button
                      onClick={() => setShowBypassModal(true)}
                      className="bg-crimson-red text-white bg-red-700 hover:bg-red-600 font-semibold text-xs px-3.5 py-1.5 rounded-lg shadow transition-colors flex items-center gap-1"
                    >
                      <AlertTriangle size={13} /> Bypass Review
                    </button>
                  )}
                </div>

                <span className="text-[10px] uppercase font-extrabold tracking-widest text-[#3b82f6] block mb-1">
                  Reviewing Item
                </span>
                <h2 className="text-2xl font-bold text-white mb-3">
                  {selectedItem.title}
                </h2>
                
                {selectedItem.abstract && (
                  <div className="mb-6">
                    <div className="text-xs font-semibold text-gray-400 mb-1">Abstract</div>
                    <div className="text-sm text-gray-300 leading-relaxed max-h-48 overflow-y-auto bg-[#050b08] p-3 rounded-lg border border-[#0d1e13]">
                      {selectedItem.abstract}
                    </div>
                  </div>
                )}

                <div className="border-t border-[#132c1c] pt-5 space-y-4">
                  <h3 className="text-sm font-semibold text-white">
                    Submit Consensus Decision
                  </h3>
                  
                  {/* Decision Options */}
                  <div className="grid grid-cols-3 gap-2">
                    <button
                      onClick={() => setDecision('approved')}
                      className={`flex flex-col items-center justify-center p-3 rounded-xl border text-xs font-medium transition-all ${decision === 'approved' ? 'bg-[#0f2d1e] border-[#10b981] text-[#10b981] shadow-[0_0_10px_rgba(16,185,129,0.15)]' : 'bg-[#050b08] border-[#12281a] hover:border-[#1c3f29]'}`}
                    >
                      <CheckCircle size={18} className="mb-1.5" />
                      Approve
                    </button>

                    <button
                      onClick={() => setDecision('revision_requested')}
                      className={`flex flex-col items-center justify-center p-3 rounded-xl border text-xs font-medium transition-all ${decision === 'revision_requested' ? 'bg-amber-950/20 border-amber-500 text-amber-500 shadow-[0_0_10px_rgba(245,158,11,0.15)]' : 'bg-[#050b08] border-[#12281a] hover:border-[#1c3f29]'}`}
                    >
                      <RefreshCw size={18} className="mb-1.5 animate-spin-slow" />
                      Revise
                    </button>

                    <button
                      onClick={() => setDecision('rejected')}
                      className={`flex flex-col items-center justify-center p-3 rounded-xl border text-xs font-medium transition-all ${decision === 'rejected' ? 'bg-red-950/30 border-red-500 text-red-500 shadow-[0_0_10px_rgba(239,68,68,0.15)]' : 'bg-[#050b08] border-[#12281a] hover:border-[#1c3f29]'}`}
                    >
                      <XCircle size={18} className="mb-1.5" />
                      Reject
                    </button>
                  </div>

                  {/* Comments */}
                  <div>
                    <label className="block text-xs font-medium text-gray-400 mb-1">
                      Comments {(decision === 'rejected' || decision === 'revision_requested') && <span className="text-red-500">* (Min 10 chars)</span>}
                    </label>
                    <textarea
                      rows={4}
                      value={comments}
                      onChange={(e) => setComments(e.target.value)}
                      placeholder="Provide reasoning, feedback or revision requests for the researcher..."
                      className="w-full bg-[#050b08] border border-[#132c1c] rounded-xl px-4 py-3 text-sm text-gray-200 placeholder-gray-600 focus:outline-none focus:border-[#2e6b3e] focus:ring-1 focus:ring-[#2e6b3e]"
                    />
                  </div>

                  <button
                    onClick={handleSubmitDecision}
                    disabled={!decision || submitting}
                    className="w-full py-3 bg-[#2e6b3e] hover:bg-[#22502e] disabled:bg-[#122a18] disabled:text-gray-500 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg transition-colors flex items-center justify-center gap-2"
                  >
                    {submitting ? 'Submitting...' : 'Submit Decision'}
                  </button>
                </div>
              </div>
            ) : (
              <div className="hidden lg:flex flex-col items-center justify-center h-96 border border-[#132c1c] border-dashed rounded-2xl text-center p-8 bg-[#040806]/40">
                <FileText size={48} className="text-gray-700 mb-3" />
                <h3 className="text-lg font-semibold text-gray-300">No Item Selected</h3>
                <p className="text-sm text-gray-500 max-w-xs mt-1">Select a document from the queue on the left to start review consensus and submit decision.</p>
              </div>
            )}
          </div>
        </div>

        {/* Bypass Confirmation Modal */}
        {showBypassModal && selectedItem && (
          <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
            <div className="bg-[#0a140f] border border-red-900/50 rounded-2xl max-w-md w-full p-6 shadow-2xl animate-in fade-in zoom-in-95 duration-200">
              <div className="flex items-center gap-3 text-red-500 mb-4">
                <div className="bg-red-500/10 p-2 rounded-lg">
                  <AlertTriangle size={24} />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-white">Emergency Review Bypass</h3>
                  <p className="text-xs text-red-400/80">Operator emergency action bypasses 3-reviewer consensus</p>
                </div>
              </div>

              <div className="bg-red-950/20 border border-red-900/30 rounded-xl p-3 mb-4 text-xs text-red-200/90 leading-relaxed">
                <strong>Important:</strong> Bypassing the review process will publish this content immediately. This action is permanently logged in the immutable audit log and notifications will be sent to reviewers and superadmins.
              </div>

              <div className="space-y-4">
                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">
                    Content Title
                  </label>
                  <div className="text-sm text-gray-300 bg-[#060c09] p-3 rounded-lg border border-[#112418] font-medium">
                    {selectedItem.title}
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">
                    Bypass Justification <span className="text-red-500">* (Min 20 chars)</span>
                  </label>
                  <textarea
                    rows={3}
                    value={bypassReason}
                    onChange={(e) => setBypassReason(e.target.value)}
                    placeholder="Enter written justification for overriding review consensus..."
                    className="w-full bg-[#050b08] border border-[#132c1c] rounded-xl px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-red-900"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-gray-400 mb-1">
                    Type 'CONFIRM' to activate bypass <span className="text-red-500">*</span>
                  </label>
                  <input
                    type="text"
                    value={bypassConfirmText}
                    onChange={(e) => setBypassConfirmText(e.target.value)}
                    placeholder="CONFIRM"
                    className="w-full bg-[#050b08] border border-[#132c1c] rounded-xl px-3 py-2 text-sm text-gray-200 focus:outline-none focus:border-red-900"
                  />
                </div>

                <div className="flex gap-3 pt-2">
                  <button
                    onClick={() => {
                      setShowBypassModal(false)
                      setBypassReason('')
                      setBypassConfirmText('')
                    }}
                    className="flex-1 py-2.5 bg-gray-900 hover:bg-gray-800 text-gray-300 font-semibold rounded-xl border border-gray-800 transition-colors"
                  >
                    Cancel
                  </button>
                  <button
                    onClick={handleBypassSubmit}
                    disabled={submitting || bypassConfirmText.trim().toUpperCase() !== 'CONFIRM' || bypassReason.trim().length < 20}
                    className="flex-1 py-2.5 bg-red-700 hover:bg-red-600 disabled:bg-red-950/30 disabled:text-gray-500 disabled:cursor-not-allowed text-white font-bold rounded-xl shadow-lg transition-colors"
                  >
                    {submitting ? 'Processing...' : 'Confirm Bypass'}
                  </button>
                </div>
              </div>
            </div>
          </div>
        )}
      </main>
    </ProtectedRoute>
  )
}

function ChevronRight(props: React.SVGProps<SVGSVGElement>) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      {...props}
    >
      <path d="m9 18 6-6-6-6" />
    </svg>
  )
}
