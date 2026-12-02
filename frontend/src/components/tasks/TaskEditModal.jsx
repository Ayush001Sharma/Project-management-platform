import { useState } from 'react'

import ApiErrorAlert from '../ApiErrorAlert'
import { Button, Modal } from '../ui'
import { useForm } from '../../hooks/useForm'
import { useToast } from '../../hooks/useToast'
import * as taskService from '../../services/taskService'
import { getApiError, getErrorDetails } from '../../utils/errors'
import { changedFields, initialTaskValues } from '../../utils/taskChanges'
import { validateTask } from '../../utils/validators'
import TaskFields from './TaskFields'

function EditForm({ task, members, onClose, onSaved }) {
  const toast = useToast()
  const form = useForm(initialTaskValues(task))
  const { values, errors, formError, submitting } = form
  const [errorDetails, setErrorDetails] = useState([])

  // The project's members; fall back to the current assignee if they could not be loaded.
  const memberOptions = (members?.length ? members : task.assignee ? [task.assignee] : []).map((member) => ({
    value: member.id,
    label: member.name,
  }))

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    const validationErrors = validateTask(values)
    form.setErrors(validationErrors)
    form.setFormError('')
    setErrorDetails([])
    if (Object.keys(validationErrors).length > 0) {
      form.focusFirstError(validationErrors)
      return
    }

    const changes = changedFields(task, values)
    if (Object.keys(changes).length === 0) {
      toast.info('No changes to save')
      onClose()
      return
    }

    form.setSubmitting(true)
    try {
      const updated = await taskService.updateTask(task.id, changes)
      toast.success('Task updated')
      onSaved(updated)
    } catch (error) {
      const apiError = getApiError(error)
      form.setErrors(apiError.fieldErrors)
      form.setFormError(apiError.message)
      setErrorDetails(getErrorDetails(error))
      form.focusFirstError(apiError.fieldErrors)
      form.setSubmitting(false)
    }
  }

  return (
    <form ref={form.formRef} onSubmit={handleSubmit} noValidate className="space-y-4" aria-label="Edit task">
      {formError ? <ApiErrorAlert message={formError} details={errorDetails} /> : null}
      <TaskFields values={values} errors={errors} onChange={form.handleChange} memberOptions={memberOptions} />
      <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" loading={submitting}>
          Save changes
        </Button>
      </div>
    </form>
  )
}

/**
 * Edit a task. Sends ONLY the changed fields with PATCH.
 * @param {boolean} open
 * @param {object} task Task from the API
 * @param {Array} members the project's members ({id, name}) for the assignee select
 * @param {() => void} onClose
 * @param {(task) => void} onSaved
 */
export default function TaskEditModal({ open, task, members, onClose, onSaved }) {
  return (
    <Modal open={open} onClose={onClose} title="Edit task">
      {open ? <EditForm task={task} members={members} onClose={onClose} onSaved={onSaved} /> : null}
    </Modal>
  )
}
