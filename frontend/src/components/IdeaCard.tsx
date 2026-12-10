import { AlertTriangle, BookOpen, Check, Copy, Database, Download, ExternalLink, Layers, Lightbulb } from 'lucide-react'
import { useState } from 'react'
import type { IdeaItem } from '../api/datasets'

interface IdeaCardProps {
  idea: IdeaItem
  index: number
  onViewPaper?: (paperId: string) => void
}

export function IdeaCard({ idea, index, onViewPaper }: IdeaCardProps) {
  const [copied, setCopied] = useState(false)

  const formatMarkdown = () => {
    let md = `## Research idea ${index + 1}: ${idea.question}\n\n`
    md += `### Rationale\n${idea.rationale}\n\n`
    md += `### Method\n${idea.method}\n\n`
    if (idea.data_sources.length > 0) {
      md += `### Data sources\n`
      idea.data_sources.forEach((ds) => { md += `- ${ds}\n` })
      md += `\n`
    }
    if (idea.risks.length > 0) {
      md += `### Risks\n`
      idea.risks.forEach((r) => { md += `- ${r}\n` })
      md += `\n`
    }
    if (idea.supporting_papers.length > 0) {
      md += `### Supporting papers\n`
      idea.supporting_papers.forEach((p) => {
        md += `- [${p.id}] ${p.title} (${p.year ?? 'n.d.'}, ${p.cited_by_count} citations)\n`
      })
    }
    return md
  }

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(formatMarkdown())
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch { /* ignore */ }
  }

  const handleDownload = () => {
    const md  = formatMarkdown()
    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
    const url  = URL.createObjectURL(blob)
    const a    = document.createElement('a')
    a.href     = url
    a.download = `idea-${idea.id || index + 1}.md`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="rounded border border-line bg-paper-raised p-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-4">
        <div className="flex items-start gap-3 flex-1">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-line bg-paper text-sm font-medium text-ink-soft tabular">
            {index + 1}
          </span>
          <div>
            {idea.gap_id && (
              <span className="text-xs text-ink-soft">Gap {idea.gap_id}</span>
            )}
            <h3 className="mt-0.5 text-base font-medium text-ink leading-snug" style={{ fontFamily: "'Newsreader', Georgia, serif" }}>
              {idea.question}
            </h3>
          </div>
        </div>

        <div className="flex items-center gap-2 shrink-0">
          <button
            type="button"
            onClick={handleCopy}
            className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer"
          >
            {copied ? <Check className="h-3.5 w-3.5 text-[#2a7d4f]" /> : <Copy className="h-3.5 w-3.5" />}
            {copied ? 'Copied' : 'Copy'}
          </button>
          <button
            type="button"
            onClick={handleDownload}
            className="inline-flex items-center gap-1.5 rounded border border-line bg-paper px-2.5 py-1.5 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            Download
          </button>
        </div>
      </div>

      {/* Body */}
      <div className="mt-4 space-y-4 text-sm">
        {/* Rationale */}
        <div>
          <div className="text-xs font-medium text-ink-soft mb-1 flex items-center gap-1.5">
            <Lightbulb className="h-3.5 w-3.5" aria-hidden />
            Rationale
          </div>
          <p className="leading-relaxed text-ink bg-paper p-3.5 rounded border border-line">
            {idea.rationale || 'No rationale provided.'}
          </p>
        </div>

        {/* Method */}
        <div>
          <div className="text-xs font-medium text-ink-soft mb-1 flex items-center gap-1.5">
            <Layers className="h-3.5 w-3.5" aria-hidden />
            Method
          </div>
          <p className="leading-relaxed text-ink bg-paper p-3.5 rounded border border-line">
            {idea.method || 'No method specified.'}
          </p>
        </div>

        {/* Data sources & Risks */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          <div className="rounded border border-line bg-paper p-3">
            <div className="text-xs font-medium text-ink-soft mb-2 flex items-center gap-1.5">
              <Database className="h-3.5 w-3.5" aria-hidden />
              Data sources
            </div>
            {idea.data_sources.length === 0 ? (
              <p className="text-ink-soft italic text-xs">No specific datasets listed.</p>
            ) : (
              <ul className="space-y-1 list-disc list-inside text-ink">
                {idea.data_sources.map((ds, i) => <li key={i} className="leading-snug">{ds}</li>)}
              </ul>
            )}
          </div>
          <div className="rounded border border-line bg-paper p-3">
            <div className="text-xs font-medium text-ink-soft mb-2 flex items-center gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5" aria-hidden />
              Risks
            </div>
            {idea.risks.length === 0 ? (
              <p className="text-ink-soft italic text-xs">No critical risks identified.</p>
            ) : (
              <ul className="space-y-1 list-disc list-inside text-ink">
                {idea.risks.map((r, i) => <li key={i} className="leading-snug">{r}</li>)}
              </ul>
            )}
          </div>
        </div>

        {/* Supporting papers */}
        <div className="rounded border border-line bg-paper p-3.5">
          <div className="text-xs font-medium text-ink mb-2.5 flex items-center justify-between">
            <span className="flex items-center gap-1.5">
              <BookOpen className="h-3.5 w-3.5 text-water" aria-hidden />
              Supporting papers ({idea.supporting_papers.length})
            </span>
            <span className="text-xs text-ink-soft">Retrieved from dataset</span>
          </div>
          {idea.supporting_papers.length === 0 ? (
            <p className="text-ink-soft italic text-sm">No supporting papers available.</p>
          ) : (
            <div className="space-y-2">
              {idea.supporting_papers.map((paper) => (
                <div
                  key={paper.id}
                  className="flex items-center justify-between gap-3 rounded border border-line bg-paper-raised p-2.5"
                >
                  <div className="flex-1 truncate">
                    <span className="font-medium text-ink">{paper.title}</span>
                    <span className="ml-2 text-xs text-ink-soft">
                      ({paper.year ?? '—'}, {paper.cited_by_count} citations)
                    </span>
                  </div>
                  <div className="flex items-center gap-2 shrink-0">
                    {onViewPaper && (
                      <button
                        type="button"
                        onClick={() => onViewPaper(paper.id)}
                        className="text-water hover:underline text-xs cursor-pointer"
                      >
                        View
                      </button>
                    )}
                    {paper.doi && (
                      <a
                        href={`https://doi.org/${paper.doi}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-ink-soft hover:text-water"
                        title="Open DOI"
                      >
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
