import { useState } from 'react'

// "Save logs for future" button: one click makes the incident chunks and stores them
// in the vector database (POST /chunks), then shows the chunks that were saved.
export default function Chunks({ log }) {
  const [saved, setSaved] = useState(null) // the POST /chunks answer: { stored, total_in_db, chunks }
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')

  async function saveLogs() {
    setSaving(true)
    setSaved(null)
    setError('')
    try {
      const response = await fetch('/api/chunks', { method: 'POST' })
      if (!response.ok) throw new Error(`HTTP ${response.status}. Are Ollama and Qdrant running?`)
      setSaved(await response.json())
    } catch (err) {
      setError(`Could not save logs: ${err.message}`)
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="chunks">
      <div className="chunks-header">
        <h3>Chunks</h3>
        <button className="review" onClick={saveLogs} disabled={saving}>
          {saving ? 'Saving…' : 'Save logs for future'}
        </button>
      </div>

      {error && <p className="error">{error}</p>}

      {saved && (
        <>
          <p className="chunks-note">
            Saved {saved.stored} chunks. The vector database now holds {saved.total_in_db}.
          </p>
          {saved.chunks.map((chunk) => {
            const containsLog = log.id >= chunk.first_log_id && log.id <= chunk.last_log_id
            return (
              <div key={chunk.id} className={containsLog ? 'chunk-card selected' : 'chunk-card'}>
                <div className="chunk-title">
                  <strong>{chunk.id}</strong>
                  {containsLog && <span className="chunk-badge">contains this log</span>}
                </div>
                <div className="chunk-meta">
                  {chunk.start}–{chunk.end} · {chunk.error_count} errors · {chunk.chars} characters · ~
                  {chunk.approx_tokens} tokens
                </div>
                <pre>{chunk.text}</pre>
              </div>
            )
          })}
        </>
      )}
    </section>
  )
}
