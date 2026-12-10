import { useMutation, useQuery } from '@tanstack/react-query'
import {
  BookOpen,
  ExternalLink,
  Loader2,
  Quote,
  Sparkles,
  Tag,
  User,
  X,
} from 'lucide-react'
import type { Paper } from '../api/datasets'
import { getCitingWorks, getRelatedPapers, type RelatedPaper } from '../api/papers'

type Props = {
  paper: Paper | null
  datasetId: number
  onClose: () => void
  onSelectPaper: (p: Paper) => void
}

export function PaperDetailDrawer({ paper, datasetId, onClose, onSelectPaper }: Props) {
  const relatedQuery = useQuery({
    queryKey: ['paper-related', datasetId, paper?.id],
    queryFn: () => (paper ? getRelatedPapers(paper.id, datasetId, 5) : Promise.resolve([])),
    enabled: Boolean(paper && datasetId),
  })

  const citingMutation = useMutation({
    mutationFn: (paperId: string) => getCitingWorks(paperId, 25),
  })

  if (!paper) return null

  const citingWorks = citingMutation.data ?? []

  return (
    <div className="fixed inset-y-0 right-0 z-50 flex w-full max-w-xl flex-col border-l border-slate-800 bg-slate-950/95 backdrop-blur-xl shadow-2xl shadow-black/80 transition-all">
      {/* Drawer Header */}
      <div className="flex items-start justify-between gap-4 border-b border-slate-800/80 p-5 bg-slate-900/40">
        <div className="min-w-0 flex-1 space-y-1">
          <div className="flex flex-wrap items-center gap-2 text-xs">
            {paper.year && (
              <span className="rounded bg-indigo-500/20 px-2 py-0.5 font-mono text-[11px] font-semibold text-indigo-300 border border-indigo-500/30">
                {paper.year}
              </span>
            )}
            {paper.venue && (
              <span className="italic text-slate-300 truncate max-w-xs">{paper.venue}</span>
            )}
            <span className="font-mono text-slate-400">
              {paper.cited_by_count.toLocaleString()} citations
            </span>
          </div>
          <h2 className="text-base font-bold text-white leading-snug">{paper.title}</h2>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white transition-colors cursor-pointer"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* Drawer Scrollable Body */}
      <div className="flex-1 overflow-y-auto p-5 space-y-6">
        {/* Authors and Links */}
        <div className="space-y-2">
          {paper.authors && paper.authors.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-300">
              <User className="h-3.5 w-3.5 text-slate-500 shrink-0" />
              <span>{paper.authors.join(', ')}</span>
            </div>
          )}

          <div className="flex flex-wrap items-center gap-3 text-xs pt-1">
            {paper.doi && (
              <a
                href={`https://doi.org/${paper.doi}`}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2.5 py-1 text-indigo-300 hover:bg-indigo-500/20 transition-colors"
              >
                <span>DOI: {paper.doi}</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {paper.url && !paper.doi && (
              <a
                href={paper.url}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-slate-300 hover:text-white transition-colors"
              >
                <span>Paper Landing Page</span>
                <ExternalLink className="h-3 w-3" />
              </a>
            )}
            {paper.cluster_id !== null && paper.cluster_id !== undefined && (
              <span className="rounded-md border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] text-slate-400">
                Cluster #{paper.cluster_id}
              </span>
            )}
          </div>
        </div>

        {/* Abstract */}
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
            <BookOpen className="h-3.5 w-3.5 text-indigo-400" />
            <span>Abstract</span>
          </div>
          <p className="rounded-xl border border-slate-800/80 bg-slate-900/50 p-4 text-xs leading-relaxed text-slate-300 whitespace-pre-wrap">
            {paper.abstract}
          </p>
        </div>

        {/* Keywords */}
        {paper.keywords && paper.keywords.length > 0 && (
          <div className="space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-400">
              <Tag className="h-3.5 w-3.5 text-indigo-400" />
              <span>Keywords</span>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {paper.keywords.map((kw, i) => (
                <span
                  key={i}
                  className="rounded-full border border-slate-800 bg-slate-900/80 px-2.5 py-0.5 text-[11px] text-slate-300"
                >
                  {kw}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Related Papers (Nearest by Embedding) */}
        <div className="space-y-3 pt-2 border-t border-slate-800/80">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-white">
              <Sparkles className="h-4 w-4 text-amber-400" />
              <span>Related Papers (Embedding Proximity)</span>
            </div>
            <span className="text-[11px] text-slate-500">Nearest in dataset</span>
          </div>

          {relatedQuery.isLoading ? (
            <div className="flex items-center gap-2 py-3 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-400" />
              <span>Finding nearest papers in embedding space...</span>
            </div>
          ) : relatedQuery.data && relatedQuery.data.length > 0 ? (
            <div className="space-y-2">
              {relatedQuery.data.map((rel: RelatedPaper) => (
                <button
                  key={rel.id}
                  type="button"
                  onClick={() => onSelectPaper(rel)}
                  className="w-full text-left rounded-xl border border-slate-800/80 bg-slate-900/40 p-3 hover:border-indigo-500/50 hover:bg-slate-900/80 transition-all cursor-pointer group"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded bg-indigo-500/10 border border-indigo-500/30 px-1.5 py-0.2 font-mono text-[10px] font-semibold text-indigo-300">
                      {(rel.similarity * 100).toFixed(1)}% match
                    </span>
                    <span className="text-[11px] text-slate-500">
                      {rel.year ?? 'n.d.'} • {rel.cited_by_count} cites
                    </span>
                  </div>
                  <p className="mt-1 text-xs font-semibold text-slate-200 group-hover:text-indigo-200 truncate">
                    {rel.title}
                  </p>
                  {rel.venue && (
                    <p className="text-[11px] text-slate-400 italic truncate mt-0.5">{rel.venue}</p>
                  )}
                </button>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500 italic">No related papers found.</p>
          )}
        </div>

        {/* On-Demand Cited By Section */}
        <div className="space-y-3 pt-2 border-t border-slate-800/80">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-white">
              <Quote className="h-4 w-4 text-indigo-400" />
              <span>Citing Works (OpenAlex)</span>
            </div>
            {!citingMutation.data && (
              <button
                type="button"
                disabled={citingMutation.isPending}
                onClick={() => citingMutation.mutate(paper.id)}
                className="flex items-center gap-1.5 rounded-lg border border-indigo-500/40 bg-indigo-600/30 hover:bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-indigo-200 hover:text-white transition-all cursor-pointer"
              >
                {citingMutation.isPending ? (
                  <>
                    <Loader2 className="h-3 w-3 animate-spin" />
                    Fetching...
                  </>
                ) : (
                  'Find Citing Works'
                )}
              </button>
            )}
          </div>

          {citingWorks.length > 0 && (
            <div className="space-y-2 max-h-60 overflow-y-auto">
              {citingWorks.map((cw) => (
                <div
                  key={cw.id}
                  className="rounded-xl border border-slate-800/80 bg-slate-900/40 p-2.5 space-y-1 text-xs"
                >
                  <div className="flex items-start justify-between gap-2">
                    <p className="font-semibold text-slate-200 leading-snug">{cw.title}</p>
                    {cw.doi && (
                      <a
                        href={`https://doi.org/${cw.doi}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-slate-400 hover:text-indigo-400 shrink-0"
                      >
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                  <div className="flex items-center gap-2 text-[10px] text-slate-500">
                    {cw.year && <span>{cw.year}</span>}
                    {cw.venue && <span className="italic truncate max-w-xs">{cw.venue}</span>}
                    <span>• {cw.cited_by_count} cites</span>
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
