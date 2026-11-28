#!/usr/bin/env python3
"""Codex CLI role dispatcher with OS sandboxing, per-role session tracking, and circuit breakers."""

from __future__ import annotations

from contextlib import contextmanager
import argparse
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional, Tuple

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows fallback
    fcntl = None  # type: ignore


DEFAULT_CONFIG: Dict[str, Any] = {
    "codex_bin": "codex",
    "timeout_seconds": 900,
    "max_rework_rounds": 2,
    "agents": {
        "astra": {"profile": "astra", "model": "", "extra_args": []},
        "sol": {"profile": "sol", "model": "", "extra_args": []},
    },
    "roles": {
        "explore": {"agent": "astra", "sandbox": "read-only"},
        "critique": {"agent": "astra", "sandbox": "read-only"},
        "implement": {"agent": "sol", "sandbox": "workspace-write"},
        "quick": {"agent": "sol", "sandbox": "workspace-write"},
        "review": {"agent": "astra", "sandbox": "read-only"},
    },
}

SAFE_TASK_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,79}$")
SAFE_SHARD_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,39}$")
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


@contextmanager
def state_file_lock(task_dir: Path) -> Iterator[None]:
    """Cross-process advisory lock protecting concurrent shard updates to state.json."""
    task_dir.mkdir(parents=True, exist_ok=True)
    lock_path = task_dir / ".state.lock"
    with lock_path.open("a+", encoding="utf-8") as lock_fh:
        if fcntl is not None:
            fcntl.flock(lock_fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            if fcntl is not None:
                fcntl.flock(lock_fh.fileno(), fcntl.LOCK_UN)


def load_task_state(task_dir: Path, task_id: str) -> Dict[str, Any]:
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
        "escalated": False,
        "escalation_reason": None,
        "threads": {},
        "shards": {},
        "shard_runs": {},
        "history": [],
    }


def save_task_state(task_dir: Path, state: Dict[str, Any]) -> None:
    state["updated_at"] = dt.datetime.now(dt.timezone.utc).isoformat()
    tmp_path = task_dir / "state.json.tmp"
    tmp_path.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp_path.replace(task_dir / "state.json")


def build_role_prompt(
    role: str,
    task_id: str,
    user_prompt: str,
    repo_root: Path,
    agent_name: str = "worker",
    shard: Optional[str] = None,
    shard_files: Optional[List[str]] = None,
    allowed_files: Optional[List[str]] = None,
) -> str:
    task_rel = f".dev/tasks/{task_id}"
    agent_tag = agent_name.upper()
    registry_note = (
        "请先阅读 `.agents/project-registry.yaml`（如存在；若涉及前端/UI 文件，同步阅读 `DESIGN.md`），"
        "核实本项目的全局样式 Token、配置中心、公共模块与正式文档白名单。请使用中文输出简明、结构化的执行/调研说明。"
    )
    shard_clause = ""
    if role in ("implement", "quick") and shard:
        files_desc = ", ".join(f"`{p}`" for p in (shard_files or [])) or "派发指令中指定的本分片专属文件"
        shard_clause = (
            f"\n[并行分片隔离契约 —— 当前分片：`{shard}`]\n"
            f"- 当前有多个 Worker 分片在同一工作区并发执行。你**只允许**新建或修改本分片专属文件范围：{files_desc}。\n"
            "- **严禁**触碰其他分片负责的文件或未分配给本分片的公共入口文件；若发现必须修改分片外文件，立即停机并输出 `STATUS: BLOCKED_SCOPE_BREACH`。\n"
            "- 编码期间优先针对本分片目标文件运行单文件校验，避免执行会锁死全局构建目录的重型命令。\n"
        )
    elif role == "explore" and shard:
        focus_desc = ", ".join(f"`{p}`" for p in (shard_files or [])) or "派发指令中指定的目标模块"
        shard_clause = (
            f"\n[并行只读调研分片 —— 当前分片：`{shard}`]\n"
            f"- 请聚焦调研范围：{focus_desc}，输出高密度的事实清单（精确文件路径、关键符号、调用链与潜在风险），供 Superagent 汇总决策。\n"
        )

    if role == "explore":
        protocol = f"""
[角色：{agent_tag} 独立只读调研 —— 只读沙箱]
任务草稿目录：`{task_rel}/`（仅作上下文参考，你处于只读沙箱，严禁修改任何文件）。
{registry_note}{shard_clause}

请作为 Superagent 的只读侦察 Worker 深入代码库调查，输出简洁、可直接用于决策的事实报告：
1. **关键定位**：精确列出相关文件路径、核心函数/类/符号及行号范围。
2. **复用资产与规范**：对照 `.agents/project-registry.yaml` / `DESIGN.md`，指出应复用的样式 Token、配置中心或公共组件。
3. **调用链与根因/影响面**：梳理数据流、上下游调用方、边界条件及可能待清理的旧代码。
4. **严禁修改任何文件**：只输出调研事实与明确建议。

回复的最后一行必须单独且精确输出以下二者之一（请勿附加标点或额外字符）：
STATUS: COMPLETED
STATUS: BLOCKED_ERROR
""".strip()
    elif role == "critique":
        protocol = f"""
[角色：{agent_tag} 独立架构挑刺 —— 只读沙箱]
任务草稿目录：`{task_rel}/`（待审契约：`{task_rel}/plan.md`）。
{registry_note}

请站在独立、挑剔的视角审阅该方案：
1. 资产复用与单一真相源：是否遗漏了 `.agents/project-registry.yaml` 或 `DESIGN.md` 中已登记的样式 Token、配置中心或公共函数？是否存在硬编码或重复造轮子风险？
2. 死代码清理完整性：`cleanup_targets` 是否完整覆盖了本次改动将淘汰的旧文件与旧符号？
3. 边界与复杂度：是否存在过度设计、隐蔽破坏性变更或前端“AI 味”堆砌风险？
4. 严禁修改任何文件，问题列表需具体可执行。

回复的最后一行必须单独且精确输出以下三者之一（请勿附加标点或额外字符）：
VERDICT: APPROVED
VERDICT: REVISE
VERDICT: FUNDAMENTAL_DISAGREEMENT
""".strip()
    elif role == "implement":
        protocol = f"""
[角色：{agent_tag} 受控代码实现 —— 工作区写沙箱]
执行契约：`{task_rel}/plan.md`。
{registry_note}{shard_clause}

强制执行铁律：
1. 严禁越界：只允许新建或修改 `{task_rel}/plan.md` 中 `allowed_files` 列出的文件（严禁新建未加白的 `.md` 文档）。
2. 强制复用：必须导入并复用 `must_reuse` 中的所有资产，严禁硬编码样式色值、魔法常量或重复编写已有工具函数。
3. 死代码核销：必须彻底删除或清理 `cleanup_targets` 中列出的全部废弃文件与符号，不留死代码残余。
4. 前端去“AI 味”铁律（涉及 UI 时）：严格遵循 `DESIGN.md` 与 `style_tokens` —— 严禁在模块标题上方加无意义胶囊小标签（Eyebrow Badge），严禁写复述界面的说明书式长副标题，严禁圆角框套圆角框，严禁无来由默认紫蓝渐变，严禁编造 `Lorem ipsum` / `John Doe` / `+24% vs last month` 等假占位数据。
5. 轻量校验：编码期间只允许运行 `{task_rel}/plan.md` 中声明的秒级 `fast_checks`（lint、typecheck、单文件测试），禁止跑全仓慢速测试套件。
6. 越界停机上报：若发现必须修改 `allowed_files` 之外的文件或核心配置才能完成需求，立即停止且不要触碰越界文件，说明原因并输出 `STATUS: BLOCKED_SCOPE_BREACH`。

回复的最后一行必须单独且精确输出以下三者之一（请勿附加标点或额外字符）：
STATUS: COMPLETED
STATUS: BLOCKED_SCOPE_BREACH
STATUS: BLOCKED_ERROR
""".strip()
    elif role == "quick":
        scope_files = allowed_files or shard_files or []
        if scope_files:
            scope_rule = (
                f"1. 严禁越界：本次轻量任务仅允许修改以下文件范围：{', '.join(f'`{p}`' for p in scope_files)}"
                "（严禁新建未加白的 `.md` 文档）。若发现必须修改范围外文件，立即停止且不要触碰越界文件，说明原因并输出 `STATUS: BLOCKED_SCOPE_BREACH`。"
            )
        else:
            scope_rule = (
                "1. 最小改动面：仅修改完成本次指令所必需的最少文件，严禁顺手重构无关代码，严禁新建未加白的 `.md` 文档。"
                "若发现任务演变为跨模块大改动或需要修改核心公共配置，立即停机上报 `STATUS: BLOCKED_SCOPE_BREACH` 交由 Superagent 升级为 `dev-plan`。"
            )
        protocol = f"""
[角色：{agent_tag} 轻量有界执行 —— 工作区写沙箱]
任务记录目录：`{task_rel}/`（轻量直派模式，无须完整 `plan.md`）。
{registry_note}{shard_clause}

强制执行铁律：
{scope_rule}
2. 复用优先：优先复用 `.agents/project-registry.yaml` 中已登记的样式 Token、配置中心与公共模块，严禁硬编码裸色值或魔法常量。
3. 顺手清零：若替换了旧函数或旧样式，同步清理不再被引用的死代码。
4. 前端去“AI 味”铁律（涉及 UI 时）：严格遵循 `DESIGN.md` —— 严禁无意义顶部胶囊小标签、说明书式废话副标题、圆角框套圆角框、无来由默认紫蓝渐变及假占位数据。
5. 轻量自验：修改后仅运行与改动直接相关的秒级检查（lint / typecheck / 定向单测），汇报改了哪些文件及校验结果。

回复的最后一行必须单独且精确输出以下三者之一（请勿附加标点或额外字符）：
STATUS: COMPLETED
STATUS: BLOCKED_SCOPE_BREACH
STATUS: BLOCKED_ERROR
""".strip()
    elif role == "review":
        protocol = f"""
[角色：{agent_tag} 独立代码审查 —— 只读沙箱]
执行契约：`{task_rel}/plan.md`（若为轻量任务无 `plan.md`，则对照本次派发指令与 `.agents/project-registry.yaml`）。
{registry_note}

请在全新、审慎的上下文中核查当前工作区改动（`git status` 与 `git diff HEAD`）：
1. 契约一致性：代码是否准确兑现了目标行为、`must_reuse` 复用项及文件修改边界？
2. 反熵增与 UI 质感审查：是否存在绕过 Token 的硬编码色值/配置？是否残留了未删净的死代码？若涉及前端 UI，是否混入了“AI 味”反模式（顶部无意义小标签、说明书式废话副标题、圆角框套圆角框、默认紫蓝渐变、假占位指标）？
3. 正确性与边界：检查异常处理、状态回归风险、类型安全与测试覆盖。
4. 严禁修改任何文件；如需打回修改，请列出精确到 `文件:行号` 的具体问题。

回复的最后一行必须单独且精确输出以下三者之一（请勿附加标点或额外字符）：
VERDICT: PASS
VERDICT: CHANGES_REQUESTED
VERDICT: ESCALATE_TO_HUMAN
""".strip()
    else:
        raise ValueError(f"Unsupported role: {role}")

    return f"{protocol}\n\n---\n### 本次派发指令\n{user_prompt.strip()}\n"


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


def artifact_filename(role: str, run_seq: int, shard: Optional[str] = None) -> str:
    if role == "explore":
        if shard:
            return f"explore-shard-{shard}-run-{run_seq}.md"
        return f"explore-run-{run_seq}.md"
    if role == "critique":
        return f"critique-round-{run_seq}.md"
    if role == "implement":
        if shard:
            return f"implement-shard-{shard}-run-{run_seq}.md"
        return f"implement-run-{run_seq}.md"
    if role == "quick":
        if shard:
            return f"quick-shard-{shard}-run-{run_seq}.md"
        return f"quick-run-{run_seq}.md"
    if role == "review":
        return f"review-round-{run_seq}.md"
    return f"{role}-{run_seq}.md"


def _parse_shard_files(raw_list: Optional[List[str]]) -> List[str]:
    if not raw_list:
        return []
    parsed: List[str] = []
    for item in raw_list:
        for part in str(item).split(","):
            clean = part.strip()
            if clean:
                parsed.append(clean)
    return parsed


def cmd_run(args: argparse.Namespace, repo_root: Path) -> int:
    task_id = (args.task_id or "").strip()
    if not task_id:
        if args.role in ("explore", "quick"):
            task_id = f"{args.role}-{dt.datetime.now(dt.timezone.utc).strftime('%Y%m%d-%H%M%S')}"
        else:
            print(
                json.dumps({"ok": False, "error": f"--task-id is required for --role {args.role}."}),
                file=sys.stderr,
            )
            return 2
    if not SAFE_TASK_ID_RE.match(task_id):
        print(json.dumps({"ok": False, "error": f"Invalid task_id '{task_id}'."}), file=sys.stderr)
        return 2

    shard: Optional[str] = args.shard.strip() if getattr(args, "shard", None) else None
    if shard:
        if args.role not in ("implement", "quick", "explore"):
            print(
                json.dumps(
                    {"ok": False, "error": "--shard is only supported with --role implement, quick, or explore."}
                ),
                file=sys.stderr,
            )
            return 2
        if not SAFE_SHARD_RE.match(shard):
            print(json.dumps({"ok": False, "error": f"Invalid shard name '{shard}'."}), file=sys.stderr)
            return 2
    shard_files = _parse_shard_files(getattr(args, "shard_files", None))
    allowed_files = _parse_shard_files(getattr(args, "allowed_files", None))

    cfg, _ = load_delegate_config(repo_root)
    role_cfg = (cfg.get("roles") or {}).get(args.role)
    if not role_cfg:
        print(json.dumps({"ok": False, "error": f"Unknown role '{args.role}'."}), file=sys.stderr)
        return 2

    agent_name = str(args.agent or role_cfg.get("agent") or "worker")
    agent_cfg = dict((cfg.get("agents") or {}).get(agent_name) or {})
    if args.profile is not None:
        agent_cfg["profile"] = args.profile
    if args.model is not None:
        agent_cfg["model"] = args.model

    sandbox = str(role_cfg.get("sandbox") or ("workspace-write" if args.role in ("implement", "quick") else "read-only"))
    if args.role in ("explore", "critique", "review"):
        sandbox = "read-only"  # Hard safety invariant: read-only roles never write files.

    user_prompt = args.prompt or ""
    if args.prompt_file:
        user_prompt = Path(args.prompt_file).read_text(encoding="utf-8")
    if not user_prompt.strip():
        print(json.dumps({"ok": False, "error": "Prompt cannot be empty."}), file=sys.stderr)
        return 2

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

    task_dir = repo_root / ".dev" / "tasks" / task_id
    logs_dir = task_dir / "logs"
    logs_dir.mkdir(parents=True, exist_ok=True)
    max_rework = int(cfg.get("max_rework_rounds", 2))
    thread_key = f"{args.role}:{shard}" if (args.role in ("implement", "quick", "explore") and shard) else args.role

    # Phase 1 (Locked): Circuit-breaker pre-check + atomic run-slot reservation
    resume_thread_id: Optional[str] = None
    with state_file_lock(task_dir):
        state = load_task_state(task_dir, task_id)
        exhausted_rework = (
            args.role in ("implement", "quick")
            and state["last_review_verdict"] == "CHANGES_REQUESTED"
            and state["rework_count"] >= max_rework
            and int(state.get("rework_counted_for_review_round", 0)) < int(state.get("review_round", 0))
            and not args.human_override
        )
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

        # Never use `resume` on read-only explore/critique/review roles so `--sandbox read-only` is always explicitly enforced.
        if args.resume and args.role in ("implement", "quick"):
            threads_map = state.get("threads") or {}
            resume_thread_id = threads_map.get(thread_key) or (None if shard else threads_map.get(args.role))

        if args.role == "explore":
            state["explore_runs"] = int(state.get("explore_runs", 0)) + 1
            if shard:
                shard_runs = state.setdefault("shard_runs", {})
                shard_key = f"explore:{shard}"
                run_seq = int(shard_runs.get(shard_key, 0)) + 1
                shard_runs[shard_key] = run_seq
            else:
                run_seq = state["explore_runs"]
        elif args.role == "critique":
            run_seq = int(state.get("critique_round", 0)) + 1
            state["critique_round"] = run_seq
        elif args.role == "review":
            run_seq = int(state.get("review_round", 0)) + 1
            state["review_round"] = run_seq
        elif args.role == "quick":
            has_prior_quick = int(state.get("quick_runs", 0)) > 0
            if (
                has_prior_quick
                and state.get("last_review_verdict") == "CHANGES_REQUESTED"
                and int(state.get("rework_counted_for_review_round", 0)) < int(state.get("review_round", 0))
            ):
                state["rework_count"] = int(state.get("rework_count", 0)) + 1
                state["rework_counted_for_review_round"] = int(state.get("review_round", 0))
            state["quick_runs"] = int(state.get("quick_runs", 0)) + 1
            if shard:
                shard_runs = state.setdefault("shard_runs", {})
                shard_key = f"quick:{shard}"
                run_seq = int(shard_runs.get(shard_key, 0)) + 1
                shard_runs[shard_key] = run_seq
            else:
                run_seq = state["quick_runs"]
        else:
            has_prior_impl = int(state.get("implement_runs", 0)) > 0
            if (
                has_prior_impl
                and state.get("last_review_verdict") == "CHANGES_REQUESTED"
                and int(state.get("rework_counted_for_review_round", 0)) < int(state.get("review_round", 0))
            ):
                state["rework_count"] = int(state.get("rework_count", 0)) + 1
                state["rework_counted_for_review_round"] = int(state.get("review_round", 0))
            state["implement_runs"] = int(state.get("implement_runs", 0)) + 1
            if shard:
                shard_runs = state.setdefault("shard_runs", {})
                run_seq = int(shard_runs.get(shard, 0)) + 1
                shard_runs[shard] = run_seq
            else:
                run_seq = state["implement_runs"]

        save_task_state(task_dir, state)

    out_name = artifact_filename(args.role, run_seq, shard=shard)
    out_file = task_dir / out_name
    log_stem = out_name[:-3]
    jsonl_log = logs_dir / f"{log_stem}.jsonl"
    stderr_log = logs_dir / f"{log_stem}.stderr.log"

    full_prompt = build_role_prompt(
        args.role,
        task_id,
        user_prompt,
        repo_root,
        agent_name=agent_name,
        shard=shard,
        shard_files=shard_files,
        allowed_files=allowed_files,
    )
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
                    "shard": shard,
                    "task_id": task_id,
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

    # Phase 2 (Locked): Reload latest state.json and merge completion record without clobbering sibling shards
    with state_file_lock(task_dir):
        state = load_task_state(task_dir, task_id)
        if thread_id:
            state.setdefault("threads", {})[thread_key] = thread_id
        if args.role == "review":
            state["last_review_verdict"] = verdict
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
        escalation_reason: Optional[str] = None
        if verdict == "FUNDAMENTAL_DISAGREEMENT":
            escalate = True
            escalation_reason = f"Worker '{agent_name}' reported FUNDAMENTAL_DISAGREEMENT on the architectural plan."
        elif verdict == "BLOCKED_SCOPE_BREACH":
            escalate = True
            shard_tag = f" (shard '{shard}')" if shard else ""
            escalation_reason = (
                f"Worker '{agent_name}'{shard_tag} halted due to BLOCKED_SCOPE_BREACH "
                "(requires changes outside allowed scope)."
            )
        elif verdict == "ESCALATE_TO_HUMAN":
            escalate = True
            escalation_reason = f"Worker '{agent_name}' requested immediate human escalation during code review."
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

        if escalate:
            state["escalated"] = True
            state["escalation_reason"] = escalation_reason
        elif args.role == "review" and verdict == "PASS":
            state["escalated"] = False
            state["escalation_reason"] = None

        state.setdefault("history", []).append(
            {
                "timestamp": dt.datetime.now(dt.timezone.utc).isoformat(),
                "role": args.role,
                "shard": shard,
                "shard_files": shard_files,
                "allowed_files": allowed_files,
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
        cur_rework_count = state["rework_count"]
        cur_review_round = state["review_round"]

    summary_lines = [ln for ln in final_text.splitlines() if ln.strip()][-12:]
    result = {
        "ok": proc.returncode == 0,
        "exit_code": proc.returncode,
        "task_id": task_id,
        "role": args.role,
        "shard": shard,
        "agent": agent_name,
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
    parser = argparse.ArgumentParser(description="Superagent worker dispatcher via codex-cli.")
    parser.add_argument("--repo-root", help="Override repository root path.")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    sub.add_parser("doctor", help="Verify codex-cli installation, profiles, and delegate config.")

    run_p = sub.add_parser("run", help="Execute a worker role via codex exec.")
    run_p.add_argument(
        "--task-id",
        help="Task slug under .dev/tasks/<task-id>/ (required for critique/implement/review; auto-generated if omitted for explore/quick).",
    )
    run_p.add_argument("--role", required=True, choices=["explore", "critique", "implement", "quick", "review"])
    run_p.add_argument("--prompt", help="Task prompt text.")
    run_p.add_argument("--prompt-file", help="Read task prompt text from file.")
    run_p.add_argument(
        "--allowed-files",
        action="append",
        help="Comma-separated or repeated allowed file paths/globs for --role quick.",
    )
    run_p.add_argument(
        "--shard",
        help="Optional parallel shard name (for --role implement, quick, or explore), isolating output files and thread_id.",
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
    run_p.add_argument("--agent", help="Override logical worker name from delegate.yaml (e.g. astra, sol, or custom).")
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
