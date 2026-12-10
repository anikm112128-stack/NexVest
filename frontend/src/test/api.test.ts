import { describe, expect, it, vi } from 'vitest'

describe('websocket URL', () => {
  it('defaults to the page host when no API base is configured', async () => {
    vi.resetModules()
    const { wsUrl } = await import('../services/api')
    expect(wsUrl('case-1')).toBe(`ws://${location.host}/ws/investigations/case-1`)
  })

  it('derives wss from an https API base and encodes the case id', async () => {
    vi.stubEnv('VITE_API_URL', 'https://api.example.com/')
    vi.resetModules()
    const { wsUrl } = await import('../services/api')
    expect(wsUrl('case 1')).toBe('wss://api.example.com/ws/investigations/case%201')
    vi.unstubAllEnvs()
  })
})
