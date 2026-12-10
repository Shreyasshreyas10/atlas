import { useMutation, useQueryClient } from '@tanstack/react-query'
import { AlertCircle, ChevronDown, ChevronUp, Loader2 } from 'lucide-react'
import { useState, type FormEvent } from 'react'
import { createDataset } from '../api/datasets'

export function NewAnalysisForm() {
  const queryClient = useQueryClient()

  // Main fields
  const [query,    setQuery]    = useState('')
  const [name,     setName]     = useState('')
  // Collapsed settings
  const [settingsOpen, setSettingsOpen] = useState(false)
  const [yearFrom,  setYearFrom]  = useState(2019)
  const [yearTo,    setYearTo]    = useState(2025)
  const [maxPapers, setMaxPapers] = useState(500)
  const [useOpenAlex, setUseOpenAlex] = useState(true)
  const [useArxiv,    setUseArxiv]    = useState(false)
  const [formError, setFormError] = useState<string | null>(null)

  const createMutation = useMutation({
    mutationFn: createDataset,
    onSuccess: async () => {
      setFormError(null)
      await queryClient.invalidateQueries({ queryKey: ['datasets'] })
      setQuery('')
      setName('')
    },
    onError: (err: Error) => setFormError(err.message),
  })

  function onSubmit(event: FormEvent) {
    event.preventDefault()

    const sources: Array<'openalex' | 'arxiv'> = []
    if (useOpenAlex) sources.push('openalex')
    if (useArxiv)    sources.push('arxiv')

    if (!query.trim()) {
      setFormError('Enter a research topic to get started.')
      return
    }
    if (yearFrom > yearTo) {
      setFormError('"From" year must be earlier than or equal to the "To" year.')
      return
    }
    if (sources.length === 0) {
      setFormError('Choose at least one source to search.')
      return
    }

    createMutation.mutate({
      name:       (name.trim() || query.trim()),
      query:      query.trim(),
      year_from:  yearFrom,
      year_to:    yearTo,
      max_papers: maxPapers,
      sources,
    })
  }

  return (
    <form onSubmit={onSubmit} className="space-y-4" noValidate>
      {/* ── Topic + submit on one row ──────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row gap-3">
        <div className="flex-1">
          <label htmlFor="topic-query" className="sr-only">
            Research topic
          </label>
          <input
            id="topic-query"
            type="text"
            placeholder="e.g. federated learning"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              if (!name) {/* keep name in sync until user sets it manually */}
            }}
            className="w-full rounded border border-line bg-paper-raised px-4 py-3 text-ink placeholder-ink-soft/60 focus:outline-none focus:border-water focus:ring-1 focus:ring-water text-base"
            autoComplete="off"
            required
          />
        </div>
        <button
          id="submit-analysis-btn"
          type="submit"
          disabled={createMutation.isPending}
          className="rounded bg-water text-white font-medium px-6 py-3 hover:bg-[#174e6a] transition-colors disabled:opacity-50 cursor-pointer whitespace-nowrap"
        >
          {createMutation.isPending ? (
            <span className="inline-flex items-center gap-2">
              <Loader2 className="h-4 w-4 animate-spin" aria-hidden />
              Starting…
            </span>
          ) : (
            'Start analysis'
          )}
        </button>
      </div>

      {/* Summary line + toggle */}
      <div className="flex flex-wrap items-center gap-2 text-sm text-ink-soft">
        <span className="tabular">
          Years {yearFrom} to {yearTo}, up to {maxPapers.toLocaleString()} papers, from{' '}
          {useOpenAlex && useArxiv ? 'OpenAlex and arXiv' : useArxiv ? 'arXiv' : 'OpenAlex'}.
        </span>
        <button
          type="button"
          onClick={() => setSettingsOpen((v) => !v)}
          className="inline-flex items-center gap-1 text-water hover:underline text-sm cursor-pointer"
          aria-expanded={settingsOpen}
        >
          {settingsOpen ? (
            <>
              <ChevronUp className="h-3.5 w-3.5" aria-hidden />
              Hide settings
            </>
          ) : (
            <>
              <ChevronDown className="h-3.5 w-3.5" aria-hidden />
              Change settings
            </>
          )}
        </button>
      </div>

      {/* ── Collapsible settings ──────────────────────────────────────── */}
      {settingsOpen && (
        <div className="border-t border-line pt-4 grid gap-4 sm:grid-cols-2">
          {/* Name (optional) */}
          <div className="sm:col-span-2">
            <label htmlFor="analysis-name" className="block text-sm text-ink-soft mb-1">
              Name <span className="text-ink-soft/70">(optional — defaults to the topic)</span>
            </label>
            <input
              id="analysis-name"
              type="text"
              placeholder={query.trim() || 'e.g. Federated Learning 2019–2025'}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded border border-line bg-paper-raised px-3 py-2 text-sm text-ink placeholder-ink-soft/60 focus:outline-none focus:border-water focus:ring-1 focus:ring-water"
            />
          </div>

          {/* Year from */}
          <div>
            <label htmlFor="year-from" className="block text-sm text-ink-soft mb-1">
              From year
            </label>
            <input
              id="year-from"
              type="number"
              min={1950}
              max={yearTo}
              value={yearFrom}
              onChange={(e) => setYearFrom(Number(e.target.value))}
              className="w-full rounded border border-line bg-paper-raised px-3 py-2 text-sm text-ink focus:outline-none focus:border-water focus:ring-1 focus:ring-water tabular"
              required
            />
          </div>

          {/* Year to */}
          <div>
            <label htmlFor="year-to" className="block text-sm text-ink-soft mb-1">
              To year
            </label>
            <input
              id="year-to"
              type="number"
              min={yearFrom}
              max={2030}
              value={yearTo}
              onChange={(e) => setYearTo(Number(e.target.value))}
              className="w-full rounded border border-line bg-paper-raised px-3 py-2 text-sm text-ink focus:outline-none focus:border-water focus:ring-1 focus:ring-water tabular"
              required
            />
          </div>

          {/* How many papers */}
          <div className="sm:col-span-2">
            <label htmlFor="max-papers" className="block text-sm text-ink-soft mb-1">
              How many papers <span className="text-ink-soft/70">(max 5,000)</span>
            </label>
            <input
              id="max-papers"
              type="number"
              min={1}
              max={5000}
              value={maxPapers}
              onChange={(e) => setMaxPapers(Number(e.target.value))}
              className="w-full rounded border border-line bg-paper-raised px-3 py-2 text-sm text-ink focus:outline-none focus:border-water focus:ring-1 focus:ring-water tabular"
              required
            />
          </div>

          {/* Where to look */}
          <div className="sm:col-span-2">
            <fieldset>
              <legend className="text-sm text-ink-soft mb-2">Where to look</legend>
              <div className="flex flex-wrap gap-4">
                <label className="flex items-center gap-2 cursor-pointer text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={useOpenAlex}
                    onChange={(e) => setUseOpenAlex(e.target.checked)}
                    className="rounded border-line accent-water h-4 w-4"
                  />
                  OpenAlex <span className="text-ink-soft">(recommended)</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer text-sm text-ink">
                  <input
                    type="checkbox"
                    checked={useArxiv}
                    onChange={(e) => setUseArxiv(e.target.checked)}
                    className="rounded border-line accent-water h-4 w-4"
                  />
                  arXiv <span className="text-ink-soft">(slower, waits 3 seconds between requests)</span>
                </label>
              </div>
            </fieldset>
          </div>
        </div>
      )}

      {/* Form error */}
      {formError && (
        <div className="flex items-start gap-2 rounded border border-mark/30 bg-mark/5 p-3 text-sm text-mark">
          <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" aria-hidden />
          <span>{formError}</span>
        </div>
      )}
    </form>
  )
}
