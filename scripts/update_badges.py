#!/usr/bin/env python3
"""README の coverage / mutation バッジ JSON をローカルで更新する。

coverage は pytest-cov の JSON レポートから、mutation は mutmut の
`export-cicd-stats` + `badge` から生成し、`badges/` 以下に書く。
生成した JSON をコミットすると、README の endpoint バッジに反映される。

Usage:
    uv run python scripts/update_badges.py            # 両方
    uv run python scripts/update_badges.py --only coverage
    uv run python scripts/update_badges.py --only mutation
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BADGES_DIR = ROOT / "badges"


def run_cmd(cmd: list[str], ok_codes: tuple[int, ...] = (0,)) -> None:
    """コマンドを実行し、許容外の終了コードなら中断する。

    Args:
        cmd: 実行するコマンドと引数。
        ok_codes: 成功とみなす終了コード。
    """
    print("+", " ".join(cmd), flush=True)
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode not in ok_codes:
        sys.exit(f"failed ({result.returncode}): {' '.join(cmd)}")


def badge_color(percent: float) -> str:
    """カバレッジ率から Shields バッジの色を決める。

    Args:
        percent: カバレッジ率（0-100）。

    Returns:
        Shields の色名。
    """
    if percent >= 90:
        return "brightgreen"
    if percent >= 80:
        return "green"
    if percent >= 70:
        return "yellow"
    if percent >= 60:
        return "orange"
    return "red"


def update_coverage() -> None:
    """pytest-cov を回して badges/coverage.json を書く。"""
    run_cmd(
        [
            "uv",
            "run",
            "pytest",
            "--cov=src/snip",
            "--cov-report=json:coverage.json",
            "-q",
        ]
    )
    report = ROOT / "coverage.json"
    percent = json.loads(report.read_text())["totals"]["percent_covered"]
    report.unlink()
    BADGES_DIR.mkdir(exist_ok=True)
    badge = {
        "schemaVersion": 1,
        "label": "coverage",
        "message": f"{percent:.1f}%",
        "color": badge_color(percent),
    }
    (BADGES_DIR / "coverage.json").write_text(json.dumps(badge) + "\n")
    print(f"coverage: {percent:.1f}%")


def update_mutation() -> None:
    """mutmut を回して badges/mutation.json を書く。"""
    BADGES_DIR.mkdir(exist_ok=True)
    mutmut = ["uv", "run", "--with", "mutmut>=3", "mutmut"]
    # 終了コード 2 は「生き残りあり」。それ以外の非 0 は実行失敗として扱う。
    run_cmd([*mutmut, "run"], ok_codes=(0, 2))
    run_cmd([*mutmut, "export-cicd-stats"])
    run_cmd([*mutmut, "badge", "--output", "badges/mutation.json"])


def main() -> None:
    """引数を解釈してバッジを更新する。"""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        choices=["coverage", "mutation"],
        help="片方だけ更新する（省略時は両方）",
    )
    args = parser.parse_args()
    if args.only in (None, "coverage"):
        update_coverage()
    if args.only in (None, "mutation"):
        update_mutation()


if __name__ == "__main__":
    main()
