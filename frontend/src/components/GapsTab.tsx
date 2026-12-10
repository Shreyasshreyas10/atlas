import { useQuery } from '@tanstack/react-query'
import { AlertCircle, HelpCircle, Info, Loader2, Sparkles } from 'lucide-react'
import { getDatasetGaps } from '../api/datasets'
import { GapCard } from './GapCard'

interface GapsTabProps {
  datasetId: number
  onFilterCluster?: (clusterId: number) => void
  onGenerateIdeas?: (gapId: number) => void
}

export function GapsTab({ datasetId, onFilterCluster, onGenerateIdeas }: GapsTabProps) {
  const gapsQuery = useQuery({
    queryKey: ['dataset-gaps', datasetId],
    queryFn:  () => getDatasetGaps(datasetId),
    enabled:  Number.isFinite(datasetId),
  })

  if (gapsQuery.isLoading) {
    return (
      <div className="flex h-80 w-full flex-col items-center justify-center rounded border border-line bg-paper-raised">
        <Loader2 className="h-7 w-7 animate-spin text-water" />
        <p className="mt-3 text-sm text-ink-soft">Looking for research gaps…</p>
      </div>
    )
  }

  if (gapsQuery.isError || !gapsQuery.data) {
    return (
      <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-sm text-mark">
        <AlertCircle className="h-5 w-5 shrink-0" />
        <span>{gapsQuery.error instanceof Error ? gapsQuery.error.message : 'Could not load research gaps.'}</span>
      </div>
    )
  }

  const { items, disclaimer, total_gaps } = gapsQuery.data

  return (
    <div className="space-y-5">
      {/* Disclaimer */}
      <div className="rounded border border-line bg-paper-raised p-4">
        <div className="flex items-start gap-3">
          <Info className="mt-0.5 h-5 w-5 shrink-0 text-ink-soft" aria-hidden />
          <div className="text-sm text-ink-soft leading-relaxed">
            <span className="font-medium text-ink block mb-1">About these results</span>
            {disclaimer}
          </div>
        </div>
      </div>

      {/* Summary bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <Sparkles className="h-4 w-4 text-mark" aria-hidden />
          <h2 className="text-base font-medium text-ink">
            Top {items.length} research gaps
          </h2>
          <span className="text-sm text-ink-soft tabular">({total_gaps} detected)</span>
        </div>
        <div className="flex items-center gap-1.5 text-xs text-ink-soft">
          <HelpCircle className="h-3.5 w-3.5" aria-hidden />
          <span>Active clusters ≥ 30 papers, similarity 0.25–0.80</span>
        </div>
      </div>

      {/* Gap cards */}
      {items.length === 0 ? (
        <div className="rounded border border-dashed border-line p-12 text-center bg-paper-raised">
          <Sparkles className="mx-auto h-7 w-7 text-ink-soft/40" />
          <p className="mt-2 text-sm font-medium text-ink">No qualifying gaps found</p>
          <p className="mt-1 text-sm text-ink-soft">
            Gaps require clusters with at least 30 papers, non-fading trends, and a centroid similarity between 0.25 and 0.80.
          </p>
        </div>
      ) : (
        <div className="space-y-4">
          {items.map((gap, idx) => (
            <GapCard
              key={gap.id || `${gap.cluster_a}-${gap.cluster_b}`}
              gap={gap}
              rank={idx + 1}
              onFilterCluster={onFilterCluster}
              onGenerateIdeas={onGenerateIdeas}
            />
          ))}
        </div>
      )}
    </div>
  )
}
