import { Component } from 'react'

/**
 * Last line of defence for rendering errors: shows a friendly page with a reload
 * button instead of a blank screen. (Data errors are handled per page; this only
 * catches bugs that throw while rendering.)
 */
export default class ErrorBoundary extends Component {
  constructor(props) {
    super(props)
    this.state = { hasError: false }
  }

  static getDerivedStateFromError() {
    return { hasError: true }
  }

  componentDidCatch(error, info) {
    // Visible in the browser console for debugging; nothing sensitive is shown to the user.
    console.error('Unhandled rendering error', error, info?.componentStack)
  }

  render() {
    if (!this.state.hasError) return this.props.children
    return (
      <main role="alert" className="flex min-h-screen flex-col items-center justify-center bg-gray-50 px-4 text-center">
        <h1 className="text-2xl font-semibold text-gray-900">Something went wrong</h1>
        <p className="mt-2 max-w-sm text-sm text-gray-600">
          An unexpected error occurred. Reloading the page usually fixes it.
        </p>
        <button
          type="button"
          onClick={() => (this.props.onReload ?? (() => window.location.reload()))()}
          className="mt-6 inline-flex min-h-10 items-center rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-indigo-500 focus-visible:ring-offset-2"
        >
          Reload page
        </button>
      </main>
    )
  }
}
