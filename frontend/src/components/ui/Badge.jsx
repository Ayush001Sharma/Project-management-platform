import {
  ArrowDownIcon,
  ArrowUpIcon,
  CheckCircleIcon,
  CircleIcon,
  HalfCircleIcon,
  MinusIcon,
} from './icons'

const TONES = {
  gray: 'bg-gray-100 text-gray-700 ring-gray-300',
  blue: 'bg-blue-50 text-blue-700 ring-blue-200',
  green: 'bg-green-50 text-green-700 ring-green-200',
  amber: 'bg-amber-50 text-amber-800 ring-amber-200',
  red: 'bg-red-50 text-red-700 ring-red-200',
  indigo: 'bg-indigo-50 text-indigo-700 ring-indigo-200',
}

/**
 * Small label.
 * @param {'gray'|'blue'|'green'|'amber'|'red'|'indigo'} [tone='gray']
 * @param {React.ComponentType} [icon] optional leading icon
 */
export default function Badge({ tone = 'gray', icon: IconComponent, children, className = '' }) {
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset ${TONES[tone] || TONES.gray} ${className}`}
    >
      {IconComponent ? <IconComponent className="h-3.5 w-3.5" /> : null}
      {children}
    </span>
  )
}

// Each value has its own icon AND its text label, so meaning never relies on colour alone.
const STATUS = {
  Todo: { tone: 'gray', icon: CircleIcon },
  'In Progress': { tone: 'blue', icon: HalfCircleIcon },
  Completed: { tone: 'green', icon: CheckCircleIcon },
}

const PRIORITY = {
  Low: { tone: 'gray', icon: ArrowDownIcon },
  Medium: { tone: 'amber', icon: MinusIcon },
  High: { tone: 'red', icon: ArrowUpIcon },
}

/** Task status badge. @param {'Todo'|'In Progress'|'Completed'} status */
export function StatusBadge({ status }) {
  const config = STATUS[status] || { tone: 'gray' }
  return (
    <Badge tone={config.tone} icon={config.icon}>
      {status}
    </Badge>
  )
}

/** Task priority badge. @param {'Low'|'Medium'|'High'} priority */
export function PriorityBadge({ priority }) {
  const config = PRIORITY[priority] || { tone: 'gray' }
  return (
    <Badge tone={config.tone} icon={config.icon}>
      <span className="sr-only">Priority: </span>
      {priority}
    </Badge>
  )
}
