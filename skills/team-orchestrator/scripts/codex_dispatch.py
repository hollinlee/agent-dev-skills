#!/usr/bin/env python3
"""Dispatch a single role through Codex CLI, Claude Code or Antigravity CLI."""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import ExitStack
from pathlib import Path
from typing import Any

from crew import ROLES, WRITERS
from dev_contract import (
    SAFE_TASK_ID_RE,
    matches_any_pattern,
    parse_simple_yaml,
    read_contract,
    validate_scope,
)
from parallel_guard import conflict
from providers import PROVIDERS, WorkCopy, channel, external_command, external_result
from task_state import save_json, state_file_lock

SAFE_SHARD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
WRITE_RESULTS = ("STATUS", ("COMPLETED", "BLOCKED_SCOPE_BREACH", "BLOCKED_ERROR"))
SHARD_ROLES = WRITERS | {"explore", "plan", "design", "solve"}
READ_RESULTS = ("STATUS", ("COMPLETED", "BLOCKED_ERROR"))
ROLE_RESULTS = {
    **{role: WRITE_RESULTS if role in WRITERS else READ_RESULTS for role in ROLES},
    "critique": ("VERDICT", ("APPROVED", "REVISE", "FUNDAMENTAL_DISAGREEMENT")),
    "trial": ("VERDICT", ("PASS", "CHANGES_REQUESTED", "BLOCKED")),
    "review": ("VERDICT", ("PASS", "CHANGES_REQUESTED", "ESCALATE_TO_HUMAN")),
}


DEFAULT_CONFIG: dict[str, Any] = {
    "codex_bin": "codex",
    "timeout_seconds": 900,
    "max_rework_rounds": 2,
    "tiers": {},
    "agents": {"default": {"profile": "", "model": "", "extra_args": []}},
    "roles": {
        role: {"sandbox": "workspace-write" if role in WRITERS else "read-only"} for role in ROLE_RESULTS
    },
}


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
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


def load_delegate_config(repo_root: Path) -> tuple[dict[str, Any], list[str]]:
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    loaded_from: list[str] = []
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
    for role, spec in cfg["roles"].items():
        if role in ROLES:
            tier = ROLES[role]["tier"]
            spec["agent"] = spec.get("agent") or (cfg["tiers"].get(tier) or {}).get("agent") or "default"
    for provider in PROVIDERS:
        key = f"{provider}_bin"
        cfg[key] = os.environ.get(key.upper()) or cfg.get(key) or provider
    return cfg, loaded_from


def inspect_codex_profiles() -> tuple[Path, list[str], list[str]]:
    """Discover standalone `<name>.config.toml` profiles in $CODEX_HOME and detect legacy `[profiles.*]`."""
    codex_home = Path(os.environ.get("CODEX_HOME", str(Path.home() / ".codex")))
    discovered: list[str] = []
    legacy_inline: list[str] = []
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


def probe(binary):
    path = shutil.which(binary)
    result = {"path": path, "version": None, "ok": False}
    if path:
        try:
            proc = subprocess.run(
                [path, "--version"], capture_output=True, text=True, timeout=10, check=False
            )
            version = (proc.stdout or proc.stderr).strip()
            result.update(
                version=version.splitlines()[0] if version else None,
                ok=proc.returncode == 0 and bool(version),
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            result["error"] = str(exc)
    return result


def cmd_doctor(repo_root: Path, selected=None) -> int:
    cfg, sources = load_delegate_config(repo_root)
    codex_bin = cfg["codex_bin"]
    channels = {p: probe(cfg[p + "_bin"]) for p in PROVIDERS if selected in (None, p)}
    codex = channels.get("codex", {})
    codex_home, toml_profiles, legacy_profiles = inspect_codex_profiles()
    warnings: list[str] = []
    required = (
        {selected}
        if selected
        else {
            channel((cfg["agents"].get(route["agent"]) or {}).get("provider", "codex"))
            for route in cfg["roles"].values()
            if route.get("agent")
        }
    )
    for provider in sorted(required):
        if not channels[provider]["ok"]:
            warnings.append(f"Check the {provider} executable and version.")

    if legacy_profiles and "codex" in required:
        warnings.append(
            f"Deprecated inline `[profiles.*]` detected in {codex_home / 'config.toml'} ({', '.join(legacy_profiles)}). "
            f"Modern codex-cli requires standalone `{codex_home}/<name>.config.toml` files instead."
        )

    agents_cfg = cfg.get("agents", {})
    for role, spec in cfg["roles"].items():
        if spec.get("agent") not in agents_cfg:
            warnings.append(f"Unknown agent for role {role}: {spec.get('agent')}")
    for agent_name, agent_spec in agents_cfg.items():
        prof = (agent_spec or {}).get("profile") or ""
        if "codex" in required and prof and prof not in toml_profiles:
            warnings.append(
                f"Agent '{agent_name}' references profile '{prof}', but `{codex_home / f'{prof}.config.toml'}` was not found. "
                f"Create `{codex_home / f'{prof}.config.toml'}` or clear `agents.{agent_name}.profile` in `.agents/delegate.yaml`."
            )

    report = {
        "ok": not warnings,
        "providers": channels,
        "repo_root": str(repo_root),
        "codex_bin": codex_bin,
        "resolved_bin": codex.get("path"),
        "codex_version": codex.get("version"),
        "config_sources": sources or ["<builtin-defaults>"],
        "codex_home": str(codex_home),
        "discovered_codex_profiles": toml_profiles,
        "roles": cfg.get("roles", {}),
        "crew": ROLES,
        "agents": agents_cfg,
        "warnings": warnings,
    }
    print(json.dumps(report, indent=2, ensure_ascii=False))
    return 0 if report["ok"] else 1


def load_task_state(task_dir: Path, task_id: str) -> dict[str, Any]:
    state_path = task_dir / "state.json"
    if state_path.is_file():
        return json.loads(state_path.read_text(encoding="utf-8"))
    return {
        "task_id": task_id,
        "created_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "explore_runs": 0,
        "implement_runs": 0,
        "quick_runs": 0,
        "rework_count": 0,
        "rework_counted_for_review_round": 0,
        "review_round": 0,
        "critique_round": 0,
        "last_review_verdict": None,
        "last_trial_verdict": None,
        "active_runs": {},
        "escalated": False,
        "escalation_reason": None,
        "threads": {},
        "shards": {},
        "shard_runs": {},
        "history": [],
    }


def save_task_state(task_dir: Path, state: dict[str, Any]) -> None:
    state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    save_json(task_dir / "state.json", state)


def worker_name(role: str, shard: str | None) -> str:
    name = ROLES[role]["name"]
    return f"{name}-{shard}" if shard else name


def check_model_tier(cfg: dict, role: str, agent: str, route: dict) -> None:
    """Enforce an explicitly configured highest tier. Do not infer model capability from an ID."""
    highest = (cfg["tiers"].get("frontier") or {}).get("agent")
    if role == "solve" or not highest:
        return
    target = cfg["agents"].get(highest) or {}
    if channel(route.get("provider", "codex")) != channel(target.get("provider", "codex")):
        return
    model, profile = route["model"], route["profile"]
    if model:
        reserved = model == target.get("model")
    elif profile:
        reserved = profile == target.get("profile")
    else:
        reserved = agent == highest
    if reserved:
        raise ValueError(f"The frontier route is reserved for solve. Choose a non-frontier model for {role}.")


def build_role_prompt(
    role: str,
    task_id: str,
    user_prompt: str,
    shard: str | None = None,
    shard_files: list[str] | None = None,
    allowed_files: list[str] | None = None,
    reason: str | None = None,
    instance: str | None = None,
    isolated: bool = False,
) -> str:
    plan = f"`.dev/tasks/{task_id}/plan.md`"
    lines = [
        f"临时岗位名 {instance or worker_name(role, shard)}，不代表同名团队成员。{ROLES[role]['brief']}",
        "只做本次交付，不派下级。到约定检查点报告已核实的进度、阻碍和下一步。",
        "用中文简报，区分观察、推测和未验证项。",
    ]
    if isolated:
        lines.append(
            "仅使用本次提供的任务和工作副本，不访问外部目录，不调用其他代理。材料不足时明确报告缺口。"
        )
        plan = "本次给定的验收条件"
    elif role != "trial":
        lines.append("按需读取 .agents/project-registry.yaml、DESIGN.md，复用公共模块、配置和样式 Token。")
    if role not in WRITERS:
        lines.append("只读。不要修改文件。")

    if role == "explore":
        lines.append("核实关键原文、数据或真实入口，给出可定位的依据和能区分假设的下一项实验。")
    elif role == "critique":
        lines.append(f"对照 {plan} 和实际调用方，寻找会推翻方案的反例、漏迁移的调用点和无法验收的目标。")
    elif role == "review":
        lines.append(
            f"依据任务与 {plan}（如有）逐项核查研究结论或工程改动的原始证据、假设和适用边界。"
            "列出可复现问题的位置、输入、影响与能提前捕获它的检查。证据不足时不能判 PASS。"
        )
    elif role == "trial":
        lines.append(
            "独立试用。仅按验收目标从真实用户入口做黑盒验收。"
            "不要读取实现者汇报、线程、运行日志或源码。不要修改源文件。"
            "给出操作、预期、实测、可复现问题和未覆盖项。无法完成验收时返回 BLOCKED。"
        )
    elif role == "solve":
        lines.append(f"主管说明的难点：{reason}。给出可验证的解法及其证据。")
    elif role == "docs":
        lines.append("仅更新已核实的文档内容。限定文件 " + ", ".join(allowed_files or []))
        lines.append("核对命令与链接，遇到需修改实现或未授权文件的情况报告 BLOCKED_SCOPE_BREACH。")
    elif role in WRITERS:
        if role == "implement":
            lines.append(
                f"按 {plan} 实现验收目标。仅改 allowed_files，复用 must_reuse，按 cleanup_targets 清理。"
            )
        lines.append("仅允许修改 " + ", ".join(f"`{p}`" for p in allowed_files or []))
        lines.extend(
            [
                "先复现或测基线，再改实现。把重复错误移到接口、类型、lint 或回归测试中。保护用户已有改动。",
                "只做文件级检查，列出交回主管执行的测试和未覆盖项，不得声称已经实测。"
                if isolated
                else "核实命令后做定向验证并走真实入口。报告前后结果、执行命令和未覆盖项。性能数字须同负载同结果。",
                "需要越界时停在边界内，返回 BLOCKED_SCOPE_BREACH。无法完成本次交付时说明阻碍并返回 BLOCKED_ERROR。",
            ]
        )
    if shard and shard_files:
        lines.append(f"分片 {shard} 仅负责 " + ", ".join(f"`{p}`" for p in shard_files or []))
    prefix, values = ROLE_RESULTS[role]
    lines.extend(["", "任务", user_prompt.strip(), "", "最后一行必须单独输出下列之一"])
    lines.extend(f"{prefix}: {value}" for value in values)
    return "\n".join(lines) + "\n"


def build_codex_command(
    codex_bin: str,
    repo_root: Path,
    sandbox: str,
    agent_cfg: dict[str, Any],
    output_file: Path,
    resume_thread_id: str | None,
) -> list[str]:
    profile = str(agent_cfg.get("profile") or "").strip()
    model = str(agent_cfg.get("model") or "").strip()
    extra_args = [str(x) for x in (agent_cfg.get("extra_args") or [])]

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
    # --profile, --cd and --sandbox belong to exec, not its resume subcommand.
    if resume_thread_id:
        cmd.extend(["resume", resume_thread_id])
    cmd.extend(["--json", "-o", str(output_file), "-"])
    return cmd


def parse_codex_jsonl(stdout_text: str) -> tuple[str | None, str]:
    """Extract thread_id and last agent message from `codex exec --json` stdout."""
    thread_id: str | None = None
    last_message = ""
    for raw_line in stdout_text.splitlines():
        line = raw_line.strip()
        if not line.startswith("{"):
            continue
        try:
            evt = json.loads(line)
        except json.JSONDecodeError:
            continue
        if not isinstance(evt, dict):
            continue
        evt_type = evt.get("type", "")
        if evt_type == "turn.failed":
            raise ValueError("Codex turn failed.")
        if evt.get("thread_id") and (evt_type == "thread.started" or not thread_id):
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


def extract_verdict(text: str, role: str) -> str | None:
    prefix, values = ROLE_RESULTS[role]
    last = text.rstrip().splitlines()[-1] if text.strip() else ""
    return next((value for value in values if last.strip() == f"{prefix}: {value}"), None)


def artifact_filename(role: str, run_seq: int, shard: str | None = None) -> str:
    if role in ("critique", "review"):
        return f"{role}-round-{run_seq}.md"
    suffix = f"-shard-{shard}" if shard else ""
    return f"{role}{suffix}-run-{run_seq}.md"


def _parse_shard_files(raw_list: list[str] | None) -> list[str]:
    if not raw_list:
        return []
    parsed: list[str] = []
    for item in raw_list:
        for part in str(item).split(","):
            clean = part.strip()
            if clean:
                parsed.append(clean)
    return parsed


def clear_active_run(task_dir: Path, task_id: str, run_id: str) -> None:
    with state_file_lock(task_dir):
        state = load_task_state(task_dir, task_id)
        if state.get("active_runs", {}).pop(run_id, None) is not None:
            save_task_state(task_dir, state)


def cmd_run(args: argparse.Namespace, repo_root: Path) -> int:
    with ExitStack() as cleanup:
        return run_worker(args, repo_root, cleanup)


def resolve_route(cfg, args):
    role_cfg = (cfg.get("roles") or {}).get(args.role)
    if not role_cfg:
        raise ValueError("Unknown role.")

    agent_name = str(args.agent or role_cfg.get("agent") or "default")
    if agent_name not in cfg["agents"]:
        raise ValueError(f"No configuration found for agent {agent_name!r}.")
    agent_cfg = dict(cfg["agents"][agent_name] or {})
    configured = channel(agent_cfg.get("provider", "codex"))
    provider = args.provider or configured
    if provider != configured:
        if args.agent:
            raise ValueError("Conflicting provider. Select a matching --agent.")
        # Explicit channel selection must never carry a different CLI's profile or model.
        agent_name, agent_cfg = provider, {}
    agent_cfg["provider"] = provider
    if args.profile is not None:
        agent_cfg["profile"] = args.profile
    if args.model is not None:
        agent_cfg["model"] = args.model
    for setting in ("profile", "model"):
        agent_cfg[setting] = str(agent_cfg.get(setting) or "").strip()
    if provider != "codex" and (agent_cfg["profile"] or agent_cfg.get("extra_args")):
        raise ValueError("Only Codex supports profile or extra_args.")
    if agent_cfg["model"].startswith("-"):
        raise ValueError("Invalid model.")
    check_model_tier(cfg, args.role, agent_name, agent_cfg)

    sandbox = str(role_cfg.get("sandbox") or ("workspace-write" if args.role in WRITERS else "read-only"))
    if args.role not in WRITERS:
        sandbox = "read-only"

    if sandbox not in ("workspace-write", "read-only"):
        raise ValueError(f"Unsupported sandbox policy: {sandbox}")
    if any(
        str(flag).split("=", 1)[0]
        in (
            "--sandbox",
            "-s",
            "--dangerously-bypass-approvals-and-sandbox",
            "--yolo",
            "resume",
            "--approve-for-me",
            "--add-dir",
            "--cd",
            "-C",
        )
        for flag in agent_cfg.get("extra_args") or []
    ):
        raise ValueError("extra_args cannot override the dispatcher sandbox or working directory.")

    return agent_name, agent_cfg, sandbox


def check_member(state, role, member, coauthors):
    authors = {x.casefold() for x in coauthors}
    checks = {"review", "trial"}
    for prior in state["history"]:
        person = (prior.get("member") or prior.get("name", "")).casefold()
        authors.update(x.casefold() for x in prior.get("coauthors", []))
        if prior["role"] not in checks:
            authors.add(person)
        elif role in checks and prior["role"] != role and member.casefold() == person:
            raise ValueError("Use different members for review and trial.")
    if role in checks and member.casefold() in authors:
        raise ValueError("An author cannot independently check their own work.")


def invoke(provider, binary, root, work, sandbox, agent, output, session, prompt, timeout, role, log, errors):
    writable = sandbox == "workspace-write"
    if provider == "codex":
        cmd = build_codex_command(binary, root, sandbox, agent, output, session)
    else:
        cmd, prompt = external_command(binary, provider, agent["model"], session, prompt, writable)
    details = {"actual_model": None, "workspace": "copy" if work else "project"}
    try:
        proc = subprocess.run(
            cmd,
            input=prompt,
            capture_output=True,
            text=True,
            cwd=str(work.cwd if work else root),
            timeout=timeout,
            check=False,
        )
    except subprocess.TimeoutExpired:
        details["error"] = f"{provider} execution timed out after {timeout}s."
        proc = subprocess.CompletedProcess(cmd, 124, "", details["error"])
    log.write_text(proc.stdout or "", encoding="utf-8")
    errors.write_text(proc.stderr or "", encoding="utf-8")
    thread, message, verdict = None, "", None
    try:
        if proc.returncode == 0:
            if provider == "codex":
                thread, message = parse_codex_jsonl(proc.stdout or "")
                if output.is_file():
                    message = output.read_text(encoding="utf-8").strip() or message
            else:
                thread, message, details["actual_model"] = external_result(provider, proc.stdout or "")
                message = work.report_links(message, output)
            if session and thread != session:
                raise ValueError("Resumed session did not match the requested ID.")
            if message:
                output.write_text(message.strip() + "\n", encoding="utf-8")
            verdict = extract_verdict(message, role)
            if work and role == "trial" and verdict == "PASS":
                details["error"] = "File-only tools cannot exercise a live entry point."
                verdict = "BLOCKED"

    except (ValueError, OSError) as exc:
        details["error"] = str(exc)
        thread, verdict = None, None
    return proc, thread, message, verdict, details


def publish(work, sandbox, verdict, details):
    if work and verdict and (sandbox == "read-only" or verdict == "COMPLETED"):
        try:
            details["imported"] = work.publish()
        except (ValueError, OSError) as exc:
            details["error"] = str(exc)
            return None
    return verdict


def run_worker(args: argparse.Namespace, repo_root: Path, cleanup: ExitStack) -> int:
    task_id = (args.task_id or "").strip()
    if args.resume and (not task_id or args.role not in ("implement", "quick")):
        raise ValueError("--resume requires --task-id and an implement or quick role.")
    if not task_id:
        if args.role in ("explore", "quick"):
            task_id = f"{args.role}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S-%f')}"
        else:
            print(
                json.dumps({"ok": False, "error": f"--task-id is required for --role {args.role}."}),
                file=sys.stderr,
            )
            return 2
    if not SAFE_TASK_ID_RE.fullmatch(task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{task_id}'."}), file=sys.stderr)
        return 2

    shard: str | None = args.shard.strip() if getattr(args, "shard", None) else None
    if shard:
        if args.role not in SHARD_ROLES:
            print(
                json.dumps({"ok": False, "error": "--shard is unavailable for this role."}),
                file=sys.stderr,
            )
            return 2
        if not SAFE_SHARD_RE.match(shard):
            print(json.dumps({"ok": False, "error": f"Invalid shard name '{shard}'."}), file=sys.stderr)
            return 2
    shard_files = _parse_shard_files(getattr(args, "shard_files", None))
    allowed_files = _parse_shard_files(args.allowed_files)
    shard_resources = _parse_shard_files(args.shard_resources)
    reason = (args.reason or "").strip()
    if args.role == "solve" and not reason:
        raise ValueError("--role solve requires --reason describing the difficult problem.")
    identity = worker_name(args.role, shard)

    cfg, _ = load_delegate_config(repo_root)
    agent_name, agent_cfg, sandbox = resolve_route(cfg, args)
    provider = agent_cfg["provider"]
    member = args.member or identity
    coauthors = _parse_shard_files(args.coauthors)
    if not all(SAFE_TASK_ID_RE.fullmatch(x) for x in (member, *coauthors)):
        raise ValueError("Invalid member or coauthor.")
    if args.input_file and provider == "codex":
        raise ValueError("Codex uses the project workspace, not --input-file copies.")
    attribution = {
        "provider": provider,
        "member": member,
        "coauthors": coauthors,
        "model": agent_cfg["model"],
        "inputs": args.input_file,
    }

    user_prompt = args.prompt or ""
    if args.prompt_file:
        user_prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    if not user_prompt.strip():
        print(json.dumps({"ok": False, "error": "Prompt cannot be empty."}), file=sys.stderr)
        return 2

    if args.allowed_files is not None and args.role not in ("quick", "docs"):
        raise ValueError("--allowed-files is only supported with --role quick or docs.")
    if args.role == "docs" and not allowed_files:
        raise ValueError("--role docs requires --allowed-files.")
    if args.role == "docs" and any(
        not p.lower().endswith((".md", ".mdx", ".txt", ".rst")) for p in allowed_files
    ):
        raise ValueError("Declare document paths for Page.")
    if args.role == "implement":
        plan, _, docs = read_contract(repo_root, task_id)
        allowed_files = plan["allowed_files"]
    elif args.role in ("quick", "docs") and not args.resume:
        allowed_files = allowed_files or shard_files
        _, _, docs = read_contract(repo_root, task_id, allowed_files)
    if (shard_files or shard_resources) and not shard:
        raise ValueError("--shard-files and --shard-resources require --shard.")

    binary = cfg[provider + "_bin"]
    resolved_bin = shutil.which(binary)
    if not resolved_bin:
        print(
            json.dumps(
                {
                    "ok": False,
                    "error": f"{provider} CLI binary '{binary}' not found in PATH. Run `doctor` or check installation.",
                },
                indent=2,
                ensure_ascii=False,
            )
        )
        return 127

    task_dir = repo_root / ".dev" / "tasks" / task_id
    if not task_dir.resolve().is_relative_to(repo_root):
        raise ValueError("Invalid task directory.")
    logs_dir = task_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    # A standalone CLI job may have no project-wide governance files.
    with (task_dir / ".gitignore").open("a+", encoding="utf-8") as ignore:
        if ignore.tell() == 0:
            ignore.write("*\n")
    max_rework = int(cfg.get("max_rework_rounds", 2))
    thread_key = f"{args.role}:{shard}" if shard else args.role
    writing = args.role in WRITERS
    timeout_sec = int(args.timeout or cfg.get("timeout_seconds") or 900)

    # Phase 1 (Locked): Circuit-breaker pre-check + atomic run-slot reservation
    resume_thread_id: str | None = None
    with state_file_lock(task_dir):
        if (task_dir / "team.json").exists():
            raise ValueError("This task already uses native supervision.")
        state = load_task_state(task_dir, task_id)
        check_member(state, args.role, member, coauthors)
        # Keep pending fixes separate from the last review result. A failed review
        # must neither reuse an earlier PASS nor erase an outstanding rework limit.
        requested_round = state.setdefault(
            "changes_requested_round",
            state["review_round"] if state["last_review_verdict"] == "CHANGES_REQUESTED" else 0,
        )
        rework = writing and requested_round > state.get("rework_counted_for_review_round", 0)
        exhausted_rework = rework and state["rework_count"] >= max_rework and not args.human_override
        if exhausted_rework:
            reason = (
                f"Circuit breaker tripped: rework_count ({state['rework_count']}) reached "
                f"max_rework_rounds ({max_rework}) without passing independent review."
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
                        "task_id": task_id,
                        "role": args.role,
                        "shard": shard,
                        "rework_count": state["rework_count"],
                    },
                    indent=2,
                    ensure_ascii=False,
                )
            )
            return 3

        if args.resume:
            resume_thread_id = state.get("threads", {}).get(thread_key)
            if not resume_thread_id:
                raise ValueError(f"No previous {thread_key} thread for task {task_id}.")
            prior = next(
                (
                    h
                    for h in reversed(state["history"])
                    if h.get("thread_id") == resume_thread_id
                    and h["role"] == args.role
                    and h.get("shard") == shard
                ),
                {},
            )
            if prior.get("provider", "codex") != provider or prior.get("member", identity) != member:
                raise ValueError("A different provider or member must start a fresh thread without --resume.")
            if prior.get("agent") != agent_name or prior.get("name", identity) != identity:
                raise ValueError("A new worker must start a fresh thread without --resume.")
            for setting in ("profile", "model"):
                current = agent_cfg[setting]
                previous = prior.get(setting, current if getattr(args, setting) is None else "")
                if (previous or "") != current:
                    raise ValueError(f"A different {setting} must start a fresh thread without --resume.")
            if provider != "codex" and (
                prior.get("inputs", []) != args.input_file
                or (allowed_files and allowed_files != prior.get("allowed_files"))
                or (shard_files and shard_files != prior.get("shard_files"))
            ):
                raise ValueError("Changed file scope. Use a fresh thread without --resume.")
            shard_files = shard_files or prior.get("shard_files", [])
            shard_resources = shard_resources or prior.get("shard_resources", [])
            if args.role == "quick":
                allowed_files = allowed_files or prior.get("allowed_files", []) or shard_files
                _, _, docs = read_contract(repo_root, task_id, allowed_files)
        if shard and not shard_files:
            raise ValueError("--shard requires a declared scope in --shard-files.")
        if shard and writing:
            validate_scope(repo_root, shard_files, docs)
            for path in shard_files:
                if path not in allowed_files and (
                    any(c in path for c in "*?[") or not matches_any_pattern(path, allowed_files)
                ):
                    raise ValueError(
                        f"Shard path {path!r} is outside allowed_files. Use a concrete path or listed glob."
                    )

        started = dt.datetime.now(dt.timezone.utc)
        run_id = f"{thread_key}:{started.isoformat()}"
        active_runs = state.setdefault("active_runs", {})
        declaration = {
            "id": shard or run_id,
            "reads": args.input_file,
            # Shard paths are exclusive even for read-only work.
            "writes": shard_files,
            "resources": shard_resources,
        }
        if shard:
            conflict(declaration, declaration, root=repo_root)
        for active in active_runs.values():
            if active.get("member", "").casefold() == member.casefold():
                raise ValueError("Member busy on another assignment.")
            if not shard or not active["shard"]:
                raise ValueError(
                    f"Task {task_id!r} already has an active run. Parallel runs require scoped shards."
                )
            reason_for_conflict = conflict(declaration, active["declaration"], root=repo_root)
            if reason_for_conflict:
                raise ValueError(f"Task {task_id!r} already has a conflicting shard: {reason_for_conflict}")

        work = None
        if provider != "codex":
            outputs = (shard_files or allowed_files) if sandbox == "workspace-write" else []
            work = WorkCopy(cleanup, repo_root, args.input_file, outputs)
        if rework:
            state["rework_count"] += 1
            state["rework_counted_for_review_round"] = requested_round
        if args.role == "review" or writing:
            state["last_review_verdict"] = None
        if writing or args.role == "trial":
            state["last_trial_verdict"] = None
        if args.role in ("quick", "implement"):
            state["requires_trial"] = True
        suffix = "round" if args.role in ("critique", "review") else "runs"
        counter = f"{args.role}_{suffix}"
        state[counter] = int(state.get(counter, 0)) + 1
        run_seq = state[counter]
        if shard:
            shard_runs = state.setdefault("shard_runs", {})
            shard_key = shard if args.role == "implement" else thread_key
            run_seq = int(shard_runs.get(shard_key, 0)) + 1
            shard_runs[shard_key] = run_seq

        instance = f"{identity}-{args.role}-{task_id}-{run_seq}"
        if args.resume:
            instance = prior.get("instance") or instance
        else:
            # A replacement may fail before reporting its own thread ID.
            # Do not allow the old worker to be resumed on the next request.
            state.setdefault("threads", {}).pop(thread_key, None)
        active_runs[run_id] = {
            **attribution,
            "role": args.role,
            "name": identity,
            "instance": instance,
            "shard": shard,
            "started_at": started.isoformat(),
            "declaration": declaration,
        }
        save_task_state(task_dir, state)
        cleanup.callback(clear_active_run, task_dir, task_id, run_id)

    out_name = artifact_filename(args.role, run_seq, shard=shard)
    out_file = task_dir / out_name
    log_stem = out_name[:-3]
    jsonl_log = logs_dir / f"{log_stem}.jsonl"
    stderr_log = logs_dir / f"{log_stem}.stderr.log"

    full_prompt = build_role_prompt(
        args.role,
        task_id,
        user_prompt,
        shard=shard,
        shard_files=shard_files,
        allowed_files=shard_files or allowed_files,
        isolated=work is not None,
        reason=reason,
        instance=instance,
    )
    proc, thread_id, final_text, verdict, details = invoke(
        provider,
        resolved_bin,
        repo_root,
        work,
        sandbox,
        agent_cfg,
        out_file,
        resume_thread_id,
        full_prompt,
        timeout_sec,
        args.role,
        jsonl_log,
        stderr_log,
    )
    duration_sec = round((dt.datetime.now(dt.timezone.utc) - started).total_seconds(), 2)

    # Phase 2 (Locked): Reload latest state.json and merge completion record without clobbering sibling shards
    with state_file_lock(task_dir):
        state = load_task_state(task_dir, task_id)
        if run_id not in state["active_runs"]:
            raise ValueError("Stale execution. Inspect the current assignment.")
        verdict = publish(work, sandbox, verdict, details)
        attribution.update(details)
        state["active_runs"].pop(run_id)
        if thread_id and verdict and args.role != "trial":
            state.setdefault("threads", {})[thread_key] = thread_id
        if args.role == "review" and run_seq == state["review_round"]:
            state["last_review_verdict"] = verdict
            if verdict == "CHANGES_REQUESTED":
                state["changes_requested_round"] = run_seq
            elif verdict == "PASS":
                state["changes_requested_round"] = 0
        if args.role == "trial":
            state["last_trial_verdict"] = verdict
        if shard:
            shard_record_key = shard if args.role == "implement" else f"{args.role}:{shard}"
            state.setdefault("shards", {})[shard_record_key] = {
                "role": args.role,
                "last_verdict": verdict,
                "thread_id": thread_id,
                "shard_files": shard_files,
                "output_file": str(out_file.relative_to(repo_root)),
                "updated_at": dt.datetime.now(dt.timezone.utc).isoformat(),
            }

        escalate = False
        escalation_reason: str | None = None
        if verdict == "FUNDAMENTAL_DISAGREEMENT":
            escalate = True
            escalation_reason = (
                f"Worker '{agent_name}' reported FUNDAMENTAL_DISAGREEMENT on the architectural plan."
            )
        elif verdict == "BLOCKED_SCOPE_BREACH":
            escalate = True
            shard_tag = f" (shard '{shard}')" if shard else ""
            escalation_reason = (
                f"Worker '{agent_name}'{shard_tag} halted due to BLOCKED_SCOPE_BREACH "
                "(requires changes outside allowed scope)."
            )
        elif verdict == "ESCALATE_TO_HUMAN":
            escalate = True
            escalation_reason = (
                f"Worker '{agent_name}' requested immediate human escalation during code review."
            )
        elif args.role == "review" and verdict == "CHANGES_REQUESTED" and state["rework_count"] >= max_rework:
            escalate = True
            escalation_reason = (
                f"Review round {state['review_round']} still returned CHANGES_REQUESTED after "
                f"{state['rework_count']} rework rounds (max_rework_rounds={max_rework})."
            )

        if escalate:
            state["escalated"] = True
            state["escalation_reason"] = escalation_reason
        elif args.role == "review" and verdict == "PASS":
            state["escalated"] = False
            state["escalation_reason"] = None

        state.setdefault("history", []).append(
            {
                **attribution,
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
                "role": args.role,
                "shard": shard,
                "shard_files": shard_files,
                "allowed_files": allowed_files,
                "agent": agent_name,
                "name": identity,
                "instance": instance,
                "profile": agent_cfg["profile"],
                "shard_resources": shard_resources,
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
        cur_rework_count = state["rework_count"]
        cur_review_round = state["review_round"]

    summary_lines = [ln for ln in final_text.splitlines() if ln.strip()][-12:]
    result = {
        **attribution,
        "ok": verdict is not None and verdict not in ("BLOCKED_ERROR", "BLOCKED") and not escalate,
        "exit_code": proc.returncode,
        "task_id": task_id,
        "role": args.role,
        "shard": shard,
        "agent": agent_name,
        "name": identity,
        "instance": instance,
        "tier": ROLES[args.role]["tier"],
        "sandbox": sandbox,
        "thread_id": thread_id,
        "verdict": verdict,
        "rework_count": cur_rework_count,
        "review_round": cur_review_round,
        "max_rework_rounds": max_rework,
        "escalate_to_human": escalate,
        "escalation_reason": escalation_reason,
        "output_file": str(out_file.relative_to(repo_root)),
        "stderr_log": str(stderr_log.relative_to(repo_root)),
        "tail_preview": "\n".join(summary_lines),
    }
    if verdict is None:
        result["error"] = details.get("error") or (
            f"{provider} exited unsuccessfully."
            if proc.returncode
            else f"Invalid final line for {args.role}."
        )
    print(json.dumps(result, indent=2, ensure_ascii=False))
    if proc.returncode != 0:
        return proc.returncode
    if escalate:
        return 3
    return 0 if result["ok"] else 1


def cmd_status(args: argparse.Namespace, repo_root: Path) -> int:
    task_dir = repo_root / ".dev" / "tasks" / args.task_id
    state_file = task_dir / "state.json"
    if not state_file.is_file():
        print(json.dumps({"ok": False, "error": f"No state found for task '{args.task_id}'."}))
        return 1
    print(state_file.read_text(encoding="utf-8"))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo-root", help="Override repository root path.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    doctor = sub.add_parser("doctor", help="Check CLI installations and routing without model requests.")
    doctor.add_argument("--provider", type=channel, choices=PROVIDERS)

    run_p = sub.add_parser("run", help="Execute one role through the selected CLI.")
    run_p.add_argument("--provider", type=channel, choices=PROVIDERS)
    run_p.add_argument("--member", help="Stable team member ID, independent of model or CLI.")
    run_p.add_argument(
        "--coauthors", action="append", help="Existing coauthors, repeated or comma-separated."
    )
    run_p.add_argument(
        "--input-file", action="append", default=[], help="Explicit file copied for Claude or agy."
    )
    run_p.add_argument(
        "--task-id",
        help="Task slug under .dev/tasks/<task-id>/ (auto-generated only for explore/quick).",
    )
    run_p.add_argument("--role", required=True, choices=tuple(ROLE_RESULTS))
    run_p.add_argument("--prompt", help="Task prompt text.")
    run_p.add_argument("--prompt-file", help="Read task prompt text from file.")
    run_p.add_argument("--reason", help="Required for solve: describe the difficult problem.")
    run_p.add_argument(
        "--shard-resources", action="append", help="Exclusive shared resources owned by this shard."
    )
    run_p.add_argument(
        "--allowed-files",
        action="append",
        help="Comma-separated or repeated allowed file paths/globs for --role quick or docs.",
    )
    run_p.add_argument(
        "--shard",
        help="Optional parallel shard name with an exclusive file scope.",
    )
    run_p.add_argument(
        "--shard-files",
        action="append",
        help="Comma-separated or repeated subset of files owned exclusively by this shard.",
    )
    run_p.add_argument(
        "--resume",
        action="store_true",
        help="Resume previous implement/quick thread (or shard thread) for this task.",
    )
    run_p.add_argument(
        "--agent", help="Override logical worker name from delegate.yaml (e.g. astra, sol, or custom)."
    )
    run_p.add_argument("--profile", help="Override codex --profile.")
    run_p.add_argument("--model", help="Override selected CLI model.")
    run_p.add_argument("--timeout", type=int, help="Timeout in seconds.")
    run_p.add_argument(
        "--human-override",
        action="store_true",
        help="Explicit human approval to continue past max_rework_rounds.",
    )

    st_p = sub.add_parser("status", help="Inspect .dev/tasks/<task-id>/state.json.")
    st_p.add_argument("--task-id", required=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    repo_root = Path(args.repo_root).resolve() if args.repo_root else find_repo_root(Path.cwd())

    if args.subcommand in ("doctor", "run"):
        try:
            return (
                cmd_doctor(repo_root, args.provider)
                if args.subcommand == "doctor"
                else cmd_run(args, repo_root)
            )
        except (ValueError, OSError) as exc:
            print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False), file=sys.stderr)
            return 2
    if args.subcommand == "status":
        if not SAFE_TASK_ID_RE.fullmatch(args.task_id):
            parser.error("Invalid --task-id.")
        return cmd_status(args, repo_root)
    return 2


if __name__ == "__main__":
    sys.exit(main())
