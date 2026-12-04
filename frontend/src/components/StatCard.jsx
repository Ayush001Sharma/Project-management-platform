/**
 * Single statistic.
 * @param {string} label
 * @param {number} value
 * @param {string} [hint] short definition shown under the value
 */
export default function StatCard({ label, value, hint }) {
  return (
    <div className="rounded-lg border border-gray-200 bg-white p-4 shadow-sm">
      <dt className="text-sm font-medium text-gray-600">{label}</dt>
      <dd className="mt-1 text-3xl font-semibold tracking-tight text-gray-900">{value}</dd>
      {hint ? <dd className="mt-1 text-xs text-gray-500">{hint}</dd> : null}
    </div>
  )
}
