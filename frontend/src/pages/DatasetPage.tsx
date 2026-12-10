import { useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, ArrowLeft, Calendar, Download, FileDown, FileText, Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { apiUrl } from '../api/base'
import { getDataset, getDatasetStatus } from '../api/datasets'
import { exportDatasetJson } from '../api/papers'
import { GapsTab } from '../components/GapsTab'
import { IdeasTab } from '../components/IdeasTab'
import { MapTab } from '../components/MapTab'
import { OverlapTab } from '../components/OverlapTab'
import { PapersTab } from '../components/PapersTab'
import { ReviewTab } from '../components/ReviewTab'
import { TrendsTab } from '../components/TrendsTab'
import { SuggestedTopicsTab } from '../components/SuggestedTopicsTab'
import { requestIdeasForSuggestion, type TopicSuggestion } from '../api/suggestions'

type TabItem = { id: string; label: string }

const TABS: TabItem[] = [
  { id: 'map',     label: 'Map' },
  { id: 'suggestions', label: 'Suggested topics' },
  { id: 'trends',  label: 'Trends' },
  { id: 'gaps',    label: 'Gaps' },
  { id: 'ideas',   label: 'Ideas' },
  { id: 'overlap', label: 'Overlap check' },
  { id: 'review',  label: 'Literature review' },
  { id: 'papers',  label: 'Papers' },
]

// Human-readable stage names
function stageLabel(stage: string | null | undefined): string {
  const map: Record<string, string> = {
    fetch:   'Collecting papers',
    clean:   'Cleaning papers',
    embed:   'Understanding papers',
    cluster: 'Grouping topics',
    label:   'Naming topics',
    trend:   'Computing trends',
    gap:     'Finding gaps',
  }
  return stage ? (map[stage] ?? stage) : 'Starting up'
}

// Dot + word status
function StatusPill({ status }: { status: string }) {
  const cfg: Record<string, { dot: string; word: string }> = {
    queued:  { dot: 'bg-fading',      word: 'Queued' },
    running: { dot: 'bg-water',       word: 'Running' },
    done:    { dot: 'bg-[#2a7d4f]',   word: 'Ready' },
    failed:  { dot: 'bg-mark',        word: 'Failed' },
  }
  const c = cfg[status] ?? cfg.queued
  return (
    <span className="inline-flex items-center gap-1.5 text-sm text-ink-soft">
      <span className={`inline-block h-2 w-2 rounded-full ${c.dot}`} />
      {c.word}
    </span>
  )
}

export function DatasetPage() {
  const queryClient = useQueryClient()
  const params      = useParams()
  const datasetId   = Number(params.id)
  const [activeTab, setActiveTab]       = useState('map')
  const [filterClusterId, setFilterClusterId] = useState<number | undefined>(undefined)
  const [selectedGapId, setSelectedGapId]     = useState<number | null>(null)
  const [suggestionHighlight, setSuggestionHighlight] = useState<number[]>([])
  const [exporting, setExporting] = useState(false)

  async function handleExport() {
    if (!datasetQuery.data) return
    try {
      setExporting(true)
      await exportDatasetJson(datasetQuery.data.id, datasetQuery.data.name)
    } catch (err) {
      alert(`Export failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setExporting(false)
    }
  }

  const datasetQuery = useQuery({
    queryKey: ['dataset', datasetId],
    queryFn:  () => getDataset(datasetId),
    enabled:  Number.isFinite(datasetId),
  })

  const statusQuery = useQuery({
    queryKey: ['dataset-status', datasetId],
    queryFn:  () => getDatasetStatus(datasetId),
    enabled:  Number.isFinite(datasetId),
    refetchInterval: (query) => {
      const current = query.state.data?.status
      return current === 'queued' || current === 'running' ? 1000 : false
    },
  })

  useEffect(() => {
    if (statusQuery.data?.status === 'done') {
      void queryClient.invalidateQueries({ queryKey: ['dataset', datasetId] })
      void queryClient.invalidateQueries({ queryKey: ['dataset-map', datasetId] })
      void queryClient.invalidateQueries({ queryKey: ['dataset-trends', datasetId] })
      void queryClient.invalidateQueries({ queryKey: ['dataset-gaps', datasetId] })
    }
  }, [statusQuery.data?.status, datasetId, queryClient])

  const status   = statusQuery.data?.status ?? datasetQuery.data?.status ?? 'queued'
  const ready    = status === 'done'
  const dataset  = datasetQuery.data
  const stats    = statusQuery.data?.stats ?? dataset?.stats
  const progress = statusQuery.data?.progress ?? dataset?.progress ?? 0
  const stage    = statusQuery.data?.stage    ?? dataset?.stage    ?? ''
  const error    = statusQuery.data?.error    ?? dataset?.error

  if (!Number.isFinite(datasetId)) {
    return (
      <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-mark">
        <AlertCircle className="h-5 w-5 shrink-0" />
        <span>Invalid dataset ID.</span>
      </div>
    )
  }

  if (datasetQuery.isLoading) {
    return (
      <div className="space-y-4" aria-busy="true">
        <div className="h-6 w-28 animate-pulse rounded bg-line/40" />
        <div className="h-36 animate-pulse rounded bg-line/30" />
      </div>
    )
  }

  if (datasetQuery.isError || !dataset) {
    return (
      <div className="space-y-4">
        <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-mark">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>
            {datasetQuery.error instanceof Error
              ? datasetQuery.error.message
              : 'Analysis not found.'}
          </span>
        </div>
        <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-water hover:underline">
          <ArrowLeft className="h-4 w-4" />
          Back to analyses
        </Link>
      </div>
    )
  }

  return (
    <div className="flex flex-col gap-6">
      {/* ── Back breadcrumb ───────────────────────────────────────────── */}
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm text-ink-soft hover:text-water">
        <ArrowLeft className="h-3.5 w-3.5" />
        Analyses
      </Link>

      {/* ── Dataset header ─────────────────────────────────────────────── */}
      <div className="border-b border-line pb-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-3 flex-wrap">
              <h1
                className="text-ink"
                style={{ fontFamily: "'Newsreader', Georgia, serif", fontWeight: 600, fontSize: '1.6rem', lineHeight: 1.1 }}
              >
                {dataset.name}
              </h1>
              <StatusPill status={status} />
            </div>

            <div className="mt-2 flex flex-wrap items-center gap-4 text-sm text-ink-soft">
              <span className="flex items-center gap-1.5">
                <Calendar className="h-3.5 w-3.5" aria-hidden />
                <span className="tabular">{dataset.year_from}–{dataset.year_to}</span>
              </span>
              <span className="flex items-center gap-1.5">
                <FileText className="h-3.5 w-3.5" aria-hidden />
                Up to {dataset.max_papers.toLocaleString()} papers
              </span>
              <span className="capitalize">{dataset.sources.join(', ')}</span>
            </div>
          </div>

          {/* Actions */}
          <div className="flex flex-wrap items-center gap-2">
            {stats && (
              <div className="text-sm text-ink-soft tabular">
                <span className="font-medium text-ink">{stats.kept.toLocaleString()}</span> papers kept
                {' '}of {stats.fetched.toLocaleString()} found
              </div>
            )}
            {ready && (
              <>
                <button
                  type="button"
                  disabled={exporting}
                  onClick={handleExport}
                  className="inline-flex items-center gap-1.5 rounded border border-line bg-paper-raised px-3 py-1.5 text-sm text-ink-soft hover:text-water hover:border-water/60 disabled:opacity-50 transition-colors cursor-pointer"
                >
                  {exporting ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Download className="h-3.5 w-3.5" />}
                  {exporting ? 'Exporting…' : 'Export bundle'}
                </button>
                <a
                  href={apiUrl(`/api/datasets/${dataset.id}/report.pdf`)}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="inline-flex items-center gap-1.5 rounded border border-water bg-water px-3 py-1.5 text-sm font-medium text-white hover:bg-[#174e6a] transition-colors"
                >
                  <FileDown className="h-3.5 w-3.5" />
                  Download PDF
                </a>
              </>
            )}
          </div>
        </div>

        {/* Progress bar */}
        {(status === 'running' || status === 'queued') && (
          <div className="mt-4">
            <div className="flex items-center justify-between text-sm text-ink-soft mb-1.5">
              <span>{stageLabel(stage)}</span>
              <span className="tabular">{progress}%</span>
            </div>
            <div className="h-1 w-full rounded-full bg-shoal overflow-hidden">
              <div
                className="h-full rounded-full progress-animated transition-all duration-300"
                style={{ width: `${Math.max(4, progress)}%` }}
              />
            </div>
          </div>
        )}

        {status === 'failed' && error && (
          <div className="mt-3 flex items-start gap-2 rounded border border-mark/30 bg-mark/5 p-3 text-sm text-mark">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>
              Something went wrong: {error}. Check the server logs, then delete and re-run the analysis.
            </span>
          </div>
        )}
      </div>

      {/* ── Tab bar ───────────────────────────────────────────────────── */}
      <div className="flex border-b border-line overflow-x-auto gap-1" role="tablist" aria-label="Dataset views">
        {TABS.map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={[
              'px-3 py-2 text-sm font-medium border-b-2 -mb-px whitespace-nowrap transition-colors cursor-pointer',
              activeTab === tab.id
                ? 'border-water text-water'
                : 'border-transparent text-ink-soft hover:text-ink hover:border-line',
            ].join(' ')}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* ── Tab panels ────────────────────────────────────────────────── */}
      <div className="tab-panel" role="tabpanel">
        {activeTab === 'map' && (
          <MapTab
            datasetId={datasetId}
            highlightClusterIds={suggestionHighlight}
            onClearHighlight={() => setSuggestionHighlight([])}
            onOpenSuggestions={() => setActiveTab('suggestions')}
            onViewPapersForCluster={(cId) => {
              setFilterClusterId(cId)
              setActiveTab('papers')
            }}
          />
        )}
        {activeTab === 'suggestions' && (
          <SuggestedTopicsTab
            datasetId={datasetId}
            onShowMap={(suggestion: TopicSuggestion) => {
              setSuggestionHighlight(suggestion.cluster_ids)
              setActiveTab('map')
            }}
            onGenerateIdeas={async (suggestionId) => {
              await requestIdeasForSuggestion(datasetId, suggestionId)
              await queryClient.invalidateQueries({ queryKey: ['dataset-ideas', datasetId] })
              setActiveTab('ideas')
            }}
          />
        )}
        {activeTab === 'papers' && (
          <PapersTab
            datasetId={datasetId}
            ready={ready}
            status={status}
            filterClusterId={filterClusterId}
            onClearClusterFilter={() => setFilterClusterId(undefined)}
          />
        )}
        {activeTab === 'trends' && (
          <TrendsTab
            datasetId={datasetId}
            onViewPapersForCluster={(cId) => {
              setFilterClusterId(cId)
              setActiveTab('papers')
            }}
          />
        )}
        {activeTab === 'gaps' && (
          <GapsTab
            datasetId={datasetId}
            onFilterCluster={(cId) => {
              setFilterClusterId(cId)
              setActiveTab('papers')
            }}
            onGenerateIdeas={(gapId) => {
              setSelectedGapId(gapId)
              setActiveTab('ideas')
            }}
          />
        )}
        {activeTab === 'ideas' && (
          <IdeasTab
            datasetId={datasetId}
            selectedGapId={selectedGapId}
            onViewPaper={() => setActiveTab('papers')}
            onNavigateToGaps={() => setActiveTab('gaps')}
          />
        )}
        {activeTab === 'overlap' && (
          <OverlapTab
            datasetId={datasetId}
            onViewPaper={() => setActiveTab('papers')}
          />
        )}
        {activeTab === 'review' && (
          <ReviewTab datasetId={datasetId} />
        )}
      </div>
    </div>
  )
}
