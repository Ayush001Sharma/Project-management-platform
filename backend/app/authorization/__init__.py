"""Centralized Policy-Based Access Control. See docs/pbac.md.

Routers/services use only what is exported here.
"""

from app.authorization.actions import Action
from app.authorization.authorization_errors import (
    AuthorizationDenied,
    PolicyRuleViolation,
    TaskCompletionNotAllowed,
)
from app.authorization.decision import Decision, DecisionKind, Violation
from app.authorization.helpers import accessible_project_ids_query, tasks_assigned_to
from app.authorization.policy_engine import authorize, evaluate
from app.authorization.validators import ensure_assignee_is_member

__all__ = [
    "Action",
    "AuthorizationDenied",
    "Decision",
    "DecisionKind",
    "PolicyRuleViolation",
    "TaskCompletionNotAllowed",
    "Violation",
    "accessible_project_ids_query",
    "authorize",
    "ensure_assignee_is_member",
    "evaluate",
    "tasks_assigned_to",
]
