import { Component, type ReactNode } from 'react'

/** Shows a recoverable message instead of a blank screen when a part of the page fails to load. */
export class ErrorBoundary extends Component<{ children: ReactNode; message?: string }, { failed: boolean }> {
  state = { failed: false }

  static getDerivedStateFromError() {
    return { failed: true }
  }

  render() {
    if (!this.state.failed) return this.props.children
    return (
      <div className="state state--error" role="alert">
        <p>{this.props.message ?? 'Part of this page failed to load.'}</p>
        <button type="button" className="btn btn--secondary" onClick={() => window.location.reload()}>
          Reload
        </button>
      </div>
    )
  }
}
