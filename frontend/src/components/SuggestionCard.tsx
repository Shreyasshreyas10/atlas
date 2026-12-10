import { ArrowUpRight, Check, Lightbulb, MapPin, X } from 'lucide-react'
import type { TopicSuggestion } from '../api/suggestions'

type Props = {
  suggestion: TopicSuggestion
  rank: number
  onShowMap: (suggestion: TopicSuggestion) => void
  onGenerateIdeas: (suggestionId: number) => void
  onStatus: (id: number, status: 'shortlisted' | 'dismissed') => void
  busy?: boolean
}

function ScoreBar({ label, score, detail }: { label: string; score: number; detail: string }) {
  const width = Math.max(0, Math.min(100, score * 100))
  return (
    <div className="space-y-1">
      <div className="flex justify-between gap-3 text-xs">
        <span className="text-ink-soft">{label}</span>
        <span className="tabular font-medium text-ink">{detail} <span className="text-ink-soft">· rank {score.toFixed(2)}</span></span>
      </div>
      <div className="h-1.5 overflow-hidden rounded bg-line/60">
        <div className="h-full rounded bg-water" style={{ width: `${width}%` }} />
      </div>
    </div>
  )
}

export function SuggestionCard({ suggestion, rank, onShowMap, onGenerateIdeas, onStatus, busy = false }: Props) {
  const scores = suggestion.score_breakdown
  const opportunityDetail = `${scores.opportunity_raw.toFixed(2)} raw · weight ${(scores.weights.opportunity * 100).toFixed(0)}%`
  const momentumDetail = `${(scores.momentum_raw * 100).toFixed(1)}% slope · weight ${(scores.weights.momentum * 100).toFixed(0)}%`
  const literatureDetail = `${scores.recent_papers} papers in the last 3 years · weight ${(scores.weights.literature_base * 100).toFixed(0)}%`
  const fitDetail = `${scores.fit_raw === null ? 'default 0.50' : `cosine ${scores.fit_raw.toFixed(2)}`} · weight ${(scores.weights.fit * 100).toFixed(0)}%`
  return (
    <article className="rounded border border-line bg-paper-raised p-5 space-y-4">
      <header className="flex flex-wrap items-start justify-between gap-3 border-b border-line pb-3">
        <div className="flex min-w-0 items-start gap-3">
          <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded border border-mark/30 bg-mark/8 text-sm font-medium text-mark">{rank}</span>
          <div>
            <h3 className="text-base font-medium text-ink" style={{ fontFamily: "'Newsreader', Georgia, serif" }}>{suggestion.title}</h3>
            <p className="mt-1 text-xs text-ink-soft">{suggestion.source_type.replaceAll('_', ' ')} · score {suggestion.score.toFixed(2)}</p>
          </div>
        </div>
        {suggestion.status === 'shortlisted' && <span className="rounded border border-water/30 bg-water/5 px-2 py-1 text-xs text-water">Shortlisted</span>}
      </header>

      <p className="text-sm leading-relaxed text-ink">{suggestion.pitch}</p>
      {(suggestion.outcome || suggestion.effort) && (
        <p className="text-xs text-ink-soft">Your target: {[suggestion.outcome, suggestion.effort].filter(Boolean).join(' · ')}</p>
      )}

      <section className="rounded border border-line bg-paper p-4 space-y-3" aria-label="Why this stands out">
        <h4 className="text-sm font-medium text-ink">Why this stands out</h4>
        <ScoreBar label="Opportunity" score={scores.opportunity} detail={opportunityDetail} />
        <ScoreBar label="Momentum" score={scores.momentum} detail={momentumDetail} />
        <ScoreBar label="Literature base" score={scores.literature_base} detail={literatureDetail} />
        <ScoreBar label="Fit" score={scores.fit} detail={fitDetail} />
        <p className="text-xs leading-relaxed text-ink-soft">{suggestion.why_now}</p>
      </section>

      <section>
        <h4 className="text-xs font-medium text-ink">First steps</h4>
        <ol className="mt-1 list-decimal space-y-1 pl-5 text-sm text-ink-soft">
          {suggestion.first_steps.slice(0, 3).map((step, index) => <li key={`${index}-${step}`}>{step}</li>)}
        </ol>
      </section>

      <section className="flex flex-wrap items-start gap-2 text-sm">
        <span className="rounded border border-line px-2 py-1 text-ink-soft">Difficulty estimate: <strong className="capitalize text-ink">{suggestion.difficulty}</strong></span>
        <span className="flex-1 min-w-[16rem] text-xs leading-relaxed text-ink-soft">{suggestion.difficulty_reason}</span>
      </section>
      {suggestion.risks.length > 0 && <p className="text-xs text-ink-soft"><strong className="text-ink">Risks:</strong> {suggestion.risks.join(' · ')}</p>}

      <section>
        <h4 className="text-xs font-medium text-ink">Supporting papers</h4>
        <ul className="mt-1 space-y-1">
          {suggestion.supporting_papers.map((paper) => {
            const href = paper.doi ? `https://doi.org/${paper.doi}` : paper.url
            return <li key={paper.id} className="text-sm">
              {href ? <a href={href} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-water hover:underline">{paper.title}<ArrowUpRight className="h-3 w-3" /></a> : <span className="text-water">{paper.title}</span>}
              <span className="ml-2 text-xs text-ink-soft">({paper.year ?? 'n.d.'})</span>
            </li>
          })}
        </ul>
      </section>

      <footer className="flex flex-wrap gap-2 border-t border-line pt-3">
        <button type="button" onClick={() => onShowMap(suggestion)} className="inline-flex items-center gap-1.5 rounded border border-line px-3 py-1.5 text-xs text-ink-soft hover:border-mark/60 hover:text-mark cursor-pointer"><MapPin className="h-3.5 w-3.5" />Show on map</button>
        <button type="button" onClick={() => onGenerateIdeas(suggestion.id)} disabled={busy} className="inline-flex items-center gap-1.5 rounded border border-mark/30 bg-mark/5 px-3 py-1.5 text-xs text-mark hover:bg-mark/10 disabled:opacity-50 cursor-pointer"><Lightbulb className="h-3.5 w-3.5" />Generate ideas</button>
        <button type="button" onClick={() => onStatus(suggestion.id, 'shortlisted')} disabled={busy || suggestion.status === 'shortlisted'} className="inline-flex items-center gap-1.5 rounded border border-water/30 px-3 py-1.5 text-xs text-water hover:bg-water/5 disabled:opacity-50 cursor-pointer"><Check className="h-3.5 w-3.5" />{suggestion.status === 'shortlisted' ? 'Shortlisted' : 'Shortlist'}</button>
        <button type="button" onClick={() => onStatus(suggestion.id, 'dismissed')} disabled={busy} className="inline-flex items-center gap-1.5 rounded border border-line px-3 py-1.5 text-xs text-ink-soft hover:text-mark disabled:opacity-50 cursor-pointer"><X className="h-3.5 w-3.5" />Dismiss</button>
      </footer>
    </article>
  )
}
