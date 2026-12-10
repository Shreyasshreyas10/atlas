import { useQuery } from '@tanstack/react-query'
import {
  BookOpen,
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FileText,
  Filter,
  Search,
  Tag,
  User,
  X,
} from 'lucide-react'
import { useState } from 'react'
import { getCollegePapers, type CollegePaperItem } from '../../api/college'

interface Props {
  reportId: number
  initialYear?: number | null
  initialDepartment?: string | null
  initialAuthor?: string | null
  initialTopic?: string | null
  onClearFilters?: () => void
}

export function CollegePapersExplorer({
  reportId,
  initialYear,
  initialDepartment,
  initialAuthor,
  initialTopic,
}: Props) {
  const [selectedYear, setSelectedYear] = useState<number | null>(initialYear ?? null)
  const [selectedDept, setSelectedDept] = useState<string>(initialDepartment ?? '')
  const [selectedAuthor, setSelectedAuthor] = useState<string>(initialAuthor ?? '')
  const [selectedTopic, setSelectedTopic] = useState<string>(initialTopic ?? '')
  const [searchQuery, setSearchQuery] = useState('')
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(25)
  const [expandedPaperId, setExpandedPaperId] = useState<string | null>(null)

  const { data, isLoading, isError } = useQuery({
    queryKey: [
      'college-papers',
      reportId,
      selectedYear,
      selectedDept,
      selectedAuthor,
      selectedTopic,
      searchQuery,
      page,
      pageSize,
    ],
    queryFn: () =>
      getCollegePapers(reportId, {
        year: selectedYear ?? undefined,
        department: selectedDept || undefined,
        author: selectedAuthor || undefined,
        topic: selectedTopic || undefined,
        q: searchQuery || undefined,
        page,
        page_size: pageSize,
      }),
  })

  const handleResetFilters = () => {
    setSelectedYear(null)
    setSelectedDept('')
    setSelectedAuthor('')
    setSelectedTopic('')
    setSearchQuery('')
    setPage(1)
  }

  const hasActiveFilters = Boolean(
    selectedYear !== null || selectedDept || selectedAuthor || selectedTopic || searchQuery,
  )

  return (
    <div className="space-y-4">
      {/* Filters Bar */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-sm font-semibold text-white">
            <Filter className="h-4 w-4 text-indigo-400" />
            <span>Filter College Publications</span>
          </div>
          {hasActiveFilters && (
            <button
              type="button"
              onClick={handleResetFilters}
              className="flex items-center gap-1 text-xs text-rose-400 hover:text-rose-300 transition-colors cursor-pointer"
            >
              <X className="h-3.5 w-3.5" /> Clear All Filters
            </button>
          )}
        </div>

        {/* Search Input */}
        <div className="relative">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => {
              setSearchQuery(e.target.value)
              setPage(1)
            }}
            placeholder="Search within college papers by title or abstract keyword..."
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 pl-9 pr-4 py-2 text-xs text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        {/* Dropdowns Row */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
          {/* Department Selector */}
          <select
            value={selectedDept}
            onChange={(e) => {
              setSelectedDept(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700/80 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Departments</option>
            {data?.available_departments.map((d) => (
              <option key={d} value={d}>
                {d.replace('Department of ', '')}
              </option>
            ))}
          </select>

          {/* Author Selector */}
          <select
            value={selectedAuthor}
            onChange={(e) => {
              setSelectedAuthor(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700/80 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Authors</option>
            {data?.available_authors.map((a) => (
              <option key={a} value={a}>
                {a}
              </option>
            ))}
          </select>

          {/* Topic Selector */}
          <select
            value={selectedTopic}
            onChange={(e) => {
              setSelectedTopic(e.target.value)
              setPage(1)
            }}
            className="rounded-xl border border-slate-700/80 bg-slate-950/80 px-3 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">All Topics</option>
            {data?.available_topics.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>
        </div>

        {/* Year Pills Bar */}
        {data?.available_years && data.available_years.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1">
            <span className="text-[11px] font-medium text-slate-400 mr-1">Publication Year:</span>
            <button
              type="button"
              onClick={() => {
                setSelectedYear(null)
                setPage(1)
              }}
              className={`px-2.5 py-0.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                selectedYear === null
                  ? 'bg-indigo-600 text-white shadow-sm'
                  : 'bg-slate-800/80 text-slate-400 hover:text-slate-200'
              }`}
            >
              All Years
            </button>
            {data.available_years.map((y) => (
              <button
                key={y}
                type="button"
                onClick={() => {
                  setSelectedYear(y)
                  setPage(1)
                }}
                className={`px-2.5 py-0.5 rounded-lg text-xs font-medium transition-colors cursor-pointer ${
                  selectedYear === y
                    ? 'bg-indigo-600 text-white shadow-sm'
                    : 'bg-slate-800/80 text-slate-400 hover:text-slate-200'
                }`}
              >
                {y}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Results Count Header */}
      <div className="flex items-center justify-between text-xs text-slate-400 px-1">
        <span>
          Showing <strong className="text-white">{data?.papers.length ?? 0}</strong> of{' '}
          <strong className="text-white">{data?.total ?? 0}</strong> indexed papers
          {selectedYear && ` published in ${selectedYear}`}
          {selectedDept && ` • ${selectedDept}`}
          {selectedAuthor && ` • Author: ${selectedAuthor}`}
          {selectedTopic && ` • Topic: ${selectedTopic}`}
        </span>
      </div>

      {/* Loading & Empty States */}
      {isLoading && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-xs text-slate-400">
          Loading indexed college papers...
        </div>
      )}

      {isError && (
        <div className="rounded-2xl border border-rose-900/60 bg-rose-950/30 p-4 text-xs text-rose-300">
          Failed to load papers. Please try again.
        </div>
      )}

      {!isLoading && data?.papers.length === 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/30 p-8 text-center text-xs text-slate-400">
          No papers found matching the selected filters.
        </div>
      )}

      {/* Papers List */}
      <div className="space-y-3">
        {data?.papers.map((p: CollegePaperItem) => {
          const isExpanded = expandedPaperId === p.id
          return (
            <div
              key={p.id}
              className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 hover:border-slate-700/80 transition-all space-y-2.5"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0 flex-1 space-y-1">
                  <h4 className="text-sm font-semibold text-white leading-snug">{p.title}</h4>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-slate-400">
                    {p.year && (
                      <span className="inline-block px-2 py-0.5 rounded-md bg-slate-800 text-slate-300 font-mono text-[11px]">
                        {p.year}
                      </span>
                    )}
                    {p.venue && <span className="italic text-slate-300 truncate max-w-md">{p.venue}</span>}
                    <span className="font-mono text-[11px] font-semibold text-indigo-400">
                      {p.citations.toLocaleString()} citations
                    </span>
                  </div>
                </div>

                <div className="flex items-center gap-2 shrink-0">
                  {p.doi && (
                    <a
                      href={`https://doi.org/${p.doi}`}
                      target="_blank"
                      rel="noreferrer"
                      className="text-slate-400 hover:text-indigo-400 transition-colors p-1"
                      title="Open DOI"
                    >
                      <ExternalLink className="h-4 w-4" />
                    </a>
                  )}
                  {p.abstract && (
                    <button
                      type="button"
                      onClick={() => setExpandedPaperId(isExpanded ? null : p.id)}
                      className="flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-2 py-1 text-[11px] text-slate-300 hover:text-white cursor-pointer"
                    >
                      <FileText className="h-3 w-3" />
                      {isExpanded ? 'Hide Abstract' : 'Abstract'}
                      {isExpanded ? <ChevronUp className="h-3 w-3" /> : <ChevronDown className="h-3 w-3" />}
                    </button>
                  )}
                </div>
              </div>

              {/* Authors List */}
              {p.authors.length > 0 && (
                <div className="flex flex-wrap items-center gap-1.5 text-xs text-slate-400">
                  <User className="h-3 w-3 text-slate-500 shrink-0" />
                  {p.authors.map((a, i) => (
                    <button
                      key={i}
                      type="button"
                      onClick={() => { setSelectedAuthor(a); setPage(1); }}
                      className="hover:text-indigo-300 hover:underline cursor-pointer"
                    >
                      {a}{i < p.authors.length - 1 ? ',' : ''}
                    </button>
                  ))}
                </div>
              )}

              {/* Department & Topic Tags */}
              <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                {p.departments.map((dept, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => { setSelectedDept(dept); setPage(1); }}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-purple-950/50 border border-purple-800/50 text-[10px] font-medium text-purple-300 hover:bg-purple-900/50 cursor-pointer"
                  >
                    <BookOpen className="h-2.5 w-2.5" />
                    {dept.replace('Department of ', '')}
                  </button>
                ))}
                {p.topics.slice(0, 3).map((t, i) => (
                  <button
                    key={i}
                    type="button"
                    onClick={() => { setSelectedTopic(t); setPage(1); }}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-950/40 border border-indigo-800/40 text-[10px] text-indigo-300 hover:bg-indigo-900/40 cursor-pointer"
                  >
                    <Tag className="h-2.5 w-2.5" />
                    {t}
                  </button>
                ))}
              </div>

              {/* Expandable Abstract */}
              {isExpanded && p.abstract && (
                <div className="rounded-xl border border-slate-800/80 bg-slate-950/70 p-3 text-xs text-slate-300 leading-relaxed mt-2 animate-fadeIn">
                  <strong className="text-slate-200 block mb-1">Abstract:</strong>
                  {p.abstract}
                </div>
              )}
            </div>
          )
        })}
      </div>

      {/* Pagination Controls */}
      {data && (
        <div className="flex flex-wrap items-center justify-between gap-3 pt-2 text-xs text-slate-400">
          <div className="flex items-center gap-2">
            <span>
              Showing {data.total === 0 ? 0 : (page - 1) * pageSize + 1}–{Math.min(page * pageSize, data.total)} of{' '}
              <strong className="text-white">{data.total.toLocaleString()}</strong> publications
            </span>
            <div className="flex items-center gap-1 ml-2">
              <span className="text-[11px] text-slate-500">Per page:</span>
              <select
                value={pageSize}
                onChange={(e) => {
                  setPageSize(Number(e.target.value))
                  setPage(1)
                }}
                className="rounded-lg border border-slate-700 bg-slate-900 px-2 py-0.5 text-xs text-slate-200"
              >
                <option value={20}>20</option>
                <option value={50}>50</option>
                <option value={100}>100</option>
                <option value={200}>200</option>
              </select>
            </div>
          </div>
          <div className="flex items-center gap-2">
            <span>Page {page} of {Math.max(1, Math.ceil(data.total / pageSize))}</span>
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-slate-300 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
            >
              Previous
            </button>
            <button
              type="button"
              disabled={page * pageSize >= data.total}
              onClick={() => setPage((p) => p + 1)}
              className="rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-slate-300 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
