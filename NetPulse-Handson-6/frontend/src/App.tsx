import { useEffect, useState } from 'react'
import {
  Activity,
  AlertCircle,
  Network,
  Plus,
  RefreshCw,
  Router,
  Search,
  Server,
  X,
} from 'lucide-react'
import '@fontsource/manrope/400.css'
import '@fontsource/manrope/500.css'
import '@fontsource/manrope/600.css'
import '@fontsource/manrope/700.css'
import '@fontsource/ibm-plex-mono/400.css'
import '@fontsource/ibm-plex-mono/500.css'
import './dashboard.css'

type DeviceType = 'router' | 'switch' | 'server'
type DeviceStatus = 'online' | 'offline'
type StatusFilter = 'all' | DeviceStatus
type DeviceTypeFilter = 'all' | DeviceType

interface Device {
  device_id: string
  name: string
  device_type: DeviceType
  ip_address: string
  status: DeviceStatus
}

type LoadState = 'loading' | 'ready' | 'error'
type DeviceDraft = Pick<Device, 'device_id' | 'name' | 'device_type' | 'ip_address'>

const EMPTY_DRAFT: DeviceDraft = {
  device_id: '',
  name: '',
  device_type: 'router',
  ip_address: '',
}

const IPV4_PATTERN = /^(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)$/

function isDevice(value: unknown): value is Device {
  if (typeof value !== 'object' || value === null) return false
  const record = value as Record<string, unknown>
  return (
    typeof record.device_id === 'string' &&
    typeof record.name === 'string' &&
    (record.device_type === 'router' ||
      record.device_type === 'switch' ||
      record.device_type === 'server') &&
    typeof record.ip_address === 'string' &&
    (record.status === 'online' || record.status === 'offline')
  )
}

async function requestDeviceList(path: string, signal: AbortSignal): Promise<Device[]> {
  const response = await fetch(path, {
    headers: { Accept: 'application/json' },
    signal,
  })
  if (!response.ok) {
    throw new Error(`Device request failed (${response.status})`)
  }

  const payload: unknown = await response.json()
  if (!Array.isArray(payload) || !payload.every(isDevice)) {
    throw new Error('The API returned an unexpected device list.')
  }
  return payload
}

function apiErrorMessage(payload: unknown, fallback: string): string {
  if (typeof payload !== 'object' || payload === null || !('detail' in payload)) {
    return fallback
  }
  const detail = (payload as { detail: unknown }).detail
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const messages = detail.flatMap((entry) => {
      if (typeof entry !== 'object' || entry === null || !('msg' in entry)) return []
      const message = (entry as { msg: unknown }).msg
      return typeof message === 'string' ? [message] : []
    })
    if (messages.length > 0) return messages.join('. ')
  }
  return fallback
}

function App() {
  const [inventory, setInventory] = useState<Device[]>([])
  const [visibleDevices, setVisibleDevices] = useState<Device[]>([])
  const [loadState, setLoadState] = useState<LoadState>('loading')
  const [errorMessage, setErrorMessage] = useState('')
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null)
  const [refreshKey, setRefreshKey] = useState(0)
  const [searchTerm, setSearchTerm] = useState('')
  const [statusFilter, setStatusFilter] = useState<StatusFilter>('all')
  const [deviceTypeFilter, setDeviceTypeFilter] = useState<DeviceTypeFilter>('all')
  const [isFormOpen, setIsFormOpen] = useState(false)
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [submissionError, setSubmissionError] = useState('')
  const [notice, setNotice] = useState('')
  const [draft, setDraft] = useState<DeviceDraft>({ ...EMPTY_DRAFT })

  useEffect(() => {
    const controller = new AbortController()

    async function loadDevices() {
      setLoadState('loading')
      setErrorMessage('')

      try {
        const query = new URLSearchParams()
        if (searchTerm.trim()) query.set('search', searchTerm.trim())
        if (statusFilter !== 'all') query.set('status', statusFilter)
        if (deviceTypeFilter !== 'all') query.set('device_type', deviceTypeFilter)

        const allDevices = await requestDeviceList('/api/devices', controller.signal)
        const queryString = query.toString()
        const filteredDevices = queryString
          ? await requestDeviceList(`/api/devices?${queryString}`, controller.signal)
          : allDevices

        setInventory(allDevices)
        setVisibleDevices(filteredDevices)
        setLastUpdated(new Date())
        setLoadState('ready')
      } catch (error) {
        if (controller.signal.aborted) return
        setErrorMessage(
          error instanceof Error ? error.message : 'Unable to load devices.',
        )
        setLoadState('error')
      }
    }

    void loadDevices()
    return () => controller.abort()
  }, [deviceTypeFilter, refreshKey, searchTerm, statusFilter])

  const onlineCount = inventory.filter((device) => device.status === 'online').length
  const offlineCount = inventory.filter((device) => device.status === 'offline').length
  const hasActiveFilters = Boolean(
    searchTerm.trim() || statusFilter !== 'all' || deviceTypeFilter !== 'all',
  )
  const connectionLabel =
    loadState === 'ready'
      ? 'API connected'
      : loadState === 'error'
        ? 'API unavailable'
        : 'Connecting'

  async function submitDevice(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setSubmissionError('')

    const device = {
      ...draft,
      device_id: draft.device_id.trim(),
      name: draft.name.trim(),
      ip_address: draft.ip_address.trim(),
      status: 'online',
    }
    if (!device.device_id || !device.name || !device.ip_address) {
      setSubmissionError('Complete all required fields.')
      return
    }
    if (!IPV4_PATTERN.test(device.ip_address)) {
      setSubmissionError('Enter a valid IPv4 address.')
      return
    }

    setIsSubmitting(true)
    try {
      const response = await fetch('/api/devices', {
        method: 'POST',
        headers: { Accept: 'application/json', 'Content-Type': 'application/json' },
        body: JSON.stringify(device),
      })
      const payload: unknown = await response.json().catch(() => null)
      if (!response.ok) {
        throw new Error(apiErrorMessage(payload, `Registration failed (${response.status}).`))
      }

      setNotice(`${device.name} added to inventory.`)
      setIsFormOpen(false)
      setDraft({ ...EMPTY_DRAFT })
      setSearchTerm('')
      setStatusFilter('all')
      setDeviceTypeFilter('all')
      setRefreshKey((key) => key + 1)
    } catch (error) {
      setSubmissionError(
        error instanceof Error ? error.message : 'Unable to register this device.',
      )
    } finally {
      setIsSubmitting(false)
    }
  }

  function clearFilters() {
    setSearchTerm('')
    setStatusFilter('all')
    setDeviceTypeFilter('all')
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-inner">
          <a className="brand" href="/" aria-label="NetPulse home">
            <span className="brand-mark" aria-hidden="true">
              <Activity size={19} strokeWidth={2.2} />
            </span>
            <span className="brand-name">NetPulse</span>
            <span className="brand-divider" aria-hidden="true" />
            <span className="brand-section">Operations</span>
          </a>
          <div className="topbar-status" aria-live="polite">
            <span className={`connection-dot ${loadState}`} aria-hidden="true" />
            <span>{connectionLabel}</span>
          </div>
        </div>
      </header>

      <main className="dashboard">
        <div className="page-heading">
          <div>
            <p className="eyebrow">
              <span className="eyebrow-line" aria-hidden="true" />
              Network / Inventory
            </p>
            <h1>Device inventory</h1>
          </div>
          <div className="page-actions">
            <span className="updated-at" aria-live="polite">
              {lastUpdated
                ? `Updated ${lastUpdated.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}`
                : 'Awaiting first sync'}
            </span>
            <button
              className="add-button"
              type="button"
              onClick={() => {
                setSubmissionError('')
                setIsFormOpen(true)
              }}
            >
              <Plus size={16} aria-hidden="true" />
              Add Device
            </button>
            <button
              className="refresh-button"
              type="button"
              onClick={() => setRefreshKey((key) => key + 1)}
              disabled={loadState === 'loading'}
              aria-label="Refresh device inventory"
            >
              <RefreshCw
                size={16}
                className={loadState === 'loading' ? 'refresh-icon spinning' : 'refresh-icon'}
                aria-hidden="true"
              />
              Refresh
            </button>
          </div>
        </div>

        {errorMessage && (
          <div className="error-banner" role="alert">
            <AlertCircle size={18} aria-hidden="true" />
            <span>{errorMessage}</span>
          </div>
        )}
        {notice && (
          <div className="success-banner" role="status">
            <span>{notice}</span>
            <button type="button" aria-label="Dismiss message" onClick={() => setNotice('')}>
              <X size={15} aria-hidden="true" />
            </button>
          </div>
        )}

        <section className="metrics" aria-label="Device totals">
          <article className="metric-card metric-total">
            <div className="metric-heading">
              <span className="metric-label">Total devices</span>
              <span className="metric-icon" aria-hidden="true">
                <Network size={18} />
              </span>
            </div>
            <div className="metric-value">
              {loadState === 'loading' && inventory.length === 0 ? '-' : inventory.length}
            </div>
            <div className="metric-foot">Registered in NetPulse</div>
          </article>
          <article className="metric-card metric-online">
            <div className="metric-heading">
              <span className="metric-label">Online devices</span>
              <span className="metric-icon" aria-hidden="true">
                <Activity size={18} />
              </span>
            </div>
            <div className="metric-value">
              {loadState === 'loading' && inventory.length === 0 ? '-' : onlineCount}
            </div>
            <div className="metric-foot">Reporting online</div>
          </article>
          <article className="metric-card metric-offline">
            <div className="metric-heading">
              <span className="metric-label">Offline devices</span>
              <span className="metric-icon" aria-hidden="true">
                <AlertCircle size={18} />
              </span>
            </div>
            <div className="metric-value">
              {loadState === 'loading' && inventory.length === 0 ? '-' : offlineCount}
            </div>
            <div className="metric-foot">Require attention</div>
          </article>
        </section>

        <section className="inventory-panel" aria-labelledby="inventory-title">
          <div className="panel-heading">
            <div>
              <h2 id="inventory-title">Registered devices</h2>
              <p>Device records from the persistent NetPulse registry</p>
            </div>
            <span className="record-count">
              {loadState === 'ready' ? `${visibleDevices.length} shown` : 'Live list'}
            </span>
          </div>
          <div className="filter-toolbar" aria-label="Device search and filters">
            <label className="search-control">
              <Search size={16} aria-hidden="true" />
              <span className="visually-hidden">Search devices</span>
              <input
                type="search"
                value={searchTerm}
                onChange={(event) => setSearchTerm(event.target.value)}
                placeholder="Search name, ID, or IP"
                aria-label="Search devices by name, ID, or IP address"
              />
            </label>
            <label className="select-control">
              <span>Status</span>
              <select
                value={statusFilter}
                onChange={(event) => setStatusFilter(event.target.value as StatusFilter)}
                aria-label="Filter by status"
              >
                <option value="all">All statuses</option>
                <option value="online">Online</option>
                <option value="offline">Offline</option>
              </select>
            </label>
            <label className="select-control">
              <span>Type</span>
              <select
                value={deviceTypeFilter}
                onChange={(event) =>
                  setDeviceTypeFilter(event.target.value as DeviceTypeFilter)
                }
                aria-label="Filter by device type"
              >
                <option value="all">All types</option>
                <option value="router">Router</option>
                <option value="switch">Switch</option>
                <option value="server">Server</option>
              </select>
            </label>
            {hasActiveFilters && (
              <button className="clear-filters" type="button" onClick={clearFilters}>
                <X size={14} aria-hidden="true" />
                Clear filters
              </button>
            )}
          </div>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th scope="col">Device ID</th>
                  <th scope="col">Name</th>
                  <th scope="col">Type</th>
                  <th scope="col">IP address</th>
                  <th scope="col">Status</th>
                </tr>
              </thead>
              <tbody>
                {loadState === 'loading' && visibleDevices.length === 0 ? (
                  Array.from({ length: 5 }, (_, index) => (
                    <tr className="loading-row" key={`loading-${index}`}>
                      <td colSpan={5}>
                        <span className="skeleton-line" />
                      </td>
                    </tr>
                  ))
                ) : loadState === 'error' && visibleDevices.length === 0 ? (
                  <tr>
                    <td colSpan={5}>
                      <div className="empty-state">
                        <AlertCircle size={22} aria-hidden="true" />
                        <strong>Inventory unavailable</strong>
                        <span>Check the API connection and try again.</span>
                      </div>
                    </td>
                  </tr>
                ) : visibleDevices.length === 0 ? (
                  <tr>
                    <td colSpan={5}>
                      <div className="empty-state">
                        {hasActiveFilters ? (
                          <Search size={22} aria-hidden="true" />
                        ) : (
                          <Network size={22} aria-hidden="true" />
                        )}
                        <strong>{hasActiveFilters ? 'No matching devices' : 'No devices registered'}</strong>
                        <span>{hasActiveFilters ? 'Try another search or filter.' : 'The inventory is empty.'}</span>
                        {hasActiveFilters && (
                          <button className="clear-filters" type="button" onClick={clearFilters}>
                            Clear filters
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ) : (
                  visibleDevices.map((device) => {
                    const TypeIcon =
                      device.device_type === 'router'
                        ? Router
                        : device.device_type === 'switch'
                          ? Network
                          : Server
                    return (
                      <tr key={device.device_id}>
                        <td className="device-id">{device.device_id}</td>
                        <td className="device-name">{device.name}</td>
                        <td>
                          <span className={`type-label type-${device.device_type}`}>
                            <TypeIcon size={15} aria-hidden="true" />
                            {device.device_type}
                          </span>
                        </td>
                        <td className="ip-address">{device.ip_address}</td>
                        <td>
                          <span className={`status-label status-${device.status}`}>
                            <span className="status-indicator" aria-hidden="true" />
                            {device.status}
                          </span>
                        </td>
                      </tr>
                    )
                  })
                )}
              </tbody>
            </table>
          </div>
          <div className="panel-footer">
            <span className="footer-mark" aria-hidden="true" />
            <span>Inventory synced from FastAPI</span>
            <span className="footer-spacer" />
            <span>SQLite persistence</span>
          </div>
        </section>
      </main>
      {isFormOpen && (
        <div
          className="modal-backdrop"
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !isSubmitting) {
              setIsFormOpen(false)
            }
          }}
        >
          <section className="add-dialog" role="dialog" aria-modal="true" aria-labelledby="add-device-title">
            <div className="dialog-heading">
              <div>
                <p className="eyebrow">Device management</p>
                <h2 id="add-device-title">Add device</h2>
              </div>
              <button
                className="dialog-close"
                type="button"
                aria-label="Close add device form"
                disabled={isSubmitting}
                onClick={() => setIsFormOpen(false)}
              >
                <X size={18} aria-hidden="true" />
              </button>
            </div>
            <form className="device-form" onSubmit={(event) => { void submitDevice(event) }}>
              <label className="form-field" htmlFor="device-id">
                <span>Device ID</span>
                <input
                  id="device-id"
                  name="device_id"
                  value={draft.device_id}
                  onChange={(event) => setDraft({ ...draft, device_id: event.target.value })}
                  placeholder="e.g. RTR-106"
                  autoComplete="off"
                  required
                  maxLength={64}
                />
              </label>
              <label className="form-field" htmlFor="device-name">
                <span>Device name</span>
                <input
                  id="device-name"
                  name="name"
                  value={draft.name}
                  onChange={(event) => setDraft({ ...draft, name: event.target.value })}
                  placeholder="e.g. Chennai-Edge-Router"
                  required
                  maxLength={120}
                />
              </label>
              <div className="form-grid">
                <label className="form-field" htmlFor="device-type">
                  <span>Device type</span>
                  <select
                    id="device-type"
                    name="device_type"
                    value={draft.device_type}
                    onChange={(event) =>
                      setDraft({ ...draft, device_type: event.target.value as DeviceType })
                    }
                    required
                  >
                    <option value="router">Router</option>
                    <option value="switch">Switch</option>
                    <option value="server">Server</option>
                  </select>
                </label>
                <label className="form-field" htmlFor="device-ip">
                  <span>IP address</span>
                  <input
                    id="device-ip"
                    name="ip_address"
                    value={draft.ip_address}
                    onChange={(event) => setDraft({ ...draft, ip_address: event.target.value })}
                    placeholder="192.168.80.10"
                    inputMode="decimal"
                    autoComplete="off"
                    required
                  />
                </label>
              </div>
              <p className="form-footnote">New devices are registered as online.</p>
              {submissionError && <p className="form-error" role="alert">{submissionError}</p>}
              <div className="dialog-actions">
                <button
                  className="cancel-button"
                  type="button"
                  disabled={isSubmitting}
                  onClick={() => setIsFormOpen(false)}
                >
                  Cancel
                </button>
                <button className="submit-button" type="submit" disabled={isSubmitting}>
                  {isSubmitting ? 'Adding...' : 'Register device'}
                </button>
              </div>
            </form>
          </section>
        </div>
      )}
    </div>
  )
}

export default App
