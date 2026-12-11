import { useEffect, useState } from 'react'

// Small components used by both the review popup and the question box.

// Show "**bold**" parts of the LLM answer as bold text; everything else stays plain text.
export function Formatted({ text }) {
  return text.split('\n').map((line, i) => (
    <p key={i}>
      {line.split(/\*\*(.+?)\*\*/).map((part, j) => (j % 2 === 1 ? <strong key={j}>{part}</strong> : part))}
    </p>
  ))
}

// Spinner with a seconds counter, so a long wait does not look like a frozen page.
export function Loader({ text, usually = '30–60 seconds' }) {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000)
    return () => clearInterval(timer) // stop counting when the loader disappears
  }, [])

  return (
    <div className="loader" role="status" aria-live="polite">
      <div className="spinner" />
      <div>
        <div>{text}</div>
        <div className="loader-time">
          {seconds}s, usually {usually}
        </div>
      </div>
    </div>
  )
}
