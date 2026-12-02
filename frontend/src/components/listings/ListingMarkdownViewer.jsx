import { Children, createElement, useEffect, useMemo, useRef, useState } from 'react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { AlertTriangle, X } from 'lucide-react'

const slug = (text) => text.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '')

/**
 * Splits the raw listing at its headings so a finding's `section` can be matched:
 *   "# …"  -> "title"; text after it up to the first "## " -> "price"; "## About this item" -> "about_this_item".
 * The text itself is never altered; joining the chunks with "\n" reproduces the original.
 */
export function splitListingSections(content) {
  const chunks = []
  let current = null
  let inFence = false
  const start = (key) => {
    current = { key, lines: [] }
    chunks.push(current)
  }

  String(content ?? '')
    .split('\n')
    .forEach((line) => {
      if (/^\s*(```|~~~)/.test(line)) inFence = !inFence

      if (!inFence && /^#\s+/.test(line)) {
        start('title')
        current.lines.push(line)
        start('price')
        return
      }
      if (!inFence && /^##\s+/.test(line)) {
        start(slug(line.replace(/^##\s+/, '').replace(/\s*#+\s*$/, '')))
        current.lines.push(line)
        return
      }
      if (!current) start('preamble')
      current.lines.push(line)
    })

  return chunks.map((c) => ({ key: c.key, text: c.lines.join('\n') }))
}

function splitAndMark(text, quote) {
  if (!quote || !text.includes(quote)) return text
  const parts = text.split(quote)
  const out = []
  parts.forEach((part, index) => {
    if (part) out.push(part)
    if (index < parts.length - 1) {
      out.push(
        <mark
          key={index}
          data-quote-highlight=""
          className="rounded bg-amber-200 px-0.5 text-slate-900 ring-1 ring-amber-400"
        >
          {quote}
        </mark>,
      )
    }
  })
  return out
}

const highlightChildren = (children, quote) =>
  Children.map(children, (child) => (typeof child === 'string' ? splitAndMark(child, quote) : child))

const TEXT_TAGS = {
  p: 'mb-3 leading-relaxed',
  li: 'leading-relaxed',
  strong: 'font-semibold text-slate-900',
  em: 'italic',
  h1: 'mb-3 text-xl font-semibold text-slate-900',
  h2: 'mb-2 mt-1 text-base font-semibold text-slate-900',
  h3: 'mb-2 text-sm font-semibold text-slate-900',
  td: 'border border-slate-200 px-3 py-2 align-top',
  th: 'border border-slate-200 bg-slate-50 px-3 py-2 text-left font-semibold',
}

// Builds the element overrides. Text inside them is searched for `quote` ('' = no highlighting).
function buildComponents(quote) {
  const components = {}
  Object.entries(TEXT_TAGS).forEach(([tag, className]) => {
    components[tag] = ({ node, children, ...props }) =>
      createElement(tag, { ...props, className }, highlightChildren(children, quote))
  })
  components.ul = ({ node, ...props }) => <ul className="mb-3 list-disc space-y-1 pl-5" {...props} />
  components.ol = ({ node, ...props }) => <ol className="mb-3 list-decimal space-y-1 pl-5" {...props} />
  components.table = ({ node, ...props }) => (
    <div className="mb-3 overflow-x-auto">
      <table className="min-w-full border-collapse text-sm" {...props} />
    </div>
  )
  components.a = ({ node, children, ...props }) => (
    <a {...props} target="_blank" rel="noopener noreferrer" className="text-brand-600 underline">
      {highlightChildren(children, quote)}
    </a>
  )
  components.code = ({ node, ...props }) => <code className="rounded bg-slate-100 px-1 py-0.5 font-mono text-xs" {...props} />
  // Remote images are not loaded from listing content.
  components.img = ({ alt }) => <span className="text-xs italic text-slate-400">[image{alt ? `: ${alt}` : ''}]</span>
  return components
}

/**
 * Shows the original listing exactly as stored, rendered or raw.
 * highlight: { section, quote } of the selected finding (or null).
 */
export default function ListingMarkdownViewer({ content, highlight, onClearHighlight }) {
  const [view, setView] = useState('rendered')
  const [matchCount, setMatchCount] = useState(null)
  const containerRef = useRef(null)

  const chunks = useMemo(() => splitListingSections(content), [content])

  const quote = (highlight?.quote ?? '').replace(/\*\*/g, '').trim()
  const section = highlight?.section ?? ''
  const sectionExists = chunks.some((c) => c.key === section)
  const isActive = (chunk) => Boolean(quote) && (!sectionExists || chunk.key === section)

  const components = useMemo(() => ({ plain: buildComponents(''), marked: buildComponents(quote) }), [quote])

  useEffect(() => {
    const marks = containerRef.current?.querySelectorAll('mark[data-quote-highlight]') ?? []
    setMatchCount(marks.length)
    if (marks.length > 0) {
      const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
      marks[0].scrollIntoView({ block: 'center', behavior: reduceMotion ? 'auto' : 'smooth' })
    }
  }, [quote, section, view, content])

  let note = null
  if (highlight) {
    if (!quote) {
      note = sectionExists
        ? `This finding has no specific quote. The “${section}” section is outlined.`
        : `This finding has no specific quote, and no “${section}” section was found in the listing text.`
    } else if (matchCount === 0) {
      note = `The quote could not be located in ${sectionExists ? `the “${section}” section` : 'the listing text'} (it may span formatting). Try the Raw view.`
    }
  }

  const hasContent = typeof content === 'string' && content.trim() !== ''

  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <h2 className="text-sm font-semibold text-slate-900">Original listing</h2>
        <div className="inline-flex rounded-lg border border-slate-200 p-0.5" role="group" aria-label="Listing view">
          {[
            ['rendered', 'Rendered'],
            ['raw', 'Raw'],
          ].map(([key, label]) => (
            <button
              key={key}
              type="button"
              onClick={() => setView(key)}
              aria-pressed={view === key}
              className={`cursor-pointer rounded-md px-3 py-1 text-xs font-medium transition-colors ${
                view === key ? 'bg-brand-600 text-white' : 'text-slate-600 hover:bg-slate-100'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {highlight && (
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 bg-slate-50 px-5 py-2 text-xs text-slate-600">
          <p className="min-w-0 break-words">
            Highlighting finding in <span className="font-medium">{section || 'listing'}</span>
            {quote && (
              <>
                : <span className="font-mono text-slate-800">{quote}</span>
              </>
            )}
          </p>
          {onClearHighlight && (
            <button
              type="button"
              onClick={onClearHighlight}
              aria-label="Clear highlight"
              className="shrink-0 cursor-pointer rounded p-1 text-slate-400 hover:bg-slate-200 hover:text-slate-600"
            >
              <X className="h-4 w-4" aria-hidden="true" />
            </button>
          )}
        </div>
      )}

      {note && (
        <p className="flex items-start gap-2 border-b border-amber-200 bg-amber-50 px-5 py-2 text-xs text-amber-800" role="status">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
          {note}
        </p>
      )}

      <div ref={containerRef} className="max-h-[40rem] overflow-y-auto px-5 py-4">
        {!hasContent ? (
          <p className="text-sm text-slate-500">No listing content is available.</p>
        ) : view === 'raw' ? (
          <pre className="whitespace-pre-wrap break-words font-mono text-xs leading-relaxed text-slate-800">
            {chunks.map((chunk, index) => (
              <span key={index}>{splitAndMark(chunk.text + (index < chunks.length - 1 ? '\n' : ''), isActive(chunk) ? quote : '')}</span>
            ))}
          </pre>
        ) : (
          <div className="text-sm text-slate-700">
            {chunks
              .filter((chunk) => chunk.text.trim() !== '')
              .map((chunk, index) => {
                const outlined = Boolean(highlight) && sectionExists && chunk.key === section
                return (
                  <div
                    key={`${chunk.key}-${index}`}
                    data-section={chunk.key}
                    className={`rounded-md border-l-4 pl-3 ${outlined ? 'border-amber-400 bg-amber-50/50' : 'border-transparent'}`}
                  >
                    <ReactMarkdown remarkPlugins={[remarkGfm]} components={isActive(chunk) ? components.marked : components.plain}>
                      {chunk.text}
                    </ReactMarkdown>
                  </div>
                )
              })}
          </div>
        )}
      </div>
    </section>
  )
}