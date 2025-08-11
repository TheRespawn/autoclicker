#!/usr/bin/env python3
"""
clicker_worker.py

A background worker that:
 - Listens on localhost:50007 for JSON commands (update/start/stop/status/shutdown)
 - Watches the chosen toggle mouse button (hold or toggle mode)
 - Simulates clicks of the chosen target mouse button (e.g. XButton1 = Mouse Button 4)
"""

import json
import socket
import socketserver
import threading
import time
import random
from pynput import mouse
from pynput.mouse import Controller, Button

HOST = "127.0.0.1"
PORT = 50007

mouse_controller = Controller()

# runtime state
state_lock = threading.Lock()
is_clicking = False
enabled = True  # worker runs only if enabled (GUI can tell it to stop)
settings = {
    "target_button": "x1",      # 'left','right','middle','x1','x2'
    "toggle_button": "x2",      # the button used to toggle/hold the auto-clicker
    "mode": "toggle",           # 'toggle' or 'hold'
    "cps": 20.0,                # clicks per second (if randomize False)
    "randomize": False,         # when True, random interval between min_cps and max_cps
    "min_cps": 15.0,
    "max_cps": 25.0
}

# helper: map string -> pynput Button
def button_from_str(name):
    name = name.lower()
    if name in ("left", "lbutton"):
        return Button.left
    if name in ("right", "rbutton"):
        return Button.right
    if name in ("middle", "mbutton"):
        return Button.middle
    if name in ("x1", "x_button1", "button4"):
        return Button.x_button1
    if name in ("x2", "x_button2", "button5"):
        return Button.x_button2
    return Button.left

def interval_from_cps(cps):
    # avoid division by zero
    return max(0.001, 1.0 / max(0.001, float(cps)))

# the clicking thread
_stop_event = threading.Event()

def click_loop():
    global is_clicking
    while not _stop_event.is_set():
        with state_lock:
            running = enabled and is_clicking
            s = settings.copy()
        if running:
            # perform one click
            btn = button_from_str(s["target_button"])
            try:
                mouse_controller.click(btn)
            except Exception:
                # ignore if OS doesn't support that button simulation
                pass

            # compute delay
            if s.get("randomize"):
                min_cps = max(0.001, float(s.get("min_cps", 1.0)))
                max_cps = max(min_cps, float(s.get("max_cps", min_cps)))
                # random CPS -> convert to interval
                chosen_cps = random.uniform(min_cps, max_cps)
                interval = interval_from_cps(chosen_cps)
            else:
                interval = interval_from_cps(float(s.get("cps", 10.0)))

            # sleep for that interval
            time.sleep(interval)
        else:
            time.sleep(0.01)

click_thread = threading.Thread(target=click_loop, daemon=True)
click_thread.start()

# mouse listener for toggle/hold
def on_mouse_event(x, y, button, pressed):
    global is_clicking
    with state_lock:
        s = settings.copy()
    toggle_btn = button_from_str(s["toggle_button"])
    # match on the same Button object type (pynput uses same class objects)
    if button == toggle_btn:
        if s["mode"] == "hold":
            with state_lock:
                is_clicking = pressed and enabled
        else:  # toggle mode
            if pressed:
                with state_lock:
                    is_clicking = not is_clicking

mouse_listener = mouse.Listener(on_click=on_mouse_event)
mouse_listener.start()


# small TCP JSON protocol
# each message is a single JSON object sent with a trailing newline.
class ThreadedTCPRequestHandler(socketserver.BaseRequestHandler):
    def handle(self):
        data = b""
        # read until newline
        while True:
            chunk = self.request.recv(4096)
            if not chunk:
                break
            data += chunk
            if b"\n" in chunk:
                break
        try:
            text = data.decode("utf-8").strip()
            if not text:
                return
            obj = json.loads(text)
        except Exception as e:
            resp = {"ok": False, "error": f"bad json: {e}"}
            self.request.sendall((json.dumps(resp) + "\n").encode("utf-8"))
            return

        cmd = obj.get("cmd")
        if cmd == "update":
            new_settings = obj.get("settings", {})
            with state_lock:
                settings.update(new_settings)
            resp = {"ok": True, "settings": settings}
        elif cmd == "start":
            with state_lock:
                enabled = True
            resp = {"ok": True}
        elif cmd == "stop":
            with state_lock:
                enabled = False
                # also stop clicking immediately
                global is_clicking
                is_clicking = False
            resp = {"ok": True}
        elif cmd == "status":
            with state_lock:
                resp = {
                    "ok": True,
                    "is_clicking": is_clicking,
                    "enabled": enabled,
                    "settings": settings
                }
        elif cmd == "shutdown":
            resp = {"ok": True}
            self.request.sendall((json.dumps(resp) + "\n").encode("utf-8"))
            # cause server shutdown
            threading.Thread(target=shutdown_server, daemon=True).start()
            return
        else:
            resp = {"ok": False, "error": "unknown cmd"}
        self.request.sendall((json.dumps(resp) + "\n").encode("utf-8"))

server = None
def shutdown_server():
    global server, _stop_event
    _stop_event.set()
    # stop mouse listener
    try:
        mouse_listener.stop()
    except Exception:
        pass
    if server:
        server.shutdown()
        server.server_close()

if __name__ == "__main__":
    class ThreadedTCPServer(socketserver.ThreadingMixIn, socketserver.TCPServer):
        allow_reuse_address = True

    server = ThreadedTCPServer((HOST, PORT), ThreadedTCPRequestHandler)
    print(f"Clicker worker listening on {HOST}:{PORT}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    shutdown_server()
    print("Clicker worker shutdown.")
