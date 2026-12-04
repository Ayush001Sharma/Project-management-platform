#!/usr/bin/env python3
"""Seed obviously fake demo data through the real API (standard library only).

    python scripts/seed_demo_data.py                       # through the frontend proxy
    python scripts/seed_demo_data.py http://localhost:8000/api

Creates four demo users (password DemoPass123), three projects and twelve tasks with
mixed statuses, priorities and some overdue due dates. This is the data shown in
docs/screenshots. Run it once on an empty database: re-running stops at the first
existing user (409). Sign in as alex.demo@example.com to see the owner's view.
"""

import json
import sys
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone

API = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000/api"
PASSWORD = "DemoPass123"


def call(method, path, token=None, body=None, expect=None):
    req = urllib.request.Request(
        API + path,
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Content-Type": "application/json", **({"Authorization": f"Bearer {token}"} if token else {})},
    )
    try:
        with urllib.request.urlopen(req) as resp:
            status, payload = resp.status, json.loads(resp.read())
    except urllib.error.HTTPError as err:
        status, payload = err.code, json.loads(err.read())
    if expect and status != expect:
        raise SystemExit(f"{method} {path} -> {status} {payload}")
    return payload["data"]


now = datetime.now(timezone.utc)
iso = lambda days: (now + timedelta(days=days)).replace(hour=17, minute=0, second=0, microsecond=0).isoformat()

people = {
    "alex": ("Alex Demo", "alex.demo@example.com"),
    "blake": ("Blake Example", "blake.example@example.com"),
    "casey": ("Casey Sample", "casey.sample@example.com"),
    "drew": ("Drew Placeholder", "drew.placeholder@example.com"),
}
users = {}
for key, (name, email) in people.items():
    user = call("POST", "/auth/register", body={"name": name, "email": email, "password": PASSWORD}, expect=201)
    token = call("POST", "/auth/login", body={"email": email, "password": PASSWORD}, expect=200)["access_token"]
    users[key] = {"id": user["id"], "token": token, "email": email}

T = lambda k: users[k]["token"]
web = call("POST", "/projects", T("alex"), {"name": "Website Redesign", "description": "Refresh the marketing site before the spring launch: new landing page, pricing page and docs."}, 201)
mobile = call("POST", "/projects", T("blake"), {"name": "Mobile App Launch", "description": "Ship version 1.0 of the companion app to both app stores."}, 201)
ops = call("POST", "/projects", T("alex"), {"name": "Internal Tools", "description": "Small improvements to the team's internal dashboards."}, 201)
for project, owner, members in ((web, "alex", ["blake", "casey"]), (mobile, "blake", ["alex", "drew"]), (ops, "alex", ["casey"])):
    for m in members:
        call("POST", f"/projects/{project['id']}/members", T(owner), {"email": users[m]["email"]}, 201)

# (project, creator, title, description, assignee, priority, due in days, final status)
tasks = [
    (web, "alex", "Write landing page copy", "Headline, three feature blurbs and a call to action.\nKeep it under 150 words.", "alex", "High", -3, "In Progress"),
    (web, "alex", "Design pricing table", "Three tiers with a monthly/yearly toggle.", "casey", "High", 4, "Todo"),
    (web, "blake", "Set up analytics events", "Track sign-up clicks and pricing toggles.", "blake", "Medium", -1, "Todo"),
    (web, "casey", "Compress hero images", "Convert to WebP and lazy-load below the fold.", "casey", "Low", 10, "Completed"),
    (web, "alex", "Review accessibility of the nav", None, None, "Medium", 7, "Todo"),
    (web, "blake", "Migrate blog posts", "Move the last 20 posts from the old CMS.", "alex", "Medium", 14, "Todo"),
    (web, "alex", "Publish the new docs index", "Group guides by topic; add search.", "alex", "Low", -6, "Completed"),
    (mobile, "blake", "Submit build to the app stores", "Prepare screenshots and release notes.", "blake", "High", 2, "In Progress"),
    (mobile, "drew", "Fix login crash on older phones", "Repro steps in the bug tracker.", "alex", "High", -2, "In Progress"),
    (mobile, "alex", "Write release notes", "Highlight offline mode and dark theme.", "alex", "Medium", 5, "Todo"),
    (mobile, "blake", "Beta feedback round-up", "Summarise feedback from 40 beta testers.", "drew", "Low", None, "Completed"),
    (ops, "alex", "Archive unused reports", None, "casey", "Low", 21, "Todo"),
]
for project, creator, title, description, assignee, priority, due, status in tasks:
    body = {"title": title, "description": description, "priority": priority, "assignee_id": users[assignee]["id"] if assignee else None, "due_date": iso(due) if due is not None else None}
    task = call("POST", f"/projects/{project['id']}/tasks", T(creator), body, 201)
    if status != "Todo":
        call("PATCH", f"/tasks/{task['id']}", T(creator), {"status": status}, 200)

print(f"Seeded 4 users, 3 projects and {len(tasks)} tasks. Sign in as {users['alex']['email']} / {PASSWORD}")
