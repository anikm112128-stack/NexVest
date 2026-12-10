import { Component, type ErrorInfo, type ReactNode } from 'react'

type Props = { children: ReactNode }
type State = { error: Error | null }

/**
 * Last-resort guard for render crashes. Data lives on the backend, so a UI
 * failure never loses a paper portfolio or research case - only the view.
 */
export class ErrorBoundary extends Component<Props, State> {
  state: State = { error: null }

  static getDerivedStateFromError(error: Error): State {
    return { error }
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('NexVest UI crashed', error, info.componentStack)
  }

  render() {
    if (!this.state.error) return this.props.children
    return (
      <div role="alert" className="app-error">
        <h1>Something went wrong</h1>
        <p>The terminal hit an unexpected error. Research cases and the paper portfolio are stored on the backend and are unaffected.</p>
        <pre>{this.state.error.message}</pre>
        <button onClick={() => window.location.reload()}>Reload the terminal</button>
      </div>
    )
  }
}
