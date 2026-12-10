import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, Download, Loader2, Sparkles } from 'lucide-react'
import { useState } from 'react'
import { createSuggestions, downloadSuggestionsPdf, listSuggestions, updateSuggestionStatus, type TopicSuggestion } from '../api/suggestions'
import { SuggestionCard } from './SuggestionCard'

type Props = {
  datasetId: number
  onShowMap: (suggestion: TopicSuggestion) => void
  onGenerateIdeas: (suggestionId: number) => Promise<void>
}

export function SuggestedTopicsTab({ datasetId, onShowMap, onGenerateIdeas }: Props) {
  const queryClient = useQueryClient()
  const [interests, setInterests] = useState('')
  const [outcome, setOutcome] = useState<'project' | 'paper'>('project')
  const [effort, setEffort] = useState<'days' | 'weeks' | 'months'>('weeks')
  const [count, setCount] = useState(6)
  const suggestionsQuery = useQuery({
    queryKey: ['dataset-suggestions', datasetId],
    queryFn: () => listSuggestions(datasetId),
    enabled: Number.isFinite(datasetId),
  })
  const shortlistQuery = useQuery({
    queryKey: ['dataset-shortlisted-suggestions', datasetId],
    queryFn: () => listSuggestions(datasetId),
    enabled: Number.isFinite(datasetId),
  })
  const createMutation = useMutation({
    mutationFn: () => createSuggestions(datasetId, {
      interests_text: interests.trim() || undefined,
              outcome,
              effort,
      count,
    }),
    onSuccess: (data) => queryClient.setQueryData(['dataset-suggestions', datasetId], data),
  })
  const statusMutation = useMutation({
    mutationFn: ({ id, status }: { id: number; status: 'shortlisted' | 'dismissed' }) => updateSuggestionStatus(id, status),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ['dataset-suggestions', datasetId] })
      await queryClient.invalidateQueries({ queryKey: ['dataset-shortlisted-suggestions', datasetId] })
    },
  })
  const ideasMutation = useMutation({
    mutationFn: async (id: number) => await onGenerateIdeas(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['dataset-ideas', datasetId] }),
  })
  const suggestions = suggestionsQuery.data?.items ?? []
  const shortlisted = shortlistQuery.data?.items.filter((item) => item.status === 'shortlisted') ?? []
  const error = createMutation.error ?? statusMutation.error ?? ideasMutation.error ?? suggestionsQuery.error

  return (
    <div className="space-y-5">
      <div className="rounded border border-line bg-paper-raised p-5 space-y-4">
        <div>
          <h2 className="flex items-center gap-2 text-base font-medium text-ink" style={{ fontFamily: "'Newsreader', Georgia, serif" }}><Sparkles className="h-4 w-4 text-mark" />Suggested topics</h2>
          <p className="mt-1 text-sm text-ink-soft">Candidates and scores come from the papers and trends in this dataset.</p>
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          <label className="space-y-1 text-xs text-ink-soft md:col-span-2">What are you interested in? <span>(optional)</span>
            <textarea value={interests} onChange={(event) => setInterests(event.target.value)} rows={2} placeholder="e.g. trustworthy AI for health research" className="w-full rounded border border-line bg-paper px-3 py-2 text-sm text-ink placeholder:text-ink-soft/60 focus:border-water focus:outline-none" />
          </label>
          <label className="space-y-1 text-xs text-ink-soft">Outcome
            <select value={outcome} onChange={(event) => setOutcome(event.target.value as typeof outcome)} className="block w-full rounded border border-line bg-paper px-3 py-2 text-sm text-ink">
              <option value="project">Project</option><option value="paper">Paper</option>
            </select>
          </label>
          <label className="space-y-1 text-xs text-ink-soft">Time
            <select value={effort} onChange={(event) => setEffort(event.target.value as typeof effort)} className="block w-full rounded border border-line bg-paper px-3 py-2 text-sm text-ink">
              <option value="days">Days</option><option value="weeks">Weeks</option><option value="months">Months</option>
            </select>
          </label>
          <label className="space-y-1 text-xs text-ink-soft">Number of suggestions
            <select value={count} onChange={(event) => setCount(Number(event.target.value))} className="block w-full rounded border border-line bg-paper px-3 py-2 text-sm text-ink">
              {[3, 4, 5, 6, 8, 10, 12].map((number) => <option key={number} value={number}>{number}</option>)}
            </select>
          </label>
          <div className="flex items-end">
            <button type="button" disabled={createMutation.isPending} onClick={() => createMutation.mutate()} className="inline-flex items-center gap-2 rounded bg-water px-4 py-2 text-sm font-medium text-white hover:bg-[#174e6a] disabled:opacity-50 cursor-pointer">
              {createMutation.isPending ? <><Loader2 className="h-4 w-4 animate-spin" />Scoring papers and writing…</> : <><Sparkles className="h-4 w-4" />Suggest topics</>}
            </button>
          </div>
        </div>
      </div>

      {error && <div role="alert" className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-3 text-sm text-mark"><AlertCircle className="h-4 w-4 shrink-0" />{error instanceof Error ? error.message : 'Could not load suggestions.'}</div>}
      {suggestionsQuery.isLoading && <div className="flex items-center gap-2 rounded border border-line bg-paper-raised p-5 text-sm text-ink-soft"><Loader2 className="h-4 w-4 animate-spin" />Loading suggestions…</div>}

      <section className="rounded border border-line bg-paper-raised p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div><h3 className="text-sm font-medium text-ink">Shortlist ({shortlisted.length})</h3><p className="text-xs text-ink-soft">Only shortlisted topics are included in the PDF.</p></div>
          <button type="button" disabled={!shortlisted.length} onClick={() => downloadSuggestionsPdf(datasetId)} className="inline-flex items-center gap-1.5 rounded border border-line px-3 py-1.5 text-xs text-ink-soft hover:text-water disabled:opacity-50 cursor-pointer"><Download className="h-3.5 w-3.5" />Download PDF</button>
        </div>
        {shortlisted.length > 0 && <ul className="mt-3 space-y-1 border-t border-line pt-3">{shortlisted.map((item) => <li key={item.id} className="text-sm text-water">{item.title}<span className="ml-2 text-xs text-ink-soft">Score {item.score.toFixed(2)}</span></li>)}</ul>}
        {!shortlisted.length && <p className="mt-3 border-t border-line pt-3 text-xs text-ink-soft">Shortlist suggestions to build a shareable evidence-backed report.</p>}
      </section>

      {!suggestionsQuery.isLoading && suggestions.length === 0 && !createMutation.isPending && (
        <div className="rounded border border-dashed border-line bg-paper-raised p-8 text-center text-sm text-ink-soft">No suggestions yet. Choose your preferences and click “Suggest topics”.</div>
      )}
      {!suggestionsQuery.isLoading && suggestions.length > 0 && <p className="text-xs leading-relaxed text-ink-soft">Suggestions come from patterns in the papers you collected. They are starting points to check, not proof that a topic is unexplored.</p>}
      <div className="space-y-4">
        {suggestions.filter((item) => item.status !== 'dismissed').map((item, index) => (
          <SuggestionCard key={item.id} suggestion={item} rank={index + 1} onShowMap={onShowMap} onGenerateIdeas={onGenerateIdeas} onStatus={(id, status) => statusMutation.mutate({ id, status })} busy={statusMutation.isPending || ideasMutation.isPending} />
        ))}
      </div>
    </div>
  )
}
