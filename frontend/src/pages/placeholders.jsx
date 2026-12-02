/*
 * Placeholder pages. Each is replaced by its real implementation in a later step;
 * they exist now so routing, the layout and navigation can be exercised end to end.
 */
import PageHeader from '../components/PageHeader'
import { Card, EmptyState } from '../components/ui'
import { CheckSquareIcon } from '../components/ui/icons'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

function ComingSoon({ icon, what }) {
  return (
    <Card>
      <EmptyState icon={icon} title="Coming soon" message={`${what} will appear here.`} />
    </Card>
  )
}

export function MyTasksPage() {
  useDocumentTitle('My Tasks')
  return (
    <>
      <PageHeader title="My Tasks" description="Tasks assigned to you across your projects." />
      <ComingSoon icon={CheckSquareIcon} what="Your tasks" />
    </>
  )
}
