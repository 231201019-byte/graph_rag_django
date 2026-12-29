import type { NextRequest } from 'next/server'

export const runtime = 'nodejs'
export const maxDuration = 60

function getFastApiBaseUrl(): string {
  const env = process.env.NEXT_PUBLIC_ARCHIVE_GPT_API_URL || process.env.ARCHIVE_GPT_API_URL
  if (env && env.trim()) return env.trim().replace(/\/+$/, '')
  return 'http://127.0.0.1:8001'
}

export async function GET(req: NextRequest): Promise<Response> {
  const base = getFastApiBaseUrl()
  const url = new URL(req.url)

  const upstream = new URL(`${base}/v1/graph/visualization`)
  for (const key of ['limit', 'offset', 'search', 'entity_name', 'relation_type']) {
    const v = url.searchParams.get(key)
    if (v !== null) upstream.searchParams.set(key, v)
  }

  const res = await fetch(upstream.toString(), {
    method: 'GET',
    headers: { Accept: 'application/json' }
  })

  const text = await res.text()
  return new Response(text, {
    status: res.status,
    headers: {
      'Content-Type': res.headers.get('content-type') || 'application/json'
    }
  })
}

