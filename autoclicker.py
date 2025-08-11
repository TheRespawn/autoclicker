import threading
import time
import tkinter as tk
from pynput import mouse
from pynput.mouse import Controller, Button

mouse_controller = Controller()
clicking = False
click_interval = 0.05  # seconds between clicks

# --- Auto Clicker Thread ---
def clicker():
    while True:
        if clicking:
            mouse_controller.click(Button.left)
            time.sleep(click_interval)
        else:
            time.sleep(0.01)

# --- Mouse Listener ---
def on_click(x, y, button, pressed):
    global clicking
    if button == Button.x_button1 and pressed:
        clicking = not clicking
        update_status()

# --- GUI Functions ---
def update_status():
    status_label.config(text="Status: ON" if clicking else "Status: OFF", fg="green" if clicking else "red")

def set_speed(val):
    global click_interval
    click_interval = max(0.001, float(val))

# --- GUI Setup ---
root = tk.Tk()
root.title("Mouse Button 4 Auto Clicker")
root.geometry("250x150")

status_label = tk.Label(root, text="Status: OFF", fg="red", font=("Arial", 12))
status_label.pack(pady=10)

speed_label = tk.Label(root, text="Click Speed (seconds):")
speed_label.pack()

speed_slider = tk.Scale(root, from_=0.001, to=0.5, resolution=0.001,
                        orient="horizontal", command=set_speed)
speed_slider.set(click_interval)
speed_slider.pack()

info_label = tk.Label(root, text="Toggle: Mouse Button 4", font=("Arial", 8))
info_label.pack(pady=5)

# --- Threads ---
threading.Thread(target=clicker, daemon=True).start()
mouse_listener = mouse.Listener(on_click=on_click)
mouse_listener.start()

root.mainloop()
