import { useState } from 'react'
import { Formatted, Loader } from './shared.jsx'

// Question box: sends the question to POST /ask and shows the answer,
// with the saved chunks the answer was based on.
export default function Ask() {
  const [question, setQuestion] = useState('')
  const [result, setResult] = useState(null) // { question, answer, sources }
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')

  async function onSubmit(event) {
    event.preventDefault() // stop the browser from reloading the page
    setLoading(true)
    setResult(null)
    setError('')
    try {
      const response = await fetch('/api/ask', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question }),
      })
      if (!response.ok) throw new Error(`HTTP ${response.status}. Are Ollama and Qdrant running?`)
      setResult({ question, ...(await response.json()) })
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  return (
    <section className="ask">
      <h2>Ask about saved logs</h2>
      <form onSubmit={onSubmit} className="ask-form">
        <input
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          placeholder="For example: Why did payments fail?"
          aria-label="Your question"
          maxLength={500}
        />
        <button type="submit" disabled={loading || !question.trim()}>
          {loading ? 'Asking…' : 'Ask'}
        </button>
      </form>

      {loading && <Loader text="Searching the saved logs and writing an answer…" usually="1–2 minutes" />}

      {error && <p className="error">Could not answer: {error}</p>}

      {result && (
        <>
          <div className="answer">
            <p>
              <strong>{result.question}</strong>
            </p>
            <Formatted text={result.answer} />
          </div>
          {result.sources.length > 0 && (
            <details>
              <summary>Saved chunks sent to the AI ({result.sources.length})</summary>
              {result.sources.map((chunk) => (
                <div key={chunk.id}>
                  <p>
                    <strong>{chunk.id}</strong> <span className="similarity">similarity {chunk.similarity}</span>
                  </p>
                  <pre>{chunk.text}</pre>
                </div>
              ))}
            </details>
          )}
        </>
      )}
    </section>
  )
}
