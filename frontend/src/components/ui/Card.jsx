/**
 * Card: white surface with border.
 * @param {string} [title] optional heading
 * @param {React.ReactNode} [actions] optional content on the right of the heading
 * @param {'div'|'section'|'article'} [as='div']
 */
export default function Card({ title, actions, as: Tag = 'div', className = '', children }) {
  return (
    <Tag className={`rounded-lg border border-gray-200 bg-white shadow-sm ${className}`}>
      {title || actions ? (
        <div className="flex items-center justify-between gap-4 border-b border-gray-200 px-4 py-3 sm:px-6">
          {title ? <h2 className="text-base font-semibold text-gray-900">{title}</h2> : <span />}
          {actions}
        </div>
      ) : null}
      <div className="p-4 sm:p-6">{children}</div>
    </Tag>
  )
}
