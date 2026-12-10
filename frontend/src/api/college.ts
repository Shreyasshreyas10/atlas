export * from './college_types'
import { apiUrl } from './base'
import type {
  AffiliationPreviewItem,
  CollegeAuthorItem,
  CollegeDepartmentItem,
  CollegeFutureDirectionsResponse,
  CollegePapersResponse,
  CollegeTopicItem,
  CreateReportInput,
  DepartmentFutureWork,
  InstitutionReport,
  UnifiedSearchCandidate,
} from './college_types'

async function readError(res: Response): Promise<string> {
  try {
    const data = (await res.json()) as { error?: string; message?: string; detail?: unknown }
    if (data.message) return data.message
    if (typeof data.detail === 'string') return data.detail
    return JSON.stringify(data)
  } catch {
    return res.statusText || `HTTP ${res.status}`
  }
}

export async function searchInstitutions(query: string): Promise<UnifiedSearchCandidate[]> {
  const q = query.trim()
  if (!q) return []
  const res = await fetch(apiUrl(`/api/institutions/search?q=${encodeURIComponent(q)}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<UnifiedSearchCandidate[]>
}

export async function searchAuthors(query: string): Promise<UnifiedSearchCandidate[]> {
  const q = query.trim()
  if (!q) return []
  const res = await fetch(apiUrl(`/api/institutions/search-authors?q=${encodeURIComponent(q)}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<UnifiedSearchCandidate[]>
}

export async function previewAffiliationStrings(params: {
  variants?: string[]
  institution_ids?: string[]
  country?: string
  limit?: number
}): Promise<AffiliationPreviewItem[]> {
  const queryParams = new URLSearchParams()
  for (const v of params.variants || []) {
    if (v.trim()) queryParams.append('variants', v.trim())
  }
  for (const id of params.institution_ids || []) {
    if (id.trim()) queryParams.append('institution_ids', id.trim())
  }
  if (params.country) queryParams.set('country', params.country)
  if (params.limit) queryParams.set('limit', String(params.limit))

  const res = await fetch(apiUrl(`/api/institutions/preview-affiliations?${queryParams.toString()}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<AffiliationPreviewItem[]>
}

export async function createInstitutionReport(
  input: CreateReportInput,
): Promise<InstitutionReport> {
  const res = await fetch(apiUrl('/api/institutions/report'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(input),
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<InstitutionReport>
}

export async function getInstitutionReport(id: number): Promise<InstitutionReport> {
  const res = await fetch(apiUrl(`/api/institutions/report/${id}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<InstitutionReport>
}

export async function getCollegePapers(
  reportId: number,
  params?: {
    year?: number
    department?: string
    author?: string
    topic?: string
    q?: string
    page?: number
    page_size?: number
  },
): Promise<CollegePapersResponse> {
  const query = new URLSearchParams()
  if (params?.year !== undefined) query.set('year', String(params.year))
  if (params?.department) query.set('department', params.department)
  if (params?.author) query.set('author', params.author)
  if (params?.topic) query.set('topic', params.topic)
  if (params?.q) query.set('q', params.q)
  if (params?.page) query.set('page', String(params.page))
  if (params?.page_size) query.set('page_size', String(params.page_size))

  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/papers?${query.toString()}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegePapersResponse>
}

export async function getCollegeTopics(reportId: number): Promise<CollegeTopicItem[]> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/topics`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegeTopicItem[]>
}

export async function getCollegeAuthors(reportId: number): Promise<CollegeAuthorItem[]> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/authors`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegeAuthorItem[]>
}

export async function getCollegeDepartments(reportId: number): Promise<CollegeDepartmentItem[]> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/departments`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegeDepartmentItem[]>
}

export async function getCollegeDepartmentRoadmaps(reportId: number): Promise<DepartmentFutureWork[]> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/roadmaps`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<DepartmentFutureWork[]>
}

export async function generateCollegeDepartmentRoadmaps(
  reportId: number,
  useLlm = true,
): Promise<DepartmentFutureWork[]> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/roadmaps/generate?use_llm=${useLlm}`), {
    method: 'POST',
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<DepartmentFutureWork[]>
}

export async function getCollegeFutureDirections(
  reportId: number,
): Promise<CollegeFutureDirectionsResponse> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/future-directions`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegeFutureDirectionsResponse>
}

export async function generateCollegeFutureDirections(
  reportId: number,
): Promise<CollegeFutureDirectionsResponse> {
  const res = await fetch(apiUrl(`/api/institutions/report/${reportId}/generate-future-directions`), {
    method: 'POST',
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CollegeFutureDirectionsResponse>
}
