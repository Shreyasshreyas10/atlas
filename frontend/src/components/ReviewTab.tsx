import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  BookOpen,
  Check,
  Copy,
  Download,
  FileDown,
  Layers,
  Loader2,
  Sparkles,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import { apiUrl } from '../api/base'
import {
  createReview,
  getDatasetMap,
  listReviews,
  type ReviewItem,
} from '../api/datasets'
import { ReferenceCard, ReviewArticle } from './ReviewMarkdownView'

type Props = {
  datasetId: number
}

export function ReviewTab({ datasetId }: Props) {
  const queryClient = useQueryClient()
  const [scopeMode, setScopeMode] = useState<'all' | 'clusters'>('all')
  const [selectedClusterIds, setSelectedClusterIds] = useState<number[]>([])
  const [focusText, setFocusText] = useState('')
  const [selectedReviewId, setSelectedReviewId] = useState<number | null>(null)
  const [viewMode, setViewMode] = useState<'rendered' | 'markdown'>('rendered')
  const [copied, setCopied] = useState(false)
  const [highlightedTag, setHighlightedTag] = useState<string | null>(null)
  const [llmError, setLlmError] = useState<string | null>(null)

  const reviewsQuery = useQuery({
    queryKey: ['dataset-reviews', datasetId],
    queryFn: () => listReviews(datasetId),
  })

  const mapQuery = useQuery({
    queryKey: ['dataset-map', datasetId],
    queryFn: () => getDatasetMap(datasetId),
  })

  const reviews = useMemo(() => reviewsQuery.data?.items ?? [], [reviewsQuery.data?.items])
  const currentReview: ReviewItem | null = useMemo(() => {
    if (!reviews.length) return null
    if (selectedReviewId) {
      const match = reviews.find((r) => r.id === selectedReviewId)
      if (match) return match
    }
    return reviews[0]
  }, [reviews, selectedReviewId])

  const createMutation = useMutation({
    mutationFn: async () => {
      setLlmError(null)
      const clusters = scopeMode === 'clusters' ? selectedClusterIds : null
      return createReview(datasetId, clusters, focusText.trim() || null)
    },
    onSuccess: (data) => {
      void queryClient.invalidateQueries({ queryKey: ['dataset-reviews', datasetId] })
      setSelectedReviewId(data.id)
    },
    onError: (err: unknown) => {
      const msg = err instanceof Error ? err.message : String(err)
      if (msg.includes('409') || msg.toLowerCase().includes('llm not configured')) {
        setLlmError(
          'LLM provider is not configured. Set OPENAI_API_KEY or ANTHROPIC_API_KEY in backend/.env to synthesize literature reviews.',
        )
      } else {
        setLlmError(msg)
      }
    },
  })

  const toggleCluster = (id: number) => {
    setSelectedClusterIds((prev) =>
      prev.includes(id) ? prev.filter((c) => c !== id) : [...prev, id],
    )
  }

  const handleCopy = () => {
    if (!currentReview) return
    void navigator.clipboard.writeText(currentReview.markdown)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  const handleDownloadMarkdown = () => {
    if (!currentReview) return
    const blob = new Blob([currentReview.markdown], { type: 'text/markdown;charset=utf-8;' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = `review-dataset-${datasetId}-${currentReview.id}.md`
    link.click()
    URL.revokeObjectURL(url)
  }

  const handleDownloadPdf = () => {
    if (!currentReview) return
    const link = document.createElement('a')
    link.href = apiUrl(`/api/reviews/${currentReview.id}.pdf`)
    link.download = `review-${currentReview.id}.pdf`
    link.click()
  }

  const scrollToTag = (tag: string) => {
    setHighlightedTag(tag)
    const el = document.getElementById(`ref-${tag}`)
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
    setTimeout(() => setHighlightedTag(null), 3500)
  }

  return (
    <div className="space-y-6">
      {/* Scope and Generation Config Card */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 backdrop-blur-md shadow-xl shadow-black/20 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-semibold text-white flex items-center gap-2">
              <BookOpen className="h-5 w-5 text-indigo-400" />
              Automated Literature Review
            </h2>
            <p className="text-xs text-slate-400 mt-0.5">
              Synthesize top research papers with strictly verified inline [P#] citations and
              code-compiled references.
            </p>
          </div>
          {reviews.length > 0 && (
            <div className="flex items-center gap-2">
              <span className="text-xs text-slate-400">History:</span>
              <select
                aria-label="Select literature review version"
                value={currentReview?.id ?? ''}
                onChange={(e) => setSelectedReviewId(Number(e.target.value))}
                className="rounded-lg border border-slate-700 bg-slate-800/90 px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:ring-1 focus:ring-indigo-500"
              >
                {reviews.map((r, idx) => (
                  <option key={r.id} value={r.id}>
                    Review #{reviews.length - idx} (
                    {new Date(r.created_at).toLocaleDateString()}) - {r.references.length} papers
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>

        {/* Config Inputs */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 pt-2 border-t border-slate-800/80">
          <div className="space-y-2">
            <label className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
              <Layers className="h-3.5 w-3.5 text-indigo-400" />
              Scope Selection
            </label>
            <div className="flex gap-2">
              <button
                type="button"
                onClick={() => setScopeMode('all')}
                className={`flex-1 rounded-xl px-3 py-2 text-xs font-medium border transition-colors ${
                  scopeMode === 'all'
                    ? 'border-indigo-500 bg-indigo-500/10 text-indigo-300'
                    : 'border-slate-800 bg-slate-900/40 text-slate-400 hover:text-slate-200'
                }`}
              >
                Whole Dataset
              </button>
              <button
                type="button"
                onClick={() => setScopeMode('clusters')}
                className={`flex-1 rounded-xl px-3 py-2 text-xs font-medium border transition-colors ${
                  scopeMode === 'clusters'
                    ? 'border-indigo-500 bg-indigo-500/10 text-indigo-300'
                    : 'border-slate-800 bg-slate-900/40 text-slate-400 hover:text-slate-200'
                }`}
              >
                Selected Clusters ({selectedClusterIds.length})
              </button>
            </div>

            {scopeMode === 'clusters' && mapQuery.data?.clusters && (
              <div className="max-h-36 overflow-y-auto space-y-1 rounded-xl border border-slate-800 bg-slate-950/50 p-2 text-xs">
                {mapQuery.data.clusters.map((c) => {
                  const active = selectedClusterIds.includes(c.id)
                  return (
                    <button
                      key={c.id}
                      type="button"
                      onClick={() => toggleCluster(c.id)}
                      className={`w-full flex items-center justify-between rounded-lg px-2.5 py-1 text-left transition-colors ${
                        active
                          ? 'bg-indigo-500/20 text-indigo-200 font-medium'
                          : 'text-slate-400 hover:bg-slate-900 hover:text-slate-200'
                      }`}
                    >
                      <span className="truncate">
                        #{c.idx + 1} {c.label}
                      </span>
                      <span className="text-[10px] text-slate-500 shrink-0 ml-2">
                        {c.size} papers
                      </span>
                    </button>
                  )
                })}
              </div>
            )}
          </div>

          <div className="space-y-2">
            <label
              htmlFor="review-focus-textarea"
              className="text-xs font-semibold text-slate-300 flex items-center gap-1.5"
            >
              <Sparkles className="h-3.5 w-3.5 text-amber-400" />
              Focus & Research Angle (Optional)
            </label>
            <textarea
              id="review-focus-textarea"
              value={focusText}
              onChange={(e) => setFocusText(e.target.value)}
              placeholder="e.g. Focus on computational bottlenecks, architectural trade-offs, and empirical benchmark results..."
              rows={3}
              className="w-full rounded-xl border border-slate-800 bg-slate-950/60 p-2.5 text-xs text-slate-200 placeholder-slate-500 focus:outline-none focus:ring-1 focus:ring-indigo-500"
            />
          </div>
        </div>

        {/* Action Button */}
        <div className="flex items-center justify-between pt-2 border-t border-slate-800/80">
          <p className="text-[11px] text-slate-500">
            Selects up to 30 most relevant papers and runs dual-pass tag validation with 80%
            paragraph coverage rule.
          </p>
          <button
            type="button"
            disabled={createMutation.isPending}
            onClick={() => createMutation.mutate()}
            className="flex items-center gap-2 rounded-xl bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50 px-4 py-2 text-xs font-semibold text-white shadow-lg shadow-indigo-600/20 transition-all cursor-pointer"
          >
            {createMutation.isPending ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Synthesizing Review...
              </>
            ) : (
              <>
                <Sparkles className="h-4 w-4" />
                Generate Review
              </>
            )}
          </button>
        </div>

        {llmError && (
          <div className="rounded-xl border border-amber-800/60 bg-amber-950/30 p-3.5 text-xs text-amber-300 flex items-start gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <div>
              <p className="font-semibold">Notice</p>
              <p className="text-amber-200/90 mt-0.5">{llmError}</p>
            </div>
          </div>
        )}
      </div>

      {/* Review Display or Empty State */}
      {!currentReview ? (
        <div className="rounded-2xl border border-dashed border-slate-800 bg-slate-900/30 p-12 text-center">
          <BookOpen className="h-10 w-10 text-slate-600 mx-auto mb-3" />
          <h3 className="text-base font-semibold text-slate-300">No Review Generated Yet</h3>
          <p className="text-xs text-slate-500 mt-1 max-w-md mx-auto">
            Choose your synthesis scope and research focus above, then click &ldquo;Generate
            Review&rdquo; to build an evidence-grounded literature review.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {/* Action Toolbar */}
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/50 p-3">
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setViewMode('rendered')}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  viewMode === 'rendered'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                Rendered Article
              </button>
              <button
                type="button"
                onClick={() => setViewMode('markdown')}
                className={`rounded-lg px-3 py-1.5 text-xs font-medium transition-colors ${
                  viewMode === 'markdown'
                    ? 'bg-indigo-600 text-white'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                Raw Markdown
              </button>
              <span className="text-xs text-slate-500 pl-2">
                {currentReview.references.length} papers synthesized
              </span>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={handleCopy}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700 transition-colors"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-emerald-400" /> Copied!
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" /> Copy .md
                  </>
                )}
              </button>
              <button
                type="button"
                onClick={handleDownloadMarkdown}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-2.5 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700 transition-colors"
              >
                <FileDown className="h-3.5 w-3.5" /> Download .md
              </button>
              <button
                type="button"
                onClick={handleDownloadPdf}
                className="flex items-center gap-1.5 rounded-lg border border-indigo-700 bg-indigo-900/40 px-3 py-1.5 text-xs font-semibold text-indigo-200 hover:bg-indigo-800/60 shadow transition-colors"
              >
                <Download className="h-3.5 w-3.5 text-indigo-300" /> Export PDF
              </button>
            </div>
          </div>

          {/* Main Review View */}
          {viewMode === 'markdown' ? (
            <div className="rounded-2xl border border-slate-800 bg-slate-950 p-6 font-mono text-xs text-slate-300 whitespace-pre-wrap leading-relaxed overflow-x-auto">
              {currentReview.markdown}
            </div>
          ) : (
            <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 md:p-8 space-y-6">
              {/* Rendered Body */}
              <div className="prose prose-invert max-w-none space-y-4 text-slate-300 text-sm leading-relaxed">
                <ReviewArticle markdown={currentReview.markdown} onTagClick={scrollToTag} />
              </div>

              {/* Verified Code-Built References Section */}
              <div className="mt-8 pt-6 border-t border-slate-800 space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h3 className="text-base font-bold text-white flex items-center gap-2">
                      <BookOpen className="h-4 w-4 text-indigo-400" />
                      Code-Compiled Reference List
                    </h3>
                    <p className="text-xs text-slate-400 mt-0.5">
                      Constructed strictly from verified database records. Never written by the LLM.
                    </p>
                  </div>
                  <span className="rounded-full border border-emerald-500/30 bg-emerald-500/10 px-2.5 py-0.5 text-xs font-medium text-emerald-400">
                    100% Verified
                  </span>
                </div>

                <div className="grid grid-cols-1 gap-2.5">
                  {currentReview.references.map((ref) => {
                    const isTarget = highlightedTag === ref.tag
                    return (
                      <ReferenceCard
                        key={ref.tag}
                        refItem={ref}
                        isHighlighted={isTarget}
                      />
                    )
                  })}
                </div>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}

