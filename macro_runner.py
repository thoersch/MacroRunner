"""
macro_runner.py
"""

import tkinter as tk
from tkinter import ttk, messagebox, simpledialog
import threading
import time
import sys

from macro_data import load_macros, save_macros, Macro, Step, STEP_TYPES, STEP_TYPE_LABELS
from input_engine import InputEngine

# ── Window detection ───────────────────────────────────────────────────────

def find_game_window():
    try:
        import win32gui
        found = []
        def cb(hwnd, _):
            t = win32gui.GetWindowText(hwnd)
            if t and ("monsters" in t.lower() or "mnm" in t.lower()):
                found.append((hwnd, t))
        win32gui.EnumWindows(cb, None)
        return (found[0][0], found[0][1]) if found else (None, None)
    except Exception as e:
        return (None, None)

def list_all_windows():
    """Return all visible top-level windows for the window picker."""
    try:
        import win32gui
        results = []
        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                t = win32gui.GetWindowText(hwnd)
                if t.strip():
                    results.append((hwnd, t))
        win32gui.EnumWindows(cb, None)
        return results
    except Exception:
        return []

# ── Theme ──────────────────────────────────────────────────────────────────

BG       = "#f8f8f6"
CARD_BG  = "#EEEDE8"
WHITE    = "#FFFFFF"
BORDER   = "#D3D1C7"
MUTED    = "#888780"
TEXT     = "#2C2C2A"
GREEN_BG = "#EAF3DE"; GREEN_FG = "#27500A"; GREEN_BD = "#97C459"
RED_BG   = "#FCEBEB"; RED_FG   = "#791F1F"
BLUE_BG  = "#E6F1FB"; BLUE_FG  = "#0C447C"
PURP_BG  = "#EEEDFE"; PURP_FG  = "#3C3489"
AMBR_BG  = "#FAEEDA"; AMBR_FG  = "#633806"
TEAL_BG  = "#E1F5EE"; TEAL_FG  = "#085041"

BADGE = {
    "key":          (TEAL_BG, TEAL_FG),
    "type":         (PURP_BG, PURP_FG),
    "chat_command": (BLUE_BG, BLUE_FG),
    "delay":        (AMBR_BG, AMBR_FG),
}

def badge_colors(t):
    return BADGE.get(t, (CARD_BG, MUTED))


# ════════════════════════════════════════════════════════════════════════════
#  Window Picker Dialog
# ════════════════════════════════════════════════════════════════════════════

class WindowPickerDialog(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("Pick game window")
        self.configure(bg=BG)
        self.geometry("460x360")
        self.grab_set()
        self.result = None  # (hwnd, title)

        tk.Label(self, text="Select the game window from the list below:",
                 bg=BG, fg=MUTED, font=("Helvetica", 11)).pack(anchor="w", padx=14, pady=(14,4))

        frame = tk.Frame(self, bg=BG)
        frame.pack(fill="both", expand=True, padx=14, pady=(0,8))

        self.lb = tk.Listbox(frame, bg=WHITE, fg=TEXT, font=("Helvetica", 11),
                             selectbackground="#C0DD97", selectforeground=GREEN_FG,
                             relief="flat", bd=1, highlightthickness=0)
        sb = ttk.Scrollbar(frame, orient="vertical", command=self.lb.yview)
        self.lb.configure(yscrollcommand=sb.set)
        self.lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.lb.bind("<Double-Button-1>", lambda e: self._pick())

        self._windows = list_all_windows()
        for hwnd, title in self._windows:
            self.lb.insert(tk.END, f"  {title}  [{hwnd:#010x}]")

        btn_row = tk.Frame(self, bg=BG)
        btn_row.pack(fill="x", padx=14, pady=(0,14))
        tk.Button(btn_row, text="Cancel", command=self.destroy,
                  bg=BG, fg=MUTED, relief="flat", bd=1,
                  font=("Helvetica", 11), padx=10).pack(side="right", padx=(6,0))
        tk.Button(btn_row, text="Select", command=self._pick,
                  bg=GREEN_BG, fg=GREEN_FG, relief="flat", bd=0,
                  font=("Helvetica", 11, "bold"), padx=14, pady=4).pack(side="right")

        self.wait_window()

    def _pick(self):
        sel = self.lb.curselection()
        if sel:
            self.result = self._windows[sel[0]]
        self.destroy()


# ════════════════════════════════════════════════════════════════════════════
#  Step Editor Dialog
# ════════════════════════════════════════════════════════════════════════════

class StepDialog(tk.Toplevel):
    def __init__(self, parent, step=None):
        super().__init__(parent)
        self.title("Edit Step" if step else "Add Step")
        self.configure(bg=BG)
        self.resizable(False, False)
        self.grab_set()
        self.result = None

        s = step or Step("key", value="")
        self._type_var  = tk.StringVar(value=s.step_type)
        self._val_var   = tk.StringVar(value=s.value)
        self._delay_var = tk.StringVar(value=str(s.delay_ms))
        self._label_var = tk.StringVar(value=s.label)

        self._build()
        self._refresh_fields()
        self.wait_window()

    def _build(self):
        P = 14
        tk.Label(self, text="Step type", bg=BG, fg=MUTED,
                 font=("Helvetica", 10)).grid(row=0, column=0, sticky="w", padx=P, pady=(P,2))
        type_frame = tk.Frame(self, bg=BG)
        type_frame.grid(row=1, column=0, sticky="ew", padx=P)
        for t in STEP_TYPES:
            tk.Radiobutton(type_frame, text=STEP_TYPE_LABELS[t],
                           variable=self._type_var, value=t, bg=BG, fg=TEXT,
                           selectcolor=BG, font=("Helvetica", 11),
                           command=self._refresh_fields).pack(side="left", padx=(0,10))

        self._fields = tk.Frame(self, bg=BG)
        self._fields.grid(row=2, column=0, sticky="ew", padx=P, pady=(10,0))

        tk.Label(self, text="Display label (optional)", bg=BG, fg=MUTED,
                 font=("Helvetica", 10)).grid(row=3, column=0, sticky="w", padx=P, pady=(10,2))
        tk.Entry(self, textvariable=self._label_var, width=36,
                 font=("Helvetica", 11)).grid(row=4, column=0, sticky="ew", padx=P)

        btn_frame = tk.Frame(self, bg=BG)
        btn_frame.grid(row=5, column=0, pady=(14, P), padx=P, sticky="e")
        tk.Button(btn_frame, text="Cancel", command=self.destroy,
                  bg=BG, fg=MUTED, relief="flat", bd=1,
                  font=("Helvetica", 11), padx=10).pack(side="left", padx=(0,8))
        tk.Button(btn_frame, text="Save", command=self._save,
                  bg=GREEN_BG, fg=GREEN_FG, relief="flat", bd=0,
                  font=("Helvetica", 11, "bold"), padx=14, pady=4).pack(side="left")
        self.columnconfigure(0, weight=1)

    def _refresh_fields(self):
        for w in self._fields.winfo_children():
            w.destroy()
        t = self._type_var.get()
        if t in ("key", "type", "chat_command"):
            lbl = {
                "key":          "Key name  (e.g.  2, enter, space, escape, f1)",
                "type":         "Text to type",
                "chat_command": "Chat command  (e.g. /assist Name)",
            }[t]
            tk.Label(self._fields, text=lbl, bg=BG, fg=MUTED,
                     font=("Helvetica", 10)).pack(anchor="w")
            tk.Entry(self._fields, textvariable=self._val_var, width=36,
                     font=("Helvetica", 11)).pack(fill="x", pady=(2,0))
        elif t == "delay":
            tk.Label(self._fields, text="Delay in milliseconds  (1000 = 1 second)",
                     bg=BG, fg=MUTED, font=("Helvetica", 10)).pack(anchor="w")
            tk.Entry(self._fields, textvariable=self._delay_var, width=12,
                     font=("Helvetica", 11)).pack(anchor="w", pady=(2,0))

    def _save(self):
        t = self._type_var.get()
        try:
            delay = int(self._delay_var.get())
        except ValueError:
            messagebox.showerror("Invalid", "Delay must be a number.", parent=self)
            return
        if t in ("key", "type", "chat_command") and not self._val_var.get().strip():
            messagebox.showerror("Invalid", "Value cannot be empty.", parent=self)
            return
        self.result = Step(step_type=t, value=self._val_var.get().strip(),
                           delay_ms=delay, label=self._label_var.get().strip())
        self.destroy()


# ════════════════════════════════════════════════════════════════════════════
#  Runner Tab
# ════════════════════════════════════════════════════════════════════════════

class RunnerTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self.running = False
        self._stop_event = threading.Event()
        self.loops = 0
        self.start_time = None
        self.last_key5  = None
        self.engine = InputEngine()
        self.engine.log_fn = self._log
        self._build()

    # ── Build ─────────────────────────────────────────────────────────────

    def _build(self):
        P = 14

        # Header
        hdr = tk.Frame(self, bg=BG)
        hdr.pack(fill="x", padx=P, pady=(P,0))
        self.dot = tk.Canvas(hdr, width=12, height=12, bg=BG, highlightthickness=0)
        self.dot.pack(side="left", padx=(0,8))
        self._oval = self.dot.create_oval(1,1,11,11, fill=MUTED, outline="")
        self.status_var = tk.StringVar(value="Idle — select a macro and press Start")
        tk.Label(hdr, textvariable=self.status_var, bg=BG,
                 font=("Helvetica",12), fg="#5F5E5A").pack(side="left")
        self.btn_stop = tk.Button(hdr, text="■  Stop", command=self.stop,
            bg=RED_BG, fg=RED_FG, relief="flat", bd=0,
            padx=14, pady=5, font=("Helvetica",12,"bold"), cursor="hand2")
        self.btn_start = tk.Button(hdr, text="▶  Start", command=self.start,
            bg=GREEN_BG, fg=GREEN_FG, relief="flat", bd=0,
            padx=14, pady=5, font=("Helvetica",12,"bold"), cursor="hand2")
        self.btn_start.pack(side="right")

        # Macro selector
        sel = tk.Frame(self, bg=BG)
        sel.pack(fill="x", padx=P, pady=(10,0))
        tk.Label(sel, text="Macro:", bg=BG, fg=MUTED,
                 font=("Helvetica",11)).pack(side="left")
        self.macro_var = tk.StringVar()
        self.macro_cb = ttk.Combobox(sel, textvariable=self.macro_var,
                                     state="readonly", width=26, font=("Helvetica",11))
        self.macro_cb.pack(side="left", padx=(8,0))
        self.macro_cb.bind("<<ComboboxSelected>>", lambda e: self._load_steps())

        # Game window row
        wrow = tk.Frame(self, bg=BG)
        wrow.pack(fill="x", padx=P, pady=(10,0))

        tk.Label(wrow, text="Target:", bg=BG, fg=MUTED,
                 font=("Helvetica",11)).pack(side="left")
        self.win_var = tk.StringVar(value="Not set")
        self.win_lbl = tk.Label(wrow, textvariable=self.win_var, bg=BG,
                                font=("Helvetica",11,"bold"), fg=RED_FG)
        self.win_lbl.pack(side="left", padx=(6,0))

        tk.Button(wrow, text="Auto-detect", command=self._scan_window,
                  bg=BG, fg=MUTED, relief="flat", bd=1,
                  font=("Helvetica",10), cursor="hand2", padx=6).pack(side="right", padx=(4,0))
        tk.Button(wrow, text="Pick manually…", command=self._pick_window,
                  bg=BLUE_BG, fg=BLUE_FG, relief="flat", bd=0,
                  font=("Helvetica",10), cursor="hand2", padx=8, pady=3).pack(side="right")

        # Test button
        test_row = tk.Frame(self, bg=BG)
        test_row.pack(fill="x", padx=P, pady=(6,0))
        tk.Button(test_row, text="Send test keystroke (key 5) to target →",
                  command=self._test_keystroke,
                  bg=AMBR_BG, fg=AMBR_FG, relief="flat", bd=0,
                  font=("Helvetica",10), cursor="hand2", padx=10, pady=4).pack(side="left")
        tk.Label(test_row, text="Use this to verify input works before running",
                 bg=BG, fg=MUTED, font=("Helvetica",9)).pack(side="left", padx=(8,0))

        # Stats
        stats = tk.Frame(self, bg=BG)
        stats.pack(fill="x", padx=P, pady=(10,0))
        for c in range(3): stats.columnconfigure(c, weight=1)
        self.stat_loops  = self._stat(stats, "Loops",    "0",  0)
        self.stat_timer  = self._stat(stats, "Key 5 in", "—",  1)
        self.stat_uptime = self._stat(stats, "Uptime",   "—",  2)

        # Progress
        pf = tk.Frame(self, bg=BG)
        pf.pack(fill="x", padx=P, pady=(10,4))
        self.progress = ttk.Progressbar(pf, mode="determinate")
        self.progress.pack(fill="x")
        sty = ttk.Style()
        sty.theme_use("default")
        sty.configure("TProgressbar", troughcolor=CARD_BG,
                       background="#639922", thickness=4, borderwidth=0)

        # Step list
        lf = tk.Frame(self, bg=BG)
        lf.pack(fill="both", expand=True, padx=P, pady=(0,4))
        cv = tk.Canvas(lf, bg=BG, highlightthickness=0)
        sb = ttk.Scrollbar(lf, orient="vertical", command=cv.yview)
        self.step_container = tk.Frame(cv, bg=BG)
        self.step_container.bind("<Configure>",
            lambda e: cv.configure(scrollregion=cv.bbox("all")))
        cv.create_window((0,0), window=self.step_container, anchor="nw")
        cv.configure(yscrollcommand=sb.set)
        cv.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        # Debug log
        log_outer = tk.Frame(self, bg=BG)
        log_outer.pack(fill="x", padx=P, pady=(0,P))
        tk.Frame(log_outer, bg=BORDER, height=1).pack(fill="x", pady=(0,4))

        log_hdr = tk.Frame(log_outer, bg=BG)
        log_hdr.pack(fill="x")
        tk.Label(log_hdr, text="Debug log", bg=BG, fg=MUTED,
                 font=("Helvetica",10)).pack(side="left")
        tk.Button(log_hdr, text="Clear", command=self._clear_log,
                  bg=BG, fg=MUTED, relief="flat", bd=0,
                  font=("Helvetica",9), cursor="hand2").pack(side="right")

        self.log_text = tk.Text(log_outer, height=5, bg="#1e1e1e", fg="#c8f7c5",
                                font=("Courier",9), relief="flat", bd=0,
                                state="disabled", wrap="word")
        self.log_text.pack(fill="x", pady=(4,0))

    def _stat(self, parent, label, val, col):
        f = tk.Frame(parent, bg=CARD_BG)
        f.grid(row=0, column=col, padx=(0 if col==0 else 6,0), sticky="ew")
        tk.Label(f, text=label, bg=CARD_BG, font=("Helvetica",10),
                 fg=MUTED).pack(anchor="w", padx=10, pady=(6,0))
        v = tk.StringVar(value=val)
        tk.Label(f, textvariable=v, bg=CARD_BG,
                 font=("Helvetica",18,"bold"), fg=TEXT).pack(anchor="w", padx=10, pady=(0,6))
        return v

    # ── Window management ─────────────────────────────────────────────────

    def _scan_window(self):
        hwnd, title = find_game_window()
        self._set_target(hwnd, title)

    def _pick_window(self):
        dlg = WindowPickerDialog(self)
        if dlg.result:
            hwnd, title = dlg.result
            self._set_target(hwnd, title)

    def _set_target(self, hwnd, title):
        self.engine.hwnd = hwnd
        if hwnd:
            self.win_var.set(f'"{title}"')
            self.win_lbl.config(fg=GREEN_FG)
            self._log(f"Target set: {title}  hwnd={hwnd:#010x}")
        else:
            self.win_var.set("Not found — use Pick manually")
            self.win_lbl.config(fg=RED_FG)
            self._log("Auto-detect found nothing. Use 'Pick manually' to choose the window.")

    def _test_keystroke(self):
        if not self.engine.hwnd:
            messagebox.showwarning("No target", "Set a target window first.", parent=self)
            return
        self._log("Sending test: press key 5 to target…")
        threading.Thread(target=lambda: self.engine.press_key("5"), daemon=True).start()

    # ── Macro list ────────────────────────────────────────────────────────

    def refresh_macros(self):
        names = [m.name for m in self.app.macros]
        self.macro_cb["values"] = names
        if names:
            if self.macro_var.get() not in names:
                self.macro_var.set(names[0])
            self._load_steps()

    def _load_steps(self):
        m = self._selected_macro()
        if m:
            self._render_steps(-1, m.steps)
            self.progress.configure(maximum=max(len(m.steps)-1, 1))

    def _selected_macro(self):
        name = self.macro_var.get()
        for m in self.app.macros:
            if m.name == name:
                return m
        return None

    # ── Step rendering ────────────────────────────────────────────────────

    def _render_steps(self, active, steps=None):
        m = self._selected_macro()
        steps = steps or (m.steps if m else [])
        for w in self.step_container.winfo_children():
            w.destroy()
        if not steps:
            tk.Label(self.step_container, text="No steps — add them in the Editor tab.",
                     bg=BG, fg=MUTED, font=("Helvetica",11)).pack(pady=20)
            return
        for i, s in enumerate(steps):
            is_active = i == active
            is_done   = active > -1 and i < active
            bg  = GREEN_BG if is_active else WHITE
            bdr = GREEN_BD if is_active else BORDER
            outer = tk.Frame(self.step_container, bg=bdr, bd=1)
            outer.pack(fill="x", pady=3)
            inner = tk.Frame(outer, bg=bg, padx=10, pady=7)
            inner.pack(fill="x")
            nfg = "#3B6D11" if is_active else MUTED
            tk.Label(inner, text=str(i+1), bg=bg, font=("Helvetica",11),
                     fg=nfg, width=2, anchor="n").pack(side="left", padx=(0,8))
            tf = tk.Frame(inner, bg=bg)
            tf.pack(side="left", fill="x", expand=True)
            sfg = "#27500A" if is_active else ("#BBBBBB" if is_done else TEXT)
            tk.Label(tf, text=s.display(), bg=bg,
                     font=("Helvetica",12,"bold" if is_active else "normal"),
                     fg=sfg, anchor="w").pack(fill="x")
            bbg, bfg = badge_colors(s.step_type)
            tk.Label(inner, text=s.badge(), bg=bbg, fg=bfg,
                     font=("Helvetica",10), padx=8, pady=2).pack(side="right")

    # ── Start / Stop ──────────────────────────────────────────────────────

    def start(self):
        if self.running:
            return
        m = self._selected_macro()
        if not m:
            messagebox.showwarning("No macro", "Select a macro first.")
            return
        if not m.steps:
            messagebox.showwarning("Empty macro", "Add steps in the Editor tab first.")
            return
        if not self.engine.hwnd:
            if not messagebox.askyesno("No target",
                    "No target window set — inputs will go to whatever window is focused.\n\nContinue?"):
                return
        self.running = True
        self.loops = 0
        self.start_time = time.time()
        self.last_key5  = time.time()
        self._stop_event.clear()
        self.btn_start.pack_forget()
        self.btn_stop.pack(side="right")
        self.dot.itemconfig(self._oval, fill="#639922")
        self.status_var.set("Running")
        self._log("=== Macro started ===")
        self._tick()
        threading.Thread(target=self._run, args=(m,), daemon=True).start()

    def stop(self):
        self.running = False
        self._stop_event.set()
        self.btn_stop.pack_forget()
        self.btn_start.pack(side="right")
        self.dot.itemconfig(self._oval, fill=MUTED)
        self.status_var.set("Stopped")
        self.stat_timer.set("—")
        self.stat_uptime.set("—")
        self.progress["value"] = 0
        m = self._selected_macro()
        self._render_steps(-1, m.steps if m else [])
        self._log(f"=== Stopped after {self.loops} loop(s) ===")

    def _setstep(self, i, steps):
        self.after(0, lambda: self._render_steps(i, steps))
        self.after(0, lambda: self.progress.configure(value=i))

    def _setstatus(self, t):
        self.after(0, lambda: self.status_var.set(t))

    def _log(self, msg):
        ts = time.strftime("%H:%M:%S")
        line = f"[{ts}] {msg}\n"
        def _append():
            self.log_text.config(state="normal")
            self.log_text.insert(tk.END, line)
            self.log_text.see(tk.END)
            self.log_text.config(state="disabled")
        self.after(0, _append)

    def _clear_log(self):
        self.log_text.config(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.config(state="disabled")

    def _wait(self, s):
        self._stop_event.wait(timeout=s)

    def _run(self, macro):
        eng = self.engine
        interval = macro.key5_interval
        while self.running:
            if interval > 0:
                elapsed = time.time() - self.last_key5
                if elapsed >= interval:
                    self._log(f"Interval hit ({interval}s) → sending key 5")
                    eng.press_key("5")
                    self.last_key5 = time.time()

            steps = macro.steps
            for i, step in enumerate(steps):
                if not self.running:
                    break
                self._setstep(i, steps)
                self._log(f"Step {i+1}: {step.display()}")
                if step.step_type == "key":
                    eng.press_key(step.value)
                    self._wait(0.1)
                elif step.step_type == "type":
                    eng.type_string(step.value)
                    self._wait(0.1)
                elif step.step_type == "chat_command":
                    eng.send_chat_command(step.value)
                    self._wait(0.3)
                elif step.step_type == "delay":
                    self._setstatus(f"Waiting {step.delay_ms}ms…")
                    self._wait(step.delay_ms / 1000)

            if not self.running:
                break
            self.loops += 1
            self.after(0, lambda l=self.loops: self.stat_loops.set(str(l)))
            self._setstatus(f"Running — loop {self.loops}")
            self._log(f"Loop {self.loops} complete")

    def _tick(self):
        if not self.running:
            return
        if self.start_time:
            self.stat_uptime.set(f"{int(time.time()-self.start_time)}s")
        m = self._selected_macro()
        if m and m.key5_interval > 0 and self.last_key5:
            remaining = max(0, m.key5_interval - int(time.time()-self.last_key5))
            self.stat_timer.set(f"{remaining}s")
        self.after(1000, self._tick)


# ════════════════════════════════════════════════════════════════════════════
#  Editor Tab
# ════════════════════════════════════════════════════════════════════════════

class EditorTab(tk.Frame):
    def __init__(self, parent, app):
        super().__init__(parent, bg=BG)
        self.app = app
        self._build()

    def _build(self):
        P = 14

        # Left pane — macro list
        left = tk.Frame(self, bg=BG, width=190)
        left.pack(side="left", fill="y", padx=(P,0), pady=P)
        left.pack_propagate(False)

        tk.Label(left, text="Macros", bg=BG, fg=MUTED,
                 font=("Helvetica",11)).pack(anchor="w")
        self.macro_lb = tk.Listbox(left, bg=WHITE, fg=TEXT, font=("Helvetica",11),
                                   selectbackground="#C0DD97", selectforeground=GREEN_FG,
                                   relief="flat", bd=1, highlightthickness=0,
                                   exportselection=False)
        self.macro_lb.pack(fill="both", expand=True, pady=(4,6))
        self.macro_lb.bind("<<ListboxSelect>>", lambda e: self._on_macro_select())

        mb = tk.Frame(left, bg=BG)
        mb.pack(fill="x")
        tk.Button(mb, text="+ New", command=self._new_macro,
                  bg=GREEN_BG, fg=GREEN_FG, relief="flat", bd=0,
                  font=("Helvetica",10), padx=8, pady=3, cursor="hand2").pack(side="left")
        tk.Button(mb, text="Rename", command=self._rename_macro,
                  bg=BG, fg=MUTED, relief="flat", bd=1,
                  font=("Helvetica",10), padx=6, pady=3, cursor="hand2").pack(side="left", padx=4)
        tk.Button(mb, text="Delete", command=self._delete_macro,
                  bg=RED_BG, fg=RED_FG, relief="flat", bd=0,
                  font=("Helvetica",10), padx=6, pady=3, cursor="hand2").pack(side="left")

        k5f = tk.Frame(left, bg=BG)
        k5f.pack(fill="x", pady=(12,0))
        tk.Label(k5f, text="Key 5 every (s, 0=off):", bg=BG, fg=MUTED,
                 font=("Helvetica",10)).pack(anchor="w")
        self.k5_var = tk.StringVar(value="60")
        k5e = tk.Entry(k5f, textvariable=self.k5_var, width=8, font=("Helvetica",11))
        k5e.pack(anchor="w", pady=(2,0))
        k5e.bind("<FocusOut>", lambda e: self._save_k5())

        # Divider
        tk.Frame(self, bg=BORDER, width=1).pack(side="left", fill="y", padx=8, pady=P)

        # Right pane — step list
        right = tk.Frame(self, bg=BG)
        right.pack(side="left", fill="both", expand=True, pady=P, padx=(0,P))

        shdr = tk.Frame(right, bg=BG)
        shdr.pack(fill="x")
        tk.Label(shdr, text="Steps", bg=BG, fg=MUTED,
                 font=("Helvetica",11)).pack(side="left")
        tk.Button(shdr, text="+ Add step", command=self._add_step,
                  bg=GREEN_BG, fg=GREEN_FG, relief="flat", bd=0,
                  font=("Helvetica",10), padx=8, pady=3, cursor="hand2").pack(side="right")

        sf = tk.Frame(right, bg=BG)
        sf.pack(fill="both", expand=True, pady=(6,0))
        self.step_lb = tk.Listbox(sf, bg=WHITE, fg=TEXT, font=("Courier",10),
                                  selectbackground="#C0DD97", selectforeground=GREEN_FG,
                                  relief="flat", bd=1, highlightthickness=0, activestyle="none",
                                  exportselection=False)
        sb = ttk.Scrollbar(sf, orient="vertical", command=self.step_lb.yview)
        self.step_lb.configure(yscrollcommand=sb.set)
        self.step_lb.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        self.step_lb.bind("<Double-Button-1>", lambda e: self._edit_step())

        sbtns = tk.Frame(right, bg=BG)
        sbtns.pack(fill="x", pady=(6,0))
        for lbl, cmd in [("Edit", self._edit_step), ("↑", self._move_up),
                          ("↓", self._move_down), ("Delete", self._delete_step)]:
            fg = RED_FG if lbl == "Delete" else MUTED
            bg = RED_BG if lbl == "Delete" else BG
            tk.Button(sbtns, text=lbl, command=cmd, bg=bg, fg=fg,
                      relief="flat", bd=1, font=("Helvetica",10),
                      padx=8, pady=3, cursor="hand2").pack(side="left", padx=(0,4))

        self.refresh()

    def _sel_midx(self):
        s = self.macro_lb.curselection()
        return s[0] if s else None

    def _sel_macro(self):
        i = self._sel_midx()
        return self.app.macros[i] if i is not None else None

    def _sel_sidx(self):
        s = self.step_lb.curselection()
        return s[0] if s else None

    def _save_refresh(self, restore_step=None):
        save_macros(self.app.macros)
        self.app.runner_tab.refresh_macros()
        mi = self._sel_midx()
        self.refresh(macro_idx=mi, restore_step=restore_step)

    def refresh(self, macro_idx=None, restore_step=None):
        self.macro_lb.delete(0, tk.END)
        for m in self.app.macros:
            self.macro_lb.insert(tk.END, m.name)
        idx = macro_idx if macro_idx is not None and macro_idx < len(self.app.macros) else 0
        if self.app.macros:
            self.macro_lb.selection_set(idx)
            self._refresh_steps(restore_step=restore_step)

    def _on_macro_select(self):
        m = self._sel_macro()
        if m:
            self.k5_var.set(str(m.key5_interval))
        self._refresh_steps()

    def _refresh_steps(self, restore_step=None):
        self.step_lb.delete(0, tk.END)
        m = self._sel_macro()
        if not m:
            return
        for i, s in enumerate(m.steps):
            self.step_lb.insert(tk.END, f"  {i+1:>2}.  [{s.badge():<13}]  {s.display()}")
        if restore_step is not None and restore_step < self.step_lb.size():
            self.step_lb.selection_set(restore_step)
            self.step_lb.see(restore_step)

    def _save_k5(self):
        m = self._sel_macro()
        if not m:
            return
        try:
            m.key5_interval = max(0, int(self.k5_var.get()))
        except ValueError:
            pass
        save_macros(self.app.macros)

    # Macro CRUD
    def _new_macro(self):
        name = simpledialog.askstring("New macro", "Macro name:", parent=self)
        if name and name.strip():
            self.app.macros.append(Macro(name=name.strip()))
            self._save_refresh()
            self.macro_lb.selection_clear(0, tk.END)
            self.macro_lb.selection_set(len(self.app.macros)-1)
            self._refresh_steps()

    def _rename_macro(self):
        m = self._sel_macro()
        if not m:
            return
        name = simpledialog.askstring("Rename", "New name:", initialvalue=m.name, parent=self)
        if name and name.strip():
            m.name = name.strip()
            self._save_refresh()

    def _delete_macro(self):
        i = self._sel_midx()
        if i is None:
            return
        if not messagebox.askyesno("Delete", f"Delete '{self.app.macros[i].name}'?", parent=self):
            return
        self.app.macros.pop(i)
        if not self.app.macros:
            self.app.macros.append(Macro(name="New Macro"))
        self._save_refresh()

    # Step CRUD
    def _add_step(self):
        m = self._sel_macro()
        if not m:
            messagebox.showwarning("No macro", "Select a macro first.", parent=self)
            return
        dlg = StepDialog(self)
        if dlg.result:
            m.steps.append(dlg.result)
            self._save_refresh(restore_step=len(m.steps)-1)

    def _edit_step(self):
        m = self._sel_macro()
        si = self._sel_sidx()
        if not m or si is None:
            return
        dlg = StepDialog(self, step=m.steps[si])
        if dlg.result:
            m.steps[si] = dlg.result
            self._save_refresh(restore_step=si)

    def _delete_step(self):
        m = self._sel_macro()
        si = self._sel_sidx()
        if m and si is not None:
            m.steps.pop(si)
            new_sel = min(si, len(m.steps)-1) if m.steps else None
            self._save_refresh(restore_step=new_sel)

    def _move_up(self):
        m = self._sel_macro()
        si = self._sel_sidx()
        if m and si and si > 0:
            m.steps[si-1], m.steps[si] = m.steps[si], m.steps[si-1]
            self._save_refresh(restore_step=si-1)

    def _move_down(self):
        m = self._sel_macro()
        si = self._sel_sidx()
        if m and si is not None and si < len(m.steps)-1:
            m.steps[si], m.steps[si+1] = m.steps[si+1], m.steps[si]
            self._save_refresh(restore_step=si+1)


# ════════════════════════════════════════════════════════════════════════════
#  Main App
# ════════════════════════════════════════════════════════════════════════════

class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("M&M Macro Runner")
        self.geometry("640x720")
        self.resizable(True, True)
        self.configure(bg=BG)
        self.minsize(520, 520)

        self.macros = load_macros()

        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)

        sty = ttk.Style()
        sty.configure("TNotebook", background=BG, borderwidth=0)
        sty.configure("TNotebook.Tab", padding=[14,6], font=("Helvetica",11))

        self.runner_tab = RunnerTab(nb, self)
        self.editor_tab = EditorTab(nb, self)
        nb.add(self.runner_tab, text="Runner")
        nb.add(self.editor_tab, text="Editor")

        self.runner_tab.refresh_macros()
        self.runner_tab._scan_window()
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _on_close(self):
        save_macros(self.macros)
        self.destroy()


if __name__ == "__main__":
    if sys.platform != "win32":
        print("Windows only.")
        sys.exit(1)
    App().mainloop()