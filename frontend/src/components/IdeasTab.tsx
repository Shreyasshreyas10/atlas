import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  AlertCircle,
  Download,
  Info,
  Lightbulb,
  Loader2,
  Sparkles,
} from 'lucide-react'
import { useState } from 'react'
import {
  generateIdeas,
  getDatasetGaps,
  listIdeas,
} from '../api/datasets'
import { IdeaCard } from './IdeaCard'

interface IdeasTabProps {
  datasetId: number
  selectedGapId?: number | null
  onViewPaper?: (paperId: string) => void
  onNavigateToGaps?: () => void
}

export function IdeasTab({
  datasetId,
  selectedGapId,
  onViewPaper,
  onNavigateToGaps,
}: IdeasTabProps) {
  const queryClient = useQueryClient()
  const [chosenGapId, setChosenGapId] = useState<number | undefined>(selectedGapId ?? undefined)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
  const [isLlmNotConfigured, setIsLlmNotConfigured] = useState(false)

  // Fetch existing ideas
  const ideasQuery = useQuery({
    queryKey: ['dataset-ideas', datasetId],
    queryFn: () => listIdeas(datasetId),
    enabled: Number.isFinite(datasetId),
  })

  // Fetch gaps for dropdown
  const gapsQuery = useQuery({
    queryKey: ['dataset-gaps', datasetId],
    queryFn: () => getDatasetGaps(datasetId),
    enabled: Number.isFinite(datasetId),
  })

  // Mutation to generate ideas
  const generateMutation = useMutation({
    mutationFn: (gapId: number) => generateIdeas(datasetId, gapId),
    onSuccess: () => {
      setErrorMessage(null)
      setIsLlmNotConfigured(false)
      void queryClient.invalidateQueries({ queryKey: ['dataset-ideas', datasetId] })
    },
    onError: (err: Error) => {
      if (err.message.includes('409') || err.message.toLowerCase().includes('llm not configured')) {
        setIsLlmNotConfigured(true)
        setErrorMessage('LLM provider is not configured. Please configure an LLM provider (OpenAI or Anthropic) with an API key in .env to generate grounded research ideas.')
      } else {
        setErrorMessage(err.message || 'Failed to generate ideas.')
      }
    },
  })

  const gaps = gapsQuery.data?.items ?? []
  const ideas = ideasQuery.data?.items ?? []
  const currentGapId = chosenGapId ?? (gaps.length > 0 ? gaps[0].id : undefined)

  const handleDownloadAll = () => {
    if (ideas.length === 0) return
    let md = `# Research Ideas for Dataset #${datasetId}\n\n`
    ideas.forEach((idea, idx) => {
      md += `## Idea #${idx + 1}: ${idea.question}\n\n`
      md += `### Rationale\n${idea.rationale}\n\n`
      md += `### Method\n${idea.method}\n\n`
      if (idea.data_sources.length > 0) {
        md += `### Data Sources\n${idea.data_sources.map((d) => `- ${d}`).join('\n')}\n\n`
      }
      if (idea.risks.length > 0) {
        md += `### Risks\n${idea.risks.map((r) => `- ${r}`).join('\n')}\n\n`
      }
      if (idea.supporting_papers.length > 0) {
        md += `### Supporting Papers\n${idea.supporting_papers.map((p) => `- [${p.id}] ${p.title} (${p.year ?? 'n.d.'})`).join('\n')}\n\n`
      }
      md += `---\n\n`
    })

    const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `dataset-${datasetId}-ideas.md`
    document.body.appendChild(a)
    a.click()
    document.body.removeChild(a)
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      {/* Generator Toolbar */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5 shadow-xl backdrop-blur-md">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <Sparkles className="h-4 w-4 text-amber-400" />
              <h2 className="text-base font-bold text-white">
                Generate Grounded Research Hypotheses
              </h2>
            </div>
            <p className="mt-1 text-xs text-slate-400">
              Synthesizes 3 concrete, feasible research ideas bridging an under-explored topic gap.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-3">
            {gaps.length > 0 && (
              <select
                value={currentGapId}
                onChange={(e) => setChosenGapId(Number(e.target.value))}
                className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none max-w-xs truncate cursor-pointer"
              >
                {gaps.map((g, idx) => (
                  <option key={g.id} value={g.id}>
                    Gap #{idx + 1}: {g.evidence.cluster_a.label} ⟷ {g.evidence.cluster_b.label}
                  </option>
                ))}
              </select>
            )}

            <button
              type="button"
              disabled={generateMutation.isPending || !currentGapId}
              onClick={() => {
                if (currentGapId) generateMutation.mutate(currentGapId)
              }}
              className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-amber-500 to-amber-600 px-4 py-2 text-xs font-semibold text-slate-950 hover:from-amber-400 hover:to-amber-500 disabled:opacity-50 transition-all shadow-md shadow-amber-500/20 cursor-pointer"
            >
              {generateMutation.isPending ? (
                <>
                  <Loader2 className="h-4 w-4 animate-spin text-slate-950" />
                  <span>Synthesizing ideas…</span>
                </>
              ) : (
                <>
                  <Lightbulb className="h-4 w-4" />
                  <span>Generate ideas for Gap</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* LLM Not Configured or Error Message */}
        {errorMessage && (
          <div
            className={`mt-4 rounded-xl border p-4 text-xs ${
              isLlmNotConfigured
                ? 'border-amber-500/30 bg-amber-500/10 text-amber-300'
                : 'border-rose-800 bg-rose-950/40 text-rose-300'
            }`}
          >
            <div className="flex items-start gap-2.5">
              {isLlmNotConfigured ? (
                <Info className="h-4 w-4 shrink-0 text-amber-400 mt-0.5" />
              ) : (
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-400 mt-0.5" />
              )}
              <div className="space-y-1">
                <span className="font-semibold block">
                  {isLlmNotConfigured ? 'LLM Not Configured' : 'Generation Error'}
                </span>
                <p className="leading-relaxed">{errorMessage}</p>
              </div>
            </div>
          </div>
        )}
      </div>

      {/* Ideas List Header */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-4 backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <Lightbulb className="h-4 w-4 text-amber-400" />
          <h2 className="text-sm font-bold text-white">
            Grounded Research Ideas ({ideas.length})
          </h2>
        </div>

        {ideas.length > 0 && (
          <button
            type="button"
            onClick={handleDownloadAll}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-800/80 px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-slate-700 hover:text-white transition-colors cursor-pointer"
          >
            <Download className="h-3.5 w-3.5" />
            <span>Download All as Markdown</span>
          </button>
        )}
      </div>

      {/* Ideas Query Loading */}
      {ideasQuery.isLoading && (
        <div className="flex h-64 w-full flex-col items-center justify-center rounded-2xl border border-slate-800 bg-slate-900/40">
          <Loader2 className="h-8 w-8 animate-spin text-amber-400" />
          <p className="mt-3 text-sm text-slate-400">Loading research ideas…</p>
        </div>
      )}

      {/* Empty State */}
      {!ideasQuery.isLoading && ideas.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-800 p-12 text-center bg-slate-900/30">
          <Lightbulb className="mx-auto h-8 w-8 text-slate-600" />
          <p className="mt-2 text-sm font-medium text-slate-300">No research ideas generated yet</p>
          <p className="mt-1 text-xs text-slate-500 max-w-md mx-auto">
            Choose a high-potential research gap above or from the Research Gaps tab, then click &ldquo;Generate ideas&rdquo; to prompt the model with grounded literature evidence.
          </p>
          {onNavigateToGaps && (
            <button
              type="button"
              onClick={onNavigateToGaps}
              className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-indigo-500/30 bg-indigo-500/10 px-4 py-2 text-xs font-semibold text-indigo-300 hover:bg-indigo-500/20 transition-colors cursor-pointer"
            >
              Browse Research Gaps →
            </button>
          )}
        </div>
      )}

      {/* Ideas Cards List */}
      <div className="space-y-4">
        {ideas.map((idea, idx) => (
          <IdeaCard
            key={idea.id}
            idea={idea}
            index={idx}
            onViewPaper={onViewPaper}
          />
        ))}
      </div>
    </div>
  )
}
