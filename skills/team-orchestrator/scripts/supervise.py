#!/usr/bin/env python3
"""Record native agent handoffs. The supervisor, never this script, operates the host's agents."""

from __future__ import annotations

import argparse
import json
import time
from graphlib import TopologicalSorter
from pathlib import Path

from crew import ROLES, WRITERS, instructions
from dev_contract import (
    SAFE_TASK_ID_RE,
    matches_any_pattern,
    read_contract,
    validate_path,
)
from parallel_guard import conflict
from task_state import save_json, state_file_lock

ACTIVE = {"reserved", "running"}
HELD = ACTIVE | {"submitted"}
CHECKERS = {"review", "trial"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def text(value):
    return isinstance(value, str) and bool(value.strip())


def valid_id(value):
    return text(value) and bool(SAFE_TASK_ID_RE.fullmatch(value))


def check_independence(jobs, events=()):
    """Check declared identities independently of transient host handles and role aliases."""
    graph = {key: job["spec"]["depends_on"] for key, job in jobs.items()}
    contributors = {}
    checkers = {}
    for event in events:
        if event["action"] == "bind" and event.get("member"):
            role = jobs[event["job"]]["spec"]["role"]
            if role in CHECKERS:
                checkers[event["member"].casefold()] = role
    for key in TopologicalSorter(graph).static_order():
        spec = jobs[key]["spec"]
        member = spec.get("member", "").casefold()
        authors = {person.casefold() for person in spec.get("coauthors", [])}
        for dep in graph[key]:
            authors.update(contributors[dep])
        role = spec["role"]
        if member and role in CHECKERS:
            require(member not in authors, f"{key}: an author cannot independently check their own work.")
            require(checkers.setdefault(member, role) == role, "Use different members for review and trial.")
        if member and role not in CHECKERS:
            authors.add(member)
        contributors[key] = authors


def initialize(spec, interval, root):
    require(isinstance(spec, list) and spec, "Provide a nonempty JSON array of assignments.")
    require(interval > 0, "Check-in interval must be positive.")
    jobs = {}
    for item in spec:
        require(isinstance(item, dict), "Invalid job.")
        fields = {
            "id",
            "role",
            "member",
            "coauthors",
            "skills",
            "goal",
            "accept",
            "reads",
            "writes",
            "resources",
            "depends_on",
            "parallel",
            "reason",
        }
        require(not item.keys() - fields, f"Unexpected fields: {item.keys() - fields}")
        key = item.get("id")
        require(
            text(key) and SAFE_TASK_ID_RE.fullmatch(key) and key not in jobs, f"Invalid or duplicate ID: {key}"
        )
        role = item.get("role")
        require(text(role) and role in ROLES, f"Unknown role for {key}")
        if "member" in item:
            require(valid_id(item["member"]), f"Invalid member ID for {key}")
        for field in ("coauthors", "skills"):
            values = item.get(field, [])
            require(isinstance(values, list) and all(map(valid_id, values)), f"Invalid {field} for {key}")
        require(text(item.get("goal")) and text(item.get("accept")), f"Missing goal or accept for {key}")
        deps = item.get("depends_on")
        require(isinstance(deps, list) and all(map(text, deps)), f"{key} must declare depends_on.")
        conflict(item, item, root=root)  # Validate declarations, even for a single job.
        require(bool(item["writes"]) == (role in WRITERS), f"Incorrect write scope for {role}")
        for path in item["writes"]:
            validate_path(root, path)
            require(path not in ("*", "**", "**/*"), "Use a bounded write scope.")
        if role == "docs":
            require(
                all(p.lower().endswith((".md", ".rst", ".txt", ".mdx")) for p in item["writes"]),
                "Declare document paths for docs.",
            )
        if "parallel" in item:
            require(text(item["parallel"]), "Use a group name only for explicitly independent jobs.")
        if role == "solve":
            require(text(item.get("reason")), "Provide a specific reason for escalation.")
        jobs[key] = {"spec": item, "state": "waiting", "generation": 1, "handle": None}
    graph = {key: j["spec"]["depends_on"] for key, j in jobs.items()}
    parents = {}
    for key in TopologicalSorter(graph).static_order():
        require(key in jobs, f"Missing dependency: {key}")
        parents[key] = set(graph[key]).union(*(parents[d] for d in graph[key]))
    builds = {key for key, j in jobs.items() if j["spec"]["role"] in ("quick", "implement")}
    if builds:
        require(
            any(j["spec"]["role"] == "trial" and builds <= parents[k] for k, j in jobs.items()),
            "Include an independent trial downstream of all implementation jobs.",
        )
        reviews = [k for k, j in jobs.items() if j["spec"]["role"] == "review"]
        require(
            not reviews or any(builds <= parents[k] for k in reviews),
            "Schedule the final review downstream of all implementation jobs.",
        )
    check_independence(jobs)
    return {"interval": interval, "jobs": jobs, "events": []}


def name(job):
    spec = job["spec"]
    label = spec.get("member") or ROLES[spec["role"]]["name"]
    return f"{label}-{spec['id']}-{job['generation']}"


def blocked(job, active, jobs, root):
    item = job["spec"]
    for dep in item["depends_on"]:
        if jobs[dep]["state"] != "accepted":
            return f"Waiting for supervisor acceptance of {dep}"
    for previous in active:
        other = previous["spec"]
        if item.get("member") and item["member"].casefold() == other.get("member", "").casefold():
            return f"Member busy on {other['id']}"
        if not item.get("parallel") or item["parallel"] != other.get("parallel"):
            return f"Serial with {other['id']}"
        reason = conflict(item, other, root=root)
        if reason:
            return f"{other['id']}: {reason}"
    return None


def status(board, root):
    jobs = board["jobs"]
    active = [j for j in jobs.values() if j["state"] in HELD]
    ready, waiting, due = [], {}, []
    for key, job in jobs.items():
        if job["state"] == "waiting":
            reason = blocked(job, active, jobs, root)
            if reason:
                waiting[key] = reason
            else:
                ready.append(key)
                active.append(job)
        elif job["state"] in ACTIVE and time.time() - job["updated"] >= board["interval"]:
            due.append(key)
    return {
        "complete": all(j["state"] == "accepted" for j in jobs.values()),
        "next_batch": ready,
        "waiting": waiting,
        "check_in_due": due,
        "jobs": {
            k: {
                "name": name(j),
                "role": j["spec"]["role"],
                "member": j["spec"].get("member"),
                "state": j["state"],
                "handle": j["handle"],
                "attempt": j.get("attempt"),
                "last_note": j.get("note"),
                "verdict": j.get("verdict"),
            }
            for k, j in jobs.items()
        },
    }


def invalidate_dependents(jobs, key):
    affected = {key}
    for child in TopologicalSorter({k: j["spec"]["depends_on"] for k, j in jobs.items()}).static_order():
        job = jobs[child]
        if not affected.intersection(job["spec"]["depends_on"]):
            continue
        require(job["state"] not in ACTIVE, f"Stop and release dependent {child} before reopening {key}.")
        affected.add(child)
        if job["state"] != "waiting" or job["handle"]:
            job.update(
                state="waiting",
                handle=None,
                generation=job["generation"] + 1,
                note=f"Recheck after changes to {key}",
                verdict=None,
                revised=False,
            )


def transition(board, args, root):
    jobs, action = board["jobs"], args.action
    require(args.job in jobs, "Provide an existing job ID.")
    job = jobs[args.job]
    spec, state = job["spec"], job["state"]
    role = spec["role"]
    event = {"time": time.time(), "job": args.job, "name": name(job), "action": action}
    event["member"] = spec.get("member")
    require(args.member is None or action == "replace", "--member applies only to replace.")
    if action != "reserve":
        require(
            args.attempt is not None and args.attempt == job.get("attempt"), "Missing or stale --attempt number."
        )
    if action == "reserve":
        require(state == "waiting", "Job is not waiting.")
        active = [j for j in jobs.values() if j["state"] in HELD]
        reason = blocked(job, active, jobs, root)
        require(not reason, reason)
        if role in WRITERS:
            if (root / ".dev/tasks" / args.task_id / "plan.md").exists():
                plan, _, _ = read_contract(root, args.task_id)
                allowed = plan["allowed_files"] + [p[5:] for p in plan["cleanup_targets"] if p.startswith("file:")]
                for path in spec["writes"]:
                    require(
                        path in allowed
                        or (not any(c in path for c in "*?[") and matches_any_pattern(path, allowed)),
                        f"{path} is outside the plan. Use concrete paths or exact declared globs.",
                    )
            else:
                read_contract(root, args.task_id, spec["writes"])
        job.update(state="reserved", verdict=None, attempt=job.get("attempt", 0) + 1)
    elif action == "bind":
        require(state == "reserved" and text(args.handle), "Reserve first, then bind a real host handle.")
        if job["handle"]:
            require(args.handle == job["handle"], "Use replace before switching worker.")
        else:
            require(not any(e.get("handle") == args.handle for e in board["events"]), "Use a fresh worker handle.")
        job.update(state="running", handle=args.handle)
    else:
        require(text(args.note), "Record evidence, specific feedback or a handoff note with --note.")
        if action in ("progress", "submit"):
            require(state == "running" and args.handle == job["handle"], "Missing or stale worker handle.")
            if action == "submit":
                if role in CHECKERS:
                    require(args.verdict, "Review and trial require --verdict pass, fail or blocked.")
                job.update(state="submitted", verdict=args.verdict)
        elif action == "accept":
            require(state == "submitted", "Inspect a submitted artifact first.")
            require(job.get("verdict") not in ("fail", "blocked"), "Resolve the failure before accepting.")
            job["state"] = "accepted"
        elif action == "revise":
            require(state in ("accepted", "submitted"), "Feedback requires a delivery.")
            require(not job.get("revised") or state == "accepted", "Repeated miss. Replace the worker.")
            invalidate_dependents(jobs, args.job)
            job.update(state="waiting", revised=True, verdict=None)
        elif action == "replace":
            require(
                state in ACTIVE | {"submitted"} or (state == "waiting" and job["handle"]),
                "Replace a current worker only.",
            )
            require(args.stopped, "Confirm that the old worker has stopped before handing off.")
            if args.member is not None:
                require(valid_id(args.member), "Invalid replacement member ID.")
                old = spec.get("member")
                if old and old.casefold() != args.member.casefold() and role not in CHECKERS and job["handle"]:
                    spec.setdefault("coauthors", []).append(old)
                spec["member"] = args.member
                check_independence(jobs, board["events"])
                event["next_member"] = args.member
            event["previous_handle"] = job["handle"]
            job.update(state="waiting", generation=job["generation"] + 1, handle=None, revised=False, verdict=None)
        job["note"] = args.note
        event["note"] = args.note
    job["updated"] = event["time"]
    event.update(handle=job["handle"], attempt=job.get("attempt"), verdict=job.get("verdict"))
    board["events"].append(event)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--task-id", required=True)
    parser.add_argument("--repo-root", type=Path, default=Path.cwd())
    parser.add_argument(
        "action",
        choices=("init", "status", "reserve", "bind", "progress", "submit", "accept", "revise", "replace"),
    )
    parser.add_argument("job", nargs="?", help="Job ID, or path to the assignments JSON for init.")
    parser.add_argument("--handle")
    parser.add_argument("--member", help="New stable member ID on replacement. Omit to keep the current member.")
    parser.add_argument(
        "--attempt",
        type=int,
        help="Required after reserve for every worker or supervisor action. Use the assigned attempt number.",
    )
    parser.add_argument("--note")
    parser.add_argument("--interval", type=int, default=120, help="Check-in interval in seconds at init.")
    parser.add_argument("--verdict", choices=("pass", "fail", "blocked"))
    parser.add_argument("--stopped", action="store_true")
    args = parser.parse_args()
    root = args.repo_root.resolve()
    directory = root / ".dev/tasks" / args.task_id
    path = directory / "team.json"
    try:
        require(
            SAFE_TASK_ID_RE.fullmatch(args.task_id) and directory.resolve().is_relative_to(root),
            "Invalid task directory.",
        )
        if args.action == "init":
            require(args.job, "Provide a path to a JSON array.")
            board = initialize(json.loads(Path(args.job).read_text(encoding="utf-8")), args.interval, root)
            directory.mkdir(parents=True, exist_ok=True)
        with state_file_lock(directory):
            if args.action == "init":
                require(not path.exists(), "Team already exists. Inspect status.")
                require(not (directory / "state.json").exists(), "This task already uses CLI dispatch.")
                ignore = directory / ".gitignore"
                if not ignore.exists():
                    ignore.write_text("*\n", encoding="utf-8")
            else:
                board = json.loads(path.read_text(encoding="utf-8"))
                if args.action != "status":
                    transition(board, args, root)
            output = status(board, root)
            if args.action == "reserve":
                job = board["jobs"][args.job]
                role = job["spec"]["role"]
                output = {
                    "assignment": {
                        **job["spec"],
                        "tier": ROLES[role]["tier"],
                        "instructions": instructions(role, job["spec"].get("member")),
                        "check_in_seconds": board["interval"],
                        "name": name(job),
                        "attempt": job["attempt"],
                        "feedback": job.get("note"),
                    }
                }
            if args.action != "status":
                save_json(path, board)
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
