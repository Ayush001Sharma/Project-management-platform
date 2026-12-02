"""The result type every policy returns."""

import enum
from dataclasses import dataclass, field


class DecisionKind(enum.StrEnum):
    ALLOW = "allow"
    # The user is not permitted to do this (HTTP 403).
    FORBIDDEN = "forbidden"
    # The user may act, but the resource's state breaks a business rule (HTTP 422).
    RULE_VIOLATION = "rule_violation"


@dataclass(frozen=True)
class Violation:
    """One unmet condition of a business rule, e.g. ("assignee_id", "Task must have an assignee")."""

    field: str
    message: str


@dataclass(frozen=True)
class Decision:
    allowed: bool
    reason: str
    kind: DecisionKind
    violations: tuple[Violation, ...] = field(default=())

    @classmethod
    def allow(cls, reason: str = "Allowed") -> "Decision":
        return cls(allowed=True, reason=reason, kind=DecisionKind.ALLOW)

    @classmethod
    def forbid(cls, reason: str) -> "Decision":
        return cls(allowed=False, reason=reason, kind=DecisionKind.FORBIDDEN)

    @classmethod
    def rule_violation(cls, reason: str, violations: list[Violation]) -> "Decision":
        return cls(
            allowed=False,
            reason=reason,
            kind=DecisionKind.RULE_VIOLATION,
            violations=tuple(violations),
        )
