"""
Alpha Controller — interface graphique
========================================
Manette virtuelle clavier + souris avec interface moderne (Connecter / Deconnecter / Quitter).

PRE-REQUIS (Windows uniquement, a installer UNE SEULE FOIS) :
  ViGEmBus : https://github.com/ViGEm/ViGEmBus/releases

MAPPING PAR DEFAUT (QWERTY) :
  Stick gauche (deplacement) : W A S D
  Stick droit (visee/camera) : mouvement de la souris
  A = Espace   B = Ctrl gauche   X = E   Y = R
  LB = Q   RB = F
  LT = clic droit souris   RT = clic gauche souris
  Start = Entree   Back = Tab
  D-pad = fleches
"""

import sys
import os
import time
import threading

try:
    import vgamepad as vg
except ImportError:
    sys.exit("Il manque 'vgamepad'. Installe-le avec : pip install vgamepad")

try:
    from pynput import keyboard, mouse
except ImportError:
    sys.exit("Il manque 'pynput'. Installe-le avec : pip install pynput")

try:
    import customtkinter as ctk
    from PIL import Image
except ImportError:
    sys.exit("Il manque 'customtkinter' et/ou 'pillow'. Installe-les avec : pip install customtkinter pillow")


# ============================= CONFIGURATION =============================

APP_NAME = "Alpha Controller"

KEY_LEFT_STICK_UP = 'w'
KEY_LEFT_STICK_DOWN = 's'
KEY_LEFT_STICK_LEFT = 'a'
KEY_LEFT_STICK_RIGHT = 'd'

KEY_A = keyboard.Key.space
KEY_B = keyboard.Key.ctrl_l
KEY_X = 'e'
KEY_Y = 'r'
KEY_LB = 'q'
KEY_RB = 'f'
KEY_START = keyboard.Key.enter
KEY_BACK = keyboard.Key.tab

MOUSE_SENSITIVITY = 1.0
STICK_DECAY = 0.85


def resource_path(filename):
    """Trouve un fichier a cote du script, meme une fois empaquete par PyInstaller."""
    if getattr(sys, "frozen", False):
        base = sys._MEIPASS
    else:
        base = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base, filename)


ICON_ICO = resource_path("alpha_controller.ico")
LOGO_PNG = resource_path("logo_display.png")

# ===========================================================================

gamepad = vg.VX360Gamepad()
connected = False
pressed_keys = set()
right_stick = [0.0, 0.0]
stick_lock = threading.Lock()
last_mouse_pos = [None]

kb_listener = None
ms_listener = None
loop_thread = None
loop_running = False


def clamp(value, low=-1.0, high=1.0):
    return max(low, min(high, value))


def update_left_stick():
    x = 0.0
    y = 0.0
    if KEY_LEFT_STICK_LEFT in pressed_keys:
        x -= 1.0
    if KEY_LEFT_STICK_RIGHT in pressed_keys:
        x += 1.0
    if KEY_LEFT_STICK_UP in pressed_keys:
        y += 1.0
    if KEY_LEFT_STICK_DOWN in pressed_keys:
        y -= 1.0
    gamepad.left_joystick_float(x_value_float=x, y_value_float=y)


def key_to_str(key):
    try:
        return key.char.lower()
    except AttributeError:
        return key


BUTTON_MAP = {
    KEY_A: vg.XUSB_BUTTON.XUSB_GAMEPAD_A,
    KEY_B: vg.XUSB_BUTTON.XUSB_GAMEPAD_B,
    KEY_X: vg.XUSB_BUTTON.XUSB_GAMEPAD_X,
    KEY_Y: vg.XUSB_BUTTON.XUSB_GAMEPAD_Y,
    KEY_LB: vg.XUSB_BUTTON.XUSB_GAMEPAD_LEFT_SHOULDER,
    KEY_RB: vg.XUSB_BUTTON.XUSB_GAMEPAD_RIGHT_SHOULDER,
    KEY_START: vg.XUSB_BUTTON.XUSB_GAMEPAD_START,
    KEY_BACK: vg.XUSB_BUTTON.XUSB_GAMEPAD_BACK,
}

DPAD_MAP = {
    keyboard.Key.up: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_UP,
    keyboard.Key.down: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_DOWN,
    keyboard.Key.left: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_LEFT,
    keyboard.Key.right: vg.XUSB_BUTTON.XUSB_GAMEPAD_DPAD_RIGHT,
}


def on_press(key):
    k = key_to_str(key)
    pressed_keys.add(k)
    update_left_stick()
    if k in BUTTON_MAP:
        gamepad.press_button(BUTTON_MAP[k])
    if key in DPAD_MAP:
        gamepad.press_button(DPAD_MAP[key])
    gamepad.update()


def on_release(key):
    k = key_to_str(key)
    pressed_keys.discard(k)
    update_left_stick()
    if k in BUTTON_MAP:
        gamepad.release_button(BUTTON_MAP[k])
    if key in DPAD_MAP:
        gamepad.release_button(DPAD_MAP[key])
    gamepad.update()


def mouse_on_move(x, y):
    if last_mouse_pos[0] is not None:
        dx = x - last_mouse_pos[0][0]
        dy = y - last_mouse_pos[0][1]
        with stick_lock:
            right_stick[0] = clamp(right_stick[0] + dx * 0.001 * MOUSE_SENSITIVITY)
            right_stick[1] = clamp(right_stick[1] - dy * 0.001 * MOUSE_SENSITIVITY)
    last_mouse_pos[0] = (x, y)


def mouse_on_click(x, y, button, pressed):
    if button == mouse.Button.left:
        gamepad.right_trigger(value=255 if pressed else 0)
        gamepad.update()
    elif button == mouse.Button.right:
        gamepad.left_trigger(value=255 if pressed else 0)
        gamepad.update()


def gamepad_loop():
    while loop_running:
        with stick_lock:
            gamepad.right_joystick_float(
                x_value_float=right_stick[0], y_value_float=right_stick[1]
            )
            right_stick[0] *= STICK_DECAY
            right_stick[1] *= STICK_DECAY
        gamepad.update()
        time.sleep(1 / 60)


def start_gamepad():
    global kb_listener, ms_listener, loop_thread, loop_running, connected
    if connected:
        return
    pressed_keys.clear()
    right_stick[0] = right_stick[1] = 0.0
    last_mouse_pos[0] = None

    kb_listener = keyboard.Listener(on_press=on_press, on_release=on_release)
    ms_listener = mouse.Listener(on_move=mouse_on_move, on_click=mouse_on_click)
    kb_listener.start()
    ms_listener.start()

    loop_running = True
    loop_thread = threading.Thread(target=gamepad_loop, daemon=True)
    loop_thread.start()
    connected = True


def stop_gamepad():
    global kb_listener, ms_listener, loop_running, connected
    if not connected:
        return
    loop_running = False
    if kb_listener:
        kb_listener.stop()
    if ms_listener:
        ms_listener.stop()
    gamepad.reset()
    gamepad.update()
    connected = False


# ============================= INTERFACE ==================================

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("green")


class AlphaControllerApp(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title(APP_NAME)
        self.geometry("380x520")
        self.resizable(False, False)
        try:
            self.iconbitmap(ICON_ICO)
        except Exception:
            pass

        self.configure(fg_color="#0e1a12")

        # Logo
        try:
            logo_image = ctk.CTkImage(Image.open(LOGO_PNG), size=(140, 140))
            logo_label = ctk.CTkLabel(self, image=logo_image, text="")
            logo_label.pack(pady=(30, 10))
        except Exception:
            pass

        title_label = ctk.CTkLabel(
            self, text="ALPHA CONTROLLER",
            font=ctk.CTkFont(size=22, weight="bold")
        )
        title_label.pack(pady=(0, 5))

        subtitle_label = ctk.CTkLabel(
            self, text="Manette virtuelle clavier & souris",
            font=ctk.CTkFont(size=13), text_color="#9fb8a8"
        )
        subtitle_label.pack(pady=(0, 25))

        # Statut
        status_frame = ctk.CTkFrame(self, fg_color="#132218", corner_radius=12)
        status_frame.pack(pady=(0, 25), padx=40, fill="x")

        self.status_dot = ctk.CTkLabel(
            status_frame, text="●", font=ctk.CTkFont(size=18),
            text_color="#e74c3c"
        )
        self.status_dot.pack(side="left", padx=(20, 8), pady=15)

        self.status_text = ctk.CTkLabel(
            status_frame, text="Déconnecté",
            font=ctk.CTkFont(size=15, weight="bold")
        )
        self.status_text.pack(side="left", pady=15)

        # Bouton principal Connecter / Deconnecter
        self.toggle_button = ctk.CTkButton(
            self, text="Connecter", height=48,
            font=ctk.CTkFont(size=16, weight="bold"),
            corner_radius=24, fg_color="#27ae60", hover_color="#1e8449",
            command=self.toggle_connection
        )
        self.toggle_button.pack(pady=(0, 15), padx=40, fill="x")

        # Bouton Quitter
        quit_button = ctk.CTkButton(
            self, text="Quitter", height=40,
            font=ctk.CTkFont(size=14),
            corner_radius=20, fg_color="transparent",
            border_width=1, border_color="#e74c3c",
            text_color="#e74c3c", hover_color="#2a1414",
            command=self.on_quit
        )
        quit_button.pack(pady=(0, 20), padx=40, fill="x")

        self.protocol("WM_DELETE_WINDOW", self.on_quit)

    def toggle_connection(self):
        if connected:
            stop_gamepad()
            self.status_dot.configure(text_color="#e74c3c")
            self.status_text.configure(text="Déconnecté")
            self.toggle_button.configure(
                text="Connecter", fg_color="#27ae60", hover_color="#1e8449"
            )
        else:
            start_gamepad()
            self.status_dot.configure(text_color="#2ecc71")
            self.status_text.configure(text="Connecté — prêt à jouer")
            self.toggle_button.configure(
                text="Déconnecter", fg_color="#c0392b", hover_color="#922b21"
            )

    def on_quit(self):
        stop_gamepad()
        self.destroy()


if __name__ == "__main__":
    app = AlphaControllerApp()
    app.mainloop()
