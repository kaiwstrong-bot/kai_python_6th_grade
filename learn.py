#update this program to have a second animation for imitating walking with the file crawler animation2.png.
import tkinter as tk
from PIL import Image, ImageTk
import math
import random
import pygame

# =========================
# Simple scheduler
# =========================
class EventManager:
    def __init__(self, tk_root: tk.Tk):
        self.tk_root = tk_root

    def schedule(self, delay_seconds: float, callback):
        if delay_seconds < 0:
            delay_seconds = 0.0
        delay_milliseconds = int(round(delay_seconds * 1000))
        self.tk_root.after(delay_milliseconds, callback)


# =========================
# Object registry and game state
# =========================
class ObjectManager:
    foot_soldiers = []
    zealots = []
    castle_item_id = None
    castle_photo = None
    canvas = None

    # Game state
    castle_health = 100
    damage_per_hit = 5
    health_label = None
    game_over = False
    event_manager = None

    @classmethod
    def castle_center(cls):
        if cls.canvas is None or cls.castle_item_id is None:
            return (0, 0)
        return tuple(cls.canvas.coords(cls.castle_item_id))

    @classmethod
    def register_footsoldier(cls, fs):
        cls.foot_soldiers.append(fs)

    @classmethod
    def unregister_footsoldier(cls, fs):
        try:
            cls.foot_soldiers.remove(fs)
        except ValueError:
            pass

    @classmethod
    def register_zealot(cls, z):
        cls.zealots.append(z)

    @classmethod
    def unregister_zealot(cls, z):
        try:
            cls.zealots.remove(z)
        except ValueError:
            pass

    @classmethod
    def update_health_label(cls):
        if cls.health_label:
            cls.health_label.config(text=f"Castle HP: {cls.castle_health}")

    @classmethod
    def deal_castle_damage(cls, amount):
        if cls.game_over:
            return
        cls.castle_health = max(0, cls.castle_health - amount)
        cls.update_health_label()
        if cls.castle_health <= 0:
            cls.trigger_game_over()

    @classmethod
    def trigger_game_over(cls):
        if cls.game_over:
            return
        cls.game_over = True
        # Clear remaining enemies and friendlies
        for z in list(cls.zealots):
            z.delete()
        cls.zealots.clear()
        for fs in list(cls.foot_soldiers):
            fs.delete()
        cls.foot_soldiers.clear()
        # Show lose message
        cw = cls.canvas.winfo_width()
        ch = cls.canvas.winfo_height()
        cls.canvas.create_text(
            cw // 2,
            ch // 2,
            text="You Lose",
            font=("Helvetica", 36, "bold"),
            fill="red",
        )


# =========================
# Base sprite
# =========================
class SpriteBase:
    def __init__(self, canvas: tk.Canvas, image_path: str, start_x: int, start_y: int, scale: float):
        self.canvas = canvas
        original_image = Image.open(image_path)
        w, h = original_image.size
        sw = max(1, int(w * scale))
        sh = max(1, int(h * scale))
        self.image_photo = ImageTk.PhotoImage(original_image.resize((sw, sh), Image.LANCZOS))
        self.canvas_item_id = self.canvas.create_image(start_x, start_y, image=self.image_photo)
        # collision radius
        self.collision_radius = int(0.4 * (sw + sh) / 2)

    def pos(self):
        return tuple(self.canvas.coords(self.canvas_item_id))

    def delete(self):
        self.canvas.delete(self.canvas_item_id)


# =========================
# Friendly unit
# =========================
class FootSoldier(SpriteBase):
    SCALE_FACTOR = 1.0 / 20.0

    def __init__(
        self,
        canvas: tk.Canvas,
        image_path: str,
        start_x: int,
        start_y: int,
        event_manager: EventManager,
        pixels_per_second: float = 200.0,
        frame_interval_seconds: float = 1.0 / 60.0,
    ):
        super().__init__(canvas, image_path, start_x, start_y, FootSoldier.SCALE_FACTOR)
        self.event_manager = event_manager
        self.pixels_per_second = pixels_per_second
        self.frame_interval_seconds = frame_interval_seconds
        ObjectManager.register_footsoldier(self)
        self._schedule_next_step()

    def _schedule_next_step(self):
        if not ObjectManager.game_over:
            self.event_manager.schedule(self.frame_interval_seconds, self._step)

    def _step(self):
        if ObjectManager.game_over:
            return
        # Move toward mouse
        pixels_to_move = self.pixels_per_second * self.frame_interval_seconds
        x, y = self.pos()

        mouse_canvas_x = self.canvas.canvasx(self.canvas.winfo_pointerx() - self.canvas.winfo_rootx())
        mouse_canvas_y = self.canvas.canvasy(self.canvas.winfo_pointery() - self.canvas.winfo_rooty())

        dx = mouse_canvas_x - x
        dy = mouse_canvas_y - y
        dist = math.hypot(dx, dy)
        if dist > 0:
            step = min(pixels_to_move, dist)
            self.canvas.move(self.canvas_item_id, (dx / dist) * step, (dy / dist) * step)

        # Collision with any Zealot
        if check_collisions_with_zealots(self):
            return

        # Despawn if offscreen
        if is_offscreen(self.canvas, self.image_photo, *self.pos()):
            remove_footsoldier(self)
            return

        self._schedule_next_step()


# =========================
# Enemy unit
# =========================
class Zealot(SpriteBase):
    SCALE_FACTOR = 1.0 / 20.0

    def __init__(
        self,
        canvas: tk.Canvas,
        image_path: str,
        start_x: int,
        start_y: int,
        event_manager: EventManager,
        pixels_per_second: float = 150.0,
        frame_interval_seconds: float = 1.0 / 60.0,
    ):
        super().__init__(canvas, image_path, start_x, start_y, Zealot.SCALE_FACTOR)
        self.event_manager = event_manager
        self.pixels_per_second = pixels_per_second
        self.frame_interval_seconds = frame_interval_seconds
        ObjectManager.register_zealot(self)
        self._schedule_next_step()

    def _schedule_next_step(self):
        if not ObjectManager.game_over:
            self.event_manager.schedule(self.frame_interval_seconds, self._step)

    def _step(self):
        if ObjectManager.game_over:
            return
        # Move toward castle
        pixels_to_move = self.pixels_per_second * self.frame_interval_seconds
        x, y = self.pos()
        castle_x, castle_y = ObjectManager.castle_center()
        dx = castle_x - x
        dy = castle_y - y
        dist = math.hypot(dx, dy)
        if dist > 0:
            step = min(pixels_to_move, dist)
            self.canvas.move(self.canvas_item_id, (dx / dist) * step, (dy / dist) * step)

        # Collision with any FootSoldier
        if check_collisions_with_footsoldiers(self):
            return

        # Reached the castle
        if dist < max(10, self.collision_radius):
            ObjectManager.deal_castle_damage(ObjectManager.damage_per_hit)
            remove_zealot(self)
            return

        # Despawn if offscreen
        if is_offscreen(self.canvas, self.image_photo, *self.pos()):
            remove_zealot(self)
            return

        self._schedule_next_step()


# =========================
# Collision and helpers
# =========================
def circles_intersect(p1, r1, p2, r2):
    return math.hypot(p1[0] - p2[0], p1[1] - p2[1]) <= (r1 + r2)

def check_collisions_with_zealots(footsoldier: FootSoldier) -> bool:
    fx, fy = footsoldier.pos()
    for z in list(ObjectManager.zealots):
        zx, zy = z.pos()
        if circles_intersect((fx, fy), footsoldier.collision_radius, (zx, zy), z.collision_radius):
            remove_footsoldier(footsoldier)
            remove_zealot(z)
            return True
    return False

def check_collisions_with_footsoldiers(zealot: Zealot) -> bool:
    zx, zy = zealot.pos()
    for fs in list(ObjectManager.foot_soldiers):
        fx, fy = fs.pos()
        if circles_intersect((zx, zy), zealot.collision_radius, (fx, fy), fs.collision_radius):
            remove_zealot(zealot)
            remove_footsoldier(fs)
            return True
    return False

def is_offscreen(canvas: tk.Canvas, photo: ImageTk.PhotoImage, x: float, y: float) -> bool:
    cw = canvas.winfo_width()
    ch = canvas.winfo_height()
    half_w = photo.width() // 2
    half_h = photo.height() // 2
    return (x + half_w < 0) or (x - half_w > cw) or (y + half_h < 0) or (y - half_h > ch)

def remove_footsoldier(fs: FootSoldier):
    ObjectManager.unregister_footsoldier(fs)
    fs.delete()

def remove_zealot(z: Zealot):
    ObjectManager.unregister_zealot(z)
    z.delete()


# =========================
# Main game setup
# =========================
def main():
    # Initialize mixer
    #pygame.mixer.init()
    #pygame.mixer.music.load("music/background.mp3")
    #pygame.mixer.music.play(-1)

    window = tk.Tk()
    window.title("Kai RTS")

    event_manager = EventManager(window)
    ObjectManager.event_manager = event_manager

    # Paths
    BACKGROUND_IMAGE_PATH = "background.png"      # <-- your new background PNG
    CASTLE_IMAGE_PATH = "Nexus_animation1.png"
    FOOT_SOLDIER_PATH = "Crawler animation1.png"
    ZEALOT_IMAGE_PATH = "enemy_against_Crawler_for_project.png"

    # Load background first
    bg_image = Image.open(BACKGROUND_IMAGE_PATH)
    bg_width, bg_height = bg_image.size
    bg_photo = ImageTk.PhotoImage(bg_image)

    # Load castle
    castle_original_image = Image.open(CASTLE_IMAGE_PATH)
    castle_scale_factor = 0.2
    castle_resized = castle_original_image.resize(
        (max(1, int(castle_original_image.size[0] * castle_scale_factor)),
         max(1, int(castle_original_image.size[1] * castle_scale_factor))),
        Image.LANCZOS
    )
    castle_photo = ImageTk.PhotoImage(castle_resized)

    # Window and canvas sized to background
    window.geometry(f"{bg_width}x{bg_height}")
    window.resizable(False, False)  # keep map crisp

    canvas = tk.Canvas(window, width=bg_width, height=bg_height, highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    # Draw background at bottom layer
    bg_item_id = canvas.create_image(0, 0, image=bg_photo, anchor="nw")
    canvas.image_reference_bg = bg_photo  # keep ref

    # Place castle centered on the map
    castle_center_x = bg_width // 2
    castle_center_y = bg_height // 2
    castle_item_id = canvas.create_image(castle_center_x, castle_center_y, image=castle_photo)
    canvas.image_reference_castle = castle_photo  # keep ref

    # Health label
    health_label = tk.Label(window, text=f"Castle HP: {ObjectManager.castle_health}", font=("Helvetica", 12, "bold"))
    health_label.place(x=8, y=8)

    # Keep castle centered if window size ever changes
    def handle_window_resize(event):
        canvas.coords(castle_item_id, event.width // 2, event.height // 2)
        canvas.coords(bg_item_id, 0, 0)  # background stays pinned to top-left
    canvas.bind("<Configure>", handle_window_resize)

    # Install into manager
    ObjectManager.canvas = canvas
    ObjectManager.castle_item_id = castle_item_id
    ObjectManager.castle_photo = castle_photo
    ObjectManager.health_label = health_label

    # Friendly spawns every 1 seconds
    def spawn_foot_soldier():
        if ObjectManager.game_over:
            return
        cx, cy = canvas.coords(castle_item_id)
        spawn_y = cy + (castle_photo.height() // 2) + 5
        FootSoldier(
            canvas=canvas,
            image_path=FOOT_SOLDIER_PATH,
            start_x=int(cx),
            start_y=int(spawn_y),
            event_manager=event_manager,
            pixels_per_second=225.0,
            frame_interval_seconds=1.0 / 60.0,
        )
        event_manager.schedule(1.0, spawn_foot_soldier)

    # Enemy waves every 10 seconds
    wave_state = {"wave": 0}

    def spawn_zealot_wave():
        if ObjectManager.game_over:
            return
        wave_state["wave"] += 1
        wave = wave_state["wave"]
        count = min(1 + wave, 50)

        cw = canvas.winfo_width()
        ch = canvas.winfo_height()

        for _ in range(count):
            side = random.choice(["top", "bottom", "left", "right"])
            if side == "top":
                x = random.randint(0, cw)
                y = -20
            elif side == "bottom":
                x = random.randint(0, cw)
                y = ch + 20
            elif side == "left":
                x = -20
                y = random.randint(0, ch)
            else:
                x = cw + 20
                y = random.randint(0, ch)

            x += random.randint(-10, 10)
            y += random.randint(-10, 10)

            Zealot(
                canvas=canvas,
                image_path=ZEALOT_IMAGE_PATH,
                start_x=int(x),
                start_y=int(y),
                event_manager=event_manager,
                pixels_per_second=90.0,
                frame_interval_seconds=1.0 / 60.0,
            )

        event_manager.schedule(10.0, spawn_zealot_wave)

    # Kick off spawns
    event_manager.schedule(2.0, spawn_foot_soldier)
    event_manager.schedule(6.0, spawn_zealot_wave)

    window.mainloop()


if __name__ == "__main__":
    main()

