export type ArchiveGptMode = 'llm' | 'search'
export type ArchiveGptLang = 'ru' | 'kg'

export type SSEEvent =
  | { type: 'delta'; content: string }
  | { type: 'done'; response_id?: string | null }
  | { type: 'error'; message: string }

function getApiBaseUrl(): string {
  const env = process.env.NEXT_PUBLIC_ARCHIVE_GPT_API_URL
  if (env && env.trim()) return env.trim().replace(/\/+$/, '')

  if (typeof window !== 'undefined' && window.location?.hostname) {
    return `http://${window.location.hostname}:8001`
  }

  return 'http://127.0.0.1:8001'
}

async function fetchJson<T>(url: string, init: RequestInit, signal?: AbortSignal): Promise<T> {
  const res = await fetch(url, { ...init, signal })
  const contentType = res.headers.get('content-type') || ''
  const text = await res.text()

  if (!res.ok) {
    throw new Error(`HTTP ${res.status} ${res.statusText}: ${text.slice(0, 400)}`)
  }
  if (!contentType.includes('application/json')) {
    throw new Error(`Expected JSON, got ${contentType || 'unknown'}: ${text.slice(0, 400)}`)
  }
  return JSON.parse(text) as T
}

export function extractMetaFromText(text: string): { rid: string | null; cleanText: string } {
  const input = String(text ?? '')
  const match = input.match(/<!--ARCHIVE_GPT_META:({[^>]*})-->/)
  const cleanText = input.replace(/\n?<!--ARCHIVE_GPT_META:[^>]*-->/g, '').trim()
  if (!match) return { rid: null, cleanText }
  try {
    const parsed = JSON.parse(match[1]) as { rid?: string }
    return { rid: parsed.rid ?? null, cleanText }
  } catch {
    return { rid: null, cleanText }
  }
}

export type DetectedFileAttachment =
  | { type: 'image'; url: string; cleanedQuery: string }
  | { type: 'doc'; url: string; cleanedQuery: string }

export function detectFileAttachment(
  query: string,
  explicitFileUrl: string | null
): DetectedFileAttachment | null {
  const url = (explicitFileUrl || '').trim()
  const q = (query || '').trim()

  const pick = url || (q.match(/https?:\/\/\S+/)?.[0] ?? '')
  if (!pick) return null

  const cleanedQuery = q.replace(pick, '').trim()
  const lower = pick.toLowerCase()
  if (/\.(png|jpe?g|webp|gif)(\?|#|$)/.test(lower)) return { type: 'image', url: pick, cleanedQuery }
  if (/\.(pdf|docx?)(\?|#|$)/.test(lower)) return { type: 'doc', url: pick, cleanedQuery }
  return null
}

type QueryPayload = {
  query: string
  type: ArchiveGptMode
  lang: ArchiveGptLang
  previous_response_id?: string | null
  file_url?: string
  image_url?: string
}

async function* streamQuery(payload: QueryPayload, signal?: AbortSignal): AsyncGenerator<SSEEvent> {
  // FastAPI provides SSE at /v1/query/stream (JSON lines in "data:" frames).
  const base = getApiBaseUrl()
  const url = `${base}/v1/query/stream`

  const res = await fetch(url, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'text/event-stream'
    },
    body: JSON.stringify({
      query: payload.query,
      type: payload.type,
      lang: payload.lang,
      previous_response_id: payload.previous_response_id ?? null
    }),
    signal
  })

  if (!res.ok || !res.body) {
    const text = await res.text().catch(() => '')
    yield { type: 'error', message: `HTTP ${res.status}: ${text.slice(0, 400)}` }
    return
  }

  const reader = res.body.getReader()
  const decoder = new TextDecoder()
  let buf = ''

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buf += decoder.decode(value, { stream: true })

    // SSE frames separated by \n\n
    const parts = buf.split('\n\n')
    buf = parts.pop() ?? ''

    for (const frame of parts) {
      const line = frame
        .split('\n')
        .map((l) => l.trim())
        .find((l) => l.startsWith('data:'))
      if (!line) continue
      const jsonPart = line.replace(/^data:\s*/, '')
      try {
        const evt = JSON.parse(jsonPart) as any
        if (evt.type === 'delta') yield { type: 'delta', content: String(evt.content ?? '') }
        else if (evt.type === 'done') yield { type: 'done', response_id: evt.response_id ?? null }
        else if (evt.type === 'error') yield { type: 'error', message: String(evt.message ?? 'Ошибка') }
      } catch {
        // ignore malformed frames
      }
    }
  }
}

export function streamQueryText(
  payload: { query: string; type: ArchiveGptMode; lang: ArchiveGptLang; previous_response_id?: string | null },
  signal?: AbortSignal
): AsyncGenerator<SSEEvent> {
  return streamQuery(
    {
      query: payload.query,
      type: payload.type,
      lang: payload.lang,
      previous_response_id: payload.previous_response_id ?? null
    },
    signal
  )
}

export function streamQueryDoc(
  payload: {
    query: string
    file_url: string
    type: 'llm'
    lang: ArchiveGptLang
    previous_response_id?: string | null
  },
  signal?: AbortSignal
): AsyncGenerator<SSEEvent> {
  // Not implemented in this thin client yet; fall back to text query.
  return streamQueryText(
    {
      query: payload.query,
      type: payload.type,
      lang: payload.lang,
      previous_response_id: payload.previous_response_id ?? null
    },
    signal
  )
}

export function streamQueryImage(
  payload: {
    query: string
    image_url: string
    type: 'llm'
    lang: ArchiveGptLang
    previous_response_id?: string | null
  },
  signal?: AbortSignal
): AsyncGenerator<SSEEvent> {
  // Not implemented in this thin client yet; fall back to text query.
  return streamQueryText(
    {
      query: payload.query,
      type: payload.type,
      lang: payload.lang,
      previous_response_id: payload.previous_response_id ?? null
    },
    signal
  )
}

// ---- Optional archive/map APIs (stubs so build succeeds) ----

export type ArchiveInitializationMode = 'backward' | 'forward'

export type GalleryDocumentCard = {
  id: number
  title?: string
  created_at?: string
  snippet?: string
}

export type GalleryCardDetailsResponse = {
  card: GalleryDocumentCard
  abstract_relations: Array<{
    object: string
    relation_type: string
    subject: string
    support?: number
  }>
  object_names: string[]
  subject_names: string[]
  relations: Array<{
    object_name: string
    relation: string
    relation_type: string
    subject_name: string
    object_type?: string
    subject_type?: string
    sources?: string[]
    confidence?: number | null
    evidence?: string | null
  }>
  total_relations: number
}

export async function initializeArchive(_: {
  mode: ArchiveInitializationMode
  lang: ArchiveGptLang
}): Promise<{
  mode: string
  passes: number
  unique_documents: number
  processed_documents: number
  created_cards: number
  graph_triplets_upserted: number
}> {
  const base = getApiBaseUrl()
  return fetchJson(`${base}/v1/gallery/initialize`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify({ mode: _.mode, lang: _.lang })
  })
}

export async function listGalleryCards(_: {
  limit: number
  offset: number
  search?: string
}): Promise<{ total: number; cards: GalleryDocumentCard[] }> {
  const base = getApiBaseUrl()
  const params = new URLSearchParams()
  params.set('limit', String(_.limit))
  params.set('offset', String(_.offset))
  if (_.search?.trim()) params.set('search', _.search.trim())

  const payload = await fetchJson<{ total: number; cards: GalleryDocumentCard[]; limit: number; offset: number }>(
    `${base}/v1/gallery/cards?${params.toString()}`,
    { method: 'GET', headers: { Accept: 'application/json' } }
  )
  return { total: payload.total, cards: payload.cards }
}

export async function getGalleryCardDetails(_: number): Promise<GalleryCardDetailsResponse> {
  const base = getApiBaseUrl()
  return fetchJson(`${base}/v1/gallery/cards/${_}/details`, {
    method: 'GET',
    headers: { Accept: 'application/json' }
  })
}

export type GalleryCardUploadResponse = {
  card: GalleryDocumentCard
  graph_triplets_upserted: number
  source_file?: string | null
  stored_in?: string
}

export async function uploadGalleryCard(file: File, lang: ArchiveGptLang): Promise<GalleryCardUploadResponse> {
  const base = getApiBaseUrl()
  const form = new FormData()
  form.append('file', file, file.name)

  const url = new URL(`${base}/v1/gallery/cards/upload`)
  url.searchParams.set('lang', lang)

  const res = await fetch(url.toString(), { method: 'POST', body: form })
  const contentType = res.headers.get('content-type') || ''
  const text = await res.text()
  if (!res.ok) throw new Error(`HTTP ${res.status} ${res.statusText}: ${text.slice(0, 400)}`)
  if (!contentType.includes('application/json')) {
    throw new Error(`Expected JSON, got ${contentType || 'unknown'}: ${text.slice(0, 400)}`)
  }
  return JSON.parse(text) as GalleryCardUploadResponse
}

export async function uploadGalleryText(_: {
  text: string
  lang: ArchiveGptLang
  title?: string
  source?: string
}): Promise<GalleryCardUploadResponse> {
  const base = getApiBaseUrl()
  return fetchJson(`${base}/v1/gallery/cards/text`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json' },
    body: JSON.stringify(_)
  })
}

export type GraphVisualizationResponse = {
  nodes: Array<{ id: string; label?: string; type?: string }>
  edges: Array<{
    source: string
    target: string
    relation_type: string
    object_name: string
    subject_name: string
    object_type?: string
    subject_type?: string
    sources: string[]
  }>
}

export async function getGraphVisualization(_: {
  query: string
  limit?: number
}): Promise<GraphVisualizationResponse> {
  const limit = typeof _.limit === 'number' ? _.limit : 1200

  // `map/page.tsx` sends `query` which is used as a general search term.
  const params = new URLSearchParams()
  params.set('limit', String(limit))
  params.set('offset', '0')
  if (_.query?.trim()) params.set('search', _.query.trim())

  // Use Next.js API proxy to avoid WSL/Windows networking issues in the browser.
  return fetchJson<GraphVisualizationResponse>(`/api/graph/visualization?${params.toString()}`, {
    method: 'GET',
    headers: { Accept: 'application/json' }
  })
}

