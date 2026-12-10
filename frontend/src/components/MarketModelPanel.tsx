import { useEffect, useState } from 'react'
import { Database, ShieldCheck } from 'lucide-react'
import { api } from '../services/api'
import type { MarketFundamentals, MarketModelOverview, MarketModelPrediction } from '../types'
import { DemoTag } from './Widgets'

export function MarketModelPanel({ symbol }: { symbol?: string }) {
  // Only real NSE/BSE tickers can appear in the attributed sample; the
  // fictional demo issuer (SIM:NVST) is intentionally not looked up.
  const marketSymbol = symbol && /^[A-Za-z0-9.^=-]{1,24}$/.test(symbol) ? symbol : undefined
  const [overview, setOverview] = useState<MarketModelOverview>()
  const [prediction, setPrediction] = useState<MarketModelPrediction>()
  const [fundamentals, setFundamentals] = useState<MarketFundamentals>()
  const [error, setError] = useState<string>()

  useEffect(() => {
    let live = true
    setError(undefined)
    void api.marketModel()
      .then(data => { if (live) setOverview(data) })
      .catch(err => { if (live) setError(err instanceof Error ? err.message : 'Model unavailable') })
    setPrediction(undefined)
    setFundamentals(undefined)
    if (marketSymbol) {
      void api.marketModelPrediction(marketSymbol).then(data => { if (live) setPrediction(data) }).catch(() => { if (live) setPrediction(undefined) })
      void api.marketFundamentals(marketSymbol).then(data => { if (live) setFundamentals(data) }).catch(() => { if (live) setFundamentals(undefined) })
    }
    return () => { live = false }
  }, [marketSymbol])

  if (error) return <section className="panel market-model-panel">
    <div className="panel-head"><div><h2>Market training model</h2><p>Point-in-time NSE/BSE classifier</p></div><DemoTag label="UNAVAILABLE" /></div>
    <p className="model-empty">{error}</p>
  </section>

  if (!overview) return <section className="panel market-model-panel">
    <div className="panel-head"><div><h2>Market training model</h2><p>Loading the attributed model card…</p></div></div>
    <div className="model-empty"><div className="skeleton" style={{ height: 90 }} /></div>
  </section>

  const metrics = overview.test_metrics
  return <section className="panel market-model-panel">
    <div className="panel-head"><div><h2>Market training model</h2><p>{overview.model} · trained on attributed NSE/BSE point-in-time data</p></div><DemoTag label="HISTORICAL · NOT LIVE" /></div>
    <div className="model-grid">
      <div className="model-stat"><span>Training samples</span><b>{overview.training_sample_count.toLocaleString('en-IN')}</b><small>{overview.training_ticker_count} tickers</small></div>
      <div className="model-stat"><span>Holdout samples</span><b>{metrics.samples.toLocaleString('en-IN')}</b><small>{overview.test_issue_from} → {overview.test_issue_to}</small></div>
      <div className="model-stat"><span>Accuracy</span><b>{(metrics.accuracy * 100).toFixed(1)}%</b><small>baseline {(metrics.baseline_accuracy * 100).toFixed(1)}%</small></div>
      <div className="model-stat"><span>Brier score</span><b>{metrics.brier.toFixed(3)}</b><small>baseline {metrics.baseline_brier.toFixed(3)} · lower is better</small></div>
    </div>
    <div className="model-body">
      <div className="model-block">
        <h4>Freshness gate {marketSymbol && <span className="tiny-mono">{marketSymbol}</span>}</h4>
        {symbol && !marketSymbol ? <p>The fictional demo issuer has no NSE/BSE symbol in the attributed sample, so no model prediction is claimed.</p> : prediction ? <>
          <div className="model-gate"><ShieldCheck size={14} /><b>{prediction.status.replaceAll('_', ' ')}</b></div>
          <p>{prediction.status === 'stale_data'
            ? `Latest observation ${prediction.latest_observation} is ${prediction.age_days} days old; the model withholds current predictions after ${overview.data_stale_after_days} days.`
            : prediction.status === 'symbol_not_in_sample'
              ? 'This symbol is not in the attributed 99-symbol price sample, so no model prediction is fabricated.'
              : prediction.reason ?? 'The model is evaluated on a dated historical sample.'}</p>
        </> : <p>Select a case to check whether its symbol has a fresh, in-sample history.</p>}
      </div>
      <div className="model-block">
        <h4>Fundamentals sample {marketSymbol && <span className="tiny-mono">{marketSymbol}</span>}</h4>
        {fundamentals && fundamentals.count ? <>
          <div className="model-gate"><Database size={14} /><b>{fundamentals.count} as-reported records</b></div>
          <p>{fundamentals.note}</p>
          {fundamentals.records.slice(0, 2).map(record => <p key={record.key} className="model-record">{record.date} · {record.metric_value}</p>)}
        </> : <p>No attributed fundamentals were loaded for this symbol.</p>}
      </div>
      <div className="model-block">
        <h4>Discipline</h4>
        <p>The model predicts a {overview.horizon_sessions}-session return bucket from lagged returns, volatility and drawdown. Probabilities are <b>not calibrated</b> and the sample is stale for current-market forecasts. {overview.leakage_controls.length} leakage controls are documented in the model card.</p>
        <p className="model-source">Source: {overview.source} · {overview.license}</p>
      </div>
    </div>
  </section>
}
