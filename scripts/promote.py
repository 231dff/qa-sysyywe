"""
版本注册表发布/回滚脚本 (Day 27)

用法:
    python scripts/promote.py --list
    python scripts/promote.py --type skill --name equity-snapshot --version v2-canary
    python scripts/promote.py --type skill --name equity-snapshot --version v1   # 回滚
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from agent.registry import get_artifact_registry  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Prompt/Skill/Config 版本推广与回滚工具")
    ap.add_argument("--list", action="store_true", help="列出所有注册版本")
    ap.add_argument("--type", dest="artifact_type", help="产物类型: prompt | skill | config")
    ap.add_argument("--name", help="产物名称，如 equity-snapshot")
    ap.add_argument("--version", help="目标版本号，如 v2-canary 或 v1")
    args = ap.parse_args()

    reg = get_artifact_registry()
    if args.list:
        items = [i.to_dict() for i in reg.list_artifacts(args.artifact_type, args.name)]
        print(json.dumps(items, ensure_ascii=False, indent=2))
        return 0

    if not (args.artifact_type and args.name and args.version):
        ap.error("推广版本必须同时指定 --type、--name 与 --version（或使用 --list）")

    promoted = reg.promote(args.artifact_type, args.name, args.version)
    print(json.dumps({"ok": True, "promoted": promoted.to_dict()}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
