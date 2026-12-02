import { Alert, Button, Input, Modal, Select, Textarea } from '../ui'
import { useForm } from '../../hooks/useForm'
import { useToast } from '../../hooks/useToast'
import * as taskService from '../../services/taskService'
import { localInputToUtcIso } from '../../utils/dates'
import { getApiError } from '../../utils/errors'
import { TASK_DESCRIPTION_MAX, TASK_TITLE_MAX, validateTask } from '../../utils/validators'
import { PRIORITY_OPTIONS } from '../../utils/taskOptions'

function TaskForm({ project, onClose, onCreated }) {
  const toast = useToast()
  // Field names match the API so backend 422 errors land on the right field.
  const form = useForm({ title: '', description: '', assignee_id: '', priority: 'Medium', due_date: '' })
  const { values, errors, formError, submitting } = form
  const memberOptions = project.members.map((member) => ({ value: member.id, label: member.name }))

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    const validationErrors = validateTask(values)
    form.setErrors(validationErrors)
    form.setFormError('')
    if (Object.keys(validationErrors).length > 0) {
      form.focusFirstError(validationErrors)
      return
    }

    form.setSubmitting(true)
    try {
      const task = await taskService.createTask(project.id, {
        title: values.title.trim(),
        description: values.description.trim() || null,
        assignee_id: values.assignee_id || null,
        priority: values.priority,
        due_date: localInputToUtcIso(values.due_date), // local input -> UTC
      })
      toast.success('Task created')
      onCreated(task)
    } catch (error) {
      const apiError = getApiError(error)
      form.setErrors(apiError.fieldErrors)
      // Show the summary only when no field explains the problem.
      form.setFormError(Object.keys(apiError.fieldErrors).length ? '' : apiError.message)
      form.focusFirstError(apiError.fieldErrors)
      form.setSubmitting(false)
    }
  }

  return (
    <form ref={form.formRef} onSubmit={handleSubmit} noValidate className="space-y-4" aria-label="New task">
      {formError ? <Alert variant="error">{formError}</Alert> : null}
      <Input
        label="Title"
        name="title"
        required
        autoFocus
        maxLength={TASK_TITLE_MAX}
        value={values.title}
        onChange={form.handleChange}
        error={errors.title}
      />
      <Textarea
        label="Description"
        name="description"
        hint="Optional. Required before the task can be completed."
        maxLength={TASK_DESCRIPTION_MAX}
        value={values.description}
        onChange={form.handleChange}
        error={errors.description}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Assignee"
          name="assignee_id"
          placeholder="Unassigned"
          options={memberOptions}
          value={values.assignee_id}
          onChange={form.handleChange}
          error={errors.assignee_id}
        />
        <Select
          label="Priority"
          name="priority"
          options={PRIORITY_OPTIONS}
          value={values.priority}
          onChange={form.handleChange}
          error={errors.priority}
        />
      </div>
      <Input
        label="Due date"
        name="due_date"
        type="datetime-local"
        hint="Optional, in your local time."
        value={values.due_date}
        onChange={form.handleChange}
        error={errors.due_date}
      />
      <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" loading={submitting}>
          Create task
        </Button>
      </div>
    </form>
  )
}

/**
 * Create a task in `project` (any member may). The assignee list is the project's members.
 * @param {boolean} open
 * @param {object} project ProjectDetail (needs id and members)
 * @param {() => void} onClose
 * @param {(task) => void} onCreated
 */
export default function TaskFormModal({ open, project, onClose, onCreated }) {
  return (
    <Modal open={open} onClose={onClose} title="New task">
      {open ? <TaskForm project={project} onClose={onClose} onCreated={onCreated} /> : null}
    </Modal>
  )
}
