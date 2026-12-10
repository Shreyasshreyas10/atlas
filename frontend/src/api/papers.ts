import { apiUrl } from './base'
import type { Paper } from './datasets'

export type RelatedPaper = Paper & {
  similarity: number
}

export type CitingWork = {
  id: string
  title: string
  year: number | null
  cited_by_count: number
  doi: string | null
  venue: string | null
  authors: string[]
}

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

export async function getPaper(paperId: string): Promise<Paper> {
  const res = await fetch(apiUrl(`/api/papers/${encodeURIComponent(paperId)}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<Paper>
}

export async function getRelatedPapers(paperId: string, datasetId: number, limit = 5): Promise<RelatedPaper[]> {
  const res = await fetch(apiUrl(`/api/papers/${encodeURIComponent(paperId)}/related?dataset_id=${datasetId}&limit=${limit}`))
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<RelatedPaper[]>
}

export async function getCitingWorks(paperId: string, limit = 25): Promise<CitingWork[]> {
  const res = await fetch(apiUrl(`/api/papers/${encodeURIComponent(paperId)}/citing?limit=${limit}`), {
    method: 'POST',
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<CitingWork[]>
}

export async function exportDatasetJson(datasetId: number, name: string): Promise<void> {
  const res = await fetch(apiUrl(`/api/datasets/${datasetId}/export`))
  if (!res.ok) throw new Error(await readError(res))
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 30)
  a.download = `atlas-dataset-${datasetId}-${slug}.json`
  a.click()
  URL.revokeObjectURL(url)
}

export async function importDatasetJson(bundle: unknown): Promise<{ id: number; name: string; message: string }> {
  const res = await fetch(apiUrl('/api/datasets/import'), {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(bundle),
  })
  if (!res.ok) throw new Error(await readError(res))
  return res.json() as Promise<{ id: number; name: string; message: string }>
}
