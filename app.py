"""Handball Goal Shot Tracker

Click on the goal diagram to mark where a shot went, then save the outcome
(Goal, Saved, Blocked or Missed). The summary shows conversion and zone stats.
"""

import csv
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# ---------- Goal geometry (3 m x 2 m goal, drawn at 120 px per metre) ----------
CANVAS_W, CANVAS_H = 600, 440
GX0, GY0, GX1, GY1 = 120, 90, 480, 330
COLS, ROWS = 3, 3
CELL_W = (GX1 - GX0) / COLS
CELL_H = (GY1 - GY0) / ROWS

ROW_NAMES = ["Top", "Middle", "Bottom"]
COL_NAMES = ["Left", "Centre", "Right"]
OUTSIDE = "Outside goal"

OUTCOMES = ["Goal", "Saved", "Blocked", "Missed"]
COLORS = {
    "Goal": "#2e9e4f",
    "Saved": "#2f6fd6",
    "Blocked": "#e08a1e",
    "Missed": "#d64545",
}
ON_GOAL_ONLY = {"Goal", "Saved"}  # these outcomes need a click inside the goal


def zone_for(x, y):
    """Return (row, col) for a point inside the goal, or None if outside."""
    if not (GX0 <= x <= GX1 and GY0 <= y <= GY1):
        return None
    col = min(int((x - GX0) // CELL_W), COLS - 1)
    row = min(int((y - GY0) // CELL_H), ROWS - 1)
    return row, col


def zone_name(zone):
    if zone is None:
        return OUTSIDE
    row, col = zone
    return f"{ROW_NAMES[row]} {COL_NAMES[col]}"


def compute_stats(shots):
    """Pure function so the maths is easy to check."""
    total = len(shots)
    counts = {o: 0 for o in OUTCOMES}
    for s in shots:
        counts[s["outcome"]] += 1
    goals = counts["Goal"]
    on_target = counts["Goal"] + counts["Saved"]
    conversion = (goals / total * 100) if total else 0.0
    on_target_pct = (on_target / total * 100) if total else 0.0
    save_pct = (counts["Saved"] / on_target * 100) if on_target else 0.0
    return {
        "total": total,
        "counts": counts,
        "conversion": conversion,
        "on_target_pct": on_target_pct,
        "keeper_save_pct": save_pct,
    }


class ShotTracker:
    def __init__(self, root):
        self.root = root
        root.title("Handball Goal Shot Tracker")
        root.geometry("1020x640")
        root.minsize(960, 600)

        self.shots = []
        self.pending = None  # (x, y) of the marked, unsaved shot

        self._build_ui()
        self._bind_keys()
        self.refresh()

    # ---------------- UI ----------------
    def _build_ui(self):
        main = ttk.Frame(self.root, padding=10)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=0)
        main.columnconfigure(1, weight=1)
        main.rowconfigure(0, weight=1)

        # Left: goal diagram + controls
        left = ttk.Frame(main)
        left.grid(row=0, column=0, sticky="n")

        ttk.Label(left, text="Click the goal to mark a shot, then save its outcome",
                  font=("Segoe UI", 11, "bold")).pack(anchor="w", pady=(0, 6))

        self.canvas = tk.Canvas(left, width=CANVAS_W, height=CANVAS_H,
                                bg="#f4f1e8", highlightthickness=1,
                                highlightbackground="#bbb")
        self.canvas.pack()
        self.canvas.bind("<Button-1>", self.on_canvas_click)

        player_row = ttk.Frame(left)
        player_row.pack(fill="x", pady=(8, 4))
        ttk.Label(player_row, text="Player (optional):").pack(side="left")
        self.player_var = tk.StringVar()
        ttk.Entry(player_row, textvariable=self.player_var, width=22).pack(side="left", padx=6)
        self.hint_var = tk.StringVar(value="No shot marked yet.")
        ttk.Label(player_row, textvariable=self.hint_var, foreground="#555").pack(side="left", padx=8)

        btn_row = ttk.Frame(left)
        btn_row.pack(fill="x", pady=4)
        self.buttons = {}
        keys = {"Goal": "G", "Saved": "S", "Blocked": "B", "Missed": "M"}
        for o in OUTCOMES:
            b = tk.Button(btn_row, text=f"Save as {o} ({keys[o]})", bg=COLORS[o], fg="white",
                          activebackground=COLORS[o], activeforeground="white",
                          relief="flat", padx=10, pady=8, font=("Segoe UI", 10, "bold"),
                          command=lambda o=o: self.save_shot(o))
            b.pack(side="left", expand=True, fill="x", padx=3)
            self.buttons[o] = b

        util_row = ttk.Frame(left)
        util_row.pack(fill="x", pady=(6, 0))
        ttk.Button(util_row, text="Clear marker", command=self.clear_pending).pack(side="left", padx=3)
        ttk.Button(util_row, text="Undo last (Ctrl+Z)", command=self.undo).pack(side="left", padx=3)
        ttk.Button(util_row, text="Export CSV", command=self.export_csv).pack(side="left", padx=3)
        ttk.Button(util_row, text="Reset all", command=self.reset_all).pack(side="right", padx=3)

        # Right: summary + log
        right = ttk.Frame(main)
        right.grid(row=0, column=1, sticky="nsew", padx=(14, 0))
        right.rowconfigure(2, weight=1)
        right.columnconfigure(0, weight=1)

        ttk.Label(right, text="Score summary", font=("Segoe UI", 12, "bold")).grid(
            row=0, column=0, sticky="w")

        summary = ttk.Frame(right, padding=(0, 6))
        summary.grid(row=1, column=0, sticky="ew")
        self.stat_vars = {}
        rows = [("Total shots", "total"), ("Goals", "Goal"), ("Saved", "Saved"),
                ("Blocked", "Blocked"), ("Missed", "Missed"),
                ("Conversion rate", "conversion"), ("On-target rate", "on_target"),
                ("Keeper save rate", "save")]
        for i, (label, key) in enumerate(rows):
            ttk.Label(summary, text=label + ":").grid(row=i, column=0, sticky="w", pady=1)
            var = tk.StringVar(value="0")
            ttk.Label(summary, textvariable=var, font=("Segoe UI", 10, "bold")).grid(
                row=i, column=1, sticky="w", padx=12)
            self.stat_vars[key] = var

        log_frame = ttk.Frame(right)
        log_frame.grid(row=2, column=0, sticky="nsew", pady=(8, 0))
        log_frame.rowconfigure(1, weight=1)
        log_frame.columnconfigure(0, weight=1)
        ttk.Label(log_frame, text="Shot log", font=("Segoe UI", 11, "bold")).grid(
            row=0, column=0, sticky="w")
        cols = ("n", "player", "zone", "outcome")
        self.tree = ttk.Treeview(log_frame, columns=cols, show="headings", height=10)
        for c, t, w in [("n", "#", 36), ("player", "Player", 100),
                        ("zone", "Zone", 110), ("outcome", "Outcome", 80)]:
            self.tree.heading(c, text=t)
            self.tree.column(c, width=w, anchor="w")
        self.tree.grid(row=1, column=0, sticky="nsew")
        sb = ttk.Scrollbar(log_frame, orient="vertical", command=self.tree.yview)
        sb.grid(row=1, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=sb.set)
        for o, c in COLORS.items():
            self.tree.tag_configure(o, foreground=c)

    def _bind_keys(self):
        for key, outcome in (("g", "Goal"), ("s", "Saved"), ("b", "Blocked"), ("m", "Missed")):
            self.root.bind(f"<KeyPress-{key}>", lambda e, o=outcome: self._key_save(o))
        self.root.bind("<Control-z>", lambda e: self.undo())
        self.root.bind("<Escape>", lambda e: self.clear_pending())

    def _key_save(self, outcome):
        if isinstance(self.root.focus_get(), (tk.Entry, ttk.Entry)):
            return
        self.save_shot(outcome)

    # ---------------- Actions ----------------
    def on_canvas_click(self, event):
        self.pending = (event.x, event.y)
        zone = zone_for(event.x, event.y)
        self.hint_var.set(f"Marked: {zone_name(zone)}")
        self.draw()

    def clear_pending(self):
        self.pending = None
        self.hint_var.set("No shot marked yet.")
        self.draw()

    def save_shot(self, outcome):
        if self.pending is None:
            messagebox.showinfo("No shot marked", "Click on the goal diagram first to mark the shot.")
            return
        x, y = self.pending
        zone = zone_for(x, y)
        if outcome in ON_GOAL_ONLY and zone is None:
            messagebox.showwarning(
                "Outside the goal",
                f"A shot marked '{outcome}' must be inside the goal.\n"
                "Use 'Missed' or 'Blocked' for shots outside the frame.")
            return
        self.shots.append({
            "n": len(self.shots) + 1,
            "player": self.player_var.get().strip() or "-",
            "x": x, "y": y,
            "zone": zone,
            "zone_name": zone_name(zone),
            "outcome": outcome,
        })
        self.pending = None
        self.hint_var.set(f"Saved: {outcome}. Mark the next shot.")
        self.refresh()

    def undo(self):
        if self.shots:
            self.shots.pop()
            self.hint_var.set("Last shot removed.")
            self.refresh()

    def reset_all(self):
        if self.shots and not messagebox.askyesno("Reset", "Delete all recorded shots?"):
            return
        self.shots.clear()
        self.pending = None
        self.hint_var.set("No shot marked yet.")
        self.refresh()

    def export_csv(self):
        if not self.shots:
            messagebox.showinfo("Nothing to export", "Record at least one shot first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv",
                                            filetypes=[("CSV files", "*.csv")],
                                            initialfile="handball_shots.csv")
        if not path:
            return
        with open(path, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(["shot_no", "player", "zone", "outcome", "x", "y"])
            for s in self.shots:
                w.writerow([s["n"], s["player"], s["zone_name"], s["outcome"], s["x"], s["y"]])
        messagebox.showinfo("Exported", f"Saved {len(self.shots)} shots to:\n{path}")

    # ---------------- Rendering ----------------
    def refresh(self):
        self.draw()
        self.update_summary()
        self.update_log()

    def update_summary(self):
        st = compute_stats(self.shots)
        self.stat_vars["total"].set(str(st["total"]))
        for o in OUTCOMES:
            self.stat_vars[o].set(str(st["counts"][o]))
        self.stat_vars["conversion"].set(f"{st['conversion']:.1f}%")
        self.stat_vars["on_target"].set(f"{st['on_target_pct']:.1f}%")
        self.stat_vars["save"].set(f"{st['keeper_save_pct']:.1f}%")

    def update_log(self):
        self.tree.delete(*self.tree.get_children())
        for s in self.shots:
            self.tree.insert("", "end", values=(s["n"], s["player"], s["zone_name"], s["outcome"]),
                             tags=(s["outcome"],))
        children = self.tree.get_children()
        if children:
            self.tree.see(children[-1])

    def draw(self):
        c = self.canvas
        c.delete("all")

        # Net background and grid
        c.create_rectangle(GX0, GY0, GX1, GY1, fill="#ffffff", outline="")
        for i in range(1, COLS):
            x = GX0 + i * CELL_W
            c.create_line(x, GY0, x, GY1, fill="#c9c9c9", dash=(4, 3))
        for j in range(1, ROWS):
            y = GY0 + j * CELL_H
            c.create_line(GX0, y, GX1, y, fill="#c9c9c9", dash=(4, 3))

        # Per-zone counts: goals / shots
        for r in range(ROWS):
            for col in range(COLS):
                in_zone = [s for s in self.shots if s["zone"] == (r, col)]
                if in_zone:
                    goals = sum(1 for s in in_zone if s["outcome"] == "Goal")
                    c.create_text(GX0 + col * CELL_W + 8, GY0 + r * CELL_H + 6,
                                  text=f"{goals}/{len(in_zone)}", anchor="nw",
                                  fill="#666", font=("Segoe UI", 9, "bold"))

        # Goal frame (posts + crossbar), floor line
        c.create_line(GX0, GY1, GX0, GY0, GX1, GY0, GX1, GY1, width=8,
                      fill="#c0392b", joinstyle="miter")
        c.create_line(GX0 - 80, GY1, GX1 + 80, GY1, width=2, fill="#888")
        c.create_text((GX0 + GX1) / 2, GY1 + 18, text="3 m wide x 2 m high goal",
                      fill="#777", font=("Segoe UI", 9))

        # Saved shots
        for s in self.shots:
            col = COLORS[s["outcome"]]
            c.create_oval(s["x"] - 8, s["y"] - 8, s["x"] + 8, s["y"] + 8,
                          fill=col, outline="white", width=2)

        # Pending marker
        if self.pending:
            x, y = self.pending
            c.create_oval(x - 10, y - 10, x + 10, y + 10, outline="#222", width=2)
            c.create_line(x - 14, y, x + 14, y, fill="#222")
            c.create_line(x, y - 14, x, y + 14, fill="#222")

        # Legend
        lx = 40
        for o in OUTCOMES:
            c.create_oval(lx, CANVAS_H - 36, lx + 14, CANVAS_H - 22, fill=COLORS[o], outline="")
            c.create_text(lx + 20, CANVAS_H - 29, text=o, anchor="w", font=("Segoe UI", 9))
            lx += 120


def main():
    root = tk.Tk()
    ShotTracker(root)
    root.mainloop()


if __name__ == "__main__":
    main()
