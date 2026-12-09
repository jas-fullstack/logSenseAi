import { useEffect, useState } from 'react'

// Show "**bold**" parts of the LLM answer as bold text; everything else stays plain text.
function Formatted({ text }) {
  return text.split('\n').map((line, i) => (
    <p key={i}>
      {line.split(/\*\*(.+?)\*\*/).map((part, j) => (j % 2 === 1 ? <strong key={j}>{part}</strong> : part))}
    </p>
  ))
}

// Spinner with a seconds counter, so a long wait does not look like a frozen page.
function Loader() {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer) // stop counting when the loader disappears
  }, [])

  return (
    <div className="loader" role="status" aria-live="polite">
      <div className="spinner" />
      <div>
        <div>Analyzing the logs around this one…</div>
        <div className="loader-time">
          {seconds}s, usually 30–60 seconds
        </div>
      </div>
    </div>
  )
}

// Popup that asks the API to review one log and shows the suggested solution.
export default function ReviewModal({ log, onClose }) {
  const [review, setReview] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    // Cancel the request if the popup closes before the answer arrives.
    const controller = new AbortController()
    fetch(`/api/logs/${log.id}/review`, { signal: controller.signal })
      .then(async (response) => {
        if (!response.ok) {
          const body = await response.json().catch(() => ({}))
          throw new Error(body.detail ?? `HTTP ${response.status}`)
        }
        return response.json()
      })
      .then(setReview)
      .catch((err) => {
        if (err.name !== 'AbortError') setError(err.message)
      })
    return () => controller.abort()
  }, [log.id])

  // Close with the Escape key.
  useEffect(() => {
    const onKey = (event) => event.key === 'Escape' && onClose()
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [onClose])

  return (
    <div className="overlay" onClick={onClose}>
      {/* stopPropagation: a click inside the popup must not reach the overlay and close it */}
      <div className="modal" role="dialog" aria-modal="true" onClick={(event) => event.stopPropagation()}>
        <div className="modal-header">
          <h2>Log review</h2>
          <button className="close" onClick={onClose} aria-label="Close">
            ×
          </button>
        </div>

        <p className="mono selected-log">
          {log.timestamp.slice(11, 19)} {log.level} {log.component}: {log.message}
        </p>

        {!review && !error && <Loader />}

        {error && <p className="error">Review failed: {error}</p>}

        {review && (
          <>
            <h3>Suggested solution</h3>
            <div className="answer">
              <Formatted text={review.answer} />
            </div>

            <h3>Similar past incidents</h3>
            <ul className="similar">
              {review.similar.map((incident) => (
                <li key={incident.id}>
                  <strong>{incident.id}</strong> {incident.title}{' '}
                  <span className="similarity">similarity {incident.similarity}</span>
                  <div className="fix">Fix then: {incident.fix}</div>
                </li>
              ))}
            </ul>

            <details>
              <summary>Log lines sent to the AI ({review.lines.length})</summary>
              <pre>{review.lines.join('\n')}</pre>
            </details>
          </>
        )}
      </div>
    </div>
  )
}
