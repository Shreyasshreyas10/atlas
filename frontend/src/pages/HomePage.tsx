import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, FileUp, Loader2, Trash2 } from 'lucide-react'
import { Fragment, useEffect, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { deleteDataset, getDatasetStatus, listDatasets, type Dataset } from '../api/datasets'
import { importDatasetJson } from '../api/papers'
import { NewAnalysisForm } from '../components/NewAnalysisForm'

// ── Contour-line SVG (decorative, behind hero only) ───────────────────────────
function ContourPattern() {
  return (
    <div className="hero-contour" aria-hidden>
      <svg
        width="100%"
        height="100%"
        viewBox="0 0 800 320"
        preserveAspectRatio="xMidYMid slice"
        xmlns="http://www.w3.org/2000/svg"
        style={{ opacity: 0.38 }}
      >
        {/* Organic contour rings suggesting a depth chart */}
        <ellipse cx="400" cy="160" rx="380" ry="140" fill="none" stroke="var(--line)" strokeWidth="1.2" />
        <ellipse cx="400" cy="160" rx="300" ry="108" fill="none" stroke="var(--line)" strokeWidth="1" />
        <ellipse cx="400" cy="160" rx="220" ry="78"  fill="none" stroke="var(--line)" strokeWidth="0.9" />
        <ellipse cx="400" cy="160" rx="145" ry="52"  fill="none" stroke="var(--line)" strokeWidth="0.8" />
        <ellipse cx="400" cy="160" rx="80"  ry="30"  fill="none" stroke="var(--line)" strokeWidth="0.7" />
        {/* Off-centre secondary island */}
        <ellipse cx="620" cy="240" rx="160" ry="65"  fill="none" stroke="var(--line)" strokeWidth="0.9" />
        <ellipse cx="620" cy="240" rx="100" ry="40"  fill="none" stroke="var(--line)" strokeWidth="0.75" />
        <ellipse cx="620" cy="240" rx="50"  ry="20"  fill="none" stroke="var(--line)" strokeWidth="0.6" />
        {/* Third island top-left */}
        <ellipse cx="130" cy="80"  rx="110" ry="48"  fill="none" stroke="var(--line)" strokeWidth="0.85" />
        <ellipse cx="130" cy="80"  rx="65"  ry="28"  fill="none" stroke="var(--line)" strokeWidth="0.7" />
      </svg>
    </div>
  )
}

// ── Coloured status dot ────────────────────────────────────────────────────────
function StatusDot({ status }: { status: string }) {
  const map: Record<string, { color: string; label: string }> = {
    queued:  { color: 'bg-fading',  label: 'Queued' },
    running: { color: 'bg-water',   label: 'Running' },
    done:    { color: 'bg-[#2a7d4f]', label: 'Ready' },
    failed:  { color: 'bg-mark',    label: 'Failed' },
  }
  const s = map[status] ?? map.queued
  return (
    <span className="inline-flex items-center gap-1.5">
      <span className={`inline-block h-2 w-2 rounded-full ${s.color}`} />
      <span>{s.label}</span>
    </span>
  )
}

// ── Stage name to human readable ──────────────────────────────────────────────
function stageLabel(stage: string | null | undefined): string {
  if (!stage) return 'Starting up'
  const map: Record<string, string> = {
    fetch:     'Collecting papers',
    clean:     'Cleaning papers',
    embed:     'Understanding papers',
    cluster:   'Grouping topics',
    label:     'Naming topics',
    trend:     'Computing trends',
    gap:       'Finding gaps',
    done:      'Ready',
  }
  return map[stage] ?? stage
}

// ── Inline progress line (thin, animated) ─────────────────────────────────────
function ProgressLine({ dataset }: { dataset: Dataset }) {
  const queryClient = useQueryClient()
  const active = dataset.status === 'queued' || dataset.status === 'running'
  const { data: status } = useQuery({
    queryKey: ['dataset-status', dataset.id],
    queryFn:  () => getDatasetStatus(dataset.id),
    enabled:  active,
    refetchInterval: active ? 1000 : false,
  })

  useEffect(() => {
    if (status?.status === 'done' || status?.status === 'failed') {
      void queryClient.invalidateQueries({ queryKey: ['datasets'] })
      void queryClient.invalidateQueries({ queryKey: ['dataset', dataset.id] })
    }
  }, [status?.status, dataset.id, queryClient])

  const progress     = status?.progress ?? dataset.progress
  const stage        = status?.stage    ?? dataset.stage
  const currentStatus= status?.status  ?? dataset.status
  const error        = status?.error   ?? dataset.error

  if (currentStatus === 'failed') {
    return (
      <td colSpan={4} className="py-2 px-4">
        <span className="text-xs text-mark">
          {error ? `Failed: ${error}` : 'Pipeline failed. Try deleting and re-running.'}
        </span>
      </td>
    )
  }

  if (!active && currentStatus !== 'running') return null

  return (
    <td colSpan={4} className="py-2 px-4">
      <div className="flex items-center gap-3">
        <div className="flex-1 h-1 rounded-full bg-shoal overflow-hidden">
          <div
            className="h-full rounded-full progress-animated transition-all duration-500"
            style={{ width: `${Math.max(4, progress)}%` }}
          />
        </div>
        <span className="text-xs text-ink-soft tabular w-8 text-right">{progress}%</span>
        <span className="text-xs text-ink-soft">{stageLabel(stage)}</span>
      </div>
    </td>
  )
}

// ── Main page ─────────────────────────────────────────────────────────────────
export function HomePage() {
  const queryClient  = useQueryClient()
  const navigate     = useNavigate()
  const fileInputRef = useRef<HTMLInputElement>(null)
  const [importing, setImporting] = useState(false)
  const [deleteError, setDeleteError] = useState<string | null>(null)

  const datasetsQuery = useQuery({
    queryKey: ['datasets'],
    queryFn:  listDatasets,
    refetchInterval: (query) => {
      const rows = query.state.data
      if (!rows) return false
      return rows.some((d) => d.status === 'queued' || d.status === 'running') ? 2000 : false
    },
  })

  const deleteMutation = useMutation({
    mutationFn: deleteDataset,
    onSuccess: async () => {
      setDeleteError(null)
      await queryClient.invalidateQueries({ queryKey: ['datasets'] })
    },
    onError: (error: Error) => setDeleteError(error.message || 'Could not delete the analysis.'),
  })

  async function handleImportFile(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file) return
    try {
      setImporting(true)
      const text = await file.text()
      const bundle = JSON.parse(text) as Record<string, unknown>
      const result = await importDatasetJson(bundle)
      await queryClient.invalidateQueries({ queryKey: ['datasets'] })
      navigate(`/datasets/${result.id}`)
    } catch (err) {
      alert(`Import failed: ${err instanceof Error ? err.message : String(err)}`)
    } finally {
      setImporting(false)
      if (fileInputRef.current) fileInputRef.current.value = ''
    }
  }

  return (
    <div className="flex flex-col gap-12">
      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section className="relative rounded-lg overflow-hidden pt-10 pb-12 px-6 sm:px-10 bg-paper-raised border border-line">
        <ContourPattern />

        {/* Text content above contour */}
        <div className="relative z-10 max-w-2xl">
          <h1
            className="text-ink"
            style={{
              fontFamily: "'Newsreader', Georgia, serif",
              fontWeight: 600,
              fontSize: 'clamp(2rem, 5vw, var(--text-hero))',
              lineHeight: 1.1,
            }}
          >
            What do you want to explore?
          </h1>
          <p className="mt-3 text-ink-soft" style={{ maxWidth: '58ch', lineHeight: 1.55 }}>
            Type a research topic and Atlas will map the papers written about it.
          </p>
        </div>

        {/* Form below heading */}
        <div className="relative z-10 mt-8">
          <NewAnalysisForm />
        </div>
      </section>

      {/* ── Analyses table ───────────────────────────────────────────────── */}
      <section>
        <div className="flex flex-wrap items-center justify-between gap-3 mb-4">
          <h2
            className="text-ink"
            style={{ fontFamily: "'Newsreader', Georgia, serif", fontWeight: 500, fontSize: '1.2rem' }}
          >
            Your analyses
          </h2>

          <div className="flex items-center gap-2">
            <input
              ref={fileInputRef}
              type="file"
              accept=".json"
              className="hidden"
              onChange={handleImportFile}
            />
            <button
              type="button"
              disabled={importing}
              onClick={() => fileInputRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded border border-line bg-paper-raised px-3 py-1.5 text-sm text-ink-soft hover:text-ink hover:border-water/60 disabled:opacity-50 transition-colors cursor-pointer"
            >
              {importing ? (
                <Loader2 className="h-3.5 w-3.5 animate-spin text-water" />
              ) : (
                <FileUp className="h-3.5 w-3.5" />
              )}
              {importing ? 'Importing…' : 'Import bundle'}
            </button>
          </div>
        </div>

        {/* Loading skeleton */}
        {datasetsQuery.isLoading && (
          <div className="space-y-2" aria-busy="true" aria-label="Loading analyses">
            {[1, 2].map((i) => (
              <div key={i} className="h-12 animate-pulse rounded bg-line/40" />
            ))}
          </div>
        )}

        {/* Error */}
        {datasetsQuery.isError && (
          <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-3 text-sm text-mark">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>
              {datasetsQuery.error instanceof Error
                ? datasetsQuery.error.message
                : 'Could not load your analyses. Refresh the page to try again.'}
            </span>
          </div>
        )}

        {deleteError && (
          <div className="mb-3 flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-3 text-sm text-mark" role="alert">
            <AlertCircle className="h-4 w-4 shrink-0" />
            <span>Delete failed: {deleteError}</span>
          </div>
        )}

        {/* Empty state */}
        {datasetsQuery.data && datasetsQuery.data.length === 0 && (
          <p className="text-ink-soft text-sm py-6 text-center border-t border-line">
            No analyses yet. Type a topic above to start.
          </p>
        )}

        {/* Table */}
        {datasetsQuery.data && datasetsQuery.data.length > 0 && (
          <div className="border border-line rounded overflow-hidden">
            <table className="w-full text-sm border-collapse">
              <thead>
                <tr className="border-b border-line bg-paper-raised">
                  <th className="text-left py-2 px-4 font-medium text-ink-soft">Name</th>
                  <th className="text-left py-2 px-4 font-medium text-ink-soft hidden sm:table-cell">Years</th>
                  <th className="text-left py-2 px-4 font-medium text-ink-soft hidden md:table-cell">Papers</th>
                  <th className="text-left py-2 px-4 font-medium text-ink-soft">Status</th>
                  <th className="py-2 px-4" />
                </tr>
              </thead>
              <tbody>
                {datasetsQuery.data.map((dataset, idx) => (
                  <Fragment key={dataset.id}>
                    <tr
                      className={`border-b border-line/70 ${idx % 2 === 0 ? '' : 'bg-paper-raised/60'}`}
                    >
                      <td className="py-3 px-4">
                        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
                          <Link
                            to={`/datasets/${dataset.id}`}
                            className="font-medium text-water hover:underline"
                          >
                            {dataset.name}
                          </Link>
                          <button
                            type="button"
                            title={`Delete "${dataset.name}"`}
                            aria-label={`Delete "${dataset.name}"`}
                            disabled={deleteMutation.isPending}
                            className="inline-flex items-center gap-1 rounded px-2 py-1 text-xs text-mark border border-mark/30 hover:bg-mark/10 disabled:cursor-wait disabled:opacity-50 transition-colors cursor-pointer"
                            onClick={() => {
                              if (confirm(`Delete analysis "${dataset.name}"?`)) {
                                setDeleteError(null)
                                deleteMutation.mutate(dataset.id)
                              }
                            }}
                          >
                            {deleteMutation.isPending && deleteMutation.variables === dataset.id ? (
                              <Loader2 className="h-3.5 w-3.5 animate-spin" />
                            ) : (
                              <Trash2 className="h-3.5 w-3.5" />
                            )}
                            <span>{deleteMutation.isPending && deleteMutation.variables === dataset.id ? 'Deleting…' : 'Delete'}</span>
                          </button>
                        </div>
                      </td>
                      <td className="py-3 px-4 text-ink-soft hidden sm:table-cell tabular">
                        {dataset.year_from}–{dataset.year_to}
                      </td>
                      <td className="py-3 px-4 text-ink-soft hidden md:table-cell tabular">
                        {dataset.stats?.kept ?? dataset.max_papers}
                      </td>
                      <td className="py-3 px-4 text-ink-soft">
                        <StatusDot status={dataset.status} />
                      </td>
                      <td className="py-3 px-4 text-right">
                        {dataset.status === 'done' && (
                          <Link
                            to={`/datasets/${dataset.id}`}
                            className="text-water hover:underline text-sm"
                          >
                            Open
                          </Link>
                        )}
                      </td>
                    </tr>
                    {/* Progress row — only shown when active */}
                    {(dataset.status === 'running' || dataset.status === 'queued' || dataset.status === 'failed') && (
                      <tr key={`${dataset.id}-progress`} className="border-b border-line/50 bg-shoal/30">
                        <ProgressLine dataset={dataset} />
                      </tr>
                    )}
                  </Fragment>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
