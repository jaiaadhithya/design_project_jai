"""Checks the study situations against the three decision tests."""

from __future__ import annotations

from .replay import run_all


EXPECTED = {
    "aligned_small": "hold",
    "permuted_small": "change",
    "switched_small old regime": "hold",
    "switched_small new regime": "change",
    "noisy_small": "hold",
    "random_small": "hold",
    "distinct64": "change",
    "glyphs64": "change",
    "glyphs64_noise": "hold",
    "aligned_small stalled": "change",
}


def main() -> None:
    rows = run_all()
    by_name: dict[str, list[dict]] = {}
    for row in rows:
        by_name.setdefault(row["name"], []).append(row)
    for name, action in EXPECTED.items():
        got = by_name[name][-1]["action"]
        if got != action:
            raise SystemExit(f"{name}: expected {action}, got {got}")
    deep = by_name["distinct64_3layer"]
    actions = [row["action"] for row in deep]
    edits = [row["edit"] for row in deep]
    if actions != ["change", "change", "change"]:
        raise SystemExit(f"distinct64_3layer actions {actions}")
    if not edits[0].startswith("open layer") or not edits[2].startswith("point source"):
        raise SystemExit(f"distinct64_3layer edits {edits}")
    hidden = by_name["distinct64"][0]
    if hidden["before"] != "DROPPED" or hidden["status"] != "ROUTED":
        raise SystemExit(
            f"distinct64 went {hidden['before']} -> {hidden['status']} ({hidden['trace_reason']})"
        )
    print(f"{len(rows)} steps ok")


if __name__ == "__main__":
    main()
