/**
 * Centered card used by the login and register pages.
 * @param {string} title heading of the card
 * @param {string} [subtitle]
 * @param {React.ReactNode} [footer] content under the card (e.g. a link to the other page)
 */
export default function AuthLayout({ title, subtitle, footer, children }) {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-gray-50 px-4 py-10">
      <div className="w-full max-w-md">
        <p className="mb-6 text-center text-sm font-semibold tracking-wide text-indigo-600">
          Project Management Platform
        </p>
        <main className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm sm:p-8">
          <h1 className="text-xl font-semibold text-gray-900">{title}</h1>
          {subtitle ? <p className="mt-1 text-sm text-gray-600">{subtitle}</p> : null}
          <div className="mt-6">{children}</div>
        </main>
        {footer ? <div className="mt-6 text-center text-sm text-gray-600">{footer}</div> : null}
      </div>
    </div>
  )
}
