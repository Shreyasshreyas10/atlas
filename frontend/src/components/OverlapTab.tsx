import { useMutation } from '@tanstack/react-query'
import {
  AlertCircle,
  BookOpen,
  ExternalLink,
  Globe,
  Info,
  Loader2,
  Search,
  Sparkles,
} from 'lucide-react'
import { useState } from 'react'
import { checkOverlap, type OverlapResult } from '../api/datasets'

interface OverlapTabProps {
  datasetId: number
  onViewPaper?: (paperId: string) => void
}

const SAMPLE_IDEA =
  'We propose a variational quantum reinforcement learning architecture utilizing parameterized quantum circuits with quantum state fidelity reward metrics for multi-agent cooperative control in high-dimensional continuous state spaces.'

export function OverlapTab({ datasetId, onViewPaper }: OverlapTabProps) {
  const [text, setText] = useState('')
  const [live, setLive] = useState(false)
  const [result, setResult] = useState<OverlapResult | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const overlapMutation = useMutation({
    mutationFn: () => checkOverlap(datasetId, text, live),
    onSuccess: (data) => {
      setResult(data)
      setErrorMessage(null)
    },
    onError: (err: Error) => {
      setErrorMessage(err.message || 'Failed to check overlap.')
    },
  })

  const getLevelBadge = (level: string) => {
    switch (level.toLowerCase()) {
      case 'high':
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-rose-500/15 px-3 py-1 font-mono text-xs font-bold text-rose-400 border border-rose-500/30">
            HIGH OVERLAP (≥ 0.60)
          </span>
        )
      case 'medium':
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-amber-500/15 px-3 py-1 font-mono text-xs font-bold text-amber-400 border border-amber-500/30">
            MEDIUM OVERLAP (0.45–0.60)
          </span>
        )
      case 'low':
      default:
        return (
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-3 py-1 font-mono text-xs font-bold text-emerald-400 border border-emerald-500/30">
            LOW OVERLAP (&lt; 0.45)
          </span>
        )
    }
  }

  return (
    <div className="space-y-6">
      {/* Input Form Card */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 shadow-xl backdrop-blur-md">
        <div className="flex items-center gap-2 mb-2">
          <Search className="h-5 w-5 text-indigo-400" />
          <h2 className="text-base font-bold text-white">Literature Overlap & Novelty Check</h2>
        </div>
        <p className="text-xs text-slate-400 leading-relaxed mb-4">
          Embed your research idea, hypothesis, or draft abstract using Sentence-Transformers and evaluate semantic cosine similarity against all papers in this dataset.
        </p>

        <div className="space-y-3">
          <textarea
            rows={5}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Paste your research proposal, draft abstract, or hypothesis here…"
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 p-4 text-xs text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none focus:ring-1 focus:ring-indigo-500 leading-relaxed font-sans"
          />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={() => setText(SAMPLE_IDEA)}
                className="text-xs text-indigo-400 hover:text-indigo-300 hover:underline cursor-pointer"
              >
                Insert sample hypothesis
              </button>
              {text && (
                <button
                  type="button"
                  onClick={() => {
                    setText('')
                    setResult(null)
                  }}
                  className="text-xs text-slate-400 hover:text-slate-200 cursor-pointer"
                >
                  Clear
                </button>
              )}
            </div>

            <div className="flex items-center gap-4">
              <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={live}
                  onChange={(e) => setLive(e.target.checked)}
                  className="rounded border-slate-700 text-indigo-600 focus:ring-indigo-500 h-4 w-4"
                />
                <span className="inline-flex items-center gap-1.5">
                  <Globe className="h-3.5 w-3.5 text-slate-400" />
                  Search live OpenAlex
                </span>
              </label>

              <button
                type="button"
                disabled={overlapMutation.isPending || !text.trim()}
                onClick={() => overlapMutation.mutate()}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-indigo-600 to-indigo-500 px-5 py-2.5 text-xs font-semibold text-white shadow-md shadow-indigo-500/20 hover:from-indigo-500 hover:to-indigo-400 disabled:opacity-50 transition-all cursor-pointer"
              >
                {overlapMutation.isPending ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    <span>Analyzing overlap…</span>
                  </>
                ) : (
                  <>
                    <Sparkles className="h-4 w-4" />
                    <span>Check Overlap</span>
                  </>
                )}
              </button>
            </div>
          </div>
        </div>

        {errorMessage && (
          <div className="mt-4 flex items-center gap-2 rounded-xl border border-rose-800 bg-rose-950/40 p-4 text-xs text-rose-300">
            <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
            <span>{errorMessage}</span>
          </div>
        )}
      </div>

      {/* Empty State when no result and not loading */}
      {!result && !overlapMutation.isPending && (
        <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/30 p-10 text-center">
          <Sparkles className="mx-auto h-8 w-8 text-slate-600 mb-2" />
          <h3 className="text-sm font-semibold text-slate-300">Ready for Novelty Assessment</h3>
          <p className="mt-1 text-xs text-slate-500 max-w-md mx-auto">
            Paste your proposed hypothesis or abstract above and click &ldquo;Check Overlap&rdquo; to analyze semantic cosine similarity against all papers in the dataset.
          </p>
        </div>
      )}

      {/* Results Section */}
      {result && (
        <div className="space-y-6 animate-in fade-in duration-200">
          {/* Overlap Summary Card */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 shadow-xl backdrop-blur-md">
            <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
              <div>
                <span className="text-[10px] uppercase font-bold tracking-wider text-slate-400">
                  Overall Novelty Assessment
                </span>
                <div className="mt-1.5 flex items-center gap-3">
                  {getLevelBadge(result.level)}
                  <span className="font-mono text-sm font-semibold text-slate-200">
                    Max Cosine Similarity: {(result.max_similarity * 100).toFixed(1)}% ({result.max_similarity.toFixed(4)})
                  </span>
                </div>
              </div>

              <div className="flex items-center gap-1.5 text-xs text-slate-500 bg-slate-950/60 px-3 py-1.5 rounded-lg border border-slate-800">
                <Info className="h-3.5 w-3.5" />
                <span>{result.note}</span>
              </div>
            </div>

            {/* Grounded Explanation if available */}
            {result.explanation ? (
              <div className="mt-5 space-y-3">
                <div className="flex items-center gap-2 text-xs font-semibold text-indigo-300">
                  <Sparkles className="h-3.5 w-3.5" />
                  <span>Grounded Literature Synthesis</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
                  <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                    <span className="font-bold text-slate-300 block mb-1 uppercase text-[10px] tracking-wider">
                      What is already done
                    </span>
                    <p className="text-slate-300 leading-relaxed">
                      {result.explanation.what_is_already_done || 'None specified.'}
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4">
                    <span className="font-bold text-emerald-400 block mb-1 uppercase text-[10px] tracking-wider">
                      What may be new
                    </span>
                    <p className="text-slate-300 leading-relaxed">
                      {result.explanation.what_may_be_new || 'None specified.'}
                    </p>
                  </div>
                </div>
                {result.explanation.cited_paper_ids.length > 0 && (
                  <div className="text-[11px] text-slate-400 flex items-center gap-1.5 pt-1">
                    <span>Cited literature records:</span>
                    {result.explanation.cited_paper_ids.map((id) => (
                      <span
                        key={id}
                        className="font-mono text-indigo-300 bg-indigo-500/10 px-1.5 py-0.5 rounded border border-indigo-500/20 text-[10px]"
                      >
                        {id}
                      </span>
                    ))}
                  </div>
                )}
              </div>
            ) : (
              <div className="mt-4 flex items-center gap-2 rounded-lg bg-slate-950/40 p-3 text-xs text-slate-400">
                <Info className="h-4 w-4 shrink-0 text-slate-500" />
                <span>
                  Grounded narrative explanation is unavailable because LLM provider is set to &ldquo;none&rdquo;.
                </span>
              </div>
            )}
          </div>

          {/* Top Overlapping Papers in Dataset */}
          <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 shadow-xl backdrop-blur-md">
            <div className="flex items-center justify-between mb-4">
              <div className="flex items-center gap-2">
                <BookOpen className="h-4 w-4 text-indigo-400" />
                <h3 className="text-sm font-bold text-white">
                  Top 10 Most Similar Papers in Dataset
                </h3>
              </div>
              <span className="text-xs text-slate-400 font-mono">
                {result.papers.length} matches ranked by cosine similarity
              </span>
            </div>

            <div className="space-y-2.5">
              {result.papers.map((paper, idx) => (
                <div
                  key={paper.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-950/60 p-3.5 hover:border-slate-700 transition-colors"
                >
                  <div className="flex items-start gap-3 flex-1 min-w-[280px]">
                    <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-lg bg-slate-800 font-mono text-xs font-bold text-slate-300">
                      #{idx + 1}
                    </span>
                    <div>
                      <div className="font-semibold text-slate-100 text-xs leading-snug">
                        {paper.title}
                      </div>
                      <div className="mt-1 flex items-center gap-3 text-[11px] text-slate-400">
                        <span>{paper.year ?? '—'}</span>
                        <span>•</span>
                        <span>{paper.venue || 'Unknown venue'}</span>
                        <span>•</span>
                        <span className="font-mono">{paper.cited_by_count} cites</span>
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-4 shrink-0">
                    <div className="text-right">
                      <div className="font-mono text-xs font-bold text-slate-200">
                        {(paper.similarity * 100).toFixed(1)}%
                      </div>
                      <div className="mt-0.5">
                        <span
                          className={`text-[10px] font-semibold uppercase px-1.5 py-0.5 rounded border ${
                            paper.level === 'high'
                              ? 'bg-rose-500/20 text-rose-400 border-rose-500/30'
                              : paper.level === 'medium'
                              ? 'bg-amber-500/20 text-amber-400 border-amber-500/30'
                              : 'bg-emerald-500/20 text-emerald-400 border-emerald-500/30'
                          }`}
                        >
                          {paper.level}
                        </span>
                      </div>
                    </div>

                    <div className="flex items-center gap-2">
                      {onViewPaper && (
                        <button
                          type="button"
                          onClick={() => onViewPaper(paper.id)}
                          className="rounded-lg bg-slate-800 px-2.5 py-1 text-[11px] text-indigo-300 hover:bg-slate-700 hover:text-white transition-colors"
                        >
                          View
                        </button>
                      )}
                      {paper.doi && (
                        <a
                          href={`https://doi.org/${paper.doi}`}
                          target="_blank"
                          rel="noreferrer"
                          className="text-slate-400 hover:text-white"
                          title="Open DOI"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </a>
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Live OpenAlex Results */}
          {result.live_papers && result.live_papers.length > 0 && (
            <div className="rounded-2xl border border-indigo-500/30 bg-slate-900/60 p-6 shadow-xl backdrop-blur-md">
              <div className="flex items-center justify-between mb-4">
                <div className="flex items-center gap-2">
                  <Globe className="h-4 w-4 text-indigo-400" />
                  <h3 className="text-sm font-bold text-white">
                    Live OpenAlex Search Results ({result.live_papers.length})
                  </h3>
                </div>
                <span className="rounded bg-indigo-500/20 px-2 py-0.5 text-[10px] font-semibold text-indigo-300 border border-indigo-500/30 uppercase">
                  One-off live query (not added to dataset)
                </span>
              </div>

              <div className="space-y-2">
                {result.live_papers.map((p, idx) => (
                  <div
                    key={p.id || idx}
                    className="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-xs"
                  >
                    <div className="flex-1 truncate">
                      <span className="font-medium text-slate-200">{p.title}</span>
                      <span className="ml-2 text-[10px] text-slate-400">
                        ({p.year ?? '—'}, {p.cited_by_count} cites)
                      </span>
                    </div>
                    {p.doi && (
                      <a
                        href={`https://doi.org/${p.doi}`}
                        target="_blank"
                        rel="noreferrer"
                        className="text-indigo-400 hover:underline flex items-center gap-1 text-[11px]"
                      >
                        <span>DOI</span>
                        <ExternalLink className="h-3 w-3" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
