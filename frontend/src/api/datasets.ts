import { apiUrl } from './base'

export type DatasetStats = {
  fetched: number
  kept: number
  dropped_no_abstract: number
  dropped_duplicates: number
}

export type Dataset = {
  id: number
  name: string
  query: string
  year_from: number
  year_to: number
  max_papers: number
  sources: string[]
  status: string
  stage: string
  progress: number
  error: string | null
  stats: DatasetStats | null
  created_at: string
}

export type DatasetStatus = {
  id: number
  status: string
  stage: string
  progress: number
  error: string | null
  stats: DatasetStats | null
}

export type Paper = {
  id: string
  title: string
  abstract: string
  year: number | null
  doi: string | null
  url: string | null
  venue: string | null
  cited_by_count: number
  authors: string[]
  keywords: string[]
  primary_topic: string | null
  source: string
  cluster_id: number | null
  row_index: number | null
}

export type PaperList = {
  items: Paper[]
  total: number
  page: number
  page_size: number
}

export type CreateDatasetInput = {
  name: string
  query: string
  year_from: number
  year_to: number
  max_papers: number
  sources: Array<'openalex' | 'arxiv'>
}

async function readError(response: Response): Promise<string> {
  try {
    const body = (await response.json()) as { message?: string }
    if (body.message) return body.message
  } catch {
    // ignore
  }
  return `Request failed (${response.status})`
}

export async function listDatasets(): Promise<Dataset[]> {
  const response = await fetch(apiUrl('/api/datasets'))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<Dataset[]>
}

export async function createDataset(input: CreateDatasetInput): Promise<Dataset> {
  const response = await fetch(apiUrl('/api/datasets'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<Dataset>
}

export async function getDataset(id: number): Promise<Dataset> {
  const response = await fetch(apiUrl(`/api/datasets/${id}`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<Dataset>
}

export async function getDatasetStatus(id: number): Promise<DatasetStatus> {
  const response = await fetch(apiUrl(`/api/datasets/${id}/status`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetStatus>
}

export async function deleteDataset(id: number): Promise<void> {
  const response = await fetch(apiUrl(`/api/datasets/${id}`), { method: 'DELETE' })
  if (!response.ok) throw new Error(await readError(response))
}

export async function listDatasetPapers(
  id: number,
  params: { page?: number; page_size?: number; q?: string; sort?: string; cluster_id?: number } = {},
): Promise<PaperList> {
  const search = new URLSearchParams()
  if (params.page) search.set('page', String(params.page))
  if (params.page_size) search.set('page_size', String(params.page_size))
  if (params.q) search.set('q', params.q)
  if (params.sort) search.set('sort', params.sort)
  if (params.cluster_id !== undefined) search.set('cluster_id', String(params.cluster_id))
  const qs = search.toString()
  const response = await fetch(apiUrl(`/api/datasets/${id}/papers${qs ? `?${qs}` : ''}`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<PaperList>
}

export type ClusterItem = {
  id: number
  idx: number
  label: string
  summary: string
  size: number
  keywords: string[]
  centroid: number[]
  x: number | null
  y: number | null
  yearly_counts: Record<string, number>
  trend_label: string
  relative_slope: number | null
}

export type MapPaperPoint = {
  id: string
  title: string
  x: number
  y: number
  cluster_id: number | null
  cluster_idx: number | null
  year: number | null
  cited_by_count: number
}

export type MapGapLine = {
  gap_id: number
  cluster_a: number
  cluster_b: number
  x0: number
  y0: number
  x1: number
  y1: number
  score: number
}

export type DatasetMap = {
  clusters: ClusterItem[]
  papers: MapPaperPoint[]
  top_gaps?: MapGapLine[]
}

export async function getDatasetMap(id: number): Promise<DatasetMap> {
  const response = await fetch(apiUrl(`/api/datasets/${id}/map`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetMap>
}

export type ClusterTrendItem = {
  id: number
  idx: number
  label: string
  size: number
  trend_label: 'rising' | 'steady' | 'fading' | 'insufficient' | string
  relative_slope: number | null
  yearly_counts: Record<string, number>
  yearly_shares: Record<string, number>
}

export type DatasetTrends = {
  dataset_id: number
  current_year_excluded: number
  years: number[]
  clusters: ClusterTrendItem[]
  yearly_totals: Record<string, number>
}

export async function getDatasetTrends(id: number): Promise<DatasetTrends> {
  const response = await fetch(apiUrl(`/api/datasets/${id}/trends`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetTrends>
}

export type GapPaperItem = {
  id: string
  title: string
  year: number | null
  cited_by_count: number
  bridge_score?: number | null
}

export type GapEvidenceCluster = {
  id: number
  idx: number
  label: string
  size: number
  trend: string
  n_papers: number
  recent_papers: number
}

export type GapEvidence = {
  cluster_a: GapEvidenceCluster
  cluster_b: GapEvidenceCluster
  observed: number
  expected: number
  similarity: number
  explanation: string
  top_papers_a: GapPaperItem[]
  top_papers_b: GapPaperItem[]
  bridge_papers: GapPaperItem[]
}

export type GapItem = {
  id: number
  dataset_id: number
  cluster_a: number
  cluster_b: number
  score: number
  observed: number
  expected: number
  similarity: number
  evidence: GapEvidence
}

export type DatasetGaps = {
  dataset_id: number
  total_gaps: number
  disclaimer: string
  items: GapItem[]
}

export async function getDatasetGaps(id: number): Promise<DatasetGaps> {
  const response = await fetch(apiUrl(`/api/datasets/${id}/gaps`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetGaps>
}

export type SupportingPaper = {
  id: string
  title: string
  year: number | null
  venue: string | null
  cited_by_count: number
  doi: string | null
  url: string | null
}

export type IdeaItem = {
  id: number
  dataset_id: number
  gap_id: number | null
  question: string
  rationale: string
  method: string
  data_sources: string[]
  risks: string[]
  supporting_paper_ids: string[]
  supporting_papers: SupportingPaper[]
  created_at: string
}

export type DatasetIdeas = {
  dataset_id: number
  total_ideas: number
  items: IdeaItem[]
}

export async function listIdeas(datasetId: number): Promise<DatasetIdeas> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/ideas`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetIdeas>
}

export async function generateIdeas(datasetId: number, gapId: number): Promise<DatasetIdeas> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/ideas`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ gap_id: gapId }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetIdeas>
}

export type OverlapPaper = {
  id: string
  title: string
  year: number | null
  venue: string | null
  cited_by_count: number
  doi: string | null
  url: string | null
  similarity: number
  level: 'high' | 'medium' | 'low' | string
  live: boolean
}

export type OverlapExplanation = {
  what_is_already_done: string
  what_may_be_new: string
  cited_paper_ids: string[]
}

export type OverlapResult = {
  dataset_id: number
  input_text: string
  max_similarity: number
  level: 'high' | 'medium' | 'low' | string
  note: string
  papers: OverlapPaper[]
  live_papers: OverlapPaper[]
  explanation: OverlapExplanation | null
}

export async function checkOverlap(
  datasetId: number,
  text: string,
  live = false,
): Promise<OverlapResult> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/overlap`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, live }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<OverlapResult>
}

export type ReviewReference = {
  tag: string
  paper_id: string
  title: string
  authors: string[]
  year: number | null
  venue: string | null
  doi: string | null
  url: string | null
  cited_by_count: number
  formatted: string
}

export type ReviewItem = {
  id: number
  dataset_id: number
  cluster_ids: number[] | null
  focus: string | null
  markdown: string
  references: ReviewReference[]
  created_at: string
}

export type DatasetReviews = {
  dataset_id: number
  total_reviews: number
  items: ReviewItem[]
}

export async function listReviews(datasetId: number): Promise<DatasetReviews> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/reviews`))
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<DatasetReviews>
}

export async function createReview(
  datasetId: number,
  clusterIds?: number[] | null,
  focus?: string | null,
): Promise<ReviewItem> {
  const response = await fetch(apiUrl(`/api/datasets/${datasetId}/review`), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ cluster_ids: clusterIds ?? null, focus: focus ?? null }),
  })
  if (!response.ok) throw new Error(await readError(response))
  return response.json() as Promise<ReviewItem>
}


