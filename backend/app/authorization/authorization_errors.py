"""Exceptions raised by authorize(). They extend core exceptions, so the global
handlers turn them into the standard error envelope."""

import uuid

from app.authorization.decision import Violation
from app.core.exceptions import ForbiddenError, UnprocessableEntityError


class AuthorizationDenied(ForbiddenError):
    """HTTP 403. The message is the policy's denial reason, which is safe to show."""

    def __init__(
        self,
        reason: str,
        *,
        action: str | None = None,
        resource_id: uuid.UUID | None = None,
    ) -> None:
        super().__init__(reason, errors={"action": action} if action else None)
        self.reason = reason
        self.action = action
        self.resource_id = resource_id


class PolicyRuleViolation(UnprocessableEntityError):
    """HTTP 422. A business rule checked by a policy is not met; lists every unmet condition."""

    default_message = "The request breaks a business rule"

    def __init__(self, violations: tuple[Violation, ...] | list[Violation], message: str | None = None):
        self.violations = tuple(violations)
        super().__init__(
            message or self.default_message,
            errors=[{"field": v.field, "message": v.message} for v in self.violations],
        )


class TaskCompletionNotAllowed(PolicyRuleViolation):
    default_message = "Task cannot be marked as Completed"
