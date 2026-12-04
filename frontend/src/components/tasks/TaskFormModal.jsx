import { Alert, Button, Modal } from '../ui'
import { useForm } from '../../hooks/useForm'
import { useToast } from '../../hooks/useToast'
import * as taskService from '../../services/taskService'
import { localInputToUtcIso } from '../../utils/dates'
import { getApiError } from '../../utils/errors'
import { validateTask } from '../../utils/validators'
import TaskFields from './TaskFields'

function TaskForm({ project, onClose, onCreated }) {
  const toast = useToast()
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
      <TaskFields values={values} errors={errors} onChange={form.handleChange} memberOptions={memberOptions} />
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
