import { useEffect, useState } from 'react'
import './App.css'
import Ask from './Ask.jsx'
import ReviewModal from './ReviewModal.jsx'

// Calls GET /logs on FastAPI (through the Vite proxy) and returns { total, logs }.
async function fetchLogs({ start, end, level, limit }) {
  const params = new URLSearchParams({ start, end, limit })
  if (level) params.set('level', level)

  const response = await fetch(`/api/logs?${params}`)
  if (!response.ok) {
    const body = await response.json().catch(() => ({}))
    // FastAPI validation errors (422) come as { detail: [{ msg: ... }] }
    const message = body.detail?.[0]?.msg ?? `HTTP ${response.status}`
    throw new Error(message)
  }
  return response.json()
}

const INITIAL_FILTERS = { start: '09:00:00', end: '11:00:00', level: 'ERROR', limit: 100 }

export default function App() {
  const [filters, setFilters] = useState(INITIAL_FILTERS)
  const [data, setData] = useState({ total: 0, logs: [] })
  const [loading, setLoading] = useState(true) // true: the first load starts right away
  const [error, setError] = useState('')
  const [reviewing, setReviewing] = useState(null) // the log shown in the popup, or null

  async function load() {
    setLoading(true)
    setError('')
    try {
      setData(await fetchLogs(filters))
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  // Load once when the page opens. State is set only when the request finishes.
  useEffect(() => {
    fetchLogs(INITIAL_FILTERS)
      .then(setData)
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false))
  }, [])

  function update(field) {
    return (event) => setFilters({ ...filters, [field]: event.target.value })
  }

  function onSubmit(event) {
    event.preventDefault() // stop the browser from reloading the page
    load()
  }

  return (
    <main>
      <h1>LogSense AI</h1>
      <p className="subtitle">payment-service logs, 2026-11-03 (UTC)</p>

      <Ask />

      <form onSubmit={onSubmit} className="filters">
        <label>
          From
          <input value={filters.start} onChange={update('start')} placeholder="HH:MM:SS" />
        </label>
        <label>
          To
          <input value={filters.end} onChange={update('end')} placeholder="HH:MM:SS" />
        </label>
        <label>
          Level
          <select value={filters.level} onChange={update('level')}>
            <option value="">All</option>
            <option value="ERROR">ERROR</option>
            <option value="WARN">WARN</option>
            <option value="INFO">INFO</option>
          </select>
        </label>
        <label>
          Limit
          <input type="number" min="1" max="1000" value={filters.limit} onChange={update('limit')} />
        </label>
        <button type="submit" disabled={loading}>
          {loading ? 'Loading…' : 'Search'}
        </button>
      </form>

      {error && <p className="error">Could not load logs: {error}</p>}

      <p className="count">
        Showing {data.logs.length} of {data.total} records
      </p>

      <table>
        <thead>
          <tr>
            <th>Time</th>
            <th>Level</th>
            <th>Component</th>
            <th>Message</th>
            <th></th>
          </tr>
        </thead>
        <tbody>
          {data.logs.map((log) => (
            <tr key={log.id}>
              <td className="mono">{log.timestamp.slice(11, 19)}</td>
              <td>
                <span className={`level level-${log.level}`}>{log.level}</span>
              </td>
              <td>{log.component}</td>
              <td className="mono">{log.message}</td>
              <td>
                <button className="review" onClick={() => setReviewing(log)}>
                  Review
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {reviewing && <ReviewModal log={reviewing} onClose={() => setReviewing(null)} />}
    </main>
  )
}
