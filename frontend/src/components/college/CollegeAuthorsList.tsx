import { Award, BookOpen, Calendar, ChevronLeft, ChevronRight, Flame, Search, Tag, User } from 'lucide-react'
import { useState } from 'react'
import type { CollegeAuthorItem, CollegeDepartmentItem } from '../../api/college'

interface Props {
  authors: CollegeAuthorItem[]
  departments: CollegeDepartmentItem[]
  onSelectAuthor: (authorName: string) => void
  onSelectDepartment: (deptName: string) => void
  onSelectDepartmentRoadmap?: (deptName: string) => void
}

type SortField = 'works' | 'citations' | 'h_index' | 'recent_year' | 'name'

export function CollegeAuthorsList({
  authors,
  departments,
  onSelectAuthor,
  onSelectDepartment,
  onSelectDepartmentRoadmap,
}: Props) {
  const [searchTerm, setSearchTerm] = useState('')
  const [selectedDeptFilter, setSelectedDeptFilter] = useState<string>('')
  const [sortField, setSortField] = useState<SortField>('works')
  const [page, setPage] = useState(1)
  const pageSize = 20

  const filtered = authors
    .filter((a) => {
      const matchSearch =
        a.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        a.departments.some((d) => d.toLowerCase().includes(searchTerm.toLowerCase()))
      const matchDept = selectedDeptFilter ? a.departments.includes(selectedDeptFilter) : true
      return matchSearch && matchDept
    })
    .sort((a, b) => {
      if (sortField === 'works') return b.works_count - a.works_count
      if (sortField === 'citations') return b.citations_count - a.citations_count
      if (sortField === 'h_index') return (b.h_index ?? 0) - (a.h_index ?? 0)
      if (sortField === 'recent_year') return (b.recent_year ?? 0) - (a.recent_year ?? 0)
      if (sortField === 'name') return a.name.localeCompare(b.name)
      return 0
    })

  const totalPages = Math.max(1, Math.ceil(filtered.length / pageSize))
  const displayedAuthors = filtered.slice((page - 1) * pageSize, page * pageSize)

  return (
    <div className="space-y-6">
      {/* Department Cards Overview */}
      {departments.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-sm font-bold text-white flex items-center gap-2">
            <BookOpen className="h-4 w-4 text-purple-400" />
            <span>Active Academic Departments ({departments.length})</span>
          </h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 gap-3">
            {departments.map((dept) => (
              <div
                key={dept.name}
                className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 space-y-2 hover:border-slate-700/80 transition-all flex flex-col justify-between"
              >
                <div>
                  <h4 className="text-xs font-bold text-purple-300 leading-snug">
                    {dept.name.replace('Department of ', '')}
                  </h4>
                  <div className="flex items-center gap-2 text-[11px] text-slate-400 mt-1">
                    <span className="font-mono text-white font-semibold">{dept.works_count} works</span>
                    <span>•</span>
                    <span>{dept.authors_count} faculty</span>
                    <span>•</span>
                    <span>{dept.citations_count.toLocaleString()} citations</span>
                  </div>
                </div>

                <div className="flex gap-2 pt-1">
                  <button
                    type="button"
                    onClick={() => onSelectDepartment(dept.name)}
                    className="flex-1 rounded-xl border border-purple-500/30 bg-purple-950/40 hover:bg-purple-900/50 py-1 text-[11px] font-semibold text-purple-300 transition-colors cursor-pointer text-center"
                  >
                    Papers →
                  </button>
                  {onSelectDepartmentRoadmap && (
                    <button
                      type="button"
                      onClick={() => onSelectDepartmentRoadmap(dept.name)}
                      className="flex-1 rounded-xl border border-emerald-500/30 bg-emerald-950/40 hover:bg-emerald-900/50 py-1 text-[11px] font-semibold text-emerald-300 transition-colors cursor-pointer text-center"
                    >
                      Roadmap →
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Authors Directory */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm font-bold text-white flex items-center gap-2">
              <User className="h-4 w-4 text-indigo-400" />
              <span>All Verified Authors of this College ({authors.length})</span>
            </h3>
            <p className="text-[11px] text-slate-400 mt-0.5">
              Showing {filtered.length} matching faculty across verified department affiliations
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Search */}
            <div className="relative min-w-[200px]">
              <Search className="absolute left-3 top-2.5 h-3.5 w-3.5 text-slate-500" />
              <input
                type="text"
                value={searchTerm}
                onChange={(e) => { setSearchTerm(e.target.value); setPage(1); }}
                placeholder="Search faculty by name..."
                className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 pl-8 pr-3 py-1.5 text-xs text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>

            {/* Department Filter */}
            <select
              value={selectedDeptFilter}
              onChange={(e) => { setSelectedDeptFilter(e.target.value); setPage(1); }}
              className="rounded-xl border border-slate-700/80 bg-slate-950/80 px-2.5 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.name} value={d.name}>
                  {d.name.replace('Department of ', '')}
                </option>
              ))}
            </select>

            {/* Sort Filter */}
            <select
              value={sortField}
              onChange={(e) => { setSortField(e.target.value as SortField); setPage(1); }}
              className="rounded-xl border border-slate-700/80 bg-slate-950/80 px-2.5 py-1.5 text-xs text-slate-200 focus:border-indigo-500 focus:outline-none"
            >
              <option value="works">Sort by Works</option>
              <option value="citations">Sort by Citations</option>
              <option value="h_index">Sort by h-Index</option>
              <option value="recent_year">Sort by Active Year</option>
              <option value="name">Sort by Name (A-Z)</option>
            </select>
          </div>
        </div>

        {filtered.length === 0 && (
          <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-xs text-slate-400">
            No authors found matching filters.
          </div>
        )}

        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {displayedAuthors.map((author) => (
            <div
              key={author.name}
              className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 hover:border-slate-700/80 transition-all flex flex-col justify-between space-y-3"
            >
              <div className="space-y-1.5">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h4 className="text-sm font-bold text-white">{author.name}</h4>
                    {author.departments.length > 0 && (
                      <p className="text-xs text-purple-300 font-medium">
                        {author.departments.map((d) => d.replace('Department of ', '')).join(', ')}
                      </p>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    {author.h_index !== undefined && author.h_index > 0 && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-amber-500/20 text-amber-300 border border-amber-500/30 text-[10px] font-mono font-bold">
                        <Flame className="h-3 w-3" /> h={author.h_index}
                      </span>
                    )}
                    {author.recent_year && (
                      <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-800 text-[10px] text-slate-400 font-mono">
                        <Calendar className="h-3 w-3" /> {author.recent_year}
                      </span>
                    )}
                  </div>
                </div>

                <div className="flex items-center gap-3 text-xs text-slate-400 pt-0.5">
                  <span className="font-mono font-semibold text-indigo-300">
                    {author.works_count} {author.works_count === 1 ? 'work' : 'works'}
                  </span>
                  <span>•</span>
                  <span className="flex items-center gap-1 font-mono text-amber-300 font-semibold">
                    <Award className="h-3 w-3 text-amber-400" />
                    {author.citations_count.toLocaleString()} citations
                  </span>
                  {author.avg_citations !== undefined && author.avg_citations > 0 && (
                    <>
                      <span>•</span>
                      <span className="font-mono text-slate-400 text-[11px]">
                        ~{author.avg_citations} cit/paper
                      </span>
                    </>
                  )}
                </div>

                {author.top_topics.length > 0 && (
                  <div className="flex flex-wrap items-center gap-1 pt-1">
                    {author.top_topics.slice(0, 3).map((t, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-slate-950/60 border border-slate-800 text-[10px] text-slate-300"
                      >
                        <Tag className="h-2.5 w-2.5 text-indigo-400" />
                        {t}
                      </span>
                    ))}
                  </div>
                )}
              </div>

              <button
                type="button"
                onClick={() => onSelectAuthor(author.name)}
                className="w-full rounded-xl border border-indigo-500/30 bg-indigo-950/40 hover:bg-indigo-900/50 py-1.5 text-xs font-semibold text-indigo-300 transition-colors cursor-pointer text-center"
              >
                View Publications by {author.name} →
              </button>
            </div>
          ))}
        </div>

        {/* Authors Pagination */}
        {totalPages > 1 && (
          <div className="flex items-center justify-between pt-3 text-xs text-slate-400">
            <span>
              Page {page} of {totalPages} ({filtered.length} total authors)
            </span>
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-slate-300 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                <ChevronLeft className="h-3.5 w-3.5" /> Prev
              </button>
              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() => setPage((p) => p + 1)}
                className="flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-800 px-3 py-1 text-slate-300 disabled:opacity-40 cursor-pointer disabled:cursor-not-allowed"
              >
                Next <ChevronRight className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
