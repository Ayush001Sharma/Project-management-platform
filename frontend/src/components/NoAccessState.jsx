import { Link } from 'react-router-dom'

import { Card, EmptyState } from './ui'
import { focusRing } from './ui/Button'
import { FolderIcon } from './ui/icons'

/**
 * Shown when a resource answers 404 or 403. Both get the same wording on purpose,
 * so the page does not reveal whether something exists.
 */
export default function NoAccessState({ what = 'Project', backTo = '/projects', backLabel = 'Back to projects' }) {
  return (
    <Card>
      <EmptyState
        icon={FolderIcon}
        title={`${what} not found or you don't have access`}
        message={`It may have been deleted, or you are not a member of this ${what.toLowerCase()}.`}
        action={
          <Link
            to={backTo}
            className={`inline-flex rounded-md bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700 ${focusRing}`}
          >
            {backLabel}
          </Link>
        }
      />
    </Card>
  )
}
