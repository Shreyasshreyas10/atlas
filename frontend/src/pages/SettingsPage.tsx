import { useQuery } from '@tanstack/react-query'
import { AlertCircle, CheckCircle2, Cpu, Key, RefreshCw, XCircle } from 'lucide-react'
import { fetchSettingsStatus } from '../api/settings'

const KEY_ROWS: Array<{
  key: keyof Awaited<ReturnType<typeof fetchSettingsStatus>>
  label: string
  desc: string
}> = [
  {
    key: 'openalex_api_key',
    label: 'OpenAlex API key',
    desc:  'Allows higher request rates when querying OpenAlex.',
  },
  {
    key: 'openalex_mailto',
    label: 'OpenAlex mailto',
    desc:  'Identifies your requests in the OpenAlex polite pool.',
  },
  {
    key: 'llm_model',
    label: 'LLM model',
    desc:  'Model configured via the LLM_MODEL environment variable.',
  },
  {
    key: 'anthropic_api_key',
    label: 'Anthropic API key',
    desc:  'Required when LLM_PROVIDER is set to anthropic.',
  },
  {
    key: 'openai_api_key',
    label: 'OpenAI API key',
    desc:  'Required when LLM_PROVIDER is set to openai.',
  },
  {
    key: 'embed_model',
    label: 'Embedding model',
    desc:  'Sentence-transformer model used to vectorise abstracts.',
  },
]

export function SettingsPage() {
  const { data, isLoading, isError, error, refetch, isFetching } = useQuery({
    queryKey: ['settings-status'],
    queryFn:  fetchSettingsStatus,
  })

  return (
    <div className="max-w-2xl space-y-6">
      {/* Header */}
      <div className="flex flex-wrap items-start justify-between gap-4 border-b border-line pb-5">
        <div>
          <h1
            className="text-ink"
            style={{ fontFamily: "'Newsreader', Georgia, serif", fontWeight: 600, fontSize: '1.6rem', lineHeight: 1.1 }}
          >
            Settings
          </h1>
          <p className="mt-1 text-sm text-ink-soft" style={{ maxWidth: '52ch' }}>
            Shows which API keys and LLM providers are active. Secret values are never shown here.
          </p>
        </div>
        <button
          type="button"
          onClick={() => void refetch()}
          disabled={isFetching}
          className="inline-flex items-center gap-1.5 rounded border border-line bg-paper-raised px-3 py-2 text-sm text-ink-soft hover:text-water hover:border-water/60 disabled:opacity-50 transition-colors cursor-pointer"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching ? 'animate-spin' : ''}`} aria-hidden />
          Refresh
        </button>
      </div>

      {/* Loading skeleton */}
      {isLoading && (
        <div className="space-y-2" aria-busy="true" aria-label="Loading settings">
          {[1, 2, 3, 4, 5, 6].map((i) => (
            <div key={i} className="h-14 animate-pulse rounded bg-line/30" />
          ))}
        </div>
      )}

      {/* Error */}
      {isError && (
        <div className="flex items-center gap-2 rounded border border-mark/30 bg-mark/5 p-4 text-sm text-mark">
          <AlertCircle className="h-5 w-5 shrink-0" />
          <span>{error instanceof Error ? error.message : 'Could not load settings.'}</span>
        </div>
      )}

      {/* Content */}
      {data && (
        <div className="border border-line rounded divide-y divide-line overflow-hidden">
          {/* LLM provider row */}
          <div className="flex items-center justify-between p-4 bg-paper-raised">
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded border border-line text-water bg-shoal/60">
                <Cpu className="h-4 w-4" aria-hidden />
              </div>
              <div>
                <dt className="text-sm font-medium text-ink">Active LLM provider</dt>
                <p className="text-xs text-ink-soft">Controlled by the LLM_PROVIDER variable in .env</p>
              </div>
            </div>
            <dd>
              <span
                className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium ${
                  data.llm_provider === 'none'
                    ? 'bg-line/60 text-ink-soft'
                    : 'bg-water/10 text-water border border-water/30'
                }`}
              >
                {data.llm_provider === 'none' ? 'Not configured' : data.llm_provider}
              </span>
            </dd>
          </div>

          {/* Key rows */}
          {KEY_ROWS.map(({ key, label, desc }) => {
            const configured = Boolean(data[key])
            return (
              <div key={key} className="flex items-center justify-between p-4">
                <div className="flex items-center gap-3">
                  <div
                    className={`flex h-8 w-8 items-center justify-center rounded border ${
                      configured
                        ? 'bg-shoal/60 border-water/30 text-water'
                        : 'bg-line/20 border-line text-ink-soft/50'
                    }`}
                  >
                    <Key className="h-4 w-4" aria-hidden />
                  </div>
                  <div>
                    <dt className="text-sm font-medium text-ink">{label}</dt>
                    <p className="text-xs text-ink-soft">{desc}</p>
                  </div>
                </div>
                <dd>
                  <span
                    className={`inline-flex items-center gap-1.5 rounded px-2.5 py-1 text-xs font-medium ${
                      configured
                        ? 'bg-shoal/60 text-water border border-water/30'
                        : 'bg-line/30 text-ink-soft border border-line'
                    }`}
                  >
                    {configured ? (
                      <>
                        <CheckCircle2 className="h-3.5 w-3.5" aria-hidden />
                        Configured
                      </>
                    ) : (
                      <>
                        <XCircle className="h-3.5 w-3.5" aria-hidden />
                        Not set
                      </>
                    )}
                  </span>
                </dd>
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}
