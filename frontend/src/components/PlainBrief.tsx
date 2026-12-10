import { BookOpenText, Info } from 'lucide-react'
import type { PlainLanguageBrief } from '../types'

export function PlainBrief({ brief }: { brief?: PlainLanguageBrief }) {
  if (!brief) return <div className="empty-inline"><BookOpenText size={15} />The investor brief appears after the investigation completes.</div>
  return <div className="plain-brief">
    <div className="plain-brief-hero">
      <span className="eyebrow">FIRST-TIME INVESTOR BRIEF</span>
      <h3>{brief.title}</h3>
      <p>{brief.one_liner}</p>
      <div className="plain-meta">
        <span>{brief.readability.avg_words_per_sentence} words per sentence on average</span>
        <span>{brief.readability.jargon_terms_defined} jargon terms defined</span>
      </div>
    </div>
    <div className="plain-sections">
      {brief.sections.map(section => <section key={section.heading}><h4>{section.heading}</h4><p>{section.body}</p></section>)}
    </div>
    <div className="plain-glossary">
      <h4>Glossary</h4>
      <dl>{brief.glossary.map(entry => <div key={entry.term}><dt>{entry.term}</dt><dd>{entry.meaning}</dd></div>)}</dl>
    </div>
    <p className="plain-note"><Info size={13} />{brief.note}</p>
  </div>
}
