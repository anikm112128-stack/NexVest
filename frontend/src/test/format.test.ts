import { describe, expect, it } from 'vitest'
import { inr, number } from '../components/Widgets'

describe('Indian number formatting', () => {
  it('groups rupees in the Indian lakh/crore system', () => {
    expect(inr(1234567, 0)).toContain('12,34,567')
  })

  it('formats plain numbers with the requested fixed digits', () => {
    expect(number(24682.4, 2)).toBe('24,682.40')
    expect(number(0.129, 1)).toBe('0.1')
  })
})
