import { useState } from 'react'

import { Button, Card } from '../ui'
import { useTaskListQuery } from '../../hooks/useTaskListQuery'
import * as taskService from '../../services/taskService'
import TaskFormModal from './TaskFormModal'
import TaskListPanel from './TaskListPanel'

/**
 * The project's task list (shared TaskListPanel) plus the "New task" modal.
 * @param {object} project ProjectDetail
 * @param {number} refreshKey changing it refetches (e.g. after member changes)
 * @param {() => void} onTaskCreated lets the page refresh its summary
 */
export default function ProjectTasksSection({ project, refreshKey, onTaskCreated }) {
  const [createOpen, setCreateOpen] = useState(false)
  const [createdCount, setCreatedCount] = useState(0)
  const query = useTaskListQuery()

  return (
    <Card
      as="section"
      title="Tasks"
      actions={
        <Button size="sm" onClick={() => setCreateOpen(true)}>
          New task
        </Button>
      }
    >
      <TaskListPanel
        query={query}
        fetchPage={(params, options) => taskService.listProjectTasks(project.id, params, options)}
        deps={[project.id, refreshKey, createdCount]}
        emptyState={{
          title: 'No tasks yet',
          message: 'Create the first task for this project.',
          action: <Button onClick={() => setCreateOpen(true)}>New task</Button>,
        }}
      />

      <TaskFormModal
        open={createOpen}
        project={project}
        onClose={() => setCreateOpen(false)}
        onCreated={() => {
          setCreateOpen(false)
          setCreatedCount((count) => count + 1)
          onTaskCreated?.()
        }}
      />
    </Card>
  )
}
