import { BookOpen, Flame, Search, Tag, Users } from 'lucide-react'
import { useState } from 'react'
import type { CollegeTopicItem } from '../../api/college'

interface Props {
  topics: CollegeTopicItem[]
  onSelectTopic: (topicName: string) => void
}

export function CollegeTopicsExplorer({ topics, onSelectTopic }: Props) {
  const [searchTerm, setSearchTerm] = useState('')
  const [sortBy, setSortBy] = useState<'works' | 'citations' | 'recent'>('works')

  const filteredTopics = topics
    .filter((t) => t.name.toLowerCase().includes(searchTerm.toLowerCase()))
    .sort((a, b) => {
      if (sortBy === 'citations') return b.citations_count - a.citations_count
      if (sortBy === 'recent') return b.recent_works_count - a.recent_works_count
      return b.works_count - a.works_count
    })

  return (
    <div className="space-y-4">
      {/* Search & Sort Controls */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800 bg-slate-900/60 p-4">
        <div className="relative min-w-[260px] flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search all published topics..."
            className="w-full rounded-xl border border-slate-700/80 bg-slate-950/80 pl-9 pr-4 py-2 text-xs text-white placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>

        <div className="flex items-center gap-2">
          <span className="text-xs text-slate-400">Sort by:</span>
          <div className="flex rounded-xl border border-slate-700/80 bg-slate-950/80 p-0.5">
            <button
              type="button"
              onClick={() => setSortBy('works')}
              className={`px-3 py-1 text-xs font-medium rounded-lg transition-colors cursor-pointer ${
                sortBy === 'works' ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Publication Count
            </button>
            <button
              type="button"
              onClick={() => setSortBy('citations')}
              className={`px-3 py-1 text-xs font-medium rounded-lg transition-colors cursor-pointer ${
                sortBy === 'citations' ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Citations
            </button>
            <button
              type="button"
              onClick={() => setSortBy('recent')}
              className={`px-3 py-1 text-xs font-medium rounded-lg transition-colors cursor-pointer ${
                sortBy === 'recent' ? 'bg-indigo-600 text-white shadow-sm' : 'text-slate-400 hover:text-white'
              }`}
            >
              Recent Activity
            </button>
          </div>
        </div>
      </div>

      {/* Topics Summary Header */}
      <div className="flex items-center justify-between px-1 text-xs text-slate-400">
        <span>
          Showing <strong className="text-white">{filteredTopics.length}</strong> of{' '}
          <strong className="text-white">{topics.length}</strong> verified research topics
        </span>
      </div>

      {filteredTopics.length === 0 && (
        <div className="rounded-2xl border border-slate-800 bg-slate-900/40 p-8 text-center text-xs text-slate-400">
          No topics found matching &quot;{searchTerm}&quot;.
        </div>
      )}

      {/* Topics Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
        {filteredTopics.map((topic) => (
          <div
            key={topic.id}
            className="rounded-2xl border border-slate-800 bg-slate-900/60 p-4 hover:border-slate-700/80 transition-all flex flex-col justify-between space-y-3"
          >
            <div className="space-y-1.5">
              <div className="flex items-start justify-between gap-2">
                <h4 className="text-sm font-bold text-white flex items-center gap-1.5">
                  <Tag className="h-4 w-4 text-indigo-400 shrink-0" />
                  <span>{topic.name}</span>
                </h4>
                {topic.recent_works_count > 0 && (
                  <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-amber-500/10 border border-amber-500/30 text-[10px] font-semibold text-amber-300 shrink-0">
                    <Flame className="h-2.5 w-2.5" /> {topic.recent_works_count} recent
                  </span>
                )}
              </div>

              <div className="flex items-center gap-3 text-xs text-slate-400">
                <span className="font-mono text-indigo-300 font-semibold">
                  {topic.works_count} {topic.works_count === 1 ? 'work' : 'works'}
                </span>
                <span>•</span>
                <span className="font-mono text-slate-300">
                  {topic.citations_count.toLocaleString()} citations
                </span>
              </div>
            </div>

            {/* Active Faculty / Authors */}
            {topic.authors.length > 0 && (
              <div className="space-y-1 pt-1 border-t border-slate-800/60">
                <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                  <Users className="h-3 w-3 text-slate-500" />
                  <span>Key Faculty: {topic.authors.slice(0, 3).join(', ')}</span>
                </div>
                {topic.departments.length > 0 && (
                  <div className="flex items-center gap-1.5 text-[11px] text-slate-500">
                    <BookOpen className="h-3 w-3" />
                    <span>{topic.departments.map((d) => d.replace('Department of ', '')).join(', ')}</span>
                  </div>
                )}
              </div>
            )}

            <button
              type="button"
              onClick={() => onSelectTopic(topic.name)}
              className="w-full mt-2 rounded-xl border border-indigo-500/30 bg-indigo-950/40 hover:bg-indigo-900/50 py-1.5 text-xs font-semibold text-indigo-300 transition-colors cursor-pointer text-center"
            >
              Explore Published Papers in this Topic →
            </button>
          </div>
        ))}
      </div>
    </div>
  )
}
