import { render, screen } from '@testing-library/react'
import { describe, expect, it } from 'vitest'
import { PlainBrief } from '../components/PlainBrief'
import type { PlainLanguageBrief } from '../types'

const brief: PlainLanguageBrief = {
  title: 'The same conclusion, without the jargon',
  one_liner: 'Demo Co: watchlist. This is a practice case.',
  sections: [
    { heading: 'What we looked at', body: 'A practice company packet with made-up numbers.' },
    { heading: 'What we decided', body: 'A watchlist is not a buy or a sell signal.' },
  ],
  glossary: [{ term: 'Watchlist', meaning: 'Kept under observation with no position taken.' }],
  readability: { avg_words_per_sentence: 12.5, jargon_terms_defined: 1 },
  note: 'Research demonstration, not financial advice.',
}

describe('PlainBrief', () => {
  it('renders every section, the glossary and the readability meta', () => {
    render(<PlainBrief brief={brief} />)
    expect(screen.getByText('The same conclusion, without the jargon')).toBeInTheDocument()
    expect(screen.getByText('What we looked at')).toBeInTheDocument()
    expect(screen.getByText('A watchlist is not a buy or a sell signal.')).toBeInTheDocument()
    expect(screen.getByText('Watchlist')).toBeInTheDocument()
    expect(screen.getByText(/12.5 words per sentence/)).toBeInTheDocument()
    expect(screen.getByText(/not financial advice/)).toBeInTheDocument()
  })

  it('shows a pending state when the investigation has no brief yet', () => {
    render(<PlainBrief />)
    expect(screen.getByText(/investor brief appears after the investigation completes/i)).toBeInTheDocument()
  })
})
