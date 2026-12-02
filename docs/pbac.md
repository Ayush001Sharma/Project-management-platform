# Policy-Based Access Control (PBAC)

Every authorization decision in the backend is made in one place:
`backend/app/authorization`. Routers and services never compare owner, creator or
assignee ids and never query memberships themselves; they call
`authorize(user, action, resource, db=..., context=...)`.

## Why PBAC rather than RBAC

Role-based access control answers "what role does this user have?" (admin, editor,
viewer) and grants permissions per role. That does not fit this domain, because almost
every rule depends on the user's **relationship to a specific resource** and on the
**resource's state**:

- "Can update this task" depends on whether the user created it or is assigned to it.
- "Can delete this task" depends on who owns *its project* **and** whether the task is
  still in `Todo`.
- "Can complete this task" depends on the task's own data (assignee, title, description).

Modelling that with roles would need a role per project per user and would still not
capture state. PBAC expresses each rule directly as a small function of
`(user, resource, context)`, keeps all rules in one reviewable table, and makes each one
individually testable. There are no global roles in this system.

## Layout

| File | Purpose |
| --- | --- |
| `actions.py` | `Action` enum: the only definition of every action string (`project:view`, ...). |
| `decision.py` | `Decision(allowed, reason, kind, violations)`; kinds are `allow`, `forbidden`, `rule_violation`. |
| `registry.py` | The policy table and the `@policy(action, resource=..., rule=...)` decorator. |
| `project_policies.py` | Policies whose resource is a `Project`. |
| `task_policies.py` | Policies about tasks (`task:create` acts on a `Project`, the rest on a `Task`). |
| `helpers.py` | `is_project_member`, `is_project_owner` (used only inside this package), plus the scoping helpers services use: `accessible_project_ids_query` and `tasks_assigned_to` (a data filter for "My Tasks"; it lives here because assignee comparisons are reserved for this package). |
| `validators.py` | `ensure_assignee_is_member`: a validation rule, not a permission. Raises **422** "Assignee must be a member of the project". |
| `membership_store.py` | Membership *persistence* (add, list, remove members; member counts). It makes no permission decisions: callers run `authorize()` first and own the transaction. It lives here so every membership query and owner comparison stays in this package. |
| `authorization_errors.py` | `AuthorizationDenied` (403), `PolicyRuleViolation` / `TaskCompletionNotAllowed` (422). |
| `policy_engine.py` | `authorize()` (enforces) and `evaluate()` (returns a `Decision` without raising). |

## How `authorize()` works

```python
authorize(current_user, Action.TASK_DELETE, task, db=db)
```

1. **Missing user**: if `user` is `None`, deny.
2. **Normalise the action**: the action (an `Action` or its string value) is parsed into
   `Action`. An unknown string is denied.
3. **Look up the policy** in the registry. Each `Action` maps to exactly one policy; an
   action with no registered policy is denied. The engine contains no per-action
   `if/else`: it is a table lookup.
4. **Check the resource type**: each policy declares the resource type it accepts
   (`Project` or `Task`). A `None` resource or the wrong type is denied, so a caller
   cannot accidentally pass a task where a project is expected.
5. **Evaluate**: the policy function runs with `(user, resource, db, context)` and
   returns a `Decision`.
6. **Allow** → `authorize()` returns `None` and the caller continues.
7. **Deny** → the denial is logged at INFO (`user`, `action`, `resource` id, kind,
   reason; never tokens), then:
   - `forbidden` decisions raise `AuthorizationDenied` → **HTTP 403**;
   - `rule_violation` decisions raise the 422 error mapped to that action
     (`TaskCompletionNotAllowed` for `task:complete`, otherwise `PolicyRuleViolation`).

**Every path fails closed.** There is no default-allow branch anywhere in the engine.

`evaluate()` runs steps 1–5 and returns the `Decision` without raising or logging. It is
meant for computing UI permission flags (e.g. "show the Delete button").

## Policy table

| Action | Resource | Rule | Failure |
| --- | --- | --- | --- |
| `project:view` | Project | User has a membership row in the project | 403 |
| `project:update` | Project | User is the project owner | 403 |
| `project:delete` | Project | User is the project owner | 403 |
| `project:manage_members` | Project | User is the project owner | 403 |
| `task:create` | Project | User is a member of the project | 403 |
| `task:view` | Task | User is a member of the task's project (delegates to `project:view`) | 403 |
| `task:update` | Task | User is the task's creator **or** its assignee | 403 |
| `task:delete` | Task | User owns the task's project **and** task status is `Todo` | 403 |
| `task:complete` | Task | Task (after the proposed change) has an assignee **and** a non-blank title **and** a non-blank description | 422 |

A guard test fails if an `Action` is added without a registered policy.

## Denials and responses

All errors go through the global handlers, so clients always get the standard envelope.

**403**: the message is the policy's reason, which is written to be safe to show:

```json
{"success": false, "message": "Only the project owner can update this project", "errors": {"action": "project:update"}}
```

**422 (task completion)**: every unmet condition is listed, not only the first:

```json
{
  "success": false,
  "message": "Task cannot be marked as Completed",
  "errors": [
    {"field": "assignee_id", "message": "Task must have an assignee"},
    {"field": "description", "message": "Task must have a description"}
  ]
}
```

Completion failures are 422 rather than 403 because the user is allowed to act; the
task's data does not yet satisfy a business rule.

## Design decisions

- **`project:view` is membership-based, not ownership-based.** The owner passes because
  they are auto-added as a member on project creation and can never be removed. The
  policy does not special-case the owner.
- **`task:view` delegates to the `project:view` policy** rather than re-implementing the
  membership check.
- **`task:update` is creator-or-assignee only.** Plain project membership is not enough,
  and neither is project ownership: the owner can update a task only if they created it
  or are assigned to it. The owner can still *delete* `Todo` tasks.
- **`task:update` does not re-check membership.** Per the spec it checks only
  creator/assignee, so a creator who has since been removed from the project can still
  update the task. However, `task:view` is member-only, so in practice they can no
  longer find or open it. (Removing a member also clears them as assignee, so this only
  affects creators.) This is covered by a test.
- **`task:delete` needs both conditions.** A non-owner is told "Only the project owner
  can delete tasks"; an owner with a non-`Todo` task is told "Only tasks in Todo status
  can be deleted". Both are 403s, as specified.
- **`task:complete` judges the task as it *would be*.** The caller passes the proposed
  changes in `context` (`assignee_id`, `title`, `description`); keys present in `context`
  override stored values, even when the new value is `None`. This lets a single update
  that sets an assignee *and* status `Completed` succeed, and stops one that clears the
  assignee while completing. Blank means empty after trimming whitespace.
- **`task:complete` does not check who is acting.** It is a pure business rule. A
  request that completes a task must authorize `task:update` (who) **and**
  `task:complete` (whether the task qualifies). The task service runs `task:complete`
  whenever the *resulting* status is Completed, including edits to a task that is
  already Completed, so an edit can never leave a Completed task without an assignee,
  title or description.
- **Scoping lists.** `accessible_project_ids_query(user)` returns a `SELECT` of the
  project ids the user is a member of. List, search and dashboard queries filter with it
  (`Task.project_id.in_(...)`), so visibility rules stay centralized too.
- **Missing resources are the caller's job.** Services look the resource up and raise
  404 if it does not exist *before* calling `authorize()`. Non-members asking for an
  existing project get 403, per the HTTP mapping in the project rules.

## Keeping authorization in one place

`backend/app/tests/test_architecture.py` scans `app/routers` and `app/services` and
fails if it finds:

- owner/creator/assignee id comparisons (`.owner_id ==`, `== x.created_by`, ...);
- membership queries (`select(ProjectMember`, `ProjectMember.user_id`, ...);
- calls to `is_project_member` / `is_project_owner`;
- hand-raised `ForbiddenError` / `AuthorizationDenied`.

Legitimate data access (for example, deleting a membership row when the owner removes a
member) can be whitelisted on that line with a comment that states the reason:

```python
stmt = delete(ProjectMember).where(ProjectMember.user_id == user_id)  # authz-allow: data op after authorize()
```

The guard has its own tests proving it catches each pattern and ignores legitimate code
such as `Project(owner_id=current_user.id)`.
