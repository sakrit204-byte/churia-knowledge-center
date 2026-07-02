'use client'

import { useEffect, useState, useMemo } from 'react'
import { api } from '../../../src/lib/api'
import { useAuth } from '../../../src/context/AuthContext'
import ProtectedRoute from '../../../src/components/auth/ProtectedRoute'
import {
  Trees,
  FileText,
  Database,
  Activity,
  Plus,
  Check,
  X,
  UploadCloud,
  Layers,
  MapPin,
  Calendar,
  Building,
  GraduationCap
} from 'lucide-react'
import { BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer, Cell, PieChart, Pie } from 'recharts'
import toast, { Toaster } from 'react-hot-toast'

interface InventoryItem {
  id: string
  forest_name: string
  fug_name: string
  dfo_office: string
  area_hectares: number
  major_species: string[]
  tree_count: number
  carbon_stock_tons: number
  latitude?: number
  longitude?: number
  created_at: string
}

interface PlanItem {
  id: string
  forest_name: string
  fug_name: string
  dfo_office: string
  plan_file_path: string
  status: string
  submitted_by?: string
  approved_by?: string
  submitted_at: string
  reviewed_at?: string
  expiration_date?: string
}

interface SyncLog {
  id: string
  sync_type: string
  status: string
  records_synced: number
  error_message?: string
  synced_at: string
}

const API_URL = process.env.NEXT_PUBLIC_API_URL || 'http://127.0.0.1:8000'

const COLORS = ['#10b981', '#3b82f6', '#f59e0b', '#ef4444', '#8b5cf6', '#ec4899']

export default function GatewayPage() {
  const { user } = useAuth()
  const [activeTab, setActiveTab] = useState<'inventory' | 'plans' | 'sync'>('inventory')

  // Inventory States
  const [inventories, setInventories] = useState<InventoryItem[]>([])
  const [loadingInv, setLoadingInv] = useState(true)
  const [showInvForm, setShowInvForm] = useState(false)
  const [invForm, setInvForm] = useState({
    forest_name: '',
    fug_name: '',
    dfo_office: '',
    area_hectares: '',
    major_species: '',
    tree_count: '',
    carbon_stock_tons: '',
    latitude: '',
    longitude: ''
  })

  // Plan States
  const [plans, setPlans] = useState<PlanItem[]>([])
  const [loadingPlans, setLoadingPlans] = useState(true)
  const [showPlanForm, setShowPlanForm] = useState(false)
  const [planForm, setPlanForm] = useState({
    forest_name: '',
    fug_name: '',
    dfo_office: '',
    plan_file_path: '',
    expiration_date: ''
  })
  const [uploading, setUploading] = useState(false)
  const [decidePlanId, setDecidePlanId] = useState<string | null>(null)
  const [decideStatus, setDecideStatus] = useState<'approved' | 'revision_requested' | ''>('')
  const [decideExpDate, setDecideExpDate] = useState('')

  // Sync States
  const [syncLogs, setSyncLogs] = useState<SyncLog[]>([])
  const [loadingSync, setLoadingSync] = useState(true)
  const [syncing, setSyncing] = useState(false)

  // ─────────────────────────────────────
  // EFFECTS & FETCHES
  // ─────────────────────────────────────

  useEffect(() => {
    fetchInventories()
    fetchPlans()
    fetchSyncLogs()
  }, [])

  const fetchInventories = async () => {
    try {
      setLoadingInv(true)
      const res = await api.get('/gateway/inventory')
      setInventories(res.data?.items || [])
    } catch (err) {
      console.error('Failed to load inventories')
    } finally {
      setLoadingInv(false)
    }
  }

  const fetchPlans = async () => {
    try {
      setLoadingPlans(true)
      const res = await api.get('/gateway/plans')
      setPlans(res.data?.items || [])
    } catch (err) {
      console.error('Failed to load plans')
    } finally {
      setLoadingPlans(false)
    }
  }

  const fetchSyncLogs = async () => {
    try {
      setLoadingSync(true)
      const res = await api.get('/gateway/sync/logs')
      setSyncLogs(res.data?.items || [])
    } catch (err) {
      console.error('Failed to load sync logs')
    } finally {
      setLoadingSync(false)
    }
  }

  // ─────────────────────────────────────
  // INVENTORY SUBMISSION
  // ─────────────────────────────────────

  const handleInvSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!invForm.forest_name || !invForm.fug_name || !invForm.dfo_office || !invForm.area_hectares) {
      toast.error('Please fill in all required fields.')
      return
    }

    try {
      setLoadingInv(true)
      const speciesList = invForm.major_species.split(',').map(s => s.trim()).filter(Boolean)
      await api.post('/gateway/inventory', {
        forest_name: invForm.forest_name,
        fug_name: invForm.fug_name,
        dfo_office: invForm.dfo_office,
        area_hectares: parseFloat(invForm.area_hectares),
        major_species: speciesList,
        tree_count: parseInt(invForm.tree_count || '0'),
        carbon_stock_tons: parseFloat(invForm.carbon_stock_tons || '0'),
        latitude: invForm.latitude ? parseFloat(invForm.latitude) : null,
        longitude: invForm.longitude ? parseFloat(invForm.longitude) : null
      })
      toast.success('Forest inventory digital record logged successfully.')
      setShowInvForm(false)
      setInvForm({
        forest_name: '',
        fug_name: '',
        dfo_office: '',
        area_hectares: '',
        major_species: '',
        tree_count: '',
        carbon_stock_tons: '',
        latitude: '',
        longitude: ''
      })
      fetchInventories()
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to submit inventory.')
    } finally {
      setLoadingInv(false)
    }
  }

  // ─────────────────────────────────────
  // PLAN FILE UPLOAD
  // ─────────────────────────────────────

  const handleFileUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0]
    if (!file) return

    const formData = new FormData()
    formData.append('file', file)

    try {
      setUploading(true)
      const res = await api.post('/files/upload', formData, {
        headers: {
          'Content-Type': 'multipart/form-data'
        }
      })
      setPlanForm(prev => ({ ...prev, plan_file_path: res.data.file_path }))
      toast.success('Document uploaded successfully.')
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'File upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const handlePlanSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!planForm.forest_name || !planForm.fug_name || !planForm.dfo_office || !planForm.plan_file_path) {
      toast.error('Please fill in all fields and upload a PDF copy.')
      return
    }

    try {
      setLoadingPlans(true)
      await api.post('/gateway/plans', {
        forest_name: planForm.forest_name,
        fug_name: planForm.fug_name,
        dfo_office: planForm.dfo_office,
        plan_file_path: planForm.plan_file_path,
        expiration_date: planForm.expiration_date || null
      })
      toast.success('Forest Operational Plan submitted successfully for review.')
      setShowPlanForm(false)
      setPlanForm({
        forest_name: '',
        fug_name: '',
        dfo_office: '',
        plan_file_path: '',
        expiration_date: ''
      })
      fetchPlans()
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to submit plan.')
    } finally {
      setLoadingPlans(false)
    }
  }

  // ─────────────────────────────────────
  // PLAN DECISION
  // ─────────────────────────────────────

  const handlePlanDecideSubmit = async () => {
    if (!decidePlanId || !decideStatus) return

    try {
      setLoadingPlans(true)
      await api.patch(`/gateway/plans/${decidePlanId}/decide`, {
        status: decideStatus,
        expiration_date: decideExpDate || null
      })
      toast.success(`Operational plan decision (${decideStatus}) submitted successfully.`)
      setDecidePlanId(null)
      setDecideStatus('')
      setDecideExpDate('')
      fetchPlans()
    } catch (err: any) {
      toast.error(err.response?.data?.detail || 'Failed to submit plan decision.')
    } finally {
      setLoadingPlans(false)
    }
  }

  // ─────────────────────────────────────
  // NFIS DATABASE SYNC
  // ─────────────────────────────────────

  const handleTriggerSync = async () => {
    try {
      setSyncing(true)
      await api.post('/gateway/sync')
      toast.success('Database synchronized with National Forest Information System (NFIS).')
      fetchSyncLogs()
    } catch (err: any) {
      toast.error('Sync execution failed.')
    } finally {
      setSyncing(false)
    }
  }

  // ─────────────────────────────────────
  // CHART CALCULATIONS
  // ─────────────────────────────────────

  const carbonChartData = inventories.slice(0, 5).map(i => ({
    name: i.forest_name,
    carbon: i.carbon_stock_tons,
    trees: i.tree_count
  }))

  const speciesPieData = useMemo(() => {
    const counts: Record<string, number> = {}
    inventories.forEach(i => {
      i.major_species.forEach(sp => {
        counts[sp] = (counts[sp] || 0) + 1
      })
    })
    return Object.entries(counts).map(([name, value]) => ({ name, value })).slice(0, 6)
  }, [inventories])

  const isOperator = user?.role === 'operator' || user?.role === 'superadmin'

  return (
    <ProtectedRoute>
      <main className="min-h-screen bg-[#f5f7fb] text-[#17376b] font-sans p-6 md:p-12 relative overflow-hidden">
        <Toaster position="top-right" />
        
        {/* Ambient Grid overlay */}
        <div className="absolute inset-0 bg-[linear-gradient(to_right,#dbe4f0_1px,transparent_1px),linear-gradient(to_bottom,#dbe4f0_1px,transparent_1px)] bg-[size:4rem_4rem] [mask-image:radial-gradient(ellipse_60%_50%_at_50%_0%,#000_70%,transparent_100%)] opacity-40 pointer-events-none" />
        
        {/* Header */}
        <header className="flex flex-col md:flex-row md:items-center justify-between gap-6 mb-12 relative z-10 border-b border-[#e2e8f2] pb-6">
          <div>
            <div className="flex items-center gap-2 text-[#10b981] text-sm font-semibold tracking-wider uppercase mb-1">
              <Layers size={16} />
              Forest Ecosystem digital gateway
            </div>
            <h1 className="text-4xl md:text-5xl font-bold tracking-tight text-[#10233f]">
              Ecosystem <span className="text-[#3b82f6]">Gateway</span>
            </h1>
          </div>

          {/* Navigation Tabs */}
          <div className="flex bg-[#eef2f7] border border-[#e2e8f2] rounded-xl p-1 relative z-10">
            <button
              onClick={() => setActiveTab('inventory')}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all ${activeTab === 'inventory' ? 'bg-[#10b981] text-white shadow-md' : 'text-[#64748b] hover:text-[#10233f]'}`}
            >
              <Trees size={14} /> Inventory
            </button>
            <button
              onClick={() => setActiveTab('plans')}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all ${activeTab === 'plans' ? 'bg-[#10b981] text-white shadow-md' : 'text-[#64748b] hover:text-[#10233f]'}`}
            >
              <FileText size={14} /> DFO Review
            </button>
            <button
              onClick={() => setActiveTab('sync')}
              className={`flex items-center gap-2 px-4 py-2.5 rounded-lg text-xs font-semibold tracking-wider uppercase transition-all ${activeTab === 'sync' ? 'bg-[#10b981] text-white shadow-md' : 'text-[#64748b] hover:text-[#10233f]'}`}
            >
              <Database size={14} /> NFIS Sync
            </button>
          </div>
        </header>

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* TAB 1: INVENTORY DIGITALIZATION */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        {activeTab === 'inventory' && (
          <div className="space-y-8 relative z-10">
            {/* Top widgets */}
            <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
              <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-lg">
                <h3 className="text-sm text-[#64748b] font-semibold mb-2">Total Logged Area</h3>
                <div className="text-3xl font-extrabold text-[#10233f]">
                  {inventories.reduce((acc, i) => acc + Number(i.area_hectares), 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}
                  <span className="text-sm font-semibold text-[#10b981] ml-1.5">Hectares</span>
                </div>
              </div>

              <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-lg">
                <h3 className="text-sm text-[#64748b] font-semibold mb-2">Estimated Carbon Stock</h3>
                <div className="text-3xl font-extrabold text-[#10233f]">
                  {inventories.reduce((acc, i) => acc + Number(i.carbon_stock_tons), 0).toLocaleString(undefined, { maximumFractionDigits: 2 })}
                  <span className="text-sm font-semibold text-blue-500 ml-1.5">Tons (C)</span>
                </div>
              </div>

              <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-lg flex items-center justify-between">
                <div>
                  <h3 className="text-sm text-[#64748b] font-semibold mb-1">Total Trees Counted</h3>
                  <div className="text-3xl font-extrabold text-[#10233f]">
                    {inventories.reduce((acc, i) => acc + i.tree_count, 0).toLocaleString()}
                  </div>
                </div>
                <button
                  onClick={() => setShowInvForm(!showInvForm)}
                  className="bg-[#10b981] hover:bg-[#0c9063] text-white p-3.5 rounded-xl shadow-lg transition-colors flex items-center gap-1.5 font-semibold text-xs uppercase"
                >
                  <Plus size={16} /> Log Record
                </button>
              </div>
            </div>

            {/* Inventory Entry Form */}
            {showInvForm && (
              <form onSubmit={handleInvSubmit} className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-xl max-w-3xl mx-auto space-y-6">
                <div className="flex justify-between items-center border-b border-[#e2e8f2] pb-3">
                  <h3 className="text-lg font-bold text-[#10233f] flex items-center gap-2">
                    <Plus className="text-[#10b981]" /> Log Digitized Inventory
                  </h3>
                  <button type="button" onClick={() => setShowInvForm(false)} className="text-[#64748b] hover:text-[#10233f]">
                    <X size={18} />
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Forest Name *</label>
                    <input
                      type="text"
                      required
                      value={invForm.forest_name}
                      onChange={e => setInvForm(prev => ({ ...prev, forest_name: e.target.value }))}
                      placeholder="e.g. Patle Community Forest"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">FUG Name *</label>
                    <input
                      type="text"
                      required
                      value={invForm.fug_name}
                      onChange={e => setInvForm(prev => ({ ...prev, fug_name: e.target.value }))}
                      placeholder="e.g. Patle Forest User Group"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Divisional Forest Office (DFO) *</label>
                    <input
                      type="text"
                      required
                      value={invForm.dfo_office}
                      onChange={e => setInvForm(prev => ({ ...prev, dfo_office: e.target.value }))}
                      placeholder="e.g. Sindhuli DFO"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Area (Hectares) *</label>
                    <input
                      type="number"
                      step="0.01"
                      required
                      value={invForm.area_hectares}
                      onChange={e => setInvForm(prev => ({ ...prev, area_hectares: e.target.value }))}
                      placeholder="0.00"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Tree Count</label>
                    <input
                      type="number"
                      value={invForm.tree_count}
                      onChange={e => setInvForm(prev => ({ ...prev, tree_count: e.target.value }))}
                      placeholder="0"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Carbon Stock (Tons)</label>
                    <input
                      type="number"
                      step="0.01"
                      value={invForm.carbon_stock_tons}
                      onChange={e => setInvForm(prev => ({ ...prev, carbon_stock_tons: e.target.value }))}
                      placeholder="0.00"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Latitude</label>
                    <input
                      type="number"
                      step="0.000001"
                      value={invForm.latitude}
                      onChange={e => setInvForm(prev => ({ ...prev, latitude: e.target.value }))}
                      placeholder="e.g. 27.234567"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Longitude</label>
                    <input
                      type="number"
                      step="0.000001"
                      value={invForm.longitude}
                      onChange={e => setInvForm(prev => ({ ...prev, longitude: e.target.value }))}
                      placeholder="e.g. 85.987654"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>
                </div>

                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1">Major Species (Comma separated)</label>
                  <input
                    type="text"
                    value={invForm.major_species}
                    onChange={e => setInvForm(prev => ({ ...prev, major_species: e.target.value }))}
                    placeholder="e.g. Shorea robusta, Pinus roxburghii, Acacia catechu"
                    className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                  />
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowInvForm(false)}
                    className="px-5 py-2.5 bg-gray-900 hover:bg-gray-800 text-[#45566f] font-semibold rounded-xl text-xs uppercase"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-5 py-2.5 bg-[#10b981] hover:bg-[#0c9063] text-white font-bold rounded-xl text-xs uppercase"
                  >
                    Save Record
                  </button>
                </div>
              </form>
            )}

            {/* Charts & Graphs Grid */}
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-8">
              {/* Carbon stock comparison */}
              <div className="lg:col-span-8 bg-white border border-[#e2e8f2] rounded-2xl p-6">
                <h3 className="text-base font-semibold text-[#10233f] mb-4">Carbon Stock & Trees by Forest</h3>
                {carbonChartData.length === 0 ? (
                  <div className="h-64 flex items-center justify-center text-[#8494ac] text-xs">No data to display. Log records first.</div>
                ) : (
                  <div className="h-72 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={carbonChartData}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#0e2417" />
                        <XAxis dataKey="name" stroke="#64748b" tick={{ fontSize: 11 }} />
                        <YAxis yAxisId="left" stroke="#3b82f6" orientation="left" />
                        <YAxis yAxisId="right" stroke="#10b981" orientation="right" />
                        <Tooltip contentStyle={{ backgroundColor: '#07100b', borderColor: '#0f281b', color: '#fff' }} />
                        <Bar yAxisId="left" dataKey="carbon" name="Carbon Stocks (Tons)" fill="#3b82f6" radius={[4, 4, 0, 0]} />
                        <Bar yAxisId="right" dataKey="trees" name="Tree Count" fill="#10b981" radius={[4, 4, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </div>

              {/* Major species pie chart */}
              <div className="lg:col-span-4 bg-white border border-[#e2e8f2] rounded-2xl p-6">
                <h3 className="text-base font-semibold text-[#10233f] mb-4">Major Species Distribution</h3>
                {speciesPieData.length === 0 ? (
                  <div className="h-64 flex items-center justify-center text-[#8494ac] text-xs">No data to display.</div>
                ) : (
                  <div className="h-72 w-full flex flex-col justify-center items-center">
                    <ResponsiveContainer width="100%" height={200}>
                      <PieChart>
                        <Pie
                          data={speciesPieData}
                          cx="50%"
                          cy="50%"
                          innerRadius={60}
                          outerRadius={80}
                          paddingAngle={5}
                          dataKey="value"
                        >
                          {speciesPieData.map((entry: any, index: number) => (
                            <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                          ))}
                        </Pie>
                        <Tooltip contentStyle={{ backgroundColor: '#07100b', borderColor: '#0f281b', color: '#fff' }} />
                      </PieChart>
                    </ResponsiveContainer>
                    <div className="grid grid-cols-2 gap-2 w-full px-2 mt-4 text-[10px]">
                      {speciesPieData.map((entry: { name: string; value: number }, idx: number) => (
                        <div key={entry.name} className="flex items-center gap-1.5 text-[#45566f]">
                          <span className="w-2.5 h-2.5 rounded-full inline-block" style={{ backgroundColor: COLORS[idx % COLORS.length] }} />
                          <span className="truncate">{entry.name} ({entry.value})</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>

            {/* Inventory table */}
            <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 overflow-hidden">
              <h3 className="text-base font-semibold text-[#10233f] mb-4">Inventory Records</h3>
              {loadingInv ? (
                <div className="h-32 flex justify-center items-center">
                  <div className="animate-spin rounded-full h-6 w-6 border-t border-[#10b981]" />
                </div>
              ) : inventories.length === 0 ? (
                <div className="text-center p-8 text-[#8494ac] text-xs">No inventory records found. Log community forest data above.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-[#e2e8f2] text-[#64748b] font-bold uppercase tracking-widest bg-[#f8fafc]">
                        <th className="p-4">Forest / FUG</th>
                        <th className="p-4">DFO Office</th>
                        <th className="p-4">Area</th>
                        <th className="p-4">Carbon Stock</th>
                        <th className="p-4">Tree Count</th>
                        <th className="p-4">Coordinates</th>
                        <th className="p-4">Species</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#0e2417]">
                      {inventories.map(item => (
                        <tr key={item.id} className="hover:bg-white transition-colors">
                          <td className="p-4 font-semibold text-[#10233f]">
                            <div>{item.forest_name}</div>
                            <div className="text-[10px] text-[#64748b] font-normal">{item.fug_name}</div>
                          </td>
                          <td className="p-4 text-[#45566f]">{item.dfo_office}</td>
                          <td className="p-4 text-[#45566f] font-mono">{item.area_hectares} ha</td>
                          <td className="p-4 text-blue-700 font-mono font-bold">{item.carbon_stock_tons} Tons</td>
                          <td className="p-4 text-[#10b981] font-mono font-bold">{item.tree_count.toLocaleString()}</td>
                          <td className="p-4 text-[#64748b] font-mono">
                            {item.latitude && item.longitude ? (
                              <span className="flex items-center gap-0.5">
                                <MapPin size={12} className="text-emerald-600" />
                                {item.latitude.toFixed(4)}, {item.longitude.toFixed(4)}
                              </span>
                            ) : 'N/A'}
                          </td>
                          <td className="p-4">
                            <div className="flex flex-wrap gap-1 max-w-xs">
                              {item.major_species.map(sp => (
                                <span key={sp} className="bg-white text-[#4ade80] text-[9px] px-1.5 py-0.5 rounded border border-[#e2e8f2]">
                                  {sp}
                                </span>
                              ))}
                            </div>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* TAB 2: OPERATIONAL PLANS PIPELINE */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        {activeTab === 'plans' && (
          <div className="space-y-8 relative z-10">
            {/* Header section with Submit Button */}
            <div className="flex justify-between items-center border-b border-[#e2e8f2] pb-4">
              <h2 className="text-xl font-semibold text-[#10233f]">Operational Plans Review Pipeline</h2>
              <button
                onClick={() => setShowPlanForm(!showPlanForm)}
                className="bg-[#10b981] hover:bg-[#0c9063] text-white px-4 py-2.5 rounded-xl shadow-lg transition-colors flex items-center gap-1.5 font-bold text-xs uppercase"
              >
                <Plus size={16} /> Submit Plan
              </button>
            </div>

            {/* Plan Submission Form */}
            {showPlanForm && (
              <form onSubmit={handlePlanSubmit} className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-xl max-w-2xl mx-auto space-y-6">
                <div className="flex justify-between items-center border-b border-[#e2e8f2] pb-3">
                  <h3 className="text-lg font-bold text-[#10233f] flex items-center gap-2">
                    <FileText className="text-[#10b981]" /> Submit Forest Operational Plan
                  </h3>
                  <button type="button" onClick={() => setShowPlanForm(false)} className="text-[#64748b] hover:text-[#10233f]">
                    <X size={18} />
                  </button>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Forest Name *</label>
                    <input
                      type="text"
                      required
                      value={planForm.forest_name}
                      onChange={e => setPlanForm(prev => ({ ...prev, forest_name: e.target.value }))}
                      placeholder="e.g. Patle Community Forest"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">FUG Name *</label>
                    <input
                      type="text"
                      required
                      value={planForm.fug_name}
                      onChange={e => setPlanForm(prev => ({ ...prev, fug_name: e.target.value }))}
                      placeholder="e.g. Patle Forest User Group"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">DFO Office *</label>
                    <input
                      type="text"
                      required
                      value={planForm.dfo_office}
                      onChange={e => setPlanForm(prev => ({ ...prev, dfo_office: e.target.value }))}
                      placeholder="e.g. Sindhuli DFO Office"
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>

                  <div>
                    <label className="block text-xs font-semibold text-[#64748b] mb-1">Expiration Date (Optional)</label>
                    <input
                      type="date"
                      value={planForm.expiration_date}
                      onChange={e => setPlanForm(prev => ({ ...prev, expiration_date: e.target.value }))}
                      className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:border-[#10b981]"
                    />
                  </div>
                </div>

                {/* Plan File PDF upload */}
                <div>
                  <label className="block text-xs font-semibold text-[#64748b] mb-1.5">Upload Plan Document (PDF) *</label>
                  <div className="border border-dashed border-[#e2e8f2] hover:border-[#10b981] bg-[#f8fafc] rounded-xl p-6 text-center cursor-pointer transition-colors relative">
                    <input
                      type="file"
                      accept=".pdf"
                      onChange={handleFileUpload}
                      className="absolute inset-0 w-full h-full opacity-0 cursor-pointer"
                      disabled={uploading}
                    />
                    <div className="flex flex-col items-center justify-center">
                      <UploadCloud size={32} className="text-[#8494ac] mb-2" />
                      {uploading ? (
                        <p className="text-xs text-[#45566f]">Uploading PDF document...</p>
                      ) : planForm.plan_file_path ? (
                        <p className="text-xs text-[#10b981] font-semibold">Document Attached: {planForm.plan_file_path.split('/').pop()}</p>
                      ) : (
                        <>
                          <p className="text-xs text-[#45566f]">Click to choose or drag & drop PDF plan document</p>
                          <p className="text-[10px] text-[#8494ac] mt-1">Maximum file size: 50MB</p>
                        </>
                      )}
                    </div>
                  </div>
                </div>

                <div className="flex justify-end gap-3 pt-2">
                  <button
                    type="button"
                    onClick={() => setShowPlanForm(false)}
                    className="px-5 py-2.5 bg-gray-900 hover:bg-gray-800 text-[#45566f] font-semibold rounded-xl text-xs uppercase"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    disabled={uploading || !planForm.plan_file_path}
                    className="px-5 py-2.5 bg-[#10b981] hover:bg-[#0c9063] disabled:bg-emerald-50/20 disabled:text-[#8494ac] disabled:cursor-not-allowed text-[#10233f] font-bold rounded-xl text-xs uppercase"
                  >
                    Submit Plan
                  </button>
                </div>
              </form>
            )}

            {/* Plans List Table */}
            <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6">
              {loadingPlans ? (
                <div className="h-32 flex justify-center items-center">
                  <div className="animate-spin rounded-full h-6 w-6 border-t border-[#10b981]" />
                </div>
              ) : plans.length === 0 ? (
                <div className="text-center p-8 text-[#8494ac] text-xs">No forest operational plans found. Submit plan above.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-[#e2e8f2] text-[#64748b] font-bold uppercase tracking-widest bg-[#f8fafc]">
                        <th className="p-4">Forest / FUG</th>
                        <th className="p-4">DFO Office</th>
                        <th className="p-4">Submitted At</th>
                        <th className="p-4">Expiry</th>
                        <th className="p-4">Document</th>
                        <th className="p-4">Status</th>
                        {isOperator && <th className="p-4 text-center">Actions</th>}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#0e2417]">
                      {plans.map(item => (
                        <tr key={item.id} className="hover:bg-white transition-colors">
                          <td className="p-4 font-semibold text-[#10233f]">
                            <div>{item.forest_name}</div>
                            <div className="text-[10px] text-[#64748b] font-normal">{item.fug_name}</div>
                          </td>
                          <td className="p-4 text-[#45566f]">{item.dfo_office}</td>
                          <td className="p-4 text-[#64748b] font-mono">
                            {new Date(item.submitted_at).toLocaleDateString()}
                          </td>
                          <td className="p-4 text-[#64748b] font-mono">
                            {item.expiration_date ? new Date(item.expiration_date).toLocaleDateString() : 'N/A'}
                          </td>
                          <td className="p-4">
                            <a
                              href={`${API_URL}${item.plan_file_path}`}
                              target="_blank"
                              rel="noreferrer"
                              className="text-blue-700 hover:text-blue-700 font-semibold underline flex items-center gap-1"
                            >
                              <FileText size={13} /> View PDF
                            </a>
                          </td>
                          <td className="p-4">
                            <span className={`px-2 py-0.5 rounded-full text-[10px] font-bold uppercase ${
                              item.status === 'approved' ? 'bg-emerald-50 text-[#10b981] border border-[#10b981]/30' :
                              item.status === 'revision_requested' ? 'bg-amber-50/20 text-amber-500 border border-amber-500/20' :
                              'bg-blue-50/20 text-blue-700 border border-blue-400/20'
                            }`}>
                              {item.status.replace('_', ' ')}
                            </span>
                          </td>
                          {isOperator && (
                            <td className="p-4">
                              {item.status === 'submitted' ? (
                                <div className="flex items-center justify-center gap-2">
                                  <button
                                    onClick={() => {
                                      setDecidePlanId(item.id)
                                      setDecideStatus('approved')
                                    }}
                                    className="bg-emerald-600 hover:bg-emerald-500 text-white p-1.5 rounded-lg transition-colors"
                                    title="Approve Plan"
                                  >
                                    <Check size={14} />
                                  </button>
                                  <button
                                    onClick={() => {
                                      setDecidePlanId(item.id)
                                      setDecideStatus('revision_requested')
                                    }}
                                    className="bg-amber-600 hover:bg-amber-500 text-white p-1.5 rounded-lg transition-colors"
                                    title="Request Revision"
                                  >
                                    <X size={14} />
                                  </button>
                                </div>
                              ) : (
                                <div className="text-[#8494ac] text-center text-[10px] font-medium">Decided</div>
                              )}
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {/* Decision Submission Dialog */}
            {decidePlanId && (
              <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4 animate-in fade-in duration-200">
                <div className="bg-white border border-[#e2e8f2] rounded-2xl max-w-md w-full p-6 shadow-2xl">
                  <h3 className="text-lg font-bold text-[#10233f] mb-4 flex items-center gap-2">
                    <Activity className="text-emerald-500" /> Plan Decision Form
                  </h3>

                  <div className="space-y-4">
                    <div>
                      <label className="block text-xs font-semibold text-[#64748b] mb-1">Decision Status</label>
                      <div className="text-sm font-semibold capitalize text-[#10b981] bg-[#f8fafc] p-3 rounded-lg border border-[#e2e8f2]">
                        {decideStatus.replace('_', ' ')}
                      </div>
                    </div>

                    {decideStatus === 'approved' && (
                      <div>
                        <label className="block text-xs font-semibold text-[#64748b] mb-1">Plan Expiration Date (Required)</label>
                        <input
                          type="date"
                          value={decideExpDate}
                          onChange={e => setDecideExpDate(e.target.value)}
                          className="w-full bg-[#f8fafc] border border-[#e2e8f2] rounded-lg px-4 py-2 text-sm focus:outline-none focus:border-[#10b981]"
                        />
                      </div>
                    )}

                    <div className="flex gap-3 pt-2">
                      <button
                        onClick={() => {
                          setDecidePlanId(null)
                          setDecideStatus('')
                          setDecideExpDate('')
                        }}
                        className="flex-1 py-2 bg-gray-900 hover:bg-gray-800 text-[#45566f] font-semibold rounded-xl text-xs uppercase"
                      >
                        Cancel
                      </button>
                      <button
                        onClick={handlePlanDecideSubmit}
                        disabled={decideStatus === 'approved' && !decideExpDate}
                        className="flex-1 py-2 bg-[#10b981] hover:bg-[#0c9063] disabled:bg-emerald-50/20 disabled:text-[#8494ac] disabled:cursor-not-allowed text-[#10233f] font-bold rounded-xl text-xs uppercase"
                      >
                        Confirm
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}

        {/* ─────────────────────────────────────────────────────────────────── */}
        {/* TAB 3: NFIS & FAO DIGITAL SYNC HUB */}
        {/* ─────────────────────────────────────────────────────────────────── */}
        {activeTab === 'sync' && (
          <div className="space-y-8 relative z-10">
            {/* Sync control block */}
            <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6 shadow-lg flex flex-col md:flex-row items-center justify-between gap-6">
              <div className="flex items-start gap-4">
                <div className="bg-[#10b981]/10 p-3.5 rounded-2xl text-[#10b981]">
                  <Database size={32} />
                </div>
                <div>
                  <h2 className="text-xl font-bold text-[#10233f] mb-1">National Forest Information System (NFIS)</h2>
                  <p className="text-xs text-[#64748b] max-w-lg leading-relaxed">
                    Synchronize digitized forest inventory coordinates, species details, tree counts, and approved operational plans with the federal ministry and FAO KMS system databases.
                  </p>
                </div>
              </div>

              {isOperator ? (
                <button
                  onClick={handleTriggerSync}
                  disabled={syncing}
                  className="bg-[#10b981] hover:bg-[#0c9063] disabled:bg-[#122a1e] disabled:text-[#8494ac] disabled:cursor-not-allowed text-[#10233f] px-5 py-3.5 rounded-xl shadow-lg transition-colors font-bold text-xs uppercase tracking-wider flex items-center gap-2"
                >
                  <Activity size={16} className={syncing ? 'animate-spin' : ''} />
                  {syncing ? 'Syncing Databases...' : 'Trigger Sync'}
                </button>
              ) : (
                <div className="bg-amber-50/20 border border-amber-500/20 px-4 py-3 rounded-xl text-xs text-amber-500 font-semibold">
                  Operator access required to trigger manual syncs.
                </div>
              )}
            </div>

            {/* Sync History Logs */}
            <div className="bg-white border border-[#e2e8f2] rounded-2xl p-6">
              <h3 className="text-base font-semibold text-[#10233f] mb-4">Sync History Logs</h3>
              {loadingSync ? (
                <div className="h-32 flex justify-center items-center">
                  <div className="animate-spin rounded-full h-6 w-6 border-t border-[#10b981]" />
                </div>
              ) : syncLogs.length === 0 ? (
                <div className="text-center p-8 text-[#8494ac] text-xs">No database sync runs recorded. Trigger manual sync above.</div>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs border-collapse">
                    <thead>
                      <tr className="border-b border-[#e2e8f2] text-[#64748b] font-bold uppercase tracking-widest bg-[#f8fafc]">
                        <th className="p-4">Sync Timestamp</th>
                        <th className="p-4">Sync Type</th>
                        <th className="p-4">Records Transferred</th>
                        <th className="p-4">Status</th>
                        <th className="p-4">Error details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#0e2417]">
                      {syncLogs.map(log => (
                        <tr key={log.id} className="hover:bg-white transition-colors">
                          <td className="p-4 text-[#10233f] font-mono">{new Date(log.synced_at).toLocaleString()}</td>
                          <td className="p-4 text-[#45566f] capitalize font-medium">{log.sync_type.replace('_', ' ')}</td>
                          <td className="p-4 text-[#10b981] font-mono font-bold">{log.records_synced} items</td>
                          <td className="p-4">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-bold uppercase ${
                              log.status === 'success' ? 'bg-emerald-50 text-[#10b981] border border-[#10b981]/20' : 'bg-red-50/20 text-red-500 border border-red-500/20'
                            }`}>
                              {log.status}
                            </span>
                          </td>
                          <td className="p-4 text-[#64748b]">{log.error_message || 'None'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        )}
      </main>
    </ProtectedRoute>
  )
}
