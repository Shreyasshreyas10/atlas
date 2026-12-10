import { apiUrl } from './base'

export type SettingsStatus = {
  openalex_api_key: boolean
  openalex_mailto: boolean
  llm_provider: string
  llm_model: boolean
  anthropic_api_key: boolean
  openai_api_key: boolean
  embed_model: boolean
}

export async function fetchSettingsStatus(): Promise<SettingsStatus> {
  const response = await fetch(apiUrl('/api/settings/status'))
  if (!response.ok) {
    let message = `Request failed (${response.status})`
    try {
      const body = (await response.json()) as { message?: string }
      if (body.message) message = body.message
    } catch {
      // keep default message
    }
    throw new Error(message)
  }
  return response.json() as Promise<SettingsStatus>
}
