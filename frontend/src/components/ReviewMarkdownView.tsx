import { ExternalLink } from 'lucide-react'
import type { ReviewReference } from '../api/datasets'

export function ReferenceCard({
  refItem,
  isHighlighted,
}: {
  refItem: ReviewReference
  isHighlighted: boolean
}) {
  const link = refItem.doi ? `https://doi.org/${refItem.doi}` : refItem.url
  return (
    <div
      id={`ref-${refItem.tag}`}
      className={`rounded-xl border p-3.5 transition-all duration-300 ${
        isHighlighted
          ? 'border-indigo-500 bg-indigo-950/40 ring-2 ring-indigo-500/50'
          : 'border-slate-800/80 bg-slate-950/40 hover:border-slate-700'
      }`}
    >
      <div className="flex items-start gap-3">
        <span className="rounded-md border border-indigo-500/40 bg-indigo-500/20 px-2 py-0.5 font-mono text-xs font-bold text-indigo-300 shrink-0 mt-0.5">
          [{refItem.tag}]
        </span>
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-baseline gap-2">
            <span className="text-xs font-semibold text-slate-200">
              {refItem.authors.join(', ') || 'Unknown Authors'}
            </span>
            {refItem.year && (
              <span className="text-xs text-slate-400">({refItem.year})</span>
            )}
          </div>
          <p className="text-sm font-medium text-white">{refItem.title}</p>
          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-400">
            {refItem.venue && (
              <span className="italic text-slate-300">{refItem.venue}</span>
            )}
            {refItem.cited_by_count > 0 && (
              <span>Citations: {refItem.cited_by_count.toLocaleString()}</span>
            )}
            {link && (
              <a
                href={link}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 text-indigo-400 hover:text-indigo-300 hover:underline"
              >
                <span>Paper Link</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}

function renderInlineWithTags(text: string, onTagClick: (tag: string) => void): React.ReactNode {
  const parts = text.split(/(\[P\d+\])/g)
  return parts.map((part, idx) => {
    const match = part.match(/^\[P(\d+)\]$/)
    if (match) {
      const tag = `P${match[1]}`
      return (
        <button
          key={idx}
          type="button"
          onClick={() => onTagClick(tag)}
          title={`Click to view reference ${tag}`}
          className="mx-0.5 inline-flex items-center rounded bg-indigo-500/20 px-1.5 py-0.2 font-mono text-xs font-semibold text-indigo-300 border border-indigo-500/40 hover:bg-indigo-500/40 hover:text-white transition-colors cursor-pointer"
        >
          [{tag}]
        </button>
      )
    }
    return <span key={idx}>{part}</span>
  })
}

export function ReviewArticle({
  markdown,
  onTagClick,
}: {
  markdown: string
  onTagClick: (tag: string) => void
}) {
  const lines = markdown.split('\n')
  const blocks: React.ReactNode[] = []
  let currentParas: string[] = []

  const flushParagraph = (key: number) => {
    if (!currentParas.length) return
    const text = currentParas.join(' ').trim()
    currentParas = []
    if (!text) return
    blocks.push(
      <p key={`p-${key}`} className="text-slate-300 leading-relaxed">
        {renderInlineWithTags(text, onTagClick)}
      </p>,
    )
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const trimmed = line.trim()

    if (/^#{1,3}\s+References/i.test(trimmed)) {
      flushParagraph(i)
      break
    }

    if (trimmed.startsWith('# ')) {
      flushParagraph(i)
      blocks.push(
        <h1 key={`h1-${i}`} className="text-2xl font-bold text-white pt-2 border-b border-slate-800 pb-2">
          {trimmed.replace(/^#\s+/, '')}
        </h1>,
      )
    } else if (trimmed.startsWith('## ')) {
      flushParagraph(i)
      blocks.push(
        <h2 key={`h2-${i}`} className="text-xl font-bold text-white pt-4 pb-1">
          {trimmed.replace(/^##\s+/, '')}
        </h2>,
      )
    } else if (trimmed.startsWith('### ')) {
      flushParagraph(i)
      blocks.push(
        <h3 key={`h3-${i}`} className="text-base font-semibold text-indigo-300 pt-2">
          {trimmed.replace(/^###\s+/, '')}
        </h3>,
      )
    } else if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
      flushParagraph(i)
      blocks.push(
        <li key={`li-${i}`} className="ml-5 list-disc text-slate-300">
          {renderInlineWithTags(trimmed.replace(/^[-*]\s+/, ''), onTagClick)}
        </li>,
      )
    } else if (trimmed === '') {
      flushParagraph(i)
    } else {
      currentParas.push(trimmed)
    }
  }
  flushParagraph(lines.length)

  return <>{blocks}</>
}
