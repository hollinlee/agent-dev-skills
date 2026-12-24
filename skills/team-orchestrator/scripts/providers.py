"""Transport and response validation for the three CLI workers."""

from __future__ import annotations

import json
import os
import re
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import quote

from dev_contract import validate_path

PROVIDERS = ("codex", "claude", "agy")


def channel(value):
    if value == "antigravity":
        return "agy"
    if value not in PROVIDERS:
        raise ValueError(f"Unknown provider: {value}")
    return value


def external_command(binary, provider, model, session, prompt, writable):
    if provider == "claude":
        cmd = [
            binary,
            "-p",
            "--output-format",
            "json",
            "--safe-mode",
            "--strict-mcp-config",
            "--permission-mode",
            "acceptEdits" if writable else "dontAsk",
            "--tools",
            "Read,Grep,Glob,Edit,Write" if writable else "Read,Grep,Glob",
        ]
        if session:
            cmd.extend(["--resume", session])
        elif not writable:
            cmd.append("--no-session-persistence")
    elif provider == "agy":
        deny = ["command(*)", "mcp(*)", "read_url(*)", "execute_url(*)"]
        if not writable:
            deny.append("write_file(*)")
        cmd = [
            binary,
            "--input-format",
            "stream-json",
            "--output-format",
            "stream-json",
            "--sandbox",
            "--no-server",
            "--disable-slash-commands",
            "--settings",
            json.dumps({"permissions": {"deny": deny}}),
        ]
        if session:
            cmd.extend(["--conversation", session])
        prompt = json.dumps({"event": "user", "message": {"content": prompt}}, ensure_ascii=False) + "\n"
    else:
        raise ValueError("Unsupported CLI.")
    if model:
        cmd.extend(["--model", model])
    return cmd, prompt


def external_result(provider, stdout):
    """Only the terminal assistant response can carry a verdict. Ignore tool text."""
    if provider == "claude":
        result = json.loads(stdout)
        if (
            not isinstance(result, dict)
            or result.get("type") != "result"
            or result.get("subtype") != "success"
            or result.get("is_error") is not False
            or result.get("permission_denials")
        ):
            raise ValueError("Claude Code failed or a tool was denied.")
        session, answer = result.get("session_id"), result.get("result")
        usage = result.get("modelUsage")
        model = next(iter(usage)) if isinstance(usage, dict) and len(usage) == 1 else None
    else:
        result = None
        session = None
        for line in stdout.splitlines():
            if not line.strip():
                continue
            event = json.loads(line)
            if not isinstance(event, dict) or result is not None:
                raise ValueError("Expected one final Antigravity result.")
            kind = event.get("event")
            if kind == "init":
                session = event.get("conversation_id")
            elif kind == "step_update":
                step = event.get("step_update")
                info = step.get("tool_info") if isinstance(step, dict) else None
                if not isinstance(step, dict) or (isinstance(info, dict) and info.get("error")):
                    raise ValueError("Antigravity tool failed or was denied.")
            elif kind == "result":
                result = event.get("result")
                if not isinstance(result, dict):
                    raise ValueError("Invalid Antigravity result.")
            else:
                raise ValueError("Unexpected Antigravity event.")
        if not result or result.get("status") != "SUCCESS" or result.get("error"):
            raise ValueError("Missing or unsuccessful Antigravity result.")
        if session and session != result.get("conversation_id"):
            raise ValueError("Antigravity conversation changed during execution.")
        session, answer = result.get("conversation_id"), result.get("response")
        model = None  # init.model only echoes the requested model.
    if not isinstance(session, str) or not session.strip() or session.startswith("-"):
        raise ValueError("Missing or invalid session ID.")
    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("Empty CLI response.")
    return session, answer, model


def checked_file(root, name):
    validate_path(root, name)
    file = root / name
    if (
        any(c in name for c in "*?[")
        or file.resolve() != file
        or file.is_symlink()
        or any(
            p.lower() in {".git", ".dev", ".agents", ".claude", ".gemini", ".ssh"}
            or p.lower().startswith(".env")
            for p in file.parts[len(root.parts) :]
        )
        or (file.exists() and (not file.is_file() or file.stat().st_nlink != 1))
    ):
        raise ValueError(f"Use an explicit, regular, non-private file: {name}")
    return file


class WorkCopy:
    """Limit automatic file transfer. The CLI still runs with the user's system permissions."""

    def __init__(self, cleanup, root, inputs, outputs):
        self.root = root
        self.cwd = Path(cleanup.enter_context(TemporaryDirectory(prefix="team-worker-"))).resolve()
        self.outputs = set(outputs)
        self.original = {}
        for name in dict.fromkeys([*inputs, *outputs]):
            src = checked_file(root, name)
            dst = self.cwd / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.exists() or name in inputs:
                self.original[name] = src.read_bytes()
                dst.write_bytes(self.original[name])
            else:
                self.original[name] = None

    def report_links(self, message, report):
        """Keep Markdown references to declared files usable after the copy is removed."""
        for name in self.original:
            uri = (self.cwd / name).as_uri()
            if uri in message:
                target = quote(Path(os.path.relpath(self.root / name, report.parent)).as_posix())
                message = re.sub(r"(?<=\]\()" + re.escape(uri) + r"(?=[)#])", target, message)
        return message

    def publish(self):
        # Validate the whole change set before copying any output into the project.
        for path in self.cwd.rglob("*"):
            if path.is_symlink() or (
                not path.is_dir() and path.relative_to(self.cwd).as_posix() not in self.original
            ):
                raise ValueError("Undeclared worker output. No changes imported.")
        changes = []
        for name, before in self.original.items():
            src = checked_file(self.cwd, name)
            dst = checked_file(self.root, name)
            if (dst.read_bytes() if dst.exists() else None) != before:
                raise ValueError(f"Stale input: {name}. No changes imported.")
            if not src.exists() and before is not None:
                raise ValueError(f"File deletion is unsupported: {name}")
            if src.exists() and src.read_bytes() != before:
                if name not in self.outputs:
                    raise ValueError(f"Read-only input changed: {name}")
                changes.append((src, dst))
        for src, dst in changes:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        return [dst.relative_to(self.root).as_posix() for _, dst in changes]
