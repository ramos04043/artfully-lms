import { useState, useEffect } from 'react'
import { 
  Database, 
  Download, 
  Info, 
  AlertTriangle, 
  CheckCircle, 
  XCircle,
  RefreshCw,
  Clock,
  HardDrive,
  Shield,
  History,
  Calendar,
  TrendingUp,
  Users,
  DollarSign
} from 'lucide-react'

interface TableInfo {
  table: string
  record_count: number
  status: string
  error?: string
}

interface BackupInfo {
  tables: TableInfo[]
  total_tables: number
  total_records: number
  backup_tables: string[]
}

interface BackupHistoryItem {
  id: string
  backup_type: 'manual' | 'daily' | 'weekly' | 'monthly'
  format: string
  record_counts: Record<string, number>
  total_records: number
  created_by: string
  created_at: string
  notes?: string
}

interface BackupStats {
  total_backups: number
  last_backup: BackupHistoryItem | null
  backup_types: Record<string, number>
  recent_backups: BackupHistoryItem[]
}

export default function BackupPage() {
  const [loading, setLoading] = useState(false)
  const [backupInfo, setBackupInfo] = useState<BackupInfo | null>(null)
  const [backupHistory, setBackupHistory] = useState<BackupHistoryItem[]>([])
  const [backupStats, setBackupStats] = useState<BackupStats | null>(null)
  const [error, setError] = useState('')
  const [success, setSuccess] = useState('')
  const [exportFormat, setExportFormat] = useState<'json' | 'excel' | 'csv'>('excel')
  
  const API_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000'

  useEffect(() => {
    let isMounted = true
    
    const initializePage = async () => {
      setLoading(true)
      setError('')
      try {
        await Promise.all([
          loadBackupInfo(),
          loadBackupHistory(),
          loadBackupStats()
        ])
      } catch (err: any) {
        console.error('Error initializing page:', err)
        if (isMounted) {
          setError('Failed to load initial data')
        }
      } finally {
        if (isMounted) {
          setLoading(false)
        }
      }
    }
    
    initializePage()
    
    return () => {
      isMounted = false
    }
  }, [])

  const loadBackupInfo = async () => {
    try {
      const token = localStorage.getItem('zendbx_token')
      if (!token) {
        throw new Error('Please log in to access backup features')
      }

      const response = await fetch(`${API_URL}/api/backup/info`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (response.status === 401) {
        throw new Error('Session expired - please log in again')
      }

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Failed to load backup info' }))
        throw new Error(errorData.detail || `Server error: ${response.status}`)
      }

      const data = await response.json()
      setBackupInfo(data)

    } catch (err: any) {
      console.error('Error loading backup info:', err)
      setError(err.message || 'Failed to load backup info')
    }
  }

  const loadBackupHistory = async () => {
    try {
      const token = localStorage.getItem('zendbx_token')
      if (!token) return

      const response = await fetch(`${API_URL}/api/backup-history/list?limit=20`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (response.status === 401) {
        console.error('Unauthorized: Session expired')
        return
      }

      if (response.ok) {
        const data = await response.json()
        setBackupHistory(data.backups || [])
      }
    } catch (err: any) {
      console.error('Error loading backup history:', err)
    }
  }

  const loadBackupStats = async () => {
    try {
      const token = localStorage.getItem('zendbx_token')
      if (!token) return

      const response = await fetch(`${API_URL}/api/backup-history/stats`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (response.status === 401) {
        console.error('Unauthorized: Session expired')
        return
      }

      if (response.ok) {
        const data = await response.json()
        setBackupStats(data)
      }
    } catch (err: any) {
      console.error('Error loading backup stats:', err)
    }
  }

  const createBackup = async () => {
    try {
      setLoading(true)
      setError('')
      setSuccess('')

      const token = localStorage.getItem('zendbx_token')
      if (!token) {
        throw new Error('Authentication required')
      }

      const response = await fetch(`${API_URL}/api/backup/create?format=${exportFormat}`, {
        headers: {
          'Authorization': `Bearer ${token}`
        }
      })

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({ detail: 'Failed to create backup' }))
        throw new Error(errorData.detail || `Server error: ${response.status}`)
      }

      // Download the backup file
      const blob = await response.blob()
      const url = window.URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      
      // Extract filename from Content-Disposition header or use default
      const contentDisposition = response.headers.get('Content-Disposition')
      const filenameMatch = contentDisposition?.match(/filename="?(.+)"?/)
      const defaultExt = exportFormat === 'excel' ? 'xlsx' : exportFormat === 'csv' ? 'zip' : 'json'
      const filename = filenameMatch ? filenameMatch[1] : `artfully_export_${new Date().toISOString().split('T')[0]}.${defaultExt}`
      
      a.download = filename
      document.body.appendChild(a)
      a.click()
      window.URL.revokeObjectURL(url)
      document.body.removeChild(a)

      setSuccess('Backup created and downloaded successfully!')
      
      // Reload backup info and history
      await Promise.all([
        loadBackupInfo(),
        loadBackupHistory(),
        loadBackupStats()
      ])

    } catch (err: any) {
      console.error('Error creating backup:', err)
      setError(err.message || 'Failed to create backup')
    } finally {
      setLoading(false)
    }
  }

  const formatDate = (dateString: string) => {
    const date = new Date(dateString)
    return date.toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    })
  }

  const getBackupTypeColor = (type: string) => {
    switch (type) {
      case 'manual': return 'bg-blue-100 text-blue-800 border-blue-200'
      case 'daily': return 'bg-green-100 text-green-800 border-green-200'
      case 'weekly': return 'bg-purple-100 text-purple-800 border-purple-200'
      case 'monthly': return 'bg-amber-100 text-amber-800 border-amber-200'
      default: return 'bg-gray-100 text-gray-800 border-gray-200'
    }
  }

  const getFormatColor = (format: string) => {
    switch (format) {
      case 'excel': return 'bg-emerald-100 text-emerald-800'
      case 'csv': return 'bg-cyan-100 text-cyan-800'
      case 'json': return 'bg-indigo-100 text-indigo-800'
      default: return 'bg-gray-100 text-gray-800'
    }
  }

  return (
    <div className="p-4 md:p-8">
      {/* Header */}
      <div className="mb-6 md:mb-8">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h1 className="text-2xl md:text-3xl font-bold text-gray-900 mb-2 flex items-center gap-3">
              <Database className="w-8 h-8 text-blue-600" />
              Database Export
            </h1>
            <p className="text-sm md:text-base text-gray-600">
              Export your data in Excel, CSV, or JSON format
            </p>
          </div>
        </div>

        {/* Info Banner */}
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4 flex items-start gap-3">
          <Shield className="w-5 h-5 text-amber-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-sm text-amber-900 font-medium mb-1">Important Information</p>
            <p className="text-xs text-amber-800">
              Exported data contains sensitive information. Store files securely and only share with authorized personnel.
            </p>
          </div>
        </div>
      </div>

      {/* Error Alert */}
      {error && (
        <div className="mb-6 bg-red-50 border border-red-200 rounded-lg p-4 flex items-start gap-3">
          <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-red-800 text-sm">{error}</p>
          </div>
          <button onClick={() => setError('')} className="text-red-600 hover:text-red-800">
            <XCircle className="w-5 h-5" />
          </button>
        </div>
      )}

      {/* Success Alert */}
      {success && (
        <div className="mb-6 bg-green-50 border border-green-200 rounded-lg p-4 flex items-start gap-3">
          <CheckCircle className="w-5 h-5 text-green-600 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-green-800 text-sm font-medium">{success}</p>
          </div>
          <button onClick={() => setSuccess('')} className="text-green-600 hover:text-green-800">
            <XCircle className="w-5 h-5" />
          </button>
        </div>
      )}

      {/* Action Cards */}
      <div className="grid md:grid-cols-1 gap-6 mb-8">
        {/* Export Data Card */}
        <div className="bg-white rounded-lg border border-gray-200 p-6 shadow-sm">
          <div className="flex items-start gap-4 mb-4">
            <div className="p-3 bg-blue-100 rounded-lg">
              <Download className="w-6 h-6 text-blue-600" />
            </div>
            <div className="flex-1">
              <h2 className="text-xl font-semibold text-gray-900 mb-1">Export Data</h2>
              <p className="text-sm text-gray-600">
                Download your data in Excel, CSV, or JSON format
              </p>
            </div>
          </div>

          <div className="mb-4">
            <label className="block text-sm font-medium text-gray-700 mb-2">Export Format</label>
            <div className="flex gap-3">
              <button
                type="button"
                onClick={() => setExportFormat('excel')}
                className={`flex-1 px-4 py-2 rounded-lg border-2 transition-colors ${
                  exportFormat === 'excel'
                    ? 'border-blue-600 bg-blue-50 text-blue-700 font-medium'
                    : 'border-gray-300 text-gray-700 hover:border-blue-400'
                }`}
              >
                Excel (.xlsx)
              </button>
              <button
                type="button"
                onClick={() => setExportFormat('csv')}
                className={`flex-1 px-4 py-2 rounded-lg border-2 transition-colors ${
                  exportFormat === 'csv'
                    ? 'border-blue-600 bg-blue-50 text-blue-700 font-medium'
                    : 'border-gray-300 text-gray-700 hover:border-blue-400'
                }`}
              >
                CSV (.zip)
              </button>
              <button
                type="button"
                onClick={() => setExportFormat('json')}
                className={`flex-1 px-4 py-2 rounded-lg border-2 transition-colors ${
                  exportFormat === 'json'
                    ? 'border-blue-600 bg-blue-50 text-blue-700 font-medium'
                    : 'border-gray-300 text-gray-700 hover:border-blue-400'
                }`}
              >
                JSON (Backup)
              </button>
            </div>
            <p className="text-xs text-gray-600 mt-2">
              {exportFormat === 'excel' && 'Best for viewing and analysis in Excel/Sheets'}
              {exportFormat === 'csv' && 'Opens in any spreadsheet application'}
              {exportFormat === 'json' && 'For database restoration only'}
            </p>
          </div>

          <button
            onClick={createBackup}
            disabled={loading}
            className="w-full flex items-center justify-center gap-2 bg-blue-600 hover:bg-blue-700 text-white font-medium py-3 px-4 rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed shadow-sm hover:shadow-md"
          >
            {loading ? (
              <>
                <RefreshCw className="w-5 h-5 animate-spin" />
                Creating Export...
              </>
            ) : (
              <>
                <Download className="w-5 h-5" />
                Export & Download Data
              </>
            )}
          </button>

          <div className="mt-4 p-3 bg-blue-50 rounded-lg">
            <p className="text-xs text-blue-800">
              <strong>Tip:</strong> {
                exportFormat === 'excel' 
                  ? 'Excel format creates a workbook with separate sheets for each table - perfect for reports!'
                  : exportFormat === 'csv'
                  ? 'CSV format creates individual files for each table in a ZIP archive.'
                  : 'JSON format is for backup/restore operations. Use Excel or CSV for data viewing.'
              }
            </p>
          </div>
        </div>
      </div>

      {/* Backup History Stats - Only show if backups exist */}
      {backupStats && backupStats.total_backups > 0 && (
        <div className="mb-8">
          <h2 className="text-xl font-semibold text-gray-900 mb-4 flex items-center gap-2">
            <TrendingUp className="w-5 h-5 text-blue-600" />
            Backup Statistics
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <div className="bg-gradient-to-br from-blue-50 to-blue-100 rounded-lg p-4 border border-blue-200">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-blue-600 rounded-lg">
                  <History className="w-5 h-5 text-white" />
                </div>
                <div>
                  <p className="text-xs text-blue-700 mb-0.5">Total Exports</p>
                  <p className="text-2xl font-bold text-blue-900">{backupStats.total_backups}</p>
                </div>
              </div>
            </div>

            <div className="bg-gradient-to-br from-green-50 to-green-100 rounded-lg p-4 border border-green-200">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-green-600 rounded-lg">
                  <Calendar className="w-5 h-5 text-white" />
                </div>
                <div>
                  <p className="text-xs text-green-700 mb-0.5">Last Export</p>
                  <p className="text-sm font-bold text-green-900">
                    {backupStats.last_backup 
                      ? new Date(backupStats.last_backup.created_at).toLocaleDateString()
                      : 'Never'
                    }
                  </p>
                </div>
              </div>
            </div>

            <div className="bg-gradient-to-br from-purple-50 to-purple-100 rounded-lg p-4 border border-purple-200">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-purple-600 rounded-lg">
                  <Users className="w-5 h-5 text-white" />
                </div>
                <div>
                  <p className="text-xs text-purple-700 mb-0.5">Students Exported</p>
                  <p className="text-2xl font-bold text-purple-900">
                    {backupStats.last_backup?.record_counts?.enrollments || 
                     backupStats.last_backup?.record_counts?.students || 0}
                  </p>
                </div>
              </div>
            </div>

            <div className="bg-gradient-to-br from-amber-50 to-amber-100 rounded-lg p-4 border border-amber-200">
              <div className="flex items-center gap-3">
                <div className="p-2 bg-amber-600 rounded-lg">
                  <DollarSign className="w-5 h-5 text-white" />
                </div>
                <div>
                  <p className="text-xs text-amber-700 mb-0.5">Transactions Exported</p>
                  <p className="text-2xl font-bold text-amber-900">
                    {backupStats.last_backup?.record_counts?.financial_transactions || 0}
                  </p>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* Export History - Only show if exports exist */}
      {backupHistory.length > 0 && (
        <div className="bg-white rounded-lg border border-gray-200 shadow-sm mb-8">
          <div className="p-6 border-b border-gray-200">
            <div className="flex items-center justify-between">
              <div className="flex items-center gap-3">
                <History className="w-6 h-6 text-gray-600" />
                <h2 className="text-xl font-semibold text-gray-900">Export History</h2>
              </div>
              <button
                onClick={() => {
                  loadBackupHistory()
                  loadBackupStats()
                }}
                disabled={loading}
                className="flex items-center gap-2 px-4 py-2 text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg transition-colors disabled:opacity-50"
              >
                <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
                Refresh
              </button>
            </div>
          </div>

          <div className="p-6">
            <div className="space-y-3">
              {backupHistory.map((backup) => (
                <div
                  key={backup.id}
                  className="border border-gray-200 rounded-lg p-4 hover:bg-gray-50 transition-colors"
                >
                  <div className="flex items-start justify-between gap-4">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-2">
                        <span className={`px-2.5 py-1 rounded-full text-xs font-medium ${getFormatColor(backup.format)}`}>
                          {backup.format.toUpperCase()}
                        </span>
                        <span className="text-xs text-gray-500">
                          {backup.total_records.toLocaleString()} records
                        </span>
                      </div>
                      
                      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 mb-2">
                        <div>
                          <p className="text-xs text-gray-500">Students</p>
                          <p className="text-sm font-semibold text-gray-900">
                            {backup.record_counts?.enrollments || 
                             backup.record_counts?.students || 0}
                          </p>
                        </div>
                        <div>
                          <p className="text-xs text-gray-500">Batches</p>
                          <p className="text-sm font-semibold text-gray-900">
                            {backup.record_counts?.batches || 0}
                          </p>
                        </div>
                        <div>
                          <p className="text-xs text-gray-500">Transactions</p>
                          <p className="text-sm font-semibold text-gray-900">
                            {backup.record_counts?.financial_transactions || 0}
                          </p>
                        </div>
                        <div>
                          <p className="text-xs text-gray-500">Payments</p>
                          <p className="text-sm font-semibold text-gray-900">
                            {backup.record_counts?.payments || 0}
                          </p>
                        </div>
                      </div>

                      <div className="flex items-center gap-4 text-xs text-gray-600">
                        <span className="flex items-center gap-1">
                          <Clock className="w-3 h-3" />
                          {formatDate(backup.created_at)}
                        </span>
                        <span>by {backup.created_by}</span>
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {/* Backup Info Card */}
      <div className="bg-white rounded-lg border border-gray-200 shadow-sm mb-8">
        <div className="p-6 border-b border-gray-200">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <Info className="w-6 h-6 text-gray-600" />
              <h2 className="text-xl font-semibold text-gray-900">Database Information</h2>
            </div>
            <button
              onClick={async () => {
                setLoading(true)
                setError('')
                await loadBackupInfo()
                setLoading(false)
              }}
              disabled={loading}
              className="flex items-center gap-2 px-4 py-2 text-sm bg-gray-100 hover:bg-gray-200 text-gray-700 rounded-lg transition-colors disabled:opacity-50"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              Refresh
            </button>
          </div>
        </div>

        {loading && !backupInfo ? (
          <div className="p-12 text-center">
            <RefreshCw className="w-16 h-16 mx-auto mb-4 text-blue-500 animate-spin" />
            <p className="text-gray-600">Loading database information...</p>
          </div>
        ) : backupInfo ? (
          <div className="p-6">
            {/* Summary Stats */}
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-6">
              <div className="bg-blue-50 rounded-lg p-4 border border-blue-200">
                <div className="flex items-center gap-3">
                  <HardDrive className="w-8 h-8 text-blue-600" />
                  <div>
                    <p className="text-sm text-blue-700 mb-1">Total Tables</p>
                    <p className="text-2xl font-bold text-blue-900">{backupInfo.total_tables}</p>
                  </div>
                </div>
              </div>

              <div className="bg-green-50 rounded-lg p-4 border border-green-200">
                <div className="flex items-center gap-3">
                  <Database className="w-8 h-8 text-green-600" />
                  <div>
                    <p className="text-sm text-green-700 mb-1">Total Records</p>
                    <p className="text-2xl font-bold text-green-900">{backupInfo.total_records.toLocaleString()}</p>
                  </div>
                </div>
              </div>

              <div className="bg-purple-50 rounded-lg p-4 border border-purple-200">
                <div className="flex items-center gap-3">
                  <Clock className="w-8 h-8 text-purple-600" />
                  <div>
                    <p className="text-sm text-purple-700 mb-1">Last Checked</p>
                    <p className="text-sm font-medium text-purple-900">{new Date().toLocaleTimeString()}</p>
                  </div>
                </div>
              </div>
            </div>

            {/* Table Details */}
            <div>
              <h3 className="font-semibold text-gray-900 mb-3">Tables to Backup</h3>
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead className="bg-gray-50 border-b border-gray-200">
                    <tr>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">
                        Table Name
                      </th>
                      <th className="px-4 py-3 text-right text-xs font-semibold text-gray-700 uppercase">
                        Records
                      </th>
                      <th className="px-4 py-3 text-left text-xs font-semibold text-gray-700 uppercase">
                        Status
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-200">
                    {backupInfo.tables.map((table) => (
                      <tr key={table.table} className="hover:bg-gray-50">
                        <td className="px-4 py-3">
                          <span className="text-sm font-medium text-gray-900">{table.table}</span>
                        </td>
                        <td className="px-4 py-3 text-right">
                          <span className="text-sm text-gray-600">{table.record_count.toLocaleString()}</span>
                        </td>
                        <td className="px-4 py-3">
                          {table.status === 'available' ? (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-green-100 text-green-800">
                              <CheckCircle className="w-3 h-3" />
                              Available
                            </span>
                          ) : (
                            <span className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium bg-red-100 text-red-800" title={table.error}>
                              <XCircle className="w-3 h-3" />
                              Error
                            </span>
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          </div>
        ) : (
          <div className="p-12 text-center">
            <Database className="w-16 h-16 mx-auto mb-4 text-gray-400" />
            <p className="text-gray-600 mb-4">Click "Refresh" to load database information</p>
            <button
              onClick={async () => {
                setLoading(true)
                await loadBackupInfo()
                setLoading(false)
              }}
              className="px-6 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors"
            >
              Load Information
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
