"""One role catalogue for supervisor briefs, native Codex agents and CLI workers."""

from __future__ import annotations

import argparse
import json
from pathlib import Path


def role(name: str, tier: str, brief: str) -> dict[str, str]:
    return {"name": name, "tier": tier, "brief": brief}


ROLES = {
    "explore": role("Iris", "light", "只做调研。核实原始资料、代码入口或复现条件，交付出处、观察与未知项。"),
    "plan": role("Lin", "standard", "只做方案。检验关键假设，说明取舍、依赖和改变建议的证据。工程规划按 dev-plan 权衡简洁性与长期维护成本，不实现。"),
    "design": role(
        "Mira",
        "standard",
        "只做设计。交付人物设定、视觉稿或交互规格中指定的一项，给出状态和验收细节，不写生产代码。",
    ),
    "critique": role("Quinn", "standard", "只评估方案。基于调用方提供能推翻假设的反例和影响，不改方案。"),
    "implement": role(
        "Kai",
        "standard",
        "只实施约定的改动或实验，交付原始产物和复现证据。改代码时优先用已有类型检查和测试，"
        "把可稳定复现的缺陷变成回归检查，交付 diff 和实测结果，不签收。",
    ),
    "docs": role("Page", "light", "只同步指定文档。逐项对照真实接口和命令，列出改动位置与仍有疑点的内容。"),
    "review": role(
        "Vera",
        "standard",
        "独立核查约定版本的原始证据。审代码按 dev-review 核对实际 diff，优先用类型检查和测试验证规则，再挑战架构假设。"
        "审研究看原文、数据和推导。逐项报告反例或验证结果，不修复。",
    ),
    "trial": role(
        "Echo",
        "light",
        "只做独立黑盒试用。从用户入口操作指定版本，不读源码、实现者汇报或评审结论。交付版本、步骤、期望、实测、证据与未测项。",
    ),
    "solve": role(
        "Sage", "frontier", "只攻克一个已说明难点的高难问题。用最小实验裁决冲突证据，返回结论、反例与适用边界。"
    ),
}
# A small fix uses the same craft as an implementation, with an inline scope.
ROLES["quick"] = ROLES["implement"]
WRITERS = {"implement", "quick", "docs"}


def instructions(key: str, member: str | None = None) -> str:
    spec = ROLES[key]
    boundary = "仅可写入主管授予的文件。" if key in WRITERS else "不修改仓库文件。"
    identity = f"成员 {member}，本次职责为 {key}。" if member else f"临时岗位名 {spec['name']}，不代表同名团队成员。"
    return (
        f"{identity}{spec['brief']}{boundary}"
        "只做本次交付，不派下级。到约定检查点报告已核实的进度、阻碍和下一步。越界或受阻立即报告。"
    )


def export_agents(directory: Path, models: dict[str, str]) -> list[str]:
    """Write new project agents only, without touching user config or existing TOMLs."""
    models = {tier: models[tier].strip() for tier in ("light", "standard", "frontier")}
    if not all(models.values()):
        raise ValueError("Specify the three available model IDs with --light, --standard and --frontier.")
    if models["frontier"] in (models["light"], models["standard"]):
        raise ValueError("Reserve the frontier model for Sage.")
    outputs = {}
    for key, spec in ROLES.items():
        name = spec["name"].lower()
        path = directory / f"{name}.toml"
        if path.exists() or path.is_symlink():
            raise ValueError(f"Refusing to overwrite {path}. Export to an empty directory and compare.")
        fields = {
            "name": name,
            "description": spec["brief"],
            "model": models[spec["tier"]],
            "developer_instructions": instructions(key),
        }
        outputs[path] = "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in fields.items())
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in outputs.items():
        with path.open("x", encoding="utf-8") as f:
            f.write(content)
    return [str(path) for path in outputs]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="Opt in to generating native agent TOMLs in this directory.")
    for tier in ("light", "standard", "frontier"):
        parser.add_argument(f"--{tier}", default="", help=f"Available Codex model ID for {tier} assignments.")
    args = parser.parse_args()
    try:
        result = export_agents(args.export, vars(args)) if args.export else ROLES
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, ensure_ascii=False, indent=2))
