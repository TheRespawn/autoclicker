#!/usr/bin/env python3
"""
fancy_gui.py

A Tkinter GUI that controls clicker_worker.py via localhost socket.
Features:
 - Choose target button (the button that WILL be clicked) [default XButton1]
 - Choose toggle button (the button you press to toggle/hold autclicker)
 - Mode: hold | toggle
 - Clicks per second, with optional random range
 - Visual pulse indicator while clicking
 - Loads and shows the reference mouse image (uses Pillow)
"""

import tkinter as tk
from tkinter import ttk, messagebox
from PIL import Image, ImageTk
import subprocess
import sys
import os
import socket
import json
import threading
import time

WORKER_HOST = "127.0.0.1"
WORKER_PORT = 50007
WORKER_PY = "clicker_worker.py"  # expected worker file name

# path to image (provided by you); update if needed
IMG_PATH = "/mnt/data/3ed9708c-8ac3-40ab-98da-4bf94184f361.png"

# helpers to talk to the worker
def send_command(obj, wait_response=True, timeout=1.0):
    try:
        with socket.create_connection((WORKER_HOST, WORKER_PORT), timeout=timeout) as s:
            s.sendall((json.dumps(obj) + "\n").encode("utf-8"))
            if wait_response:
                data = b""
                while True:
                    chunk = s.recv(4096)
                    if not chunk:
                        break
                    data += chunk
                    if b"\n" in chunk:
                        break
                if not data:
                    return None
                return json.loads(data.decode("utf-8").strip())
            else:
                return None
    except Exception:
        return None

# auto-launch worker if not running
_worker_proc = None
def ensure_worker_running():
    global _worker_proc
    resp = send_command({"cmd":"status"}, timeout=0.3)
    if resp is None:
        # try to start a worker in background
        try:
            if sys.platform.startswith("win"):
                _worker_proc = subprocess.Popen([sys.executable, WORKER_PY],
                                                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
            else:
                _worker_proc = subprocess.Popen([sys.executable, WORKER_PY],
                                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            # wait briefly
            time.sleep(0.5)
            # try again
            resp = send_command({"cmd":"status"}, timeout=1.0)
            if resp is None:
                raise RuntimeError("Worker did not start")
            return True
        except Exception as e:
            messagebox.showerror("Worker start failed", f"Could not start worker: {e}")
            return False
    return True

# GUI
class FancyGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Fancy Auto Clicker")
        self.geometry("560x420")
        self.resizable(False, False)
        self.style = ttk.Style(self)
        self.style.theme_use('clam')

        main = ttk.Frame(self, padding=12)
        main.pack(fill="both", expand=True)

        # top: Activation
        act_frame = ttk.LabelFrame(main, text="Activation", padding=8)
        act_frame.grid(row=0, column=0, sticky="ew")

        # Toggle button chooser
        self.toggle_var = tk.StringVar(value="left")
        ttk.Label(act_frame, text="Toggle Button:").grid(row=0, column=0, sticky="w")
        toggle_cb = ttk.Combobox(act_frame, textvariable=self.toggle_var, state="readonly",
                                 values=["left","right","middle","x1","x2"], width=12)
        toggle_cb.grid(row=0, column=1, sticky="w", padx=6)

        # Mode
        self.mode_var = tk.StringVar(value="toggle")
        ttk.Label(act_frame, text="Mode:").grid(row=0, column=2, sticky="w", padx=(8,0))
        ttk.Radiobutton(act_frame, text="Hold", value="hold", variable=self.mode_var).grid(row=0, column=3, sticky="w")
        ttk.Radiobutton(act_frame, text="Toggle", value="toggle", variable=self.mode_var).grid(row=0, column=4, sticky="w")

        # clicks frame
        clicks_frame = ttk.LabelFrame(main, text="Clicks", padding=8)
        clicks_frame.grid(row=1, column=0, sticky="ew", pady=8)

        # image on the right
        try:
            pil = Image.open(IMG_PATH)
            pil = pil.resize((220, 220), Image.LANCZOS)
            self.imgtk = ImageTk.PhotoImage(pil)
            img_label = ttk.Label(clicks_frame, image=self.imgtk)
            img_label.grid(row=0, column=2, rowspan=6, padx=(12,0))
        except Exception:
            self.imgtk = None

        # Target button selection (the button that WILL BE CLICKED)
        ttk.Label(clicks_frame, text="Target Button (clicked):").grid(row=0, column=0, sticky="w")
        self.target_var = tk.StringVar(value="x1")
        target_cb = ttk.Combobox(clicks_frame, textvariable=self.target_var, state="readonly",
                                 values=["left","right","middle","x1","x2"], width=12)
        target_cb.grid(row=0, column=1, sticky="w", padx=6)

        # CPS controls
        ttk.Label(clicks_frame, text="Clicks per second (CPS):").grid(row=1, column=0, sticky="w", pady=(8,0))
        self.cps_var = tk.DoubleVar(value=20.0)
        cps_spin = ttk.Spinbox(clicks_frame, from_=0.1, to=1000.0, increment=0.1, textvariable=self.cps_var, width=10)
        cps_spin.grid(row=1, column=1, sticky="w", padx=6, pady=(8,0))

        # randomize
        self.random_var = tk.BooleanVar(value=False)
        rand_cb = ttk.Checkbutton(clicks_frame, text="Randomize CPS", variable=self.random_var, command=self.toggle_random)
        rand_cb.grid(row=2, column=0, sticky="w", pady=(6,0))

        ttk.Label(clicks_frame, text="Min CPS:").grid(row=3, column=0, sticky="w")
        self.min_var = tk.DoubleVar(value=15.0)
        min_spin = ttk.Spinbox(clicks_frame, from_=0.1, to=1000.0, increment=0.1, textvariable=self.min_var, width=10)
        min_spin.grid(row=3, column=1, sticky="w", padx=6)

        ttk.Label(clicks_frame, text="Max CPS:").grid(row=4, column=0, sticky="w")
        self.max_var = tk.DoubleVar(value=25.0)
        max_spin = ttk.Spinbox(clicks_frame, from_=0.1, to=1000.0, increment=0.1, textvariable=self.max_var, width=10)
        max_spin.grid(row=4, column=1, sticky="w", padx=6)

        # disable min/max if random disabled
        self.toggle_random()

        # status & control
        ctrl_frame = ttk.Frame(main)
        ctrl_frame.grid(row=2, column=0, sticky="ew")

        self.indicator_canvas = tk.Canvas(ctrl_frame, width=40, height=40, highlightthickness=0)
        self.indicator_canvas.grid(row=0, column=0, padx=(0,12))
        self.indicator_circle = self.indicator_canvas.create_oval(6,6,34,34, fill="#d9534f")

        self.status_label = ttk.Label(ctrl_frame, text="Status: unknown")
        self.status_label.grid(row=0, column=1, sticky="w")

        apply_btn = ttk.Button(ctrl_frame, text="Apply Settings", command=self.apply_settings)
        apply_btn.grid(row=1, column=0, pady=8, sticky="w")

        start_btn = ttk.Button(ctrl_frame, text="Start Worker", command=self.start_worker)
        start_btn.grid(row=1, column=1, padx=6, sticky="w")

        stop_btn = ttk.Button(ctrl_frame, text="Shutdown Worker", command=self.shutdown_worker)
        stop_btn.grid(row=1, column=2, padx=6, sticky="w")

        # polling
        self.pulse_phase = 0.0
        self.after(150, self.poll_status)

        # ensure worker is running
        ensure_worker_running()
        # apply initial settings (so worker has what we want)
        self.apply_settings()

    def toggle_random(self):
        state = "normal" if self.random_var.get() else "disabled"
        for widget in self.children.values():
            pass
        # find spinboxes by variable references:
        for w in (self.nametowidget(str(self)) ,):
            pass
        # manually enable/disable min/max entry widgets:
        # we kept references, so just enable/disable via their variables (Spinboxes are direct children).
        for child in self.winfo_children():
            pass
        # easier: just update via children query:
        for child in self.winfo_children():
            # clicks_frame handles min/max; we can reach them by walking widget tree, but simpler:
            pass
        # direct approach: set widget state by finding them based on types:
        for widget in self.winfo_children():
            pass
        # Instead of complex traversal, use the variables to block applying random when disabled.
        # but still set the spinbox state by finding them directly by grid location:
        # hack: iterate all widgets and if they are ttk.Spinbox and their variable is min_var/max_var set state
        for widget in self.winfo_children():
            for sub in widget.winfo_children():
                try:
                    if getattr(sub, "cget", None) and "textvariable" in sub.configure():
                        tv = sub.cget("textvariable")
                        if tv in (str(self.min_var), str(self.max_var)):
                            sub.config(state=("normal" if self.random_var.get() else "disabled"))
                except Exception:
                    pass

    def start_worker(self):
        ok = ensure_worker_running()
        if ok:
            resp = send_command({"cmd":"status"})
            if resp:
                messagebox.showinfo("Worker", "Worker is running.")
            else:
                messagebox.showerror("Worker", "Could not contact worker.")

    def shutdown_worker(self):
        resp = send_command({"cmd":"shutdown"})
        if resp and resp.get("ok"):
            messagebox.showinfo("Worker", "Shutdown request sent.")
        else:
            messagebox.showwarning("Worker", "Could not send shutdown; it may already be stopped.")

    def apply_settings(self):
        # validate target vs toggle: we don't want them to be the same
        target = self.target_var.get()
        toggle = self.toggle_var.get()
        if target == toggle:
            messagebox.showwarning("Invalid selection", "Toggle button must be different than the target button that is being clicked.")
            return
        payload = {
            "cmd": "update",
            "settings": {
                "target_button": target,
                "toggle_button": toggle,
                "mode": self.mode_var.get(),
                "cps": float(self.cps_var.get()),
                "randomize": bool(self.random_var.get()),
                "min_cps": float(self.min_var.get()),
                "max_cps": float(self.max_var.get())
            }
        }
        resp = send_command(payload)
        if resp and resp.get("ok"):
            messagebox.showinfo("Settings", "Settings applied to worker.")
        else:
            messagebox.showerror("Settings", "Could not apply settings. Is the worker running?")

    # visual indicator update & status poll
    def poll_status(self):
        resp = send_command({"cmd":"status"})
        if resp and resp.get("ok"):
            is_clicking = resp.get("is_clicking", False)
            enabled = resp.get("enabled", True)
            self.status_label.config(text=f"Status: {'CLICKING' if is_clicking else 'idle'}")
            # pulse animation when clicking
            if is_clicking:
                self.pulse_phase = (self.pulse_phase + 0.3) % (2 * 3.14159)
                bright = int(128 + 127 * (0.5 + 0.5 * (math_sin(self.pulse_phase))))
                color = f"#{bright:02x}40{40:02x}"
            else:
                color = "#d9534f"
            self.indicator_canvas.itemconfig(self.indicator_circle, fill=color)
        else:
            self.status_label.config(text="Status: worker offline")
            self.indicator_canvas.itemconfig(self.indicator_circle, fill="#777777")
        self.after(150, self.poll_status)

def math_sin(x):
    # tiny wrapper to avoid importing math at top-level? we'll import here
    import math
    return math.sin(x)

if __name__ == "__main__":
    app = FancyGUI()
    app.mainloop()
