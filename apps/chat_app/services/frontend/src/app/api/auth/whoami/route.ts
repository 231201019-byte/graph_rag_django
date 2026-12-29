import type { NextRequest } from 'next/server'

export const runtime = 'edge'

function getHostname(req: NextRequest): string {
  const host = req.headers.get('host') || ''
  // host is usually "127.0.0.1:3000" or "192.168.x.x:3000"
  return host.split(':')[0] || '127.0.0.1'
}

export async function GET(req: NextRequest): Promise<Response> {
  const hostname = getHostname(req)
  const djangoBase = `http://${hostname}:8000`
  const url = `${djangoBase}/api/whoami/`

  const cookie = req.headers.get('cookie') || ''

  try {
    const res = await fetch(url, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        ...(cookie ? { cookie } : {})
      }
    })

    const text = await res.text()
    return new Response(text, {
      status: res.status,
      headers: {
        'Content-Type': res.headers.get('content-type') || 'application/json',
        'Cache-Control': 'no-store'
      }
    })
  } catch (err) {
    const message = err instanceof Error ? err.message : 'Unknown error'
    return new Response(JSON.stringify({ authenticated: false, error: message }), {
      status: 200,
      headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' }
    })
  }
}

