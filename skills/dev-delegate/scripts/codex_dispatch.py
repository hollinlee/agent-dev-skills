#!/usr/bin/env python3
"""Codex CLI role dispatcher with OS sandboxing, per-role session tracking, and circuit breakers."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


DEFAULT_CONFIG: Dict[str, Any] = {
    "codex_bin": "codex",
    "timeout_seconds": 900,
    "max_rework_rounds": 2,
    "agents": {
        "astra": {"profile": "astra", "model": "", "extra_args": []},
        "sol": {"profile": "sol", "model": "", "extra_args": []},
    },
    "roles": {
        "critique": {"agent": "astra", "sandbox": "read-only"},
        "implement": {"agent": "sol", "sandbox": "workspace-write"},
        "review": {"agent": "astra", "sandbox": "read-only"},
    },
}

SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
VERDICT_RE = re.compile(r"^\s*(VERDICT|STATUS)\s*:\s*([A-Z_]+)\s*$", re.MULTILINE)


def parse_simple_yaml(text: str) -> Dict[str, Any]:
    """Parse YAML using PyYAML if available, otherwise a clean indentation-based subset + JSON fallback."""
    stripped = text.strip()
    if not stripped:
        return {}
    if stripped.startswith("{"):
        return json.loads(stripped)
    try:
        import yaml  # type: ignore

        loaded = yaml.safe_load(text)
        return loaded if isinstance(loaded, dict) else {}
    except ImportError:
        pass

    lines: List[Tuple[int, str]] = []
    for raw in text.splitlines():
        clean = _strip_yaml_comment(raw).rstrip()
        if not clean.strip():
            continue
        indent = len(clean) - len(clean.lstrip(" "))
        lines.append((indent, clean.strip()))

    if not lines:
        return {}
    val, _ = _parse_yaml_block(lines, 0, lines[0][0])
    return val if isinstance(val, dict) else {}


def _strip_yaml_comment(line: str) -> str:
    in_single = False
    in_double = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == "'" and not in_double:
            in_single = not in_single
        elif ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "#" and not in_single and not in_double:
            if idx == 0 or line[idx - 1].isspace():
                return line[:idx]
    return line


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if not val or val in ("null", "~"):
        return None
    if val in ("true", "True"):
        return True
    if val in ("false", "False"):
        return False
    if (val.startswith("[") and val.endswith("]")) or (val.startswith("{") and val.endswith("}")):
        try:
            return json.loads(val)
        except json.JSONDecodeError:
            if val.startswith("[") and val.endswith("]"):
                inner = val[1:-1].strip()
                if not inner:
                    return []
                return [_parse_scalar(part) for part in inner.split(",")]
    if (val.startswith('"') and val.endswith('"')) or (val.startswith("'") and val.endswith("'")):
        if val.startswith('"'):
            try:
                return json.loads(val)
            except json.JSONDecodeError:
                return val[1:-1]
        return val[1:-1]
    if re.fullmatch(r"-?\d+", val):
        return int(val)
    return val


def _parse_yaml_block(lines: List[Tuple[int, str]], start: int, base_indent: int) -> Tuple[Any, int]:
    if start >= len(lines):
        return {}, start
    _, first_content = lines[start]
    if first_content.startswith("- ") or first_content == "-":
        items: List[Any] = []
        idx = start
        while idx < len(lines):
            indent, content = lines[idx]
            if indent < base_indent or not (content.startswith("- ") or content == "-"):
                break
            if indent > base_indent:
                break
            rest = content[1:].strip()
            idx += 1
            if not rest:
                if idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    items.append(sub)
                else:
                    items.append(None)
            elif ":" in rest and not (rest.startswith('"') or rest.startswith("'")):
                k, v = rest.split(":", 1)
                entry: Dict[str, Any] = {k.strip(): _parse_scalar(v) if v.strip() else None}
                if not v.strip() and idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    entry[k.strip()] = sub
                elif idx < len(lines) and lines[idx][0] > base_indent:
                    sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                    if isinstance(sub, dict):
                        entry.update(sub)
                items.append(entry)
            else:
                items.append(_parse_scalar(rest))
        return items, idx

    mapping: Dict[str, Any] = {}
    idx = start
    while idx < len(lines):
        indent, content = lines[idx]
        if indent < base_indent:
            break
        if indent > base_indent or content.startswith("- "):
            break
        if ":" not in content:
            idx += 1
            continue
        key, rest = content.split(":", 1)
        key = key.strip().strip('"').strip("'")
        rest = rest.strip()
        idx += 1
        if rest:
            mapping[key] = _parse_scalar(rest)
        else:
            if idx < len(lines) and lines[idx][0] > base_indent:
                sub, idx = _parse_yaml_block(lines, idx, lines[idx][0])
                mapping[key] = sub
            else:
                mapping[key] = None
    return mapping, idx


def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
    merged = json.loads(json.dumps(base))
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(merged.get(k), dict):
            merged[k] = deep_merge(merged[k], v)
        else:
            merged[k] = v
    return merged


def find_repo_root(start: Path) -> Path:
    cur = start.resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / ".git").exists() or (candidate / ".agents").exists():
            return candidate
    return cur


def load_delegate_config(repo_root: Path) -> Tuple[Dict[str, Any], List[str]]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    loaded_from: List[str] = []
    candidates = [
        Path.home() / ".config" / "agent-dev-skills" / "delegate.yaml",
        Path.home() / ".config" / "agent-dev-skills" / "delegate.json",
        repo_root / ".agents" / "delegate.yaml",
        repo_root / ".agents" / "delegate.json",
    ]
    for path in candidates:
        if path.is_file():
            parsed = parse_simple_yaml(path.read_text(encoding="utf-8"))
            cfg = deep_merge(cfg, parsed)
            loaded_from.append(str(path))
    env_bin = os.environ.get("CODEX_BIN")
    if env_bin:
        cfg["codex_bin"] = env_bin
    return cfg, loaded_from


def inspect_codex_profiles() -> Tuple[Path, List[str], List[str]]:
    """Discover standalone `<name>.config.toml` profiles in $CODEX_HOME and detect legacy `[profiles.*]`."""
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    discovered: List[str] = []
    legacy_inline: List[str] = []
    if not codex_home.is_dir():
        return codex_home, discovered, legacy_inline

    for path in sorted(codex_home.glob("*.config.toml")):
        if path.is_file():
            name = path.name[: -len(".config.toml")]
            if name:
                discovered.append(name)

    base_toml = codex_home / "config.toml"
    if base_toml.is_file():
        try:
            content = base_toml.read_text(encoding="utf-8")
            legacy_inline = sorted(
                set(re.findall(r"^\s*\[profiles\.([A-Za-z0-9_-]+)\]\s*$", content, flags=re.MULTILINE))
            )
        except OSError:
            pass
    return codex_home, sorted(set(discovered)), legacy_inline


def cmd_doctor(repo_root: Path) -> int:
    cfg, sources = load_delegate_config(repo_root)
    codex_bin = str(cfg.get("codex_bin") or "codex")
    resolved_bin = shutil.which(codex_bin)
    version = None
    if resolved_bin:
        try:
            proc = subprocess.run(
                [resolved_bin, "--version"],
                capture_output=True,
                text=True,
                timeout=10,
                check=False,
            )
            version = (proc.stdout or proc.stderr).strip().splitlines()[0] if (proc.stdout or proc.stderr) else ""
        except OSError as exc:
            version = f"error: {exc}"

    codex_home, toml_profiles, legacy_profiles = inspect_codex_profiles()
    warnings: List[str] = []
    if not resolved_bin:
        warnings.append(f"Codex binary '{codex_bin}' not found in PATH.")

    if legacy_profiles:
        warnings.append(
            f"Deprecated inline `[profiles.*]` detected in {codex_home / 'config.toml'} ({', '.join(legacy_profiles)}). "
            f"Modern codex-cli requires standalone `{codex_home}/<name>.config.toml` files instead."
        )

    agents_cfg = cfg.get("agents", {})
    for agent_name, agent_spec in agents_cfg.items():
        prof = (agent_spec or {}).get("profile") or ""
        model = (agent_spec or {}).get("model") or ""
        if prof and codex_home.is_dir() and prof not in toml_profiles and not model:
            warnings.append(
                f"Agent '{agent_name}' references profile '{prof}', but `{codex_home / f'{prof}.config.toml'}` was not found. "
                f"Create `{codex_home / f'{prof}.config.toml'}` or set `agents.{agent_name}.model` in `.agents/delegate.yaml`."
            )

    report = {
        "ok": resolved_bin is not None and len(warnings) == 0,
        "repo_root": str(repo_root),
        "codex_bin": codex_bin,
        "resolved_bin": resolved_bin,
        "codex_version": version,
        "config_sources": sources or ["<builtin-defaults>"],
        "codex_home": str(codex_home),
        "discovered_codex_profiles": toml_profiles,
        "roles": cfg.get("roles", {}),
        "agents": agents_cfg,
        "warnings": warnings,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if resolved_bin else 1


def load_task_state(task_dir: Path, task_id: str) -> Dict[str, Any]:
    state_path = task_dir / "state.json"
    if state_path.is_file():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {
        "task_id": task_id,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "implement_runs": 0,
        "rework_count": 0,
        "review_round": 0,
        "critique_round": 0,
        "last_review_verdict": None,
        "escalated": False,
        "escalation_reason": None,
        "threads": {},
        "history": [],
    }


def save_task_state(task_dir: Path, state: Dict[str, Any]) -> None:
    state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    (task_dir / "state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def build_role_prompt(role: str, task_id: str, user_prompt: str, repo_root: Path) -> str:
    task_rel = f".dev/tasks/{task_id}"
    registry_note = (
        "Read `.agents/project-registry.yaml` first if it exists to verify canonical style tokens, "
        "central config files, shared utilities, and the documentation whitelist."
    )
    if role == "critique":
        protocol = f"""
[ROLE: ASTRA DESIGN CRITIQUE — READ-ONLY SANDBOX]
Task workspace artifacts: `{task_rel}/` (draft contract: `{task_rel}/plan.md`).
{registry_note}

Evaluate the proposed plan independently and critically:
1. Reuse & Single Source of Truth: Did the plan miss existing style tokens, config centers, or shared helpers registered in `.agents/project-registry.yaml`? Does it introduce hardcoded values or duplicate styling?
2. Dead-Code Hygiene: Are `cleanup_targets` complete for everything superseded by this change?
3. Scope & Simplicity: Is there over-engineering, hidden breaking behavior, or missing edge-case coverage?
4. Do NOT modify any files. Keep findings concise and actionable.

End your response with EXACTLY one of these lines on its own final line:
VERDICT: APPROVED
VERDICT: REVISE
VERDICT: FUNDAMENTAL_DISAGREEMENT
""".strip()
    elif role == "implement":
        protocol = f"""
[ROLE: SOL BOUNDED IMPLEMENTER — WORKSPACE-WRITE SANDBOX]
Task contract: `{task_rel}/plan.md`.
{registry_note}

Execution Contract (STRICT):
1. Only create or modify files listed under `allowed_files` in `{task_rel}/plan.md` (never create unwhitelisted `.md` docs).
2. Reuse every item listed in `must_reuse`; do NOT hardcode style values, magic constants, or duplicate helpers.
3. Delete or clean up every item listed in `cleanup_targets` so zero orphaned/dead code remains.
4. Mid-coding validation: run ONLY the lightweight `fast_checks` specified in `{task_rel}/plan.md` (lint, typecheck, targeted unit tests). Do NOT run slow full-repo test suites.
5. ESCALATION RULE: If completing the task genuinely requires modifying files or core configs outside `allowed_files`, STOP immediately without touching out-of-scope files, explain why, and output `STATUS: BLOCKED_SCOPE_BREACH`.

End your response with EXACTLY one of these lines on its own final line:
STATUS: COMPLETED
STATUS: BLOCKED_SCOPE_BREACH
STATUS: BLOCKED_ERROR
""".strip()
    elif role == "review":
        protocol = f"""
[ROLE: ASTRA INDEPENDENT CODE REVIEW — READ-ONLY SANDBOX]
Task contract: `{task_rel}/plan.md`.
{registry_note}

Audit the current working tree changes (`git status` and `git diff HEAD`) in a clean, skeptical context:
1. Contract Compliance: Do the code changes match external behavior goals, `must_reuse` entries, and `allowed_files`?
2. Anti-Entropy Audit: Any hardcoded colors/styles/configs instead of shared tokens? Any duplicated helper logic? Any leftover dead code from `cleanup_targets`?
3. Correctness & Edge Cases: Check error handling, state regressions, type safety, and test adequacy.
4. Do NOT modify any files. List concrete `file:line` findings if requesting changes.

End your response with EXACTLY one of these lines on its own final line:
VERDICT: PASS
VERDICT: CHANGES_REQUESTED
VERDICT: ESCALATE_TO_HUMAN
""".strip()
    else:
        raise ValueError(f"Unsupported role: {role}")

    return f"{protocol}\n\n---\n### Dispatch Instructions\n{user_prompt.strip()}\n"


def build_codex_command(
    codex_bin: str,
    repo_root: Path,
    sandbox: str,
    agent_cfg: Dict[str, Any],
    output_file: Path,
    resume_thread_id: Optional[str],
) -> List[str]:
    profile = str(agent_cfg.get("profile") or "").strip()
    model = str(agent_cfg.get("model") or "").strip()
    extra_args = [str(x) for x in (agent_cfg.get("extra_args") or [])]

    if resume_thread_id:
        cmd = [codex_bin, "exec", "resume", resume_thread_id]
        if profile:
            cmd.extend(["--profile", profile])
        if model:
            cmd.extend(["--model", model])
        cmd.extend(extra_args)
        cmd.extend(["--json", "-o", str(output_file), "-"])
        return cmd

    cmd = [
        codex_bin,
        "exec",
        "--cd",
        str(repo_root),
        "--sandbox",
        sandbox,
    ]
    if profile:
        cmd.extend(["--profile", profile])
    if model:
        cmd.extend(["--model", model])
    cmd.extend(extra_args)
    cmd.extend(["--json", "-o", str(output_file), "-"])
    return cmd


def parse_codex_jsonl(stdout_text: str) -> Tuple[Optional[str], str]:
    """Extract thread_id and last agent message from `codex exec --json` stdout."""
    thread_id: Optional[str] = None
    last_message = ""
    for raw_line in stdout_text.splitlines():
        line = raw_line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        evt_type = evt.get("type", "")
        if evt_type == "thread.started" and evt.get("thread_id"):
            thread_id = str(evt["thread_id"])
        elif evt.get("thread_id") and not thread_id:
            thread_id = str(evt["thread_id"])

        item = evt.get("item")
        if isinstance(item, dict):
            item_type = item.get("type", "")
            if item_type in ("agent_message", "message"):
                if isinstance(item.get("text"), str) and item["text"].strip():
                    last_message = item["text"]
                elif isinstance(item.get("content"), list):
                    parts = [
                        p.get("text", "")
                        for p in item["content"]
                        if isinstance(p, dict) and isinstance(p.get("text"), str)
                    ]
                    joined = "\n".join(p for p in parts if p).strip()
                    if joined:
                        last_message = joined
        elif isinstance(evt.get("message"), str) and evt["message"].strip():
            last_message = evt["message"]
    return thread_id, last_message


def extract_verdict(text: str) -> Optional[str]:
    matches = VERDICT_RE.findall(text)
    if not matches:
        return None
    return matches[-1][1]


def artifact_filename(role: str, state: Dict[str, Any]) -> str:
    if role == "critique":
        return f"critique-round-{state['critique_round'] + 1}.md"
    if role == "implement":
        return f"implement-run-{state['implement_runs'] + 1}.md"
    if role == "review":
        return f"review-round-{state['review_round'] + 1}.md"
    return f"{role}.md"


def cmd_run(args: argparse.Namespace, repo_root: Path) -> int:
    if not SAFE_TASK_ID_RE.match(args.task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{args.task_id}'."}), file=sys.stderr)
        return 2

    cfg, _ = load_delegate_config(repo_root)
    role_cfg = (cfg.get("roles") or {}).get(args.role)
    if not role_cfg:
        print(json.dumps({"ok": False, "error": f"Unknown role '{args.role}'."}), file=sys.stderr)
        return 2

    agent_name = args.agent or role_cfg.get("agent")
    agent_cfg = dict((cfg.get("agents") or {}).get(agent_name) or {})
    if args.profile is not None:
        agent_cfg["profile"] = args.profile
    if args.model is not None:
        agent_cfg["model"] = args.model

    sandbox = str(role_cfg.get("sandbox") or ("workspace-write" if args.role == "implement" else "read-only"))
    if args.role in ("critique", "review"):
        sandbox = "read-only"  # Hard safety invariant: Astra never writes files.

    task_dir = repo_root / ".dev" / "tasks" / args.task_id
    logs_dir = task_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    state = load_task_state(task_dir, args.task_id)
    max_rework = int(cfg.get("max_rework_rounds", 2))

    # Circuit-breaker pre-check before starting an unauthorized rework round
    if (
        args.role == "implement"
        and state["last_review_verdict"] == "CHANGES_REQUESTED"
        and state["rework_count"] >= max_rework
        and not args.human_override
    ):
        reason = (
            f"Circuit breaker tripped: rework_count ({state['rework_count']}) reached "
            f"max_rework_rounds ({max_rework}) without passing Astra review."
        )
        state["escalated"] = True
        state["escalation_reason"] = reason
        save_task_state(task_dir, state)
        print(
            json.dumps(
                {
                    "ok": False,
                    "escalate_to_human": True,
                    "escalation_reason": reason,
                    "task_id": args.task_id,
                    "role": args.role,
                    "rework_count": state["rework_count"],
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 3

    user_prompt = args.prompt or ""
    if args.prompt_file:
        user_prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    if not user_prompt.strip():
        print(json.dumps({"ok": False, "error": "Prompt cannot be empty."}), file=sys.stderr)
        return 2

    # Never use `resume` on read-only critique/review roles so `--sandbox read-only` is always explicitly enforced.
    resume_thread_id: Optional[str] = None
    if args.resume and args.role == "implement":
        resume_thread_id = (state.get("threads") or {}).get("implement")

    out_name = artifact_filename(args.role, state)
    out_file = task_dir / out_name
    log_stem = out_name[:-3]
    jsonl_log = logs_dir / f"{log_stem}.jsonl"
    stderr_log = logs_dir / f"{log_stem}.stderr.log"

    codex_bin = str(cfg.get("codex_bin") or "codex")
    resolved_bin = shutil.which(codex_bin)
    if not resolved_bin:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Codex CLI binary '{codex_bin}' not found in PATH. Run `doctor` or check installation.",
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 127

    full_prompt = build_role_prompt(args.role, args.task_id, user_prompt, repo_root)
    cmd = build_codex_command(
        codex_bin=resolved_bin,
        repo_root=repo_root,
        sandbox=sandbox,
        agent_cfg=agent_cfg,
        output_file=out_file,
        resume_thread_id=resume_thread_id,
    )

    timeout_sec = int(args.timeout or cfg.get("timeout_seconds") or 900)
    started = dt.datetime.now(dt.timezone.utc)
    try:
        proc = subprocess.run(
            cmd,
            input=full_prompt,
            capture_output=True,
            text=True,
            cwd=str(repo_root),
            timeout=timeout_sec,
            check=False,
        )
    except subprocess.TimeoutExpired:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"Codex execution timed out after {timeout_sec}s.",
                    "role": args.role,
                    "task_id": args.task_id,
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 124

    duration_sec = round((dt.datetime.now(dt.timezone.utc) - started).total_seconds(), 2)
    jsonl_log.write_text(proc.stdout or "", encoding="utf-8")
    stderr_log.write_text(proc.stderr or "", encoding="utf-8")

    thread_id, fallback_msg = parse_codex_jsonl(proc.stdout or "")
    if (not out_file.is_file() or not out_file.read_text(encoding="utf-8").strip()) and fallback_msg:
        out_file.write_text(fallback_msg.strip() + "\n", encoding="utf-8")

    final_text = out_file.read_text(encoding="utf-8").strip() if out_file.is_file() else fallback_msg.strip()
    verdict = extract_verdict(final_text)

    # Update counters & threads
    if thread_id:
        state.setdefault("threads", {})[args.role] = thread_id
    if args.role == "critique":
        state["critique_round"] += 1
    elif args.role == "implement":
        if state["implement_runs"] > 0 and state["last_review_verdict"] == "CHANGES_REQUESTED":
            state["rework_count"] += 1
        state["implement_runs"] += 1
    elif args.role == "review":
        state["review_round"] += 1
        state["last_review_verdict"] = verdict

    escalate = False
    escalation_reason: Optional[str] = None
    if verdict == "FUNDAMENTAL_DISAGREEMENT":
        escalate = True
        escalation_reason = "Astra reported FUNDAMENTAL_DISAGREEMENT on the architectural plan."
    elif verdict == "BLOCKED_SCOPE_BREACH":
        escalate = True
        escalation_reason = "Sol halted due to BLOCKED_SCOPE_BREACH (requires changes outside allowed_files)."
    elif verdict == "ESCALATE_TO_HUMAN":
        escalate = True
        escalation_reason = "Astra requested immediate human escalation during code review."
    elif (
        args.role == "review"
        and verdict == "CHANGES_REQUESTED"
        and state["rework_count"] >= max_rework
    ):
        escalate = True
        escalation_reason = (
            f"Review round {state['review_round']} still returned CHANGES_REQUESTED after "
            f"{state['rework_count']} rework rounds (max_rework_rounds={max_rework})."
        )

    state["escalated"] = escalate
    state["escalation_reason"] = escalation_reason
    state.setdefault("history", []).append(
        {
            "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
            "role": args.role,
            "agent": agent_name,
            "sandbox": sandbox,
            "resumed_from": resume_thread_id,
            "thread_id": thread_id,
            "exit_code": proc.returncode,
            "duration_seconds": duration_sec,
            "verdict": verdict,
            "output_file": str(out_file.relative_to(repo_root)),
        }
    )
    save_task_state(task_dir, state)

    summary_lines = [ln for ln in final_text.splitlines() if ln.strip()][-12:]
    result = {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "task_id": args.task_id,
        "role": args.role,
        "agent": agent_name,
        "sandbox": sandbox,
        "thread_id": thread_id,
        "verdict": verdict,
        "rework_count": state["rework_count"],
        "review_round": state["review_round"],
        "max_rework_rounds": max_rework,
        "escalate_to_human": escalate,
        "escalation_reason": escalation_reason,
        "output_file": str(out_file.relative_to(repo_root)),
        "stderr_log": str(stderr_log.relative_to(repo_root)),
        "tail_preview": "\n".join(summary_lines),
    }
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if proc.returncode != 0:
        return proc.returncode
    return 3 if escalate else 0


def cmd_status(args: argparse.Namespace, repo_root: Path) -> int:
    task_dir = repo_root / ".dev" / "tasks" / args.task_id
    state_file = task_dir / "state.json"
    if not state_file.is_file():
        print(json.dumps({"ok": False, "error": f"No state found for task '{args.task_id}'."}))
        return 1
    print(state_file.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Dispatch Astra/Sol roles via codex-cli.")
    parser.add_argument("--repo-root", help="Override repository root path.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("doctor", help="Verify codex-cli installation, profiles, and delegate config.")

    run_p = sub.add_parser("run", help="Execute a role via codex exec.")
    run_p.add_argument("--task-id", required=True, help="Task slug under .dev/tasks/<task-id>/.")
    run_p.add_argument("--role", required=True, choices=["critique", "implement", "review"])
    run_p.add_argument("--prompt", help="Task prompt text.")
    run_p.add_argument("--prompt-file", help="Read task prompt text from file.")
    run_p.add_argument("--resume", action="store_true", help="Resume previous implement thread for this task.")
    run_p.add_argument("--agent", help="Override logical agent name (astra or sol).")
    run_p.add_argument("--profile", help="Override codex --profile.")
    run_p.add_argument("--model", help="Override codex --model.")
    run_p.add_argument("--timeout", type=int, help="Timeout in seconds.")
    run_p.add_argument(
        "--human-override",
        action="store_true",
        help="Explicit human approval to continue past max_rework_rounds.",
    )

    st_p = sub.add_parser("status", help="Inspect .dev/tasks/<task-id>/state.json.")
    st_p.add_argument("--task-id", required=True)
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand == "doctor":
        return cmd_doctor(repo_root)
    if args.subcommand == "run":
        return cmd_run(args, repo_root)
    if args.subcommand == "status":
        return cmd_status(args, repo_root)
    return 2


if __name__ == "__main__":
    sys.exit(main())
