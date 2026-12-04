"""Policy table: maps each Action to exactly one policy function.

Policies register themselves with the @policy decorator in project_policies.py
and task_policies.py. The engine only ever looks actions up here, so it has no
per-action branching, and anything not registered is denied.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import Any

from sqlalchemy.orm import Session

from app.authorization.actions import Action
from app.authorization.decision import Decision
from app.models import User

PolicyCheck = Callable[[User, Any, Session, Mapping[str, Any]], Decision]


@dataclass(frozen=True)
class Policy:
    action: Action
    resource_type: type
    check: PolicyCheck
    rule: str  # Human-readable rule, used in docs and denial logs.


_REGISTRY: dict[Action, Policy] = {}


def policy(action: Action, *, resource: type, rule: str) -> Callable[[PolicyCheck], PolicyCheck]:
    """Register `fn` as the one policy for `action`, applying to resources of type `resource`."""

    def decorator(fn: PolicyCheck) -> PolicyCheck:
        if action in _REGISTRY:
            raise RuntimeError(f"A policy is already registered for {action.value}")
        _REGISTRY[action] = Policy(action=action, resource_type=resource, check=fn, rule=rule)
        return fn

    return decorator


def get_policy(action: Action) -> Policy | None:
    return _REGISTRY.get(action)


def registered_policies() -> Mapping[Action, Policy]:
    return MappingProxyType(_REGISTRY)
