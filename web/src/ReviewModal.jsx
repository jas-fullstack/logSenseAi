import { useEffect, useState } from 'react'
import Chunks from './Chunks.jsx'
import { Formatted, Loader } from './shared.jsx'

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

        {!review && !error && <Loader text="Analyzing the logs around this one…" />}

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

        <Chunks log={log} />
      </div>
    </div>
  )
}
