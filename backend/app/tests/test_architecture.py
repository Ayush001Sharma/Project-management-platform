"""Architecture guard: authorization logic must not leak out of app/authorization.

Scans app/routers and app/services for direct ownership/membership comparisons,
membership queries, membership helper calls and hand-raised 403s. Every check
like that belongs in a policy behind authorize().

A line can be whitelisted explicitly with a trailing comment explaining why:
    ... # authz-allow: <reason>
(e.g. a service that *creates* a membership row, which is data access, not a check).
"""

import re
from pathlib import Path

import pytest

APP_DIR = Path(__file__).resolve().parents[1]
SCANNED_DIRS = [APP_DIR / "routers", APP_DIR / "services"]

ALLOW_MARKER = re.compile(r"#\s*authz-allow:\s*\S+")

FORBIDDEN_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"\.owner_id\s*[!=]="), "ownership comparison"),
    (re.compile(r"[!=]=\s*[\w.()]*\.owner_id\b"), "ownership comparison"),
    (re.compile(r"\.created_by\s*[!=]="), "creator comparison"),
    (re.compile(r"[!=]=\s*[\w.()]*\.created_by\b"), "creator comparison"),
    (re.compile(r"\.assignee_id\s*[!=]="), "assignee comparison"),
    (re.compile(r"[!=]=\s*[\w.()]*\.assignee_id\b"), "assignee comparison"),
    (re.compile(r"\bProjectMember\.(user_id|project_id)\b"), "membership query"),
    (re.compile(r"\b(select|query)\(\s*ProjectMember\b"), "membership query"),
    (re.compile(r"\bis_project_(member|owner)\s*\("), "membership/ownership helper call"),
    (re.compile(r"\b(ForbiddenError|AuthorizationDenied)\s*\("), "hand-raised authorization error"),
]


def find_violations(source: str) -> list[tuple[int, str, str]]:
    violations = []
    for lineno, line in enumerate(source.splitlines(), start=1):
        if ALLOW_MARKER.search(line):
            continue
        for pattern, label in FORBIDDEN_PATTERNS:
            if pattern.search(line):
                violations.append((lineno, label, line.strip()))
    return violations


def scanned_files() -> list[Path]:
    return sorted(path for directory in SCANNED_DIRS for path in directory.rglob("*.py"))


def test_scanned_directories_exist_and_have_files():
    assert all(directory.is_dir() for directory in SCANNED_DIRS)
    assert scanned_files(), "nothing to scan"


def test_no_authorization_logic_in_routers_or_services():
    problems = []
    for path in scanned_files():
        for lineno, label, line in find_violations(path.read_text(encoding="utf-8")):
            problems.append(f"{path.relative_to(APP_DIR)}:{lineno}: {label}: {line}")
    assert not problems, (
        "Authorization logic found outside app/authorization; use authorize() "
        "or whitelist with '# authz-allow: <reason>':\n" + "\n".join(problems)
    )


# --- the guard itself must actually catch things ----------------------------------------------


@pytest.mark.parametrize(
    "snippet",
    [
        "if project.owner_id == current_user.id:",
        "if current_user.id != project.owner_id:",
        "if task.created_by == user.id:",
        "allowed = user.id == task.assignee_id",
        "stmt = select(ProjectMember).where(ProjectMember.user_id == user.id)",
        "db.query(ProjectMember).filter_by(project_id=pid)",
        "if not is_project_member(db, user.id, project.id):",
        "if is_project_owner(user.id, project): pass",
        'raise ForbiddenError("nope")',
        'raise AuthorizationDenied("nope")',
    ],
)
def test_guard_detects_authorization_logic(snippet):
    assert find_violations(snippet), f"guard missed: {snippet}"


@pytest.mark.parametrize(
    "snippet",
    [
        "authorize(current_user, Action.PROJECT_UPDATE, project, db=db)",
        "project = Project(name=data.name, owner_id=current_user.id)",
        "task = Task(created_by=user.id, assignee_id=data.assignee_id)",
        "stmt = select(Task).where(Task.project_id.in_(accessible_project_ids_query(user)))",
        "db.add(ProjectMember(project_id=project.id, user_id=user.id))",
    ],
)
def test_guard_allows_legitimate_code(snippet):
    assert find_violations(snippet) == []


def test_guard_respects_explicit_whitelist_with_reason():
    whitelisted = "stmt = delete(ProjectMember).where(ProjectMember.user_id == uid)  # authz-allow: data op"
    assert find_violations(whitelisted) == []
    # A bare marker without a reason does not count.
    assert find_violations("x = ProjectMember.user_id  # authz-allow:")
