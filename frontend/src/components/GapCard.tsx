import { ChevronDown, ChevronUp, GitBranch, Layers, Lightbulb, Sparkles } from 'lucide-react'
import { useState } from 'react'
import type { GapItem } from '../api/datasets'

interface GapCardProps {
  gap: GapItem
  rank: number
  onFilterCluster?: (clusterId: number) => void
  onGenerateIdeas?: (gapId: number) => void
}

export function GapCard({ gap, rank, onFilterCluster, onGenerateIdeas }: GapCardProps) {
  const [expanded, setExpanded] = useState(false)
  const { evidence } = gap
  const clusterA = evidence.cluster_a
  const clusterB = evidence.cluster_b

  return (
    <div className="rounded border border-line bg-paper-raised p-5">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-4">
        <div className="flex items-start gap-3">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-mark/30 bg-mark/8 text-sm font-medium text-mark tabular">
            {rank}
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-sm font-medium text-ink">{clusterA.label}</span>
              <span className="text-xs text-ink-soft px-1.5 py-0.5 rounded border border-line bg-paper">↔</span>
              <span className="text-sm font-medium text-ink">{clusterB.label}</span>
            </div>
            <div className="mt-1 flex flex-wrap items-center gap-3 text-xs text-ink-soft">
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-water inline-block" />
                Topic {clusterA.idx + 1} ({clusterA.size} papers, {clusterA.trend})
              </span>
              <span>·</span>
              <span className="inline-flex items-center gap-1">
                <span className="h-2 w-2 rounded-full bg-fading inline-block" />
                Topic {clusterB.idx + 1} ({clusterB.size} papers, {clusterB.trend})
              </span>
            </div>
          </div>
        </div>

        <div className="text-right">
          <div className="text-xs text-ink-soft">Gap score</div>
          <div className="tabular text-base font-medium text-ink">{gap.score.toFixed(2)}</div>
        </div>
      </div>

      {/* Explanation */}
      <div className="mt-4 rounded border border-line bg-paper p-3.5 text-sm leading-relaxed text-ink">
        <div className="flex items-start gap-2">
          <Sparkles className="mt-0.5 h-4 w-4 shrink-0 text-mark" aria-hidden />
          <div>{evidence.explanation}</div>
        </div>
      </div>

      {/* Metrics */}
      <div className="mt-4 grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
        {[
          { label: 'Topic A (N)', value: clusterA.n_papers, sub: `${clusterA.recent_papers} recent` },
          { label: 'Topic B (M)', value: clusterB.n_papers, sub: `${clusterB.recent_papers} recent` },
          { label: 'Expected overlap', value: gap.expected.toFixed(2), sub: 'E = (N × M)/total' },
          { label: 'Observed overlap', value: gap.observed.toFixed(2), sub: '∑ min(m_A, m_B)' },
          { label: 'Similarity', value: `${(gap.similarity * 100).toFixed(1)}%`, sub: gap.similarity.toFixed(2) },
          { label: 'Under-explored', value: gap.observed > 0 ? `${(gap.expected / gap.observed).toFixed(1)}×` : `>${(gap.expected + 1).toFixed(0)}×`, sub: 'gap ratio' },
        ].map((m) => (
          <div key={m.label} className="rounded border border-line bg-paper p-2.5">
            <div className="text-xs text-ink-soft">{m.label}</div>
            <div className="tabular text-sm font-medium text-ink mt-0.5">{m.value}</div>
            <div className="text-xs text-ink-soft/60">{m.sub}</div>
          </div>
        ))}
      </div>

      {/* Bridge papers */}
      <div className="mt-4 rounded border border-line bg-paper p-3.5">
        <div className="flex items-center justify-between text-xs font-medium text-ink mb-2">
          <div className="flex items-center gap-1.5">
            <GitBranch className="h-3.5 w-3.5 text-ink-soft" aria-hidden />
            <span>Bridge papers ({evidence.bridge_papers.length})</span>
          </div>
          <span className="text-ink-soft">Highest joint membership min(m_A, m_B)</span>
        </div>

        {evidence.bridge_papers.length === 0 ? (
          <p className="text-sm italic text-ink-soft">
            No bridge papers found. This is a pure whitespace gap between the two topics.
          </p>
        ) : (
          <div className="space-y-1.5">
            {evidence.bridge_papers.map((p) => (
              <div
                key={p.id}
                className="flex items-center justify-between gap-3 rounded border border-line bg-paper-raised p-2 text-sm"
              >
                <div className="flex-1 truncate">
                  <span className="font-medium text-ink">{p.title}</span>
                  <span className="ml-2 text-xs text-ink-soft">
                    ({p.year ?? '—'}, {p.cited_by_count} citations)
                  </span>
                </div>
                {p.bridge_score != null && (
                  <span
                    className="shrink-0 tabular text-xs text-water border border-water/30 bg-water/5 px-1.5 py-0.5 rounded"
                    title="Joint membership min(m_A, m_B)"
                  >
                    {(p.bridge_score * 100).toFixed(0)}%
                  </span>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Footer actions */}
      <div className="mt-3 flex items-center justify-between pt-2 border-t border-line">
        <button
          type="button"
          onClick={() => setExpanded(!expanded)}
          className="inline-flex items-center gap-1.5 text-sm text-water hover:underline cursor-pointer"
        >
          {expanded ? <ChevronUp className="h-3.5 w-3.5" /> : <ChevronDown className="h-3.5 w-3.5" />}
          {expanded ? 'Hide cluster papers' : 'Show representative papers'}
        </button>

        <div className="flex items-center gap-2">
          {onFilterCluster && (
            <>
              <button
                type="button"
                onClick={() => onFilterCluster(clusterA.id)}
                className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer"
              >
                <Layers className="h-3 w-3" aria-hidden />
                Topic A papers
              </button>
              <button
                type="button"
                onClick={() => onFilterCluster(clusterB.id)}
                className="inline-flex items-center gap-1 rounded border border-line bg-paper px-2.5 py-1 text-xs text-ink-soft hover:text-water hover:border-water/60 transition-colors cursor-pointer"
              >
                <Layers className="h-3 w-3" aria-hidden />
                Topic B papers
              </button>
            </>
          )}
          <button
            type="button"
            onClick={() => { if (onGenerateIdeas) onGenerateIdeas(gap.id) }}
            className="inline-flex items-center gap-1 rounded border border-mark/30 bg-mark/8 px-2.5 py-1 text-xs font-medium text-mark hover:bg-mark/15 transition-colors cursor-pointer"
          >
            <Lightbulb className="h-3 w-3" aria-hidden />
            Generate ideas
          </button>
        </div>
      </div>

      {/* Expandable cluster papers */}
      {expanded && (
        <div className="mt-3 grid grid-cols-1 md:grid-cols-2 gap-3 pt-3 border-t border-line">
          {[
            { cluster: clusterA, papers: evidence.top_papers_a },
            { cluster: clusterB, papers: evidence.top_papers_b },
          ].map(({ cluster, papers }, side) => (
            <div key={side} className="rounded border border-line bg-paper p-3">
              <div className="text-xs font-medium text-ink mb-2 flex items-center justify-between">
                <span>Topic {cluster.idx + 1}: {cluster.label}</span>
                <span className="text-ink-soft">Most cited</span>
              </div>
              <div className="space-y-1.5">
                {papers.slice(0, 4).map((p) => (
                  <div key={p.id} className="text-sm text-ink border-b border-line/60 pb-1.5 last:border-0">
                    <div className="font-medium line-clamp-1">{p.title}</div>
                    <div className="text-xs text-ink-soft flex items-center gap-2 mt-0.5">
                      <span>{p.year ?? '—'}</span>
                      <span>·</span>
                      <span className="tabular">{p.cited_by_count} citations</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
