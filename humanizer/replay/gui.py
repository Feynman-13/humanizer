"""Tkinter editor for the writing-replay forger.

The window does three jobs: edit the finished text and its simulated thought
stream, draw the compiled timeline, and drive a replay on a worker thread so
the UI keeps painting while keys are being sent. Run with
``python -m humanizer.replay.gui``.
"""

from __future__ import annotations

import argparse
import queue
import threading
import tkinter as tk
from dataclasses import replace
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Sequence

from ..platform import FONT_MONO, FONT_UI
from . import driver, planner, script as script_mod
from .models import ReplayScript, ThinkingPlan, Thought
from .obsctl import ObsController
from .visual import COLORS, Segment, format_duration, layout, thought_rows, ticks


def parse_countdown(value: object) -> int:
    """Read the Spinbox without letting a stray character crash Start."""
    try:
        return max(0, min(30, int(str(value).strip())))
    except (ValueError, TypeError, AttributeError):
        return 3


def options_match(
    script: ReplayScript, seed: int | None, speed: float, with_obs: bool
) -> bool:
    """Check whether a compiled script still matches the editable options."""
    if seed != script.seed or abs(speed - script.speed) > 1e-6:
        return False
    has_control = any(a.kind == "control" for a in script.actions)
    return has_control == with_obs


class HesitationDialog(tk.Toplevel):
    """Modal editor for one thought's hesitation coefficient."""

    def __init__(self, parent: tk.Tk, thought: Thought) -> None:
        super().__init__(parent)
        self.title("Edit hesitation")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result: float | None = None
        self._value = tk.DoubleVar(value=thought.hesitation)

        ttk.Label(self, text=thought.intent, wraplength=380).grid(
            row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(12, 4)
        )
        ttk.Label(self, text="hesitation").grid(row=1, column=0, sticky="w", padx=12)
        ttk.Scale(
            self, from_=0.0, to=1.0, variable=self._value,
            orient=tk.HORIZONTAL, length=260,
        ).grid(row=1, column=1, sticky="ew", pady=8)
        ttk.Label(self, textvariable=self._value, width=6).grid(row=1, column=2, padx=8)
        buttons = ttk.Frame(self)
        buttons.grid(row=2, column=0, columnspan=3, sticky="e", padx=12, pady=(0, 12))
        ttk.Button(buttons, text="Cancel", command=self.destroy).pack(side="right")
        ttk.Button(buttons, text="Apply", command=self._apply).pack(side="right", padx=6)
        self.wait_window(self)

    def _apply(self) -> None:
        self.result = round(self._value.get(), 2)
        self.destroy()


class ReplayApp(ttk.Frame):
    """Visual planner, timeline viewer and replay controller."""

    def __init__(
        self, parent: tk.Misc, initial_text: str = "", *, standalone: bool = True
    ) -> None:
        super().__init__(parent, padding=8)
        self.root = parent.winfo_toplevel()
        self.standalone = standalone
        if standalone:
            self.root.title("Writing Replay — visual studio")
            self.root.geometry("1240x820")
            self.grid(row=0, column=0, sticky="nsew")
            parent.columnconfigure(0, weight=1)
            parent.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self._source_text = initial_text
        self.plan: ThinkingPlan | None = None
        self.script: ReplayScript | None = None
        self.segments: list[Segment] = []
        self.canvas_width = 900
        self.playhead_ms = 0
        self.active_index = -1
        self.running = False
        self.analyzing = False
        self.stop_event: threading.Event | None = None
        self.worker: threading.Thread | None = None
        self.obs: ObsController | None = None
        self.events: queue.Queue[tuple] = queue.Queue()

        self.seed = tk.StringVar(value="")
        self.speed = tk.DoubleVar(value=1.0)
        self.speed_text = tk.StringVar(value="1.00")
        self.speed.trace_add("write", self._on_speed_change)
        self.use_llm = tk.BooleanVar(value=False)
        self.with_obs = tk.BooleanVar(value=False)
        self.focus_title = tk.StringVar(value="")
        self.countdown = tk.IntVar(value=3)
        self.obs_url = tk.StringVar(value="ws://localhost:4455")
        self.obs_password = tk.StringVar(value="")
        self.status = tk.StringVar(value="ready")

        self._build_ui()
        self.text.edit_modified(False)
        self.text.bind("<<Modified>>", self._on_source_modified)
        self._refresh()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        header = ttk.Frame(self)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(
            header, text="Writing Replay — visual studio",
            font=(FONT_UI, 15, "bold"),
        ).pack(side="left")
        ttk.Label(header, textvariable=self.status, foreground="#2b709a").pack(side="right")

        panes = ttk.PanedWindow(self, orient=tk.HORIZONTAL)
        panes.grid(row=1, column=0, sticky="nsew")
        self.rowconfigure(1, weight=1)
        left = ttk.Frame(panes, padding=(0, 0, 6, 0))
        right = ttk.Frame(panes, padding=(6, 0, 0, 0))
        panes.add(left, weight=1)
        panes.add(right, weight=1)

        self._build_source_panel(left)
        self._build_timeline_panel(right)

    def _build_source_panel(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=3)
        parent.rowconfigure(3, weight=2)

        source = ttk.LabelFrame(parent, text="1  Source text", padding=6)
        source.grid(row=0, column=0, sticky="nsew")
        source.columnconfigure(0, weight=1)
        source.rowconfigure(0, weight=1)
        self.text = scrolledtext.ScrolledText(source, wrap=tk.WORD, height=9)
        self.text.grid(row=0, column=0, sticky="nsew")
        self.text.insert("1.0", self._source_text)

        params = ttk.LabelFrame(parent, text="2  Timing & hooks", padding=6)
        params.grid(row=1, column=0, sticky="ew", pady=6)
        ttk.Label(params, text="seed").grid(row=0, column=0, sticky="w")
        ttk.Entry(params, textvariable=self.seed, width=9).grid(row=0, column=1, sticky="w")
        ttk.Label(params, text="speed").grid(row=0, column=2, sticky="w", padx=(10, 0))
        ttk.Scale(
            params, from_=0.25, to=4.0, variable=self.speed,
            orient=tk.HORIZONTAL, length=110,
        ).grid(row=0, column=3, sticky="w")
        ttk.Label(params, textvariable=self.speed_text, width=5).grid(row=0, column=4)
        ttk.Checkbutton(params, text="AI thinking", variable=self.use_llm).grid(
            row=0, column=5, sticky="w"
        )
        ttk.Checkbutton(params, text="OBS record", variable=self.with_obs).grid(
            row=0, column=6, sticky="w"
        )
        ttk.Label(params, text="Word window").grid(row=1, column=0, sticky="w", pady=(6, 0))
        ttk.Entry(params, textvariable=self.focus_title, width=20).grid(
            row=1, column=1, columnspan=3, sticky="ew", pady=(6, 0)
        )
        ttk.Label(params, text="countdown").grid(row=1, column=4, sticky="w", pady=(6, 0))
        ttk.Spinbox(params, from_=0, to=30, textvariable=self.countdown, width=5).grid(
            row=1, column=5, pady=(6, 0)
        )
        ttk.Label(params, text="OBS URL").grid(row=2, column=0, sticky="w", pady=(4, 0))
        ttk.Entry(params, textvariable=self.obs_url, width=22).grid(
            row=2, column=1, columnspan=3, sticky="ew", pady=(4, 0)
        )
        ttk.Label(params, text="password").grid(row=2, column=4, sticky="w", pady=(4, 0))
        ttk.Entry(params, textvariable=self.obs_password, show="*", width=14).grid(
            row=2, column=5, columnspan=2, sticky="w", pady=(4, 0)
        )

        actions = ttk.Frame(parent)
        actions.grid(row=2, column=0, sticky="ew", pady=4)
        self.analyze_btn = ttk.Button(actions, text="Analyze / compile", command=self._analyze)
        self.analyze_btn.pack(side="left")
        ttk.Button(actions, text="Save JSON", command=self._save).pack(side="left", padx=5)
        self.load_btn = ttk.Button(actions, text="Load JSON", command=self._load)
        self.load_btn.pack(side="left")
        self.clear_btn = ttk.Button(actions, text="Clear", command=self._clear)
        self.clear_btn.pack(side="left", padx=5)

        thoughts = ttk.LabelFrame(
            parent, text="3  Thought stream — double-click to edit hesitation", padding=6
        )
        thoughts.grid(row=3, column=0, sticky="nsew")
        thoughts.columnconfigure(0, weight=1)
        thoughts.rowconfigure(0, weight=1)
        columns = ("num", "boundary", "hes", "revise", "intent", "span")
        self.tree = ttk.Treeview(thoughts, columns=columns, show="headings", height=7)
        headings = {
            "num": "#", "boundary": "boundary", "hes": "hesitation",
            "revise": "fix", "intent": "thinking", "span": "text",
        }
        widths = {
            "num": 34, "boundary": 90, "hes": 74, "revise": 42,
            "intent": 210, "span": 250,
        }
        for name in columns:
            self.tree.heading(name, text=headings[name])
            self.tree.column(name, width=widths[name], anchor="w")
        self.tree.column("num", anchor="center")
        self.tree.grid(row=0, column=0, sticky="nsew")
        scroll = ttk.Scrollbar(thoughts, orient="vertical", command=self.tree.yview)
        scroll.grid(row=0, column=1, sticky="ns")
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.bind("<Double-1>", self._edit_hesitation)

    def _build_timeline_panel(self, parent: ttk.Frame) -> None:
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(0, weight=0)
        parent.rowconfigure(2, weight=1)

        strip = ttk.LabelFrame(parent, text="4  Timeline", padding=6)
        strip.grid(row=0, column=0, sticky="ew")
        strip.columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(strip, height=150, bg="#141414", highlightthickness=0)
        self.canvas.grid(row=0, column=0, sticky="ew")
        self.canvas.bind("<Configure>", self._on_canvas_resize)
        self.canvas.bind("<Button-1>", self._seek)
        legend = ttk.Frame(strip)
        legend.grid(row=1, column=0, sticky="w", pady=(4, 0))
        for kind, label in (
            ("pause", "hesitation"), ("type", "typing"),
            ("activity", "activity"), ("control", "OBS"),
        ):
            tk.Label(legend, text="  ", bg=COLORS[kind], width=2).pack(side="left")
            ttk.Label(legend, text=f"{label}  ").pack(side="left")

        stats = ttk.Frame(parent)
        stats.grid(row=1, column=0, sticky="ew", pady=6)
        self.stat_labels: dict[str, ttk.Label] = {}
        for key, caption in (
            ("total", "total"), ("keys", "keystrokes"), ("pauses", "pauses"),
            ("activities", "activities"), ("units", "thoughts"), ("source", "plan"),
        ):
            box = ttk.Frame(stats, padding=(6, 2))
            box.pack(side="left", padx=(0, 6))
            ttk.Label(box, text=caption, foreground="#777").pack(anchor="w")
            value = ttk.Label(box, text="-", font=(FONT_UI, 11, "bold"))
            value.pack(anchor="w")
            self.stat_labels[key] = value

        detail = ttk.LabelFrame(parent, text="5  Timeline detail", padding=6)
        detail.grid(row=2, column=0, sticky="nsew")
        detail.columnconfigure(0, weight=1)
        detail.rowconfigure(0, weight=1)
        self.detail = scrolledtext.ScrolledText(detail, height=12, font=(FONT_MONO, 9))
        self.detail.grid(row=0, column=0, sticky="nsew")

        controls = ttk.Frame(parent)
        controls.grid(row=3, column=0, sticky="ew", pady=(6, 0))
        self.preview_btn = ttk.Button(
            controls, text="Preview timeline (no keys)", command=lambda: self._start(dry=True)
        )
        self.preview_btn.pack(side="left")
        self.play_btn = ttk.Button(controls, text="Start replay", command=self._start_run)
        self.play_btn.pack(side="left", padx=6)
        self.stop_btn = ttk.Button(controls, text="Stop", command=self._stop, state="disabled")
        self.stop_btn.pack(side="left")

    # -------------------------------------------------------------- editing

    def _on_speed_change(self, *_: object) -> None:
        self.speed_text.set(f"{self.speed.get():.2f}")

    def _read_options(self) -> tuple[int | None, float]:
        raw = self.seed.get().strip()
        seed = int(raw) if raw.lstrip("-").isdigit() else None
        speed = self.speed.get()
        if speed <= 0:
            speed = 1.0
        return seed, speed

    def _on_source_modified(self, event: tk.Event | None = None) -> None:
        if not self.text.edit_modified():
            return
        self.text.edit_modified(False)
        if self.script is not None and not (self.running or self.analyzing):
            self.status.set("source changed — analyze to recompile")

    def _set_source(self, text: str) -> None:
        self.text.delete("1.0", "end")
        if text:
            self.text.insert("1.0", text)
        self.text.edit_modified(False)

    def set_source(self, text: str) -> None:
        """Replace the source text from another tab and drop the stale script."""
        if self.running:
            return
        self._set_source(text)
        self.plan = None
        self.script = None
        self._source_text = text
        self.playhead_ms = 0
        self._refresh()
        self.status.set("source updated — analyze to compile")

    def _analyze(self) -> None:
        if self.running or self.analyzing:
            return
        text = self.text.get("1.0", "end-1c")
        if not text.strip():
            messagebox.showinfo("Source text", "Paste the finished document first.")
            return
        seed, speed = self._read_options()
        use_llm = self.use_llm.get()
        with_obs = self.with_obs.get()
        self.text.edit_modified(False)
        self.analyzing = True
        self.analyze_btn.configure(state="disabled")
        self.status.set("analyzing...")
        self.root.after(40, self._poll)

        def work() -> None:
            try:
                plan = planner.plan_thinking(text, use_llm=use_llm, seed=seed)
                script = script_mod.compile_script(
                    text, plan, seed=seed, speed=speed, with_obs=with_obs
                )
            except Exception as exc:
                self.events.put(("analyze_error", str(exc)))
            else:
                self.events.put(("plan", text, plan, script))

        threading.Thread(target=work, daemon=True).start()

    def _recompile(self) -> None:
        if self.plan is None:
            return
        if self.text.get("1.0", "end-1c") != self._source_text:
            self.status.set("source changed — analyze first")
            return
        seed, speed = self._read_options()
        self.script = script_mod.compile_script(
            self._source_text, self.plan, seed=seed, speed=speed,
            with_obs=self.with_obs.get(),
        )
        self.playhead_ms = 0
        self._refresh()

    def _sync_options_script(self) -> bool:
        if self.script is None:
            return False
        if self.text.get("1.0", "end-1c") != self._source_text:
            self.status.set("source changed — analyze first")
            return False
        seed, speed = self._read_options()
        if not options_match(self.script, seed, speed, self.with_obs.get()):
            self._recompile()
        return True

    def _edit_hesitation(self, event: tk.Event) -> None:
        if self.plan is None:
            return
        row = self.tree.identify_row(event.y)
        if not row:
            return
        index = int(self.tree.item(row, "values")[0]) - 1
        dialog = HesitationDialog(self.root, self.plan.thoughts[index])
        if dialog.result is None:
            return
        thoughts = list(self.plan.thoughts)
        thoughts[index] = replace(thoughts[index], hesitation=dialog.result)
        self.plan = ThinkingPlan(tuple(thoughts), self.plan.source, self.plan.model)
        self._recompile()
        self.status.set(f"thought {index + 1} hesitation = {dialog.result:.2f}")

    def _save(self) -> None:
        if self.script is None:
            messagebox.showinfo("Save", "Compile a script first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("JSON script", "*.json")]
        )
        if not path:
            return
        script_mod.save_script(self.script, Path(path))
        self.status.set(f"saved {path}")

    def _load(self) -> None:
        if self.running:
            return
        path = filedialog.askopenfilename(filetypes=[("JSON script", "*.json")])
        if not path:
            return
        try:
            loaded = script_mod.load_script(Path(path))
        except Exception as exc:
            messagebox.showerror("Load failed", str(exc))
            return
        self.script = loaded
        self.plan = loaded.plan
        self._source_text = "".join(t.span for t in loaded.plan.thoughts)
        self._set_source(self._source_text)
        if loaded.seed is not None:
            self.seed.set(str(loaded.seed))
        else:
            self.seed.set("")
        self.speed.set(loaded.speed)
        self.with_obs.set(any(a.kind == "control" for a in loaded.actions))
        self.use_llm.set(loaded.plan.source == "llm")
        self.playhead_ms = 0
        self._refresh()
        self.status.set(f"loaded {path}")

    def _clear(self) -> None:
        if self.running:
            return
        self._set_source("")
        self.plan = None
        self.script = None
        self._source_text = ""
        self.playhead_ms = 0
        self._refresh()
        self.status.set("ready")

    # ------------------------------------------------------------- painting

    def _on_canvas_resize(self, event: tk.Event) -> None:
        self.canvas_width = event.width
        self._draw_timeline()

    def _refresh(self) -> None:
        self.tree.delete(*self.tree.get_children())
        if self.plan:
            for row in thought_rows(self.plan):
                self.tree.insert("", "end", values=row)
        self.detail.delete("1.0", "end")
        if self.script:
            self.detail.insert("1.0", driver.format_timeline(self.script))
            vals = {
                "total": format_duration(self.script.total_ms),
                "keys": str(self.script.keystrokes),
                "pauses": str(self.script.pauses),
                "activities": str(self.script.activities),
                "units": str(len(self.plan.thoughts)) if self.plan else "-",
                "source": self.plan.source if self.plan else "-",
            }
        else:
            vals = dict.fromkeys(self.stat_labels, "-")
        for key, value in vals.items():
            self.stat_labels[key].configure(text=value)
        self._draw_timeline()

    def _draw_timeline(self) -> None:
        self.canvas.delete("all")
        width = max(self.canvas.winfo_width(), 300) - 16
        self.segments = layout(self.script, width) if self.script else []
        total = self.script.total_ms if self.script else 0
        self.canvas.create_rectangle(8, 30, 8 + width, 112, fill="#1c1c1c", outline="#383838")
        for segment in self.segments:
            x0 = 8 + segment.x
            x1 = x0 + max(segment.width, 1.5)
            self.canvas.create_rectangle(x0, 46, x1, 96, fill=segment.color, outline="")
            if segment.width >= 34:
                caption = segment.label.replace("\n", " ")[:max(4, int(segment.width / 6))]
                self.canvas.create_text(
                    x0 + 3, 50, text=caption, anchor="nw", fill="#101010",
                    font=(FONT_UI, 8),
                )
        for tick in ticks(width, total):
            x = 8 + tick.x
            self.canvas.create_line(x, 96, x, 103, fill="#888888")
            self.canvas.create_text(
                x, 106, text=tick.label, anchor="n", fill="#aaaaaa",
                font=(FONT_MONO, 8),
            )
        self._draw_playhead()

    def _draw_playhead(self) -> None:
        self.canvas.delete("playhead")
        if not self.script:
            return
        width = max(self.canvas.winfo_width(), 300) - 16
        fraction = min(1.0, max(0.0, self.playhead_ms / max(self.script.total_ms, 1)))
        x = 8 + fraction * width
        self.canvas.create_line(x, 24, x, 98, fill="#ff5252", width=2, tags="playhead")
        self.canvas.create_text(
            x + 4, 18, text=format_duration(self.playhead_ms), anchor="nw",
            fill="#ff8a80", font=(FONT_MONO, 9), tags="playhead",
        )
        if 0 <= self.active_index < len(self.segments):
            seg = self.segments[self.active_index]
            self.canvas.create_rectangle(
                8 + seg.x, 44, 8 + seg.x + max(seg.width, 1.5), 98,
                outline="white", width=2, tags="playhead",
            )

    def _seek(self, event: tk.Event) -> None:
        if not self.script:
            return
        width = max(self.canvas.winfo_width(), 300) - 16
        fraction = min(1.0, max(0.0, (event.x - 8) / width))
        self.playhead_ms = fraction * self.script.total_ms
        self._draw_playhead()

    # -------------------------------------------------------------- playback

    def _set_busy(self, busy: bool) -> None:
        state = "disabled" if busy else "normal"
        self.preview_btn.configure(state=state)
        self.play_btn.configure(state=state)
        self.stop_btn.configure(state="normal" if busy else "disabled")
        self.analyze_btn.configure(
            state="disabled" if busy or self.analyzing else "normal"
        )
        self.load_btn.configure(state=state)
        self.clear_btn.configure(state=state)

    def _start_run(self) -> None:
        self._start(dry=False)

    def _start(self, *, dry: bool) -> None:
        if self.running or self.analyzing:
            return
        if self.script is None:
            messagebox.showinfo("Replay", "Compile a script first.")
            return
        if not self._sync_options_script():
            messagebox.showinfo("Replay", "Source or options changed — analyze first.")
            return
        script_snapshot = self.script
        focus = self.focus_title.get().strip() or None
        if not dry and focus:
            try:
                focused = driver.focus_window(focus)
            except Exception as exc:
                messagebox.showerror("Window focus failed", str(exc))
                return
            if not focused:
                messagebox.showerror(
                    "Window focus failed",
                    f"No window matching '{focus}' was found. Replay aborted.",
                )
                return
            focus = None  # already focused on the UI thread
        if not dry and any(
            len(stroke.key) != 1 or ord(stroke.key) >= 128
            for action in script_snapshot.actions
            for stroke in action.strokes
        ):
            try:
                import pyperclip  # noqa: F401  (preflight before any key or OBS action)
            except ImportError:
                messagebox.showerror(
                    "pyperclip missing",
                    "Non-ASCII text needs pyperclip; pip install pyperclip to replay.",
                )
                return
        obs: ObsController | None = None
        if self.with_obs.get() and not dry:
            obs = ObsController(
                self.obs_url.get().strip(), self.obs_password.get(), timeout=5.0
            )
        if not dry and driver.pyautogui is None:
            messagebox.showerror(
                "pyautogui missing", "pip install pyautogui to send real keystrokes."
            )
            return
        self.obs = obs
        self.stop_event = threading.Event()
        self.running = True
        self.active_index = -1
        self.playhead_ms = 0
        self._set_busy(True)
        self.analyze_btn.configure(state="disabled")
        self.status.set("previewing" if dry else "replaying")
        countdown = 0 if dry else parse_countdown(self.countdown.get())

        def work() -> None:
            try:
                # OBS connect used to block the UI thread for up to 45 s.
                if obs is not None:
                    try:
                        obs.connect()
                    except Exception as exc:
                        raise RuntimeError(f"OBS connect failed: {exc}") from exc
                    self.events.put(("status", "OBS connected"))
                driver.execute(
                    script_snapshot, focus_title=focus, countdown=countdown,
                    dry_run=dry, obs=obs, stop_event=self.stop_event,
                    on_action=lambda index, action: self.events.put(("action", index, action)),
                )
            except Exception as exc:
                self.events.put(("error", str(exc)))
            finally:
                if obs:
                    obs.close()
                self.events.put(("done",))

        self.worker = threading.Thread(target=work, daemon=True)
        self.worker.start()
        self.root.after(40, self._poll)

    def _stop(self) -> None:
        if self.stop_event:
            self.stop_event.set()
        self.status.set("stopping...")

    def _poll(self) -> None:
        try:
            while True:
                event = self.events.get_nowait()
                script = self.script  # snapshot per event; a run may outlive its script
                if event[0] == "action":
                    if script is None:
                        continue
                    index = event[1]
                    self.active_index = index
                    if 0 <= index < len(self.segments):
                        self.playhead_ms = self.segments[index].start_ms
                    self.status.set(f"{index + 1}/{len(script.actions)}  {event[2].label[:52]}")
                    self._draw_playhead()
                elif event[0] == "status":
                    self.status.set(event[1])
                elif event[0] == "error":
                    messagebox.showerror("Replay failed", event[1])
                    self.status.set("failed")
                elif event[0] == "plan":
                    text, plan, script = event[1], event[2], event[3]
                    if self.text.get("1.0", "end-1c") != text:
                        self.analyzing = False
                        self.analyze_btn.configure(state="normal")
                        self.status.set("source changed during analysis — run Analyze again")
                        continue
                    self._source_text = text
                    self.plan = plan
                    self.script = script
                    self.playhead_ms = 0
                    self.analyzing = False
                    self.text.edit_modified(False)
                    self.analyze_btn.configure(state="normal")
                    self._refresh()
                    self.status.set(f"compiled — {script.total_ms / 1000:.1f}s")
                elif event[0] == "analyze_error":
                    self.analyzing = False
                    self.analyze_btn.configure(state="normal")
                    messagebox.showerror("Analysis failed", event[1])
                    self.status.set("analysis failed")
                elif event[0] == "done":
                    self.running = False
                    self._set_busy(False)
                    if self.stop_event and self.stop_event.is_set():
                        self.status.set("stopped")
                    elif self.status.get() != "failed":
                        self.status.set("finished")
                        if self.script:
                            self.playhead_ms = self.script.total_ms
                            self._draw_playhead()
                    if not self.analyzing:
                        return
        except queue.Empty:
            pass
        if self.running or self.analyzing:
            self.root.after(40, self._poll)


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Visual editor for writing replays.")
    parser.add_argument("--text", metavar="FILE", help="preload a source document")
    args = parser.parse_args(argv)
    initial = Path(args.text).read_text(encoding="utf-8") if args.text else ""
    root = tk.Tk()
    ReplayApp(root, initial_text=initial)
    root.mainloop()


if __name__ == "__main__":
    main()
