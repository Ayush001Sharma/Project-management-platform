import { Input, Select, Textarea } from '../ui'
import { PRIORITY_OPTIONS } from '../../utils/taskOptions'
import { TASK_DESCRIPTION_MAX, TASK_TITLE_MAX } from '../../utils/validators'

/**
 * The editable task fields shared by the create and edit forms. Field names
 * match the API so backend 422 errors land on the right field.
 * @param {object} values {title, description, assignee_id, priority, due_date}
 * @param {object} errors field errors
 * @param {(event) => void} onChange
 * @param {Array<{value, label}>} memberOptions assignee choices ("Unassigned" is added)
 */
export default function TaskFields({ values, errors, onChange, memberOptions }) {
  return (
    <>
      <Input
        label="Title"
        name="title"
        required
        autoFocus
        maxLength={TASK_TITLE_MAX}
        value={values.title}
        onChange={onChange}
        error={errors.title}
      />
      <Textarea
        label="Description"
        name="description"
        hint="Optional. Required before the task can be completed."
        maxLength={TASK_DESCRIPTION_MAX}
        value={values.description}
        onChange={onChange}
        error={errors.description}
      />
      <div className="grid gap-4 sm:grid-cols-2">
        <Select
          label="Assignee"
          name="assignee_id"
          placeholder="Unassigned"
          options={memberOptions}
          value={values.assignee_id}
          onChange={onChange}
          error={errors.assignee_id}
        />
        <Select
          label="Priority"
          name="priority"
          options={PRIORITY_OPTIONS}
          value={values.priority}
          onChange={onChange}
          error={errors.priority}
        />
      </div>
      <Input
        label="Due date"
        name="due_date"
        type="datetime-local"
        hint="Optional, in your local time."
        value={values.due_date}
        onChange={onChange}
        error={errors.due_date}
      />
    </>
  )
}
