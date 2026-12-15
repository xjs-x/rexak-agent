"""Offline accounting for two fixed, historical synthetic examples only."""
import json
import re
from collections import defaultdict
from datetime import datetime
from pathlib import Path


def union_seconds(intervals):
    """Elapsed time covered by at least one interval, without double counting."""
    end = None
    total = 0.0
    for start, stop in sorted(intervals):
        if stop < start:
            raise ValueError("结束时间早于起始时间")
        if end is None or end < start:
            end = start
        if stop > end:
            total += (stop - end).total_seconds()
            end = stop
    return round(total, 6)


def usage(records):
    rows = list(records)
    result = {"attempts": len(rows)}
    for key in ("input_tokens", "output_tokens", "cache_read_tokens"):
        known = [r[key] for r in rows if r.get(key) is not None]
        result[key] = {
            "known_subtotal": sum(known) if known else None,
            "missing": len(rows) - len(known),
            "total": sum(known) if rows and len(known) == len(rows) else None,
        }
    return result


def summarize(case):
    runs = case["runs"]
    workers = case["workers"]
    groups = defaultdict(list)
    for call in case["main_calls"]:
        groups[call["run_id"]].append(call)
    if set(groups) - {r["id"] for r in runs}:
        raise ValueError("历史用量缺少对应批次")

    def dates(rows):
        return [(datetime.fromisoformat(r["created_at"]),
                 datetime.fromisoformat(r["updated_at"])) for r in rows]

    a, b = dates(runs), dates(workers)
    return {
        "mission": case["mission_id"],
        "recorded_status": case["status"],
        "original_passed": case["passed"],
        "runs": {r["id"]: usage(groups[r["id"]]) for r in runs},
        "worker_record_seconds": {
            r["id"]: (stop - start).total_seconds()
            for r, (start, stop) in zip(workers, b, strict=True)
        },
        "run_union_s": union_seconds(a),
        "worker_union_s": union_seconds(b),
        "combined_union_s": union_seconds(a + b),
        "main_usage": usage(case["main_calls"]),
        "worker_usage": None,
        "mission_usage": None,
        "billed_cost": None,
    }


def main():
    folder = Path(__file__).resolve().parent
    reports = folder.parents[1]
    result = {}
    for name in ("live-sleep", "live-sleep-fixed"):
        path = reports / "architecture-p1-fixes" / name / "live-results.json"
        source = json.loads(path.read_text(encoding="utf8"))
        result[name] = [summarize(case) for case in source["cases"]]
    source = reports / "context-real-model-20261128" / "acceptance.md"
    rows = []
    for line in source.read_text(encoding="utf8").splitlines():
        if not re.match(r"^\| \d+ \| (agent|compaction) \|", line):
            continue
        fields = [s.strip() for s in line.split("|")]
        rows.append(dict(zip(("input_tokens", "output_tokens", "cache_read_tokens"),
                             (None if x == "未知" else int(x) for x in fields[3:6]), strict=True)))
    if len(rows) != 23:
        raise ValueError("历史表格格式或行数已改变")
    result["separate_context_sample"] = usage(rows)
    (folder / "archive-totals.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
