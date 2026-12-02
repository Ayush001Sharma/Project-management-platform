import { Alert, Button, Input, Modal, Textarea } from '../ui'
import { useForm } from '../../hooks/useForm'
import { useToast } from '../../hooks/useToast'
import * as projectService from '../../services/projectService'
import { getApiError } from '../../utils/errors'
import { PROJECT_DESCRIPTION_MAX, PROJECT_NAME_MAX, validateProject } from '../../utils/validators'

function ProjectForm({ project, onClose, onSaved }) {
  const toast = useToast()
  const editing = Boolean(project)
  const form = useForm({ name: project?.name ?? '', description: project?.description ?? '' })
  const { values, errors, formError, submitting } = form

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    const validationErrors = validateProject(values)
    form.setErrors(validationErrors)
    form.setFormError('')
    if (Object.keys(validationErrors).length > 0) {
      form.focusFirstError(validationErrors)
      return
    }

    form.setSubmitting(true)
    const payload = { name: values.name.trim(), description: values.description.trim() || null }
    try {
      const saved = editing
        ? await projectService.updateProject(project.id, payload)
        : await projectService.createProject(payload)
      toast.success(editing ? 'Project updated' : 'Project created')
      onSaved(saved)
    } catch (error) {
      const apiError = getApiError(error)
      form.setErrors(apiError.fieldErrors)
      form.setFormError(apiError.message)
      form.setSubmitting(false)
    }
  }

  return (
    <form ref={form.formRef} onSubmit={handleSubmit} noValidate className="space-y-4" aria-label={editing ? 'Edit project' : 'New project'}>
      {formError ? <Alert variant="error">{formError}</Alert> : null}
      <Input
        label="Name"
        name="name"
        required
        autoFocus
        maxLength={PROJECT_NAME_MAX}
        value={values.name}
        onChange={form.handleChange}
        error={errors.name}
      />
      <Textarea
        label="Description"
        name="description"
        hint={`Optional, up to ${PROJECT_DESCRIPTION_MAX} characters.`}
        maxLength={PROJECT_DESCRIPTION_MAX}
        value={values.description}
        onChange={form.handleChange}
        error={errors.description}
      />
      <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
        <Button variant="secondary" onClick={onClose} disabled={submitting}>
          Cancel
        </Button>
        <Button type="submit" loading={submitting}>
          {editing ? 'Save changes' : 'Create project'}
        </Button>
      </div>
    </form>
  )
}

/**
 * Create (no `project`) or edit (`project` given) a project.
 * @param {boolean} open
 * @param {() => void} onClose
 * @param {(project) => void} onSaved called after a successful save (a toast is shown)
 */
export default function ProjectFormModal({ open, onClose, project, onSaved }) {
  return (
    <Modal open={open} onClose={onClose} title={project ? 'Edit project' : 'New project'}>
      {/* Mounted only while open, so every opening starts from fresh values. */}
      {open ? <ProjectForm project={project} onClose={onClose} onSaved={onSaved} /> : null}
    </Modal>
  )
}
