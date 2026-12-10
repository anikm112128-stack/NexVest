import { timingSafeEqual } from 'node:crypto'

const API_URL = 'https://api.vachana.ai/v1/chat/completions'
const DEFAULT_MODEL = 'evon-v3.5'
const MAX_INSTRUCTIONS_LENGTH = 16000
const MAX_INPUT_LENGTH = 60000

function unauthorized(req, expectedToken) {
  const authorization = typeof req.headers.authorization === 'string' ? req.headers.authorization : ''
  if (!authorization.startsWith('Bearer ')) return true

  const supplied = Buffer.from(authorization.slice(7))
  const expected = Buffer.from(expectedToken)
  return supplied.length !== expected.length || !timingSafeEqual(supplied, expected)
}

export default async function handler(req, res) {
  res.setHeader('Cache-Control', 'no-store')
  res.setHeader('X-Content-Type-Options', 'nosniff')

  if (req.method !== 'POST') {
    res.setHeader('Allow', 'POST')
    return res.status(405).json({ detail: 'Method not allowed.' })
  }

  const apiKey = process.env.GNANI_API_KEY
  const proxyToken = process.env.NEXVEST_LLM_PROXY_TOKEN
  if (!apiKey || !proxyToken) {
    return res.status(503).json({ detail: 'Gnani provider is not configured on the server.' })
  }
  if (unauthorized(req, proxyToken)) {
    return res.status(401).json({ detail: 'Unauthorized.' })
  }

  const body = typeof req.body === 'string' ? safeJsonParse(req.body) : req.body
  if (!body || typeof body !== 'object' || Array.isArray(body)) {
    return res.status(400).json({ detail: 'Expected a JSON object.' })
  }

  const { instructions, input } = body
  if (
    typeof instructions !== 'string' || instructions.length === 0 || instructions.length > MAX_INSTRUCTIONS_LENGTH ||
    typeof input !== 'string' || input.length === 0 || input.length > MAX_INPUT_LENGTH
  ) {
    return res.status(400).json({ detail: 'The instructions or input is missing or exceeds the allowed size.' })
  }

  try {
    const upstream = await fetch(API_URL, {
      method: 'POST',
      headers: {
        'X-API-Key-ID': apiKey,
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        model: process.env.GNANI_MODEL || DEFAULT_MODEL,
        messages: [
          { role: 'system', content: instructions },
          { role: 'user', content: input },
        ],
        temperature: 0.1,
        max_tokens: 3000,
        reasoning_effort: 'medium',
        response_format: { type: 'json_object' },
        stream: false,
      }),
      signal: AbortSignal.timeout(50000),
    })

    if (!upstream.ok) {
      console.error('Gnani upstream request failed with status', upstream.status)
      return res.status(502).json({ detail: 'Gnani could not complete the model request.' })
    }

    const result = await upstream.json()
    const outputText = result?.choices?.[0]?.message?.content
    if (typeof outputText !== 'string' || !outputText.trim()) {
      return res.status(502).json({ detail: 'Gnani returned an incomplete or empty model response.' })
    }

    return res.status(200).json({ output_text: outputText })
  } catch (error) {
    console.error('Gnani proxy request failed', error instanceof Error ? error.message : 'Unknown error')
    return res.status(502).json({ detail: 'The Gnani service is temporarily unavailable.' })
  }
}

function safeJsonParse(value) {
  try {
    return JSON.parse(value)
  } catch {
    return null
  }
}
