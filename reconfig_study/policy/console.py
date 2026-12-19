"""Sliders for the policy, then one replay through the routing module."""

from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from .engine import Sliders
from .replay import run_all

PAPER = "#1e1e1e"
INK = "#d4d4d4"
CARD = "#252526"
FIELD = "#3c3c3c"
ACCENT = "#007acc"


class PolicyConsole(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title("policy engine")
        self.configure(bg=PAPER)
        self.geometry("860x640")
        tk.Label(
            self,
            text="policy engine",
            bg=PAPER,
            fg=INK,
            font=("Segoe UI", 16),
        ).pack(anchor="w", padx=20, pady=(16, 4))

        controls = tk.Frame(self, bg=CARD)
        controls.pack(fill="x", padx=20, pady=8)
        self.stall = self._slider(controls, "Stall limit", 1, 8, 3, 0)
        self.step = self._slider(controls, "Step size", 1, 4, 2, 1)
        self.strong = self._slider(controls, "Strong path", 0, 100, 55, 2)
        self.quiet = self._slider(controls, "Quiet path", 0, 100, 20, 3)
        mode_row = tk.Frame(controls, bg=CARD)
        mode_row.grid(row=4, column=0, columnspan=2, sticky="ew", padx=12, pady=8)
        tk.Label(mode_row, text="Routing mode", bg=CARD, fg=INK, font=("Segoe UI", 11)).pack(side="left")
        self.mode = ttk.Combobox(
            mode_row,
            state="readonly",
            width=28,
            values=(
                "0 static crossbar",
                "1 address-event table",
                "2 time-division reuse",
                "3 layer bypass",
            ),
        )
        self.mode.current(1)
        self.mode.pack(side="left", padx=12)

        tk.Button(
            self,
            text="Run study situations",
            command=self._run,
            bg=ACCENT,
            fg="#ffffff",
            activebackground=ACCENT,
            relief="flat",
            font=("Segoe UI", 12),
            padx=12,
            pady=6,
        ).pack(anchor="w", padx=20, pady=(4, 8))

        self.out = tk.Text(
            self,
            bg=FIELD,
            fg=INK,
            insertbackground=INK,
            font=("Consolas", 11),
            relief="flat",
            wrap="word",
        )
        self.out.pack(fill="both", expand=True, padx=20, pady=(0, 16))
        self._run()

    def _slider(self, parent: tk.Frame, label: str, lo: int, hi: int, start: int, row: int) -> tk.Scale:
        tk.Label(parent, text=label, bg=CARD, fg=INK, font=("Segoe UI", 11)).grid(
            row=row, column=0, sticky="w", padx=12, pady=4
        )
        scale = tk.Scale(
            parent,
            from_=lo,
            to=hi,
            orient="horizontal",
            resolution=1,
            bg=CARD,
            fg=INK,
            troughcolor=FIELD,
            highlightthickness=0,
            length=280,
        )
        scale.set(start)
        scale.grid(row=row, column=1, sticky="ew", padx=12, pady=4)
        return scale

    def _sliders(self) -> Sliders:
        return Sliders(
            stall_limit=int(self.stall.get()),
            step=int(self.step.get()),
            strong=int(self.strong.get()) / 100,
            quiet=int(self.quiet.get()) / 100,
            mode=int(self.mode.get().split()[0]),
        )

    def _run(self) -> None:
        rows = run_all(self._sliders())
        lines = [
            f"{'situation':<28} {'action':<8} {'before':<8} {'after':<8} {'routed':>6} {'dropped':>7}  edit",
            "",
        ]
        for row in rows:
            lines.append(
                f"{row['name']:<28} {row['action']:<8} {row['before']:<8} {row['status']:<8} "
                f"{row['routed']:>6} {row['dropped']:>7}  {row['edit'] or ''}"
            )
            lines.append(f"  {row['reason']}")
        self.out.delete("1.0", "end")
        self.out.insert("end", "\n".join(lines))


def main() -> None:
    PolicyConsole().mainloop()


if __name__ == "__main__":
    main()
