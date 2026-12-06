#!/usr/bin/env python3
"""Freecash旧合計の公開前関門。

- campaigns.json の対象案件が新値を持つことを確認する。
- テキスト表面に旧値（カンマ有無・全角表記）が残っていないか走査する。
- 画像は画素を読まず、画像マニフェストに宣言された表示値を正本と照合する。
  画像そのものの目視／OCRは別工程であり、本スクリプトの合格だけで代替しない。
"""
from __future__ import annotations

import argparse
import csv
import fnmatch
import json
import re
import sys
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path

TEXT_SUFFIXES = {
    ".html", ".htm", ".txt", ".md", ".json", ".js", ".css", ".xml",
    ".csv", ".py", ".yml", ".yaml", ".toml",
}
SKIP_DIRS = {"__pycache__", ".git", "node_modules"}


def normalize(text: str) -> str:
    """全角数字・全角カンマ等を半角へ寄せる。"""
    return unicodedata.normalize("NFKC", text)


def value_pattern(value: int) -> re.Pattern[str]:
    """カンマ有無の両表記に一致し、より長い数字の一部には一致しない。"""
    plain = str(value)
    grouped = f"{value:,}"
    alternatives = sorted({re.escape(plain), re.escape(grouped)}, key=len, reverse=True)
    return re.compile(r"(?<![0-9])(?:" + "|".join(alternatives) + r")(?![0-9])")


def classify(rel: Path) -> str:
    parts = rel.parts
    if not parts:
        return "unknown"
    if parts[0] in {"backups", "backup"} or any("backup" in p for p in parts):
        return "history"
    if parts[0] in {"pages-src", "static-perfect", "data", "logo-assets", "pages-assets", "scripts", "templates"}:
        return "source"
    if parts[0] in {"dist", "_site", "games"} or rel.name == "index.html":
        return "generated"
    return "other"


def is_allowed(rel: Path, line: str, config: dict) -> bool:
    rel_text = rel.as_posix()
    for rule in config.get("allowlist", []):
        path_ok = rel_text == rule.get("path") or (
            rule.get("path_glob") and fnmatch.fnmatch(rel_text, rule["path_glob"])
        )
        if not path_ok:
            continue
        pattern = rule.get("line_regex")
        if not pattern or re.search(pattern, line):
            return True
    return False


def check_campaigns(path: Path, config: dict) -> list[dict]:
    rows = json.loads(path.read_text(encoding="utf-8"))
    by_id = {row.get("campaign_id"): row for row in rows if isinstance(row, dict)}
    findings = []
    for campaign_id, expected in config["campaigns"].items():
        row = by_id.get(campaign_id)
        if row is None:
            findings.append({
                "kind": "campaign_missing", "path": str(path),
                "campaign_id": campaign_id, "expected": expected["value"],
            })
            continue
        text = normalize(str(row.get("reward_amount", "")))
        if not value_pattern(expected["value"]).search(text):
            findings.append({
                "kind": "campaign_value_mismatch", "path": str(path),
                "campaign_id": campaign_id, "expected": expected["value"],
                "actual_excerpt": text[:240],
            })
        for old in config["old_values"]:
            if value_pattern(old["value"]).search(text):
                findings.append({
                    "kind": "campaign_old_value", "path": str(path),
                    "campaign_id": campaign_id, "value": old["value"],
                })
    return findings


def scan_root(root: Path, config: dict) -> tuple[list[dict], list[dict]]:
    """戻り値: (違反, 全ヒット棚卸し)。"""
    tracked = config["old_values"] + config["new_values"]
    patterns = [(item, value_pattern(item["value"])) for item in tracked]
    violations: list[dict] = []
    inventory: list[dict] = []

    for path in sorted(root.rglob("*")):
        if not path.is_file() or SKIP_DIRS.intersection(path.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and not path.name.endswith(".html.txt"):
            continue
        rel = path.relative_to(root)
        try:
            text = normalize(path.read_text(encoding="utf-8", errors="ignore"))
        except OSError:
            continue
        for item, pattern in patterns:
            matches = list(pattern.finditer(text))
            if not matches:
                continue
            inventory.append({
                "path": rel.as_posix(),
                "category": classify(rel),
                "label": item["label"],
                "value": item["value"],
                "count": len(matches),
                "old": bool(item.get("old")),
            })
            if not item.get("old"):
                continue
            for match in matches:
                line_start = text.rfind("\n", 0, match.start()) + 1
                line_end = text.find("\n", match.end())
                if line_end < 0:
                    line_end = len(text)
                line = text[line_start:line_end]
                if is_allowed(rel, line, config):
                    continue
                violations.append({
                    "kind": "old_value_in_text",
                    "path": rel.as_posix(),
                    "category": classify(rel),
                    "label": item["label"],
                    "value": item["value"],
                    "line": text.count("\n", 0, match.start()) + 1,
                    "excerpt": line.strip()[:300],
                })
    return violations, inventory


def check_image_manifest(path: Path, config: dict) -> list[dict]:
    if not path.is_file():
        return [{"kind": "image_manifest_missing", "path": str(path)}]
    manifest = json.loads(path.read_text(encoding="utf-8"))
    findings = []
    expected_by_campaign = {
        campaign_id: item["value"] for campaign_id, item in config["campaigns"].items()
    }
    for image in manifest.get("images", []):
        declared = image.get("declared_values", [])
        for entry in declared:
            campaign_id = entry.get("campaign_id")
            expected = expected_by_campaign.get(campaign_id)
            if expected is not None and entry.get("value") != expected:
                findings.append({
                    "kind": "image_declared_value_stale",
                    "path": image.get("path"),
                    "campaign_id": campaign_id,
                    "declared": entry.get("value"),
                    "expected": expected,
                })
        if image.get("amount_bearing") and not declared:
            findings.append({
                "kind": "image_amount_undeclared",
                "path": image.get("path"),
            })
    return findings


def summarize(inventory: list[dict]) -> dict:
    by_category: dict[str, Counter] = defaultdict(Counter)
    files: dict[str, set] = defaultdict(set)
    for row in inventory:
        by_category[row["category"]][str(row["value"])] += row["count"]
        files[row["category"]].add(row["path"])
    return {
        category: {"files": len(files[category]), "counts": dict(counts)}
        for category, counts in sorted(by_category.items())
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--config", required=True, type=Path)
    parser.add_argument("--campaigns", type=Path, help="既定は <root>/data/campaigns.json")
    parser.add_argument("--image-manifest", type=Path)
    parser.add_argument("--inventory-csv", type=Path)
    parser.add_argument("--report-json", type=Path)
    parser.add_argument("--max-violations", type=int, default=50)
    args = parser.parse_args()

    config = json.loads(args.config.read_text(encoding="utf-8"))
    campaigns_path = args.campaigns or (args.root / "data" / "campaigns.json")

    violations = check_campaigns(campaigns_path, config)
    text_violations, inventory = scan_root(args.root, config)
    violations.extend(text_violations)
    if args.image_manifest:
        violations.extend(check_image_manifest(args.image_manifest, config))

    if args.inventory_csv:
        args.inventory_csv.parent.mkdir(parents=True, exist_ok=True)
        with args.inventory_csv.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.DictWriter(
                fh, fieldnames=["path", "category", "label", "value", "count", "old"]
            )
            writer.writeheader()
            writer.writerows(inventory)

    report = {
        "root": str(args.root),
        "campaigns": str(campaigns_path),
        "passed": not violations,
        "violation_count": len(violations),
        "violations": violations[: args.max_violations],
        "violations_truncated": len(violations) > args.max_violations,
        "inventory_summary": summarize(inventory),
        "inventory_rows": len(inventory),
    }
    if args.report_json:
        args.report_json.parent.mkdir(parents=True, exist_ok=True)
        args.report_json.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0 if not violations else 1


if __name__ == "__main__":
    sys.exit(main())
