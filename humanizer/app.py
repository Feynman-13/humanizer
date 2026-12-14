"""Unified desktop application for ai-humanizer.

One window, two jobs: rewrite machine-sounding prose, then compile the result
into a timed writing replay. Both tabs share the same Tk root, so sending text
from the editor to the replay studio never touches the clipboard or a file.

Run with ``python -m humanizer.app``. Packaged builds call :func:`main` too.
"""

from __future__ import annotations

import argparse
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, scrolledtext, ttk
from typing import Any, Sequence

from . import __version__
from .config import HumanizeConfig
from .engine import HumanizeResult, humanize
from .metrics import TextMetrics, measure, verdict
from .platform import FONT_MONO, FONT_UI, IS_MACOS, MODIFIER_LABEL
from .replay.gui import ReplayApp


def _seed(value: str) -> int | None:
    stripped = value.strip()
    return int(stripped) if stripped.lstrip("-").isdigit() else None


class HumanizeTab(ttk.Frame):
    """Editor, rewrite controls and before/after measurements."""

    def __init__(self, parent: ttk.Widget, app: "HumanizerApp") -> None:
        super().__init__(parent, padding=10)
        self.app = app
        self.busy = False
        self.events: queue.Queue[tuple] = queue.Queue()
        self.generation = 0
        self._rewrite_generation: int | None = None

        self.intensity = tk.DoubleVar(value=0.72)
        self.candidates = tk.IntVar(value=5)
        self.seed = tk.StringVar(value="")
        self.colloquial = tk.BooleanVar(value=True)
        self.opinions = tk.BooleanVar(value=True)
        self.rhythm = tk.BooleanVar(value=True)
        self.punctuation = tk.BooleanVar(value=True)

        self._build_ui()

    # ------------------------------------------------------------------ UI

    def _build_ui(self) -> None:
        self.columnconfigure(0, weight=1)
        self.rowconfigure(2, weight=1)

        toolbar = ttk.Frame(self)
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, 8))
        self.rewrite_btn = ttk.Button(toolbar, text="Rewrite", command=self.rewrite)
        self.rewrite_btn.pack(side="left")
        ttk.Button(toolbar, text="Score", command=self.score).pack(side="left", padx=6)
        ttk.Button(toolbar, text="Open…", command=self.open_file).pack(side="left")
        ttk.Button(toolbar, text="Save output…", command=self.save_file).pack(
            side="left", padx=6
        )
        ttk.Button(toolbar, text="Copy output", command=self.copy_output).pack(side="left")
        ttk.Button(toolbar, text="Send to Replay →", command=self.send_to_replay).pack(
            side="right"
        )

        options = ttk.LabelFrame(self, text="Rewrite settings", padding=6)
        options.grid(row=1, column=0, sticky="ew", pady=(0, 8))
        ttk.Label(options, text="intensity").grid(row=0, column=0, sticky="w")
        ttk.Scale(
            options, from_=0.0, to=1.0, variable=self.intensity,
            orient=tk.HORIZONTAL, length=140,
        ).grid(row=0, column=1, sticky="w", padx=(4, 8))
        self.intensity_label = ttk.Label(options, text="0.72", width=5)
        self.intensity_label.grid(row=0, column=2, sticky="w")
        self.intensity.trace_add("write", self._on_intensity_change)

        ttk.Label(options, text="candidates").grid(row=0, column=3, sticky="w", padx=(12, 0))
        ttk.Spinbox(
            options, from_=1, to=20, textvariable=self.candidates, width=4
        ).grid(row=0, column=4, sticky="w", padx=4)
        ttk.Label(options, text="seed").grid(row=0, column=5, sticky="w", padx=(12, 0))
        ttk.Entry(options, textvariable=self.seed, width=8).grid(row=0, column=6, sticky="w")

        checks = ttk.Frame(options)
        checks.grid(row=1, column=0, columnspan=7, sticky="w", pady=(6, 0))
        for label, variable in (
            ("colloquial", self.colloquial),
            ("opinions", self.opinions),
            ("rhythm", self.rhythm),
            ("punctuation", self.punctuation),
        ):
            ttk.Checkbutton(checks, text=label, variable=variable).pack(side="left", padx=(0, 12))

        panes = ttk.PanedWindow(self, orient=tk.VERTICAL)
        panes.grid(row=2, column=0, sticky="nsew")
        self.rowconfigure(2, weight=1)

        source = ttk.LabelFrame(panes, text="Source text", padding=6)
        source.columnconfigure(0, weight=1)
        source.rowconfigure(0, weight=1)
        self.source_text = scrolledtext.ScrolledText(
            source, wrap=tk.WORD, font=(FONT_MONO, 10), height=12
        )
        self.source_text.grid(row=0, column=0, sticky="nsew")

        result = ttk.LabelFrame(panes, text="Rewritten text", padding=6)
        result.columnconfigure(0, weight=1)
        result.rowconfigure(0, weight=1)
        self.output_text = scrolledtext.ScrolledText(
            result, wrap=tk.WORD, font=(FONT_MONO, 10), height=12
        )
        self.output_text.grid(row=0, column=0, sticky="nsew")

        panes.add(source, weight=1)
        panes.add(result, weight=1)

        metrics = ttk.LabelFrame(self, text="Detector-facing estimates", padding=6)
        metrics.grid(row=3, column=0, sticky="ew", pady=(8, 0))
        self.metric_vars: dict[str, tk.StringVar] = {}
        for key, caption in (
            ("risk", "risk"),
            ("ppl", "perplexity"),
            ("burst", "burstiness"),
            ("verdict", "verdict"),
            ("elapsed", "engine time"),
        ):
            box = ttk.Frame(metrics, padding=(6, 2))
            box.pack(side="left", padx=(0, 12))
            ttk.Label(box, text=caption, foreground="#777").pack(anchor="w")
            variable = tk.StringVar(value="—")
            ttk.Label(box, textvariable=variable, font=(FONT_UI, 11, "bold")).pack(anchor="w")
            self.metric_vars[key] = variable

    def _on_intensity_change(self, *_: object) -> None:
        self.intensity_label.set(f"{self.intensity.get():.2f}")

    # -------------------------------------------------------------- actions

    def set_input(self, text: str) -> None:
        # Invalidate results from a rewrite that started against the old document.
        self.generation += 1
        self.output_text.delete("1.0", "end")
        for variable in self.metric_vars.values():
            variable.set("—")
        self.source_text.delete("1.0", "end")
        if text:
            self.source_text.insert("1.0", text)
        self.app.set_status(f"loaded {len(text)} characters")

    def _text(self) -> str:
        return self.source_text.get("1.0", "end-1c").strip()

    def _config(self) -> HumanizeConfig:
        return HumanizeConfig(
            intensity=self.intensity.get(),
            candidates=max(1, min(20, self.candidates.get())),
            seed=_seed(self.seed.get()),
            colloquial=self.colloquial.get(),
            opinions=self.opinions.get(),
            rhythm=self.rhythm.get(),
            punctuation=self.punctuation.get(),
        )

    def _set_busy(self, busy: bool) -> None:
        self.busy = busy
        state = "disabled" if busy else "normal"
        self.rewrite_btn.configure(state=state)

    def rewrite(self) -> None:
        if self.busy:
            return
        text = self._text()
        if not text:
            messagebox.showinfo("Humanizer", "Paste or open a document first.")
            return
        config = self._config()
        generation = self.generation
        self._rewrite_generation = generation
        self._set_busy(True)
        self.app.set_status("rewriting…")

        def work() -> None:
            try:
                result = humanize(text, config)
            except Exception as exc:  # surfaced on the UI thread below
                self.events.put(("error", str(exc), generation))
            else:
                self.events.put(("result", result, generation))

        threading.Thread(target=work, daemon=True).start()
        self.after(40, self._poll)

    def score(self) -> None:
        text = self._text()
        if not text:
            messagebox.showinfo("Humanizer", "Paste or open a document first.")
            return
        try:
            metrics = measure(text)
        except Exception as exc:
            messagebox.showerror("Scoring failed", str(exc))
            return
        self._show_metrics(metrics)
        self.app.set_status(f"scored · risk {metrics.risk:.1f}")

    def open_file(self) -> None:
        path = filedialog.askopenfilename(
            filetypes=[("Text and Markdown", "*.txt *.md *.markdown"), ("All files", "*.*")]
        )
        if not path:
            return
        try:
            text = Path(path).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Open failed", str(exc))
            return
        self.set_input(text)

    def save_file(self) -> None:
        text = self.output_text.get("1.0", "end-1c")
        if not text:
            messagebox.showinfo("Save output", "Rewrite or paste text first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("Markdown", "*.md"), ("All files", "*.*")],
        )
        if not path:
            return
        try:
            Path(path).write_text(text, encoding="utf-8")
        except OSError as exc:
            messagebox.showerror("Save failed", str(exc))
            return
        self.app.set_status(f"saved {path}")

    def copy_output(self) -> None:
        text = self.output_text.get("1.0", "end-1c")
        if not text:
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.app.set_status("output copied to clipboard")

    def send_to_replay(self) -> None:
        text = self.output_text.get("1.0", "end-1c").strip() or self._text()
        if not text:
            messagebox.showinfo("Humanizer", "Nothing to send yet.")
            return
        self.app.send_to_replay(text)

    # -------------------------------------------------------------- painting

    def _show_metrics(self, metrics: TextMetrics, elapsed_ms: float | None = None) -> None:
        self.metric_vars["risk"].set(f"{metrics.risk:.1f}")
        self.metric_vars["ppl"].set(f"{metrics.perplexity_proxy:.2f}")
        self.metric_vars["burst"].set(f"{metrics.burstiness:.2f}")
        self.metric_vars["verdict"].set(verdict(metrics.risk))
        self.metric_vars["elapsed"].set(
            f"{elapsed_ms:.0f} ms" if elapsed_ms is not None else "—"
        )

    def _poll(self) -> None:
        try:
            while True:
                kind = self.events.get_nowait()
                if kind[0] not in ("result", "error"):
                    continue
                generation = kind[2]
                stale = generation != self.generation
                if self._rewrite_generation == generation:
                    self._rewrite_generation = None
                    self._set_busy(False)
                if stale:
                    # A different document was loaded while this rewrite ran.
                    if not self.busy:
                        self.app.set_status("rewrite discarded — document changed")
                    continue
                if kind[0] == "result":
                    result: HumanizeResult = kind[1]
                    self.output_text.delete("1.0", "end")
                    self.output_text.insert("1.0", result.text)
                    self._show_metrics(result.rewritten, result.elapsed_ms)
                    self.app.set_status(
                        f"risk {result.original.risk:.1f} → {result.rewritten.risk:.1f} "
                        f"· {result.elapsed_ms:.0f} ms"
                    )
                else:
                    messagebox.showerror("Rewrite failed", kind[1])
                    self.app.set_status("rewrite failed")
        except queue.Empty:
            pass
        if self.busy:
            self.after(40, self._poll)


class HumanizerApp:
    """Top-level window, shared status bar and menu commands."""

    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        root.title(f"Humanizer Studio {__version__}")
        root.geometry("1320x880")
        root.minsize(900, 620)
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)
        root.option_add("*tearOff", False)
        if IS_MACOS:
            root.createcommand("tk::mac::Quit", self.quit)

        self.status = tk.StringVar(value="ready")
        self.notebook = ttk.Notebook(root)
        self.notebook.grid(row=0, column=0, sticky="nsew")

        self.humanize = HumanizeTab(self.notebook, self)
        self.notebook.add(self.humanize, text="Humanize")

        replay_frame = ttk.Frame(self.notebook)
        self.replay = ReplayApp(replay_frame, standalone=False)
        self.replay.pack(fill=tk.BOTH, expand=True)
        self.notebook.add(replay_frame, text="Replay Studio")

        ttk.Label(
            root, textvariable=self.status, anchor="w", padding=(10, 4)
        ).grid(row=1, column=0, sticky="ew")

        self._build_menu()
        self._bind_shortcuts()

    def _build_menu(self) -> None:
        menubar = tk.Menu(self.root)
        self.root.configure(menu=menubar)

        file_menu = tk.Menu(menubar)
        menubar.add_cascade(label="File", menu=file_menu)
        file_menu.add_command(
            label="Open…", command=self.humanize.open_file, accelerator=f"{MODIFIER_LABEL}+O"
        )
        file_menu.add_command(
            label="Save output…",
            command=self.humanize.save_file,
            accelerator=f"{MODIFIER_LABEL}+S",
        )
        file_menu.add_separator()
        file_menu.add_command(label="Quit", command=self.quit, accelerator=f"{MODIFIER_LABEL}+Q")

        edit_menu = tk.Menu(menubar)
        menubar.add_cascade(label="Edit", menu=edit_menu)
        edit_menu.add_command(
            label="Copy output",
            command=self.humanize.copy_output,
        )
        edit_menu.add_command(label="Send to Replay", command=self.humanize.send_to_replay)

        help_menu = tk.Menu(menubar)
        menubar.add_cascade(label="Help", menu=help_menu)
        help_menu.add_command(label="About Humanizer Studio", command=self.about)

    def _bind_shortcuts(self) -> None:
        bindings: tuple[tuple[str, Any], ...] = (
            ("<Control-o>", self.humanize.open_file),
            ("<Control-s>", self.humanize.save_file),
            ("<Control-q>", self.quit),
            ("<Control-r>", self.humanize.rewrite),
            ("<Control-Return>", self._toggle_replay),
        )
        if IS_MACOS:
            bindings += (
                ("<Command-o>", self.humanize.open_file),
                ("<Command-s>", self.humanize.save_file),
                ("<Command-q>", self.quit),
                ("<Command-r>", self.humanize.rewrite),
                ("<Command-Return>", self._toggle_replay),
            )
        for sequence, command in bindings:
            self.root.bind(sequence, lambda _event, cmd=command: cmd())

    def set_status(self, message: str) -> None:
        self.status.set(message)

    def _toggle_replay(self) -> None:
        if self.replay.running:
            self.replay._stop()
        else:
            self.replay._start_run()

    def send_to_replay(self, text: str) -> None:
        self.replay.set_source(text)
        self.notebook.select(1)
        self.set_status(f"sent {len(text)} characters to Replay Studio")

    def about(self) -> None:
        messagebox.showinfo(
            "About Humanizer Studio",
            f"Humanizer Studio {__version__}\n\n"
            "Local rewriting engine and writing-replay studio in one window.\n"
            "No account, no API key, no network call for the default engine.\n\n"
            "Replay sends real keystrokes. On macOS, grant Accessibility and "
            "Automation permission when the system asks.",
        )

    def quit(self) -> None:
        self.root.quit()


def main(argv: Sequence[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Humanizer Studio desktop app.")
    parser.add_argument("--text", metavar="FILE", help="preload a source document")
    parser.add_argument(
        "--tab", choices=("humanize", "replay"), default="humanize",
        help="tab to show on launch (default: humanize)",
    )
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    args = parser.parse_args(argv)

    root = tk.Tk()
    app = HumanizerApp(root)
    text = ""
    if args.text:
        try:
            text = Path(args.text).read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            messagebox.showerror("Open failed", str(exc))
        else:
            app.humanize.set_input(text)
    if args.tab == "replay":
        if text:
            app.send_to_replay(text)
        else:
            app.notebook.select(1)
    root.mainloop()


if __name__ == "__main__":
    main()
