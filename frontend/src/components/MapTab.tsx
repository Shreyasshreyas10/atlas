import { useQuery } from '@tanstack/react-query'
import { AlertCircle, Eye, EyeOff, Layers, Loader2 } from 'lucide-react'
import Plotly from 'plotly.js-dist-min'
import { useState } from 'react'
import createPlotlyComponent from 'react-plotly.js/factory'
import { getDatasetMap, type ClusterItem } from '../api/datasets'
import { listSuggestions } from '../api/suggestions'
import { ClusterSidePanel } from './ClusterSidePanel'

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const Plot = (createPlotlyComponent as any)(Plotly)

// Design-token colours (must match CSS vars exactly)
const COLOR = {
  rising:      '#B3236B', // --mark
  steady:      '#1D5C7A', // --water
  fading:      '#8A98A1', // --fading
  insufficient:'#8A98A1', // same as fading
  gapLine:     '#B3236B', // dashed gap links in --mark
  paper:       '#C9D4D8', // --line (individual paper dots)
  label:       '#12263A', // --ink
  plotBg:      'rgba(238,242,240,0)',   // transparent on --paper
  gridColor:   '#C9D4D8', // --line
} as const

function clusterColor(trend: string): string {
  switch (trend) {
    case 'rising':      return COLOR.rising
    case 'steady':      return COLOR.steady
    case 'fading':      return COLOR.fading
    case 'insufficient':
    default:            return COLOR.insufficient
  }
}

interface MapTabProps {
  datasetId: number
  onViewPapersForCluster?: (clusterId: number) => void
  highlightClusterIds?: number[]
  onClearHighlight?: () => void
  onOpenSuggestions?: () => void
}

export function MapTab({ datasetId, onViewPapersForCluster, highlightClusterIds = [], onClearHighlight, onOpenSuggestions }: MapTabProps) {
  const [selectedCluster, setSelectedCluster] = useState<ClusterItem | null>(null)
  const [showPapers, setShowPapers] = useState(false)
  const [showGaps, setShowGaps]     = useState(true)

  const mapQuery = useQuery({
    queryKey: ['dataset-map', datasetId],
    queryFn:  () => getDatasetMap(datasetId),
    enabled:  Number.isFinite(datasetId),
  })
  const suggestionsQuery = useQuery({
    queryKey: ['dataset-suggestions', datasetId],
    queryFn: () => listSuggestions(datasetId),
    enabled: Number.isFinite(datasetId),
  })

  if (mapQuery.isLoading) {
    return (
      <div className="flex h-[520px] w-full flex-col items-center justify-center rounded border border-line bg-paper-raised">
        <Loader2 className="h-7 w-7 animate-spin text-water" />
        <p className="mt-3 text-sm text-ink-soft">Loading topic map…</p>
      </div>
    )
  }

  if (mapQuery.isError || !mapQuery.data) {
    return (
      <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-sm text-mark">
        <AlertCircle className="h-5 w-5 shrink-0" />
        <span>{mapQuery.error instanceof Error ? mapQuery.error.message : 'Could not load the map.'}</span>
      </div>
    )
  }

  const { clusters, papers, top_gaps = [] } = mapQuery.data

  if (clusters.length === 0) {
    return (
      <div className="rounded border border-dashed border-line p-12 text-center bg-paper-raised">
        <Layers className="mx-auto h-7 w-7 text-ink-soft/40" />
        <p className="mt-2 text-sm font-medium text-ink">No topics found yet</p>
        <p className="mt-1 text-sm text-ink-soft">The pipeline needs to finish grouping papers before the map appears.</p>
      </div>
    )
  }

  const maxSize   = Math.max(...clusters.map((c) => c.size), 1)
  const bubbleSizes = clusters.map((c) => {
    const ratio = c.size / maxSize
    return Math.max(20, Math.min(60, 20 + ratio * 40))
  })
  const bubbleColors = clusters.map((c) => clusterColor(c.trend_label))

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const plotData: any[] = []

  // Individual paper dots
  if (showPapers && papers.length > 0) {
    plotData.push({
      type: 'scatter',
      mode: 'markers',
      name: 'Papers',
      x: papers.map((p) => p.x),
      y: papers.map((p) => p.y),
      text: papers.map((p) => `<b>${p.title}</b><br>Year: ${p.year ?? '—'} · Cited: ${p.cited_by_count}`),
      hoverinfo: 'text',
      marker: { size: 4, color: COLOR.paper, opacity: 0.5 },
      showlegend: false,
    })
  }

  // Gap dashed lines in --mark
  if (showGaps && top_gaps.length > 0) {
    const lineX: (number | null)[] = []
    const lineY: (number | null)[] = []
    for (const gap of top_gaps) {
      lineX.push(gap.x0, gap.x1, null)
      lineY.push(gap.y0, gap.y1, null)
    }
    plotData.push({
      type: 'scatter',
      mode: 'lines',
      name: 'Top gaps',
      x: lineX,
      y: lineY,
      line: { dash: 'dash', color: COLOR.gapLine, width: 2 },
      hoverinfo: 'none',
      showlegend: false,
    })
  }

  const highlightedClusters = highlightClusterIds.length >= 2
    ? clusters.filter((cluster) => highlightClusterIds.includes(cluster.id)).slice(0, 2)
    : []
  if (highlightedClusters.length === 2 && highlightedClusters.every((cluster) => cluster.x != null && cluster.y != null)) {
    plotData.push({
      type: 'scatter', mode: 'lines', name: 'Selected suggestion gap',
      x: highlightedClusters.map((cluster) => cluster.x), y: highlightedClusters.map((cluster) => cluster.y),
      line: { color: COLOR.gapLine, width: 5 }, hoverinfo: 'none', showlegend: false,
    })
  }

  // Cluster bubbles
  plotData.push({
    type: 'scatter',
    mode: 'markers+text',
    name: 'Topics',
    x: clusters.map((c) => c.x ?? 0),
    y: clusters.map((c) => c.y ?? 0),
    text: clusters.map((c) => c.label),
    textposition: 'top center',
    textfont: {
      family: "'Public Sans', system-ui, sans-serif",
      size:   11,
      color:  COLOR.label,
    },
    hoverinfo: 'text',
    hovertext: clusters.map(
      (c) => `<b>${c.label}</b><br>${c.size} papers<br>Keywords: ${c.keywords.slice(0, 4).join(', ')}`,
    ),
    marker: {
      size:    bubbleSizes,
      color:   bubbleColors,
      opacity: 0.82,
      line:    {
        color: clusters.map((cluster) => highlightClusterIds.includes(cluster.id) ? COLOR.gapLine : 'white'),
        width: clusters.map((cluster) => highlightClusterIds.includes(cluster.id) ? 4 : 1.5),
      },
    },
    showlegend: false,
  })

  const layout = {
    autosize: true,
    height: 560,
    margin: { l: 16, r: 16, t: 24, b: 16 },
    paper_bgcolor: COLOR.plotBg,
    plot_bgcolor:  'rgba(238,242,240,0.55)',
    hovermode: 'closest',
    xaxis: { showgrid: true, gridcolor: COLOR.gridColor, zeroline: false, showticklabels: false },
    yaxis: { showgrid: true, gridcolor: COLOR.gridColor, zeroline: false, showticklabels: false },
  }

  const config = { responsive: true, displayModeBar: false }

  return (
    <div className="flex flex-col gap-4">
      {/* Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded border border-line bg-paper-raised px-4 py-2.5">
        <div className="flex items-center gap-4 text-sm text-ink-soft">
          {/* Legend dots */}
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLOR.rising }} />
            Rising
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLOR.steady }} />
            Steady
          </span>
          <span className="flex items-center gap-1.5">
            <span className="inline-block h-2.5 w-2.5 rounded-full" style={{ background: COLOR.fading }} />
            Fading
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-4 text-sm text-ink-soft">
          {highlightClusterIds.length > 0 && onClearHighlight && (
            <button type="button" onClick={onClearHighlight} className="rounded border border-mark/40 px-2.5 py-1 text-xs text-mark hover:bg-mark/5 cursor-pointer">Clear highlight</button>
          )}
          {top_gaps.length > 0 && (
            <label className="flex items-center gap-2 cursor-pointer select-none">
              <input
                type="checkbox"
                checked={showGaps}
                onChange={(e) => setShowGaps(e.target.checked)}
                className="rounded border-line accent-mark h-4 w-4"
              />
              <span className="flex items-center gap-1.5" style={{ color: COLOR.gapLine }}>
                <span className="inline-block h-0 w-4 border-b-2 border-dashed" style={{ borderColor: COLOR.gapLine }} />
                Gap links ({top_gaps.length})
              </span>
            </label>
          )}
          <label className="flex items-center gap-2 cursor-pointer select-none">
            <input
              type="checkbox"
              checked={showPapers}
              onChange={(e) => setShowPapers(e.target.checked)}
              className="rounded border-line accent-water h-4 w-4"
            />
            <span className="inline-flex items-center gap-1.5">
              {showPapers ? <Eye className="h-3.5 w-3.5" /> : <EyeOff className="h-3.5 w-3.5" />}
              Papers ({papers.length})
            </span>
          </label>
        </div>
      </div>

      {/* Map + side panel */}
      <div className="relative flex flex-col lg:flex-row gap-4 items-start">
        <div className="w-full flex-1 overflow-hidden rounded border border-line bg-paper-raised">
          <Plot
            data={plotData}
            layout={layout}
            config={config}
            style={{ width: '100%', height: '560px' }}
            // eslint-disable-next-line @typescript-eslint/no-explicit-any
            onClick={(event: any) => {
              if (event.points?.length > 0) {
                const point = event.points[0]
                const clusterTraceIdx = plotData.length - 1
                if (point.curveNumber === clusterTraceIdx) {
                  const idx = point.pointIndex
                  if (idx >= 0 && idx < clusters.length) {
                    setSelectedCluster(clusters[idx])
                  }
                }
              }
            }}
          />
        </div>

        {selectedCluster && (
          <ClusterSidePanel
            cluster={selectedCluster}
            datasetId={datasetId}
            onClose={() => setSelectedCluster(null)}
            onViewPapersForCluster={onViewPapersForCluster}
          />
        )}
      </div>

      <section className="rounded border border-line bg-paper-raised p-4" aria-label="Top 3 suggestions">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-medium text-ink">Top 3 suggestions</h2>
          {onOpenSuggestions && <button type="button" onClick={onOpenSuggestions} className="text-xs text-water hover:underline cursor-pointer">View all suggestions</button>}
        </div>
        {suggestionsQuery.data?.items.length ? (
          <div className="mt-3 grid gap-2 md:grid-cols-3">
            {suggestionsQuery.data.items.slice(0, 3).map((suggestion) => (
              <button key={suggestion.id} type="button" onClick={onOpenSuggestions} className="rounded border border-line bg-paper p-3 text-left hover:border-water/60 cursor-pointer">
                <span className="block text-sm font-medium text-water line-clamp-2">{suggestion.title}</span>
                <span className="mt-1 block text-xs text-ink-soft">Score {suggestion.score.toFixed(2)} · {suggestion.score_breakdown.recent_papers} recent papers</span>
              </button>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-xs text-ink-soft">Generate suggestions to see data-backed topic candidates here.</p>
        )}
      </section>
    </div>
  )
}
