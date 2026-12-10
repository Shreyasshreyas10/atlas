import { apiUrl } from './base'

export type SuggestionInput = {
  interests_text?: string
  outcome?: 'project' | 'paper'
  effort?: 'days' | 'weeks' | 'months'
  count: number
  regenerate?: boolean
}

export type SuggestionBreakdown = {
  opportunity: number
  opportunity_raw: number
  momentum: number
  momentum_raw: number
  literature_base: number
  recent_papers: number
  fit: number
  fit_raw: number | null
  weights: Record<string, number>
}

export type SuggestedPaper = {
  id: string
  title: string
  year: number | null
  venue: string | null
  doi: string | null
  url: string | null
}

export type TopicSuggestion = {
  id: number
  dataset_id: number
  source_type: string
  source_ref: string
  title: string
  pitch: string
  why_now: string
  first_steps: string[]
  difficulty: 'low' | 'medium' | 'high'
  difficulty_reason: string
  risks: string[]
  supporting_paper_ids: string[]
  supporting_papers: SuggestedPaper[]
  score: number
  score_breakdown: SuggestionBreakdown
  cluster_ids: number[]
  status: 'new' | 'shortlisted' | 'dismissed'
  created_at: string
  outcome: 'project' | 'paper' | null
  effort: 'days' | 'weeks' | 'months' | null
}

export type DatasetSuggestions = {
  dataset_id: number
  total: number
  items: TopicSuggestion[]
}

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { message?: string; detail?: { message?: string } }
    return body.message ?? body.detail?.message ?? `Request failed (${response.status})`
  } catch {
    return `Request failed (${response.status})`
  }
}

export async function listSuggestions(datasetId: number): Promise<DatasetSuggestions> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/suggestions`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetSuggestions>
}

export async function createSuggestions(datasetId: number, input: SuggestionInput): Promise<DatasetSuggestions> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/suggestions`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetSuggestions>
}

export async function updateSuggestionStatus(id: number, status: 'shortlisted' | 'dismissed' | 'new'): Promise<TopicSuggestion> {
  const response = await fetch(apiUrl(`/api/suggestions/${id}`), {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ status }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<TopicSuggestion>
}

export async function requestIdeasForSuggestion(datasetId: number, suggestionId: number): Promise<void> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/ideas`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ suggestion_id: suggestionId }),
  })
  if (!response.ok) throw new Error(await readError(response))
}

export function downloadSuggestionsPdf(datasetId: number): void {
  const link = document.createElement('a')
  link.href = apiUrl(`/api/datasets/${datasetId}/suggestions.pdf`)
  link.download = `atlas-suggestions-${datasetId}.pdf`
  link.click()
}
