import { useQuery } from '@tanstack/react-query'
import {
  AlertCircle, Calendar, CheckSquare, HelpCircle, Info,
  Layers, Loader2, Square, TrendingDown, TrendingUp, ArrowRight,
} from 'lucide-react'
import { useMemo, useState } from 'react'
import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts'
import { getDatasetTrends } from '../api/datasets'
import { TrendBadge } from './TrendBadge'

// Design token values matching CSS vars
const C_RISING      = '#B3236B'
const C_STEADY      = '#1D5C7A'
const C_FADING      = '#8A98A1'
const C_LINE        = '#C9D4D8'
const C_INK         = '#12263A'
const C_INK_SOFT    = '#4B5D6B'
const C_PAPER_RAISED= '#F8FAF9'

interface TrendsTabProps {
  datasetId: number
  onViewPapersForCluster?: (clusterId: number) => void
}

export function TrendsTab({ datasetId, onViewPapersForCluster }: TrendsTabProps) {
  const trendsQuery = useQuery({
    queryKey: ['dataset-trends', datasetId],
    queryFn:  () => getDatasetTrends(datasetId),
    enabled:  Number.isFinite(datasetId),
  })

  const [selectedClusterIds, setSelectedClusterIds] = useState<number[]>([])
  const { clusters = [], years = [], current_year_excluded = 0 } = trendsQuery.data ?? {}

  const activeClusterIds = useMemo(() => {
    if (selectedClusterIds.length > 0) return selectedClusterIds
    return clusters.slice(0, 6).map((c) => c.id)
  }, [clusters, selectedClusterIds])

  const toggleCluster = (id: number) => {
    if (activeClusterIds.includes(id)) {
      if (activeClusterIds.length > 1) setSelectedClusterIds(activeClusterIds.filter((cid) => cid !== id))
    } else {
      setSelectedClusterIds([...activeClusterIds, id])
    }
  }

  const selectAll  = () => setSelectedClusterIds(clusters.map((c) => c.id))
  const selectTop5 = () => setSelectedClusterIds(clusters.slice(0, 5).map((c) => c.id))

  // Assign chart colours from design token palette
  const clusterColors = useMemo(() => {
    const map = new Map<number, string>()
    const risingPalette  = [C_RISING, '#d4517e', '#8e1454']
    const steadyPalette  = [C_STEADY, '#2d7fa8', '#4a9abf']
    const fadingPalette  = [C_FADING, '#a4b0b7']
    let rIdx = 0; let sIdx = 0; let fIdx = 0
    clusters.forEach((c) => {
      if (c.trend_label === 'rising') {
        map.set(c.id, risingPalette[rIdx % risingPalette.length]); rIdx++
      } else if (c.trend_label === 'steady') {
        map.set(c.id, steadyPalette[sIdx % steadyPalette.length]); sIdx++
      } else {
        map.set(c.id, fadingPalette[fIdx % fadingPalette.length]); fIdx++
      }
    })
    return map
  }, [clusters])

  const chartData = useMemo(() => {
    if (!years || years.length === 0) return []
    return years.map((yr) => {
      const yrStr = String(yr)
      const row: Record<string, number | string> = { year: yrStr }
      clusters.forEach((c) => {
        if (activeClusterIds.includes(c.id)) {
          row[`c_${c.id}`] = Number(((c.yearly_shares?.[yrStr] ?? 0) * 100).toFixed(2))
        }
      })
      return row
    })
  }, [years, clusters, activeClusterIds])

  const sortedClusters = useMemo(() => {
    const order: Record<string, number> = { rising: 0, steady: 1, fading: 2, insufficient: 3 }
    return [...clusters].sort((a, b) => {
      const ordA = order[a.trend_label] ?? 4
      const ordB = order[b.trend_label] ?? 4
      if (ordA !== ordB) return ordA - ordB
      return (b.relative_slope ?? -999) - (a.relative_slope ?? -999)
    })
  }, [clusters])

  if (trendsQuery.isLoading) {
    return (
      <div className="flex h-80 w-full flex-col items-center justify-center rounded border border-line bg-paper-raised">
        <Loader2 className="h-7 w-7 animate-spin text-water" />
        <p className="mt-3 text-sm text-ink-soft">Computing trend trajectories…</p>
      </div>
    )
  }

  if (trendsQuery.isError) {
    return (
      <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-sm text-mark">
        <AlertCircle className="h-5 w-5 shrink-0" />
        <span>{trendsQuery.error instanceof Error ? trendsQuery.error.message : 'Could not load trends.'}</span>
      </div>
    )
  }

  if (clusters.length === 0) {
    return (
      <div className="rounded border border-dashed border-line p-12 text-center bg-paper-raised">
        <Layers className="mx-auto h-7 w-7 text-ink-soft/40" />
        <p className="mt-2 text-sm font-medium text-ink">No trend data yet</p>
        <p className="mt-1 text-sm text-ink-soft">The pipeline needs to finish grouping and labelling topics first.</p>
      </div>
    )
  }

  const countsByTrend = {
    rising:      clusters.filter((c) => c.trend_label === 'rising').length,
    steady:      clusters.filter((c) => c.trend_label === 'steady').length,
    fading:      clusters.filter((c) => c.trend_label === 'fading').length,
    insufficient:clusters.filter((c) => c.trend_label === 'insufficient').length,
  }

  return (
    <div className="space-y-6">
      {/* Summary */}
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-line pb-4">
        <div>
          <p className="text-sm text-ink-soft">
            Yearly paper share over the last 10 complete years. Trend slope is computed over the last 5 years.
          </p>
        </div>
        <div className="inline-flex items-center gap-1.5 rounded border border-line bg-paper-raised px-3 py-1.5 text-sm text-ink-soft">
          <Calendar className="h-3.5 w-3.5" aria-hidden />
          <span>Current partial year ({current_year_excluded}) excluded</span>
        </div>
      </div>

      {/* Stat cells */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <div className="rounded border border-mark/30 bg-mark/5 p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-mark">Rising</span>
            <TrendingUp className="h-4 w-4 text-mark" aria-hidden />
          </div>
          <div className="mt-1 text-2xl font-medium tabular text-ink">{countsByTrend.rising}</div>
          <div className="text-xs text-ink-soft">slope ≥ +10 %/yr</div>
        </div>
        <div className="rounded border border-water/30 bg-water/5 p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-water">Steady</span>
            <ArrowRight className="h-4 w-4 text-water" aria-hidden />
          </div>
          <div className="mt-1 text-2xl font-medium tabular text-ink">{countsByTrend.steady}</div>
          <div className="text-xs text-ink-soft">-10 % to +10 %/yr</div>
        </div>
        <div className="rounded border border-line bg-paper-raised p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-fading">Fading</span>
            <TrendingDown className="h-4 w-4 text-fading" aria-hidden />
          </div>
          <div className="mt-1 text-2xl font-medium tabular text-ink">{countsByTrend.fading}</div>
          <div className="text-xs text-ink-soft">slope ≤ -10 %/yr</div>
        </div>
        <div className="rounded border border-line bg-paper-raised p-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-medium text-ink-soft">Insufficient</span>
            <HelpCircle className="h-4 w-4 text-ink-soft/50" aria-hidden />
          </div>
          <div className="mt-1 text-2xl font-medium tabular text-ink">{countsByTrend.insufficient}</div>
          <div className="text-xs text-ink-soft">&lt; 3 years of data</div>
        </div>
      </div>

      {/* Line chart */}
      <div className="rounded border border-line bg-paper-raised p-5">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 mb-4">
          <div>
            <h2 className="text-sm font-medium text-ink">Yearly share of papers per topic (%)</h2>
            <p className="text-xs text-ink-soft mt-0.5">Toggle topics below to compare trajectories.</p>
          </div>
          <div className="flex items-center gap-2">
            <button type="button" onClick={selectTop5}
              className="rounded border border-line bg-paper px-2.5 py-1 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer">
              Top 5
            </button>
            <button type="button" onClick={selectAll}
              className="rounded border border-line bg-paper px-2.5 py-1 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer">
              Select all
            </button>
          </div>
        </div>

        {/* Cluster toggle pills */}
        <div className="flex flex-wrap gap-1.5 mb-5 p-3 rounded border border-line bg-paper">
          {clusters.map((c) => {
            const isSelected = activeClusterIds.includes(c.id)
            const color = clusterColors.get(c.id) ?? C_STEADY
            return (
              <button
                key={c.id}
                type="button"
                onClick={() => toggleCluster(c.id)}
                className={[
                  'inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium transition-colors cursor-pointer border',
                  isSelected
                    ? 'bg-shoal border-water/40 text-ink'
                    : 'bg-paper-raised border-line text-ink-soft hover:text-ink',
                ].join(' ')}
              >
                {isSelected
                  ? <CheckSquare className="h-3 w-3" style={{ color }} aria-hidden />
                  : <Square className="h-3 w-3 text-fading" aria-hidden />}
                <span className="truncate max-w-[140px]">{c.label}</span>
              </button>
            )
          })}
        </div>

        <div className="h-72 w-full">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 30, left: 0, bottom: 5 }}>
              <CartesianGrid strokeDasharray="3 3" stroke={C_LINE} vertical={false} />
              <XAxis dataKey="year" stroke={C_INK_SOFT} tick={{ fontSize: 12, fill: C_INK_SOFT }} />
              <YAxis
                stroke={C_INK_SOFT}
                tick={{ fontSize: 12, fill: C_INK_SOFT }}
                unit="%"
                domain={[0, 'auto']}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: C_PAPER_RAISED,
                  borderColor:     C_LINE,
                  borderRadius:    '6px',
                  fontSize:        '13px',
                  color:           C_INK,
                }}
                // eslint-disable-next-line @typescript-eslint/no-explicit-any
                formatter={(value: any) => [`${value ?? 0}%`, '']}
                labelFormatter={(label) => `Year: ${label}`}
              />
              <Legend
                wrapperStyle={{ fontSize: '12px', paddingTop: '10px', color: C_INK_SOFT }}
                formatter={(value) => {
                  const clusterId = Number(String(value).replace('c_', ''))
                  return clusters.find((c) => c.id === clusterId)?.label ?? value
                }}
              />
              {clusters
                .filter((c) => activeClusterIds.includes(c.id))
                .map((c) => (
                  <Line
                    key={c.id}
                    type="monotone"
                    dataKey={`c_${c.id}`}
                    name={`c_${c.id}`}
                    stroke={clusterColors.get(c.id) ?? C_STEADY}
                    strokeWidth={2}
                    dot={{ r: 3, fill: clusterColors.get(c.id) ?? C_STEADY }}
                    activeDot={{ r: 5 }}
                  />
                ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Trends table */}
      <div className="rounded border border-line overflow-hidden">
        <div className="flex items-center justify-between px-4 py-3 border-b border-line bg-paper-raised">
          <h2 className="text-sm font-medium text-ink">Topic trend details</h2>
          <span className="text-xs text-ink-soft flex items-center gap-1">
            <Info className="h-3.5 w-3.5" aria-hidden />
            Relative slope = regression slope ÷ mean share
          </span>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-sm border-collapse">
            <thead>
              <tr className="border-b border-line text-xs text-ink-soft">
                <th className="text-left py-2.5 px-4 font-medium w-8">#</th>
                <th className="text-left py-2.5 px-4 font-medium">Topic</th>
                <th className="text-left py-2.5 px-4 font-medium">Papers</th>
                <th className="text-left py-2.5 px-4 font-medium">Trend</th>
                <th className="text-left py-2.5 px-4 font-medium">Slope</th>
                <th className="text-left py-2.5 px-4 font-medium hidden md:table-cell">Recent share</th>
                <th className="py-2.5 px-4" />
              </tr>
            </thead>
            <tbody>
              {sortedClusters.map((c, idx) => {
                const latestYear = years[years.length - 1]
                const prevYear   = years[years.length - 2]
                const shareLatest= latestYear ? (c.yearly_shares?.[String(latestYear)] ?? 0) * 100 : 0
                const sharePrev  = prevYear   ? (c.yearly_shares?.[String(prevYear)]   ?? 0) * 100 : 0
                const slopeColor = (c.relative_slope ?? 0) >= 0.10
                  ? 'text-mark'
                  : (c.relative_slope ?? 0) <= -0.10
                  ? 'text-fading'
                  : 'text-water'
                return (
                  <tr key={c.id} className={`border-b border-line/60 ${idx % 2 === 1 ? 'bg-paper-raised/60' : ''}`}>
                    <td className="py-2.5 px-4 text-xs text-ink-soft tabular">{c.idx + 1}</td>
                    <td className="py-2.5 px-4 font-medium text-ink max-w-xs truncate">{c.label}</td>
                    <td className="py-2.5 px-4 text-ink-soft tabular">{c.size}</td>
                    <td className="py-2.5 px-4"><TrendBadge trend={c.trend_label} /></td>
                    <td className={`py-2.5 px-4 tabular font-medium text-sm ${slopeColor}`}>
                      {c.relative_slope !== null ? (
                        `${c.relative_slope > 0 ? '+' : ''}${(c.relative_slope * 100).toFixed(1)}%/yr`
                      ) : '—'}
                    </td>
                    <td className="py-2.5 px-4 text-ink-soft tabular hidden md:table-cell">
                      {sharePrev.toFixed(1)}% → {shareLatest.toFixed(1)}%
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      {onViewPapersForCluster && (
                        <button
                          type="button"
                          onClick={() => onViewPapersForCluster(c.id)}
                          className="text-water hover:underline text-sm cursor-pointer"
                        >
                          Papers
                        </button>
                      )}
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
