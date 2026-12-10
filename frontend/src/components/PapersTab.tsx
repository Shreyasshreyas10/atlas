import { useQuery } from '@tanstack/react-query'
import {
  AlertCircle,
  BookOpen,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  Loader2,
  Search,
  Tag,
  User,
  X,
} from 'lucide-react'
import { Fragment, useState } from 'react'
import { listDatasetPapers, type Paper } from '../api/datasets'
import { PaperDetailDrawer } from './PaperDetailDrawer'

interface PapersTabProps {
  datasetId: number
  ready: boolean
  status: string
  filterClusterId?: number
  onClearClusterFilter?: () => void
}

export function PapersTab({
  datasetId,
  ready,
  status,
  filterClusterId,
  onClearClusterFilter,
}: PapersTabProps) {
  const [page, setPage] = useState(1)
  const [pageSize] = useState(25)
  const [q, setQ] = useState('')
  const [search, setSearch] = useState('')
  const [sortBy, setSortBy] = useState<'cited_by_count' | 'year' | 'title'>('cited_by_count')
  const [openId, setOpenId] = useState<string | null>(null)
  const [drawerPaper, setDrawerPaper] = useState<Paper | null>(null)

  const papersQuery = useQuery({
    queryKey: ['dataset-papers', datasetId, page, pageSize, search, sortBy, filterClusterId],
    queryFn: () =>
      listDatasetPapers(datasetId, {
        page,
        page_size: pageSize,
        q: search || undefined,
        sort: sortBy,
        cluster_id: filterClusterId,
      }),
    enabled: Number.isFinite(datasetId) && ready,
  })

  if (!ready && status !== 'failed') {
    return (
      <div className="rounded-xl border border-dashed border-slate-800 p-8 text-center bg-slate-900/30">
        <Loader2 className="mx-auto h-7 w-7 text-indigo-400 animate-spin" />
        <p className="mt-3 text-sm font-medium text-slate-300">
          Pipeline is currently collecting, embedding, and clustering papers…
        </p>
        <p className="mt-1 text-xs text-slate-500">
          The papers table will automatically load once processing completes.
        </p>
      </div>
    )
  }

  return (
    <div className="space-y-4">
      {/* Search and Sort Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-800 bg-slate-900/60 p-3">
        <form
          className="flex flex-1 items-center gap-2 max-w-md"
          onSubmit={(e) => {
            e.preventDefault()
            setPage(1)
            setSearch(q.trim())
          }}
        >
          <div className="relative flex-1">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
            <input
              id="search-papers-input"
              className="w-full rounded-lg border border-slate-700/80 bg-slate-950/70 pl-9 pr-3 py-2 text-xs text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              placeholder="Search title, abstract, or keywords…"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          <button
            type="submit"
            className="rounded-lg bg-slate-800 px-3.5 py-2 text-xs font-medium text-slate-200 hover:bg-slate-700 transition-colors border border-slate-700 cursor-pointer"
          >
            Search
          </button>
          {search && (
            <button
              type="button"
              className="text-xs text-slate-400 hover:text-white cursor-pointer"
              onClick={() => {
                setQ('')
                setSearch('')
                setPage(1)
              }}
            >
              Clear
            </button>
          )}
        </form>

        {/* Cluster filter indicator if active */}
        {filterClusterId !== undefined && (
          <div className="flex items-center gap-2 rounded-lg bg-indigo-500/15 border border-indigo-500/30 px-3 py-1.5 text-xs text-indigo-300">
            <span>Filtered by Cluster ID #{filterClusterId}</span>
            <button
              type="button"
              onClick={onClearClusterFilter}
              className="rounded p-0.5 hover:bg-indigo-500/20 text-indigo-200 hover:text-white cursor-pointer"
              title="Clear cluster filter"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Sort selector */}
        <div className="flex items-center gap-2 text-xs text-slate-400">
          <span>Sort by:</span>
          <div className="flex rounded-lg border border-slate-800 bg-slate-950/60 p-0.5">
            {(['cited_by_count', 'year', 'title'] as const).map((s) => (
              <button
                key={s}
                type="button"
                onClick={() => { setSortBy(s); setPage(1) }}
                className={`px-2.5 py-1 rounded-md transition-colors capitalize ${
                  sortBy === s ? 'bg-indigo-600 text-white font-medium' : 'text-slate-400 hover:text-white'
                }`}
              >
                {s === 'cited_by_count' ? 'Citations' : s}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Loading indicator */}
      {papersQuery.isLoading && (
        <div className="space-y-2">
          {[1, 2, 3, 4, 5].map((i) => (
            <div
              key={i}
              className="h-16 animate-pulse rounded-xl border border-slate-800 bg-slate-900/50"
            />
          ))}
        </div>
      )}

      {/* Error indicator */}
      {papersQuery.isError && (
        <div className="flex items-center gap-2 rounded-xl bg-rose-950/40 border border-rose-800 p-4 text-sm text-rose-300">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-400" />
          <span>
            {papersQuery.error instanceof Error
              ? papersQuery.error.message
              : 'Failed to load papers.'}
          </span>
        </div>
      )}

      {/* Empty state */}
      {papersQuery.data && papersQuery.data.items.length === 0 && (
        <div className="rounded-2xl border border-dashed border-slate-800 p-10 text-center">
          <FileText className="mx-auto h-8 w-8 text-slate-600" />
          <p className="mt-2 text-sm font-medium text-slate-300">
            No papers found matching your query
          </p>
          <p className="mt-1 text-xs text-slate-500">
            Try adjusting your search terms or clearing the filter.
          </p>
        </div>
      )}

      {/* Papers Table */}
      {papersQuery.data && papersQuery.data.items.length > 0 && (
        <div className="overflow-hidden rounded-2xl border border-slate-800 bg-slate-900/50 shadow-xl shadow-black/20">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 bg-slate-950/80 text-[11px] uppercase tracking-wider text-slate-400">
                <tr>
                  <th className="py-3.5 pl-4 pr-3">Title</th>
                  <th className="px-3 py-3.5 w-20">Year</th>
                  <th className="px-3 py-3.5 w-24">Citations</th>
                  <th className="px-3 py-3.5 w-32">Venue</th>
                  <th className="px-3 py-3.5 w-28">Source</th>
                  <th className="py-3.5 pl-3 pr-4 w-12 text-center" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {papersQuery.data.items.map((paper) => {
                  const isOpen = openId === paper.id
                  return (
                    <Fragment key={paper.id}>
                      <tr
                        onClick={() => setOpenId(isOpen ? null : paper.id)}
                        className={`cursor-pointer transition-colors ${
                          isOpen
                            ? 'bg-slate-800/60'
                            : 'hover:bg-slate-800/40 bg-slate-900/30'
                        }`}
                      >
                        <td className="py-3.5 pl-4 pr-3">
                          <div className="font-medium text-slate-100 leading-snug">
                            {paper.title}
                          </div>
                          {paper.authors && paper.authors.length > 0 && (
                            <div className="mt-1 text-[11px] text-slate-400 flex items-center gap-1 line-clamp-1">
                              <User className="h-3 w-3 shrink-0 text-slate-500" />
                              <span>{paper.authors.slice(0, 4).join(', ')}</span>
                              {paper.authors.length > 4 && <span>et al.</span>}
                            </div>
                          )}
                        </td>
                        <td className="px-3 py-3.5 text-slate-300 font-mono">
                          {paper.year ?? '—'}
                        </td>
                        <td className="px-3 py-3.5 text-slate-300 font-mono">
                          <span className="rounded bg-slate-800/80 px-2 py-0.5 border border-slate-700/50">
                            {paper.cited_by_count}
                          </span>
                        </td>
                        <td className="px-3 py-3.5 text-slate-400 truncate max-w-[130px]">
                          {paper.venue || '—'}
                        </td>
                        <td className="px-3 py-3.5">
                          <span
                            className={`inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-wide border ${
                              paper.source === 'openalex'
                                ? 'bg-indigo-500/10 text-indigo-400 border-indigo-500/30'
                                : 'bg-emerald-500/10 text-emerald-400 border-emerald-500/30'
                            }`}
                          >
                            {paper.source}
                          </span>
                        </td>
                        <td className="py-3.5 pl-3 pr-4 text-center">
                          <div className="flex items-center justify-center gap-2">
                            <button
                              type="button"
                              onClick={(e) => {
                                e.stopPropagation()
                                setDrawerPaper(paper)
                              }}
                              className="rounded bg-indigo-600/20 hover:bg-indigo-600/40 text-indigo-300 border border-indigo-500/30 px-2 py-0.5 text-[11px] font-medium transition-colors"
                              title="Open paper detail drawer with related papers and citing works"
                            >
                              Drawer
                            </button>
                            <span className="text-slate-400">
                              {isOpen ? (
                                <ChevronUp className="h-4 w-4 inline" />
                              ) : (
                                <ChevronDown className="h-4 w-4 inline" />
                              )}
                            </span>
                          </div>
                        </td>
                      </tr>

                      {isOpen && (
                        <tr className="bg-slate-950/70 border-b border-slate-800/80">
                          <td colSpan={6} className="p-5">
                            <div className="space-y-3">
                              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800/60 pb-2">
                                <div className="text-xs font-semibold text-slate-300">
                                  {paper.primary_topic && (
                                    <span className="text-indigo-400 mr-2">
                                      Topic: {paper.primary_topic}
                                    </span>
                                  )}
                                  {paper.cluster_id !== null && paper.cluster_id !== undefined && (
                                    <span className="rounded bg-slate-800 px-2 py-0.5 text-[10px] text-slate-300 border border-slate-700">
                                      Cluster #{paper.cluster_id}
                                    </span>
                                  )}
                                </div>
                                <div className="flex items-center gap-3 text-xs">
                                  {paper.doi && (
                                    <a
                                      href={`https://doi.org/${paper.doi}`}
                                      target="_blank"
                                      rel="noreferrer"
                                      className="inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200 hover:underline"
                                      onClick={(e) => e.stopPropagation()}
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
                                      className="inline-flex items-center gap-1 text-indigo-300 hover:text-indigo-200 hover:underline"
                                      onClick={(e) => e.stopPropagation()}
                                    >
                                      <span>Direct Link</span>
                                      <ExternalLink className="h-3 w-3" />
                                    </a>
                                  )}
                                </div>
                              </div>

                              <div>
                                <div className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-1.5 flex items-center gap-1.5">
                                  <BookOpen className="h-3.5 w-3.5 text-indigo-400" />
                                  <span>Reconstructed Abstract</span>
                                </div>
                                <p className="text-sm leading-relaxed text-slate-200 whitespace-pre-wrap bg-slate-900/60 p-4 rounded-lg border border-slate-800">
                                  {paper.abstract}
                                </p>
                              </div>

                              {paper.keywords && paper.keywords.length > 0 && (
                                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                                  <Tag className="h-3.5 w-3.5 text-slate-500 mr-1" />
                                  {paper.keywords.map((kw, i) => (
                                    <span
                                      key={i}
                                      className="rounded-full bg-slate-800/80 px-2.5 py-0.5 text-[11px] text-slate-300 border border-slate-700/60"
                                    >
                                      {kw}
                                    </span>
                                  ))}
                                </div>
                              )}
                            </div>
                          </td>
                        </tr>
                      )}
                    </Fragment>
                  )
                })}
              </tbody>
            </table>
          </div>

          {/* Pagination Footer */}
          {papersQuery.data && papersQuery.data.total > 0 && (
            <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 bg-slate-950/60 px-4 py-3 text-xs text-slate-400">
              <div>
                Showing {(page - 1) * pageSize + 1} to{' '}
                {Math.min(page * pageSize, papersQuery.data.total)} of{' '}
                <span className="font-semibold text-white font-mono">
                  {papersQuery.data.total}
                </span>{' '}
                papers
              </div>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => Math.max(1, p - 1))}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-40 transition-colors cursor-pointer"
                >
                  Previous
                </button>
                <span className="font-mono text-slate-300 px-2">
                  Page {page} of {Math.ceil(papersQuery.data.total / pageSize)}
                </span>
                <button
                  type="button"
                  disabled={page * pageSize >= papersQuery.data.total}
                  onClick={() => setPage((p) => p + 1)}
                  className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1.5 font-medium text-slate-200 hover:bg-slate-700 disabled:opacity-40 transition-colors cursor-pointer"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}

      <PaperDetailDrawer
        paper={drawerPaper}
        datasetId={datasetId}
        onClose={() => setDrawerPaper(null)}
        onSelectPaper={(p) => setDrawerPaper(p)}
      />
    </div>
  )
}
