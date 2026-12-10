import { useQuery } from '@tanstack/react-query'
import { BookOpen, Tag, X } from 'lucide-react'
import { listDatasetPapers, type ClusterItem } from '../api/datasets'
import { TrendBadge } from './TrendBadge'

interface ClusterSidePanelProps {
  cluster: ClusterItem
  datasetId: number
  onClose: () => void
  onViewPapersForCluster?: (clusterId: number) => void
}

export function ClusterSidePanel({ cluster, datasetId, onClose, onViewPapersForCluster }: ClusterSidePanelProps) {
  const clusterPapersQuery = useQuery({
    queryKey: ['cluster-papers', datasetId, cluster.id],
    queryFn:  () => listDatasetPapers(datasetId, { cluster_id: cluster.id, page: 1, page_size: 6, sort: 'cited_by_count' }),
  })

  const barColor =
    cluster.trend_label === 'rising'  ? '#B3236B' :
    cluster.trend_label === 'steady'  ? '#1D5C7A' :
    '#8A98A1'

  return (
    <div className="w-full lg:w-88 shrink-0 rounded border border-line bg-paper-raised p-5">
      {/* Header */}
      <div className="flex items-start justify-between border-b border-line pb-3">
        <div>
          <span className="text-xs text-ink-soft">Topic {cluster.idx + 1}</span>
          <h3 className="mt-0.5 text-base font-medium text-ink leading-snug" style={{ fontFamily: "'Newsreader', Georgia, serif" }}>
            {cluster.label}
          </h3>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded p-1 text-ink-soft hover:text-ink hover:bg-shoal/50 transition-colors cursor-pointer"
          aria-label="Close panel"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="mt-4 space-y-4 text-sm">
        {/* Summary */}
        <div>
          <div className="text-xs font-medium text-ink-soft mb-1">Summary</div>
          <p className="text-ink leading-relaxed">{cluster.summary || 'No summary available.'}</p>
        </div>

        {/* Stats */}
        <div className="grid grid-cols-2 gap-2">
          <div className="rounded border border-line bg-paper p-2.5">
            <div className="text-xs text-ink-soft">Papers</div>
            <div className="tabular text-base font-medium text-ink">{cluster.size}</div>
          </div>
          <div className="rounded border border-line bg-paper p-2.5">
            <div className="text-xs text-ink-soft">Trend</div>
            <div className="mt-0.5 flex items-center gap-1.5">
              <TrendBadge trend={cluster.trend_label} />
              {cluster.relative_slope != null && (
                <span className="text-xs text-ink-soft tabular">
                  {cluster.relative_slope > 0 ? '+' : ''}{(cluster.relative_slope * 100).toFixed(1)}%/yr
                </span>
              )}
            </div>
          </div>
        </div>

        {/* Mini bar chart */}
        {cluster.yearly_counts && Object.keys(cluster.yearly_counts).length > 0 && (
          <div>
            <div className="text-xs font-medium text-ink-soft mb-2 flex items-center justify-between">
              <span>Papers per year</span>
              <span className="text-ink-soft/60">(excludes partial year)</span>
            </div>
            <div className="rounded border border-line bg-paper p-2.5">
              <div className="flex items-end gap-1 h-14 w-full">
                {Object.entries(cluster.yearly_counts)
                  .sort(([a], [b]) => Number(a) - Number(b))
                  .slice(-10)
                  .map(([yr, count]) => {
                    const maxCount = Math.max(...Object.values(cluster.yearly_counts), 1)
                    const heightPct = Math.max(8, Math.round((count / maxCount) * 100))
                    return (
                      <div key={yr} className="flex-1 flex flex-col items-center gap-0.5 group relative">
                        <div
                          className="w-full rounded-t"
                          style={{ height: `${heightPct}%`, backgroundColor: barColor }}
                          title={`${yr}: ${count} papers`}
                        />
                        <span className="text-[8px] text-ink-soft">{yr.slice(2)}</span>
                      </div>
                    )
                  })}
              </div>
            </div>
          </div>
        )}

        {/* Keywords */}
        {cluster.keywords?.length > 0 && (
          <div>
            <div className="text-xs font-medium text-ink-soft mb-1.5 flex items-center gap-1">
              <Tag className="h-3 w-3" aria-hidden />
              Keywords
            </div>
            <div className="flex flex-wrap gap-1.5">
              {cluster.keywords.slice(0, 8).map((kw, i) => (
                <span key={i} className="rounded border border-line bg-paper px-2 py-0.5 text-xs text-ink-soft">
                  {kw}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Top papers */}
        <div>
          <div className="text-xs font-medium text-ink-soft mb-1.5 flex items-center justify-between">
            <span className="flex items-center gap-1">
              <BookOpen className="h-3 w-3" aria-hidden />
              Most cited papers
            </span>
            {onViewPapersForCluster && (
              <button
                type="button"
                onClick={() => onViewPapersForCluster(cluster.id)}
                className="text-water hover:underline cursor-pointer"
              >
                View all
              </button>
            )}
          </div>

          {clusterPapersQuery.isLoading && (
            <div className="space-y-2">
              {[1, 2, 3].map((i) => (
                <div key={i} className="h-10 animate-pulse rounded bg-line/30" />
              ))}
            </div>
          )}

          {clusterPapersQuery.data && (
            <div className="space-y-2">
              {clusterPapersQuery.data.items.slice(0, 5).map((paper) => (
                <div key={paper.id} className="rounded border border-line bg-paper p-2.5">
                  <div className="text-sm font-medium text-ink line-clamp-2 leading-snug">{paper.title}</div>
                  <div className="mt-1 flex items-center justify-between text-xs text-ink-soft">
                    <span>{paper.year ?? '—'}</span>
                    <span className="tabular">{paper.cited_by_count} citations</span>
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
