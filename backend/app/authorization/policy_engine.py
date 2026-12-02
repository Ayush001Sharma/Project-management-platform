"""The public entry point of the authorization layer: authorize().

Flow:
  1. A missing user is denied.
  2. The action is normalised to an Action; unknown actions are denied.
  3. The policy registered for the action is looked up; no policy -> denied.
  4. The resource must be of the type the policy expects; otherwise denied.
  5. The policy returns a Decision. Allow -> return None. Deny -> log and raise
     AuthorizationDenied (403), or a PolicyRuleViolation subclass (422) for
     business-rule decisions such as task completion.

Everything fails closed: no path through the engine allows by default.
"""

import logging
from collections.abc import Mapping
from typing import Any

from sqlalchemy.orm import Session

from app.authorization.actions import Action
from app.authorization.authorization_errors import (
    AuthorizationDenied,
    PolicyRuleViolation,
    TaskCompletionNotAllowed,
)
from app.authorization.decision import Decision, DecisionKind
from app.authorization.registry import get_policy
from app.models import User

# Importing the policy modules registers their policies.
from app.authorization import project_policies, task_policies  # noqa: F401, E402  isort: skip

logger = logging.getLogger("app.authorization")

# Which 422 exception to raise for a business-rule denial, per action.
_RULE_VIOLATION_ERRORS: dict[Action, type[PolicyRuleViolation]] = {
    Action.TASK_COMPLETE: TaskCompletionNotAllowed,
}


def _parse_action(action: Action | str) -> Action | None:
    try:
        return Action(action)
    except ValueError:
        return None


def evaluate(
    user: User | None,
    action: Action | str,
    resource: Any,
    *,
    db: Session,
    context: Mapping[str, Any] | None = None,
) -> Decision:
    """Return the Decision for `user` doing `action` on `resource`, without raising.

    Useful for computing UI permission flags. Use authorize() to enforce.
    """
    if user is None:
        return Decision.forbid("Authentication is required")

    parsed = _parse_action(action)
    if parsed is None:
        return Decision.forbid("Unknown action")

    registered = get_policy(parsed)
    if registered is None:
        return Decision.forbid("No policy is defined for this action")

    if resource is None or not isinstance(resource, registered.resource_type):
        return Decision.forbid("Invalid resource for this action")

    return registered.check(user, resource, db, dict(context or {}))


def authorize(
    user: User | None,
    action: Action | str,
    resource: Any,
    *,
    db: Session,
    context: Mapping[str, Any] | None = None,
) -> None:
    """Enforce the policy for `action`. Returns None if allowed, raises if denied."""
    decision = evaluate(user, action, resource, db=db, context=context)
    if decision.allowed:
        return None

    parsed = _parse_action(action)
    action_name = parsed.value if parsed else str(action)
    resource_id = getattr(resource, "id", None)
    logger.info(
        "Authorization denied: user=%s action=%s resource=%s kind=%s reason=%s",
        getattr(user, "id", None),
        action_name,
        resource_id,
        decision.kind.value,
        decision.reason,
    )

    if decision.kind is DecisionKind.RULE_VIOLATION and parsed is not None:
        error_cls = _RULE_VIOLATION_ERRORS.get(parsed, PolicyRuleViolation)
        raise error_cls(decision.violations)
    raise AuthorizationDenied(decision.reason, action=action_name, resource_id=resource_id)
