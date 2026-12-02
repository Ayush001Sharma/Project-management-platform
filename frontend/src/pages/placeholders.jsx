/*
 * Placeholder pages. Each is replaced by its real implementation in a later step;
 * they exist now so routing, the layout and navigation can be exercised end to end.
 */
import { useParams } from 'react-router-dom'

import PageHeader from '../components/PageHeader'
import { Card, EmptyState } from '../components/ui'
import { CheckSquareIcon, FolderIcon, HomeIcon } from '../components/ui/icons'
import { useAuth } from '../hooks/useAuth'
import { useDocumentTitle } from '../hooks/useDocumentTitle'

function ComingSoon({ icon, what }) {
  return (
    <Card>
      <EmptyState icon={icon} title="Coming soon" message={`${what} will appear here.`} />
    </Card>
  )
}

export function DashboardPage() {
  useDocumentTitle('Dashboard')
  const { user } = useAuth()
  return (
    <>
      <PageHeader title="Dashboard" description={`Welcome back, ${user?.name ?? ''}.`} />
      <ComingSoon icon={HomeIcon} what="Your project and task statistics" />
    </>
  )
}

export function ProjectsPage() {
  useDocumentTitle('Projects')
  return (
    <>
      <PageHeader title="Projects" description="Projects you are a member of." />
      <ComingSoon icon={FolderIcon} what="Your projects" />
    </>
  )
}

export function ProjectDetailsPage() {
  const { projectId } = useParams()
  useDocumentTitle('Project')
  return (
    <>
      <PageHeader title="Project" description={`Project ${projectId}`} />
      <ComingSoon icon={FolderIcon} what="Project details, members and tasks" />
    </>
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

export function TaskDetailsPage() {
  const { taskId } = useParams()
  useDocumentTitle('Task')
  return (
    <>
      <PageHeader title="Task" description={`Task ${taskId}`} />
      <ComingSoon icon={CheckSquareIcon} what="Task details" />
    </>
  )
}
