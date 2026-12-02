import { useState } from 'react'

import { Badge, Button, Card, ConfirmDialog, Input } from '../ui'
import { useToast } from '../../hooks/useToast'
import * as projectService from '../../services/projectService'
import { formatDate } from '../../utils/dates'
import { getApiError } from '../../utils/errors'
import { validateEmail } from '../../utils/validators'

function AddMemberForm({ projectId, onAdded }) {
  const toast = useToast()
  const [email, setEmail] = useState('')
  const [error, setError] = useState('')
  const [submitting, setSubmitting] = useState(false)

  async function handleSubmit(event) {
    event.preventDefault()
    if (submitting) return
    const validationError = validateEmail(email)
    setError(validationError)
    if (validationError) return

    setSubmitting(true)
    try {
      const member = await projectService.addMember(projectId, { email: email.trim().toLowerCase() })
      toast.success(`${member.name} was added to the project`)
      setEmail('')
      onAdded()
    } catch (err) {
      const apiError = getApiError(err)
      if (apiError.status === 404) {
        setError('No user with that email address. They need to create an account first.')
      } else if (apiError.status === 409 || apiError.status === 422) {
        setError(apiError.fieldErrors.email || apiError.message)
      } else {
        // e.g. 403 if ownership changed: keep the page, explain why.
        setError(apiError.message)
        toast.error(apiError.message)
      }
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-2 sm:flex-row sm:items-start" aria-label="Add member">
      <div className="flex-1">
        <Input
          label="Add member by email"
          name="email"
          type="email"
          autoComplete="off"
          placeholder="teammate@example.com"
          value={email}
          onChange={(event) => {
            setEmail(event.target.value)
            setError('')
          }}
          error={error}
        />
      </div>
      <Button type="submit" loading={submitting} className="sm:mt-6">
        Add member
      </Button>
    </form>
  )
}

/**
 * Members of a project. Owner-only controls (add/remove) are shown only when
 * `isOwner` is true; the backend enforces it either way.
 * @param {object} project ProjectDetail
 * @param {boolean} isOwner
 * @param {() => void} onChanged called after a member is added or removed
 */
export default function MembersSection({ project, isOwner, onChanged }) {
  const toast = useToast()
  const [toRemove, setToRemove] = useState(null)
  const [removing, setRemoving] = useState(false)
  const [removeError, setRemoveError] = useState('')

  function closeRemove() {
    setToRemove(null)
    setRemoveError('')
  }

  async function confirmRemove() {
    setRemoving(true)
    setRemoveError('')
    try {
      await projectService.removeMember(project.id, toRemove.id)
      toast.success(`${toRemove.name} was removed from the project`)
      closeRemove()
      onChanged()
    } catch (err) {
      const apiError = getApiError(err)
      setRemoveError(apiError.message)
      toast.error(apiError.message)
    } finally {
      setRemoving(false)
    }
  }

  return (
    <Card title={`Members (${project.members.length})`} as="section">
      {isOwner ? (
        <div className="mb-4 border-b border-gray-100 pb-4">
          <AddMemberForm projectId={project.id} onAdded={onChanged} />
        </div>
      ) : null}

      <ul className="-my-2 divide-y divide-gray-100" aria-label="Project members">
        {project.members.map((member) => (
          <li key={member.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
            <div className="min-w-0">
              <p className="flex items-center gap-2 font-medium text-gray-900">
                <span className="truncate">{member.name}</span>
                {member.is_owner ? <Badge tone="indigo">Owner</Badge> : null}
              </p>
              <p className="truncate text-sm text-gray-600">{member.email}</p>
              <p className="text-xs text-gray-500">
                Joined <time dateTime={member.joined_at}>{formatDate(member.joined_at)}</time>
              </p>
            </div>
            {isOwner && !member.is_owner ? (
              <Button variant="secondary" size="sm" onClick={() => setToRemove(member)} aria-label={`Remove ${member.name}`}>
                Remove
              </Button>
            ) : null}
          </li>
        ))}
      </ul>

      <ConfirmDialog
        open={Boolean(toRemove)}
        title="Remove member"
        confirmLabel="Remove member"
        busy={removing}
        error={removeError}
        onCancel={closeRemove}
        onConfirm={confirmRemove}
      >
        <p>
          Remove <strong>{toRemove?.name}</strong> from <strong>{project.name}</strong>?
        </p>
        <p>Tasks assigned to {toRemove?.name} in this project will become unassigned. They will lose access to the project.</p>
      </ConfirmDialog>
    </Card>
  )
}
