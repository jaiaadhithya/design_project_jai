"""Replay the study situations and print the routing-module trace metrics."""

from __future__ import annotations

from .replay import run_all


def main() -> None:
    rows = run_all()
    print(
        f"{'situation':<28} {'action':<8} {'before':<8} {'after':<8} {'routed':>6} {'dropped':>7}  edit"
    )
    for row in rows:
        edit = row["edit"] or ""
        print(
            f"{row['name']:<28} {row['action']:<8} {row['before']:<8} {row['status']:<8} "
            f"{row['routed']:>6} {row['dropped']:>7}  {edit}"
        )
        print(f"  {row['reason']}")


if __name__ == "__main__":
    main()
