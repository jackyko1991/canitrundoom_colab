"""Headless Doom session built on ViZDoom.

Single source of truth for the game logic. `scripts/build_notebook.py` inlines
this file into `doom_colab.ipynb`, so the notebook stays self-contained.
"""
import base64
import io
import os
import re

import numpy as np
import vizdoom as vzd
from PIL import Image

VIZDOOM_DIR = os.path.dirname(vzd.__file__)
FREEDOOM2 = os.path.join(VIZDOOM_DIR, "freedoom2.wad")
FREEDOOM1 = os.path.join(VIZDOOM_DIR, "freedoom1.wad")

_MAP_RE = re.compile(r"MAP\d\d|E\dM\d")


def wad_maps(path):
    """Map names (MAP01, E1M1, ...) present in a WAD, read from its lump directory."""
    import struct
    with open(path, "rb") as f:
        header = f.read(12)
        if len(header) < 12 or header[:4] not in (b"IWAD", b"PWAD"):
            raise ValueError(f"{path} is not a Doom WAD")
        numlumps, dir_ofs = struct.unpack("<ii", header[4:])
        f.seek(dir_ofs)
        directory = f.read(16 * numlumps)
    names = (directory[i + 8:i + 16].rstrip(b"\0").decode("ascii", "replace").upper()
             for i in range(0, len(directory), 16))
    return {n for n in names if _MAP_RE.fullmatch(n)}

# Order matters: index in this list == index in the action vector.
BUTTONS = [
    vzd.Button.MOVE_FORWARD,
    vzd.Button.MOVE_BACKWARD,
    vzd.Button.TURN_LEFT,
    vzd.Button.TURN_RIGHT,
    vzd.Button.MOVE_LEFT,
    vzd.Button.MOVE_RIGHT,
    vzd.Button.ATTACK,
    vzd.Button.USE,
    vzd.Button.SPEED,
    vzd.Button.SELECT_NEXT_WEAPON,
    vzd.Button.SELECT_PREV_WEAPON,
] + [getattr(vzd.Button, f"SELECT_WEAPON{i}") for i in range(1, 8)]
_IDX = {b: i for i, b in enumerate(BUTTONS)}

# Browser KeyboardEvent.code -> buttons it presses
KEYMAP = {
    "KeyW": [vzd.Button.MOVE_FORWARD],
    "ArrowUp": [vzd.Button.MOVE_FORWARD],
    "KeyS": [vzd.Button.MOVE_BACKWARD],
    "ArrowDown": [vzd.Button.MOVE_BACKWARD],
    "ArrowLeft": [vzd.Button.TURN_LEFT],
    "ArrowRight": [vzd.Button.TURN_RIGHT],
    "KeyA": [vzd.Button.MOVE_LEFT],
    "KeyD": [vzd.Button.MOVE_RIGHT],
    "Comma": [vzd.Button.MOVE_LEFT],
    "Period": [vzd.Button.MOVE_RIGHT],
    "ControlLeft": [vzd.Button.ATTACK],
    "ControlRight": [vzd.Button.ATTACK],
    "Space": [vzd.Button.ATTACK],
    "KeyF": [vzd.Button.ATTACK],
    "KeyE": [vzd.Button.USE],
    "Enter": [vzd.Button.USE],
    "ShiftLeft": [vzd.Button.SPEED],
    "ShiftRight": [vzd.Button.SPEED],
    "KeyQ": [vzd.Button.SELECT_NEXT_WEAPON],
    "KeyZ": [vzd.Button.SELECT_PREV_WEAPON],
    **{f"Digit{i}": [getattr(vzd.Button, f"SELECT_WEAPON{i}")] for i in range(1, 8)},
}
# Buttons that should fire once per key press, not every frame while held.
EDGE_TRIGGERED = {vzd.Button.SELECT_NEXT_WEAPON, vzd.Button.SELECT_PREV_WEAPON} | {
    getattr(vzd.Button, f"SELECT_WEAPON{i}") for i in range(1, 8)
}

HUD_VARS = [
    vzd.GameVariable.HEALTH,
    vzd.GameVariable.ARMOR,
    vzd.GameVariable.SELECTED_WEAPON_AMMO,
    vzd.GameVariable.KILLCOUNT,
]


def make_game(wad=FREEDOOM2, doom_map="MAP01", skill=3, visible=False, spectator=False):
    """Create and init a full-game (not scenario) DoomGame."""
    game = vzd.DoomGame()
    game.set_doom_game_path(wad)
    game.set_doom_map(doom_map)
    game.set_doom_skill(skill)
    game.set_screen_resolution(vzd.ScreenResolution.RES_320X240)
    game.set_screen_format(vzd.ScreenFormat.RGB24)
    game.set_render_hud(True)
    game.set_render_minimal_hud(False)
    game.set_render_weapon(True)
    game.set_render_crosshair(False)
    game.set_render_decals(True)
    game.set_render_particles(True)
    game.set_render_messages(True)
    game.set_render_corpses(True)
    game.set_render_screen_flashes(True)
    game.set_episode_timeout(0)  # play as long as you like
    game.set_available_buttons(BUTTONS)
    game.set_available_game_variables(HUD_VARS)
    game.set_window_visible(visible)
    game.set_sound_enabled(False)
    game.set_mode(vzd.Mode.SPECTATOR if spectator else vzd.Mode.PLAYER)
    game.init()
    return game


def encode_jpeg(frame, quality=70):
    buf = io.BytesIO()
    Image.fromarray(frame).save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def _next_map(name):
    """MAP01..MAP32 (Doom II / Freedoom2) or E1M1..E4M8 (Doom / Freedoom1)."""
    m = re.fullmatch(r"MAP(\d\d)", name.upper())
    if m:
        n = int(m.group(1)) + 1
        return f"MAP{n:02d}" if n <= 32 else "MAP01"
    m = re.fullmatch(r"E(\d)M(\d)", name.upper())
    if m:
        e, n = int(m.group(1)), int(m.group(2))
        if n < 8:
            return f"E{e}M{n + 1}"
        return f"E{e + 1}M1" if e < 4 else "E1M1"
    return name


class DoomSession:
    """One running game. `step(keys)` advances it and returns a JPEG frame."""

    def __init__(self, wad=FREEDOOM2, doom_map="MAP01", skill=3, tics_per_step=2,
                 jpeg_quality=70, max_recorded_frames=3000):
        self.wad, self.map, self.skill = wad, doom_map, skill
        self.start_map = doom_map
        self.maps = wad_maps(wad)
        self.tics_per_step = tics_per_step
        self.jpeg_quality = jpeg_quality
        self.game = make_game(wad, doom_map, skill)
        self.prev_keys = set()
        self.recording = False
        self.recorded = []  # JPEG bytes, cheap on RAM
        self.max_recorded_frames = max_recorded_frames
        self.last_frame = None
        self.deaths = 0
        self.message = ""

    # -- input --------------------------------------------------------------
    def keys_to_action(self, keys):
        keys = set(keys or [])
        if "KeyR" in keys and "KeyR" not in self.prev_keys:
            self.recording = not self.recording
            self.message = "Recording ON" if self.recording else f"Recording OFF ({len(self.recorded)} frames)"
        action = [0] * len(BUTTONS)
        for k in keys:
            for b in KEYMAP.get(k, []):
                if b in EDGE_TRIGGERED and k in self.prev_keys:
                    continue
                action[_IDX[b]] = 1
        self.prev_keys = keys
        return action

    # -- game loop ----------------------------------------------------------
    def _handle_episode_end(self):
        if self.game.is_player_dead():
            self.deaths += 1
            self.message = f"You died ({self.deaths}). Restarting {self.map}..."
        else:
            self.map = _next_map(self.map)
            if self.map not in self.maps:  # e.g. shareware has no E2M1; ViZDoom would hang
                self.map = self.start_map
            self.message = f"Level complete! Warping to {self.map}"
            self.game.set_doom_map(self.map)
        self.game.new_episode()

    def step(self, keys=(), tics=None):
        """Advance the game by `tics` (default tics_per_step) and return a JSON-friendly dict.

        Doom runs at 35 tics/s. The browser passes tics ~= round-trip-time / 28.6 ms so
        game time keeps pace with wall time however slow the connection is.
        """
        tics = max(1, min(int(self.tics_per_step if tics is None else tics), 6))
        if self.game.is_episode_finished() or self.game.is_player_dead():
            self._handle_episode_end()
        self.game.make_action(self.keys_to_action(keys), tics)
        if self.game.is_episode_finished() or self.game.is_player_dead():
            self._handle_episode_end()

        state = self.game.get_state()
        if state is not None:
            self.last_frame = state.screen_buffer
            hp, armor, ammo, kills = (int(v) for v in state.game_variables)
        else:
            hp = armor = ammo = kills = 0
        jpg = encode_jpeg(self.last_frame, self.jpeg_quality)
        if self.recording and len(self.recorded) < self.max_recorded_frames:
            self.recorded.append(jpg)
        msg, self.message = self.message, ""
        return {
            "frame": base64.b64encode(jpg).decode("ascii"),
            "health": hp, "armor": armor, "ammo": ammo, "kills": kills,
            "map": self.map, "deaths": self.deaths, "message": msg,
            "recording": self.recording, "recorded": len(self.recorded),
        }

    def screenshot(self):
        return Image.fromarray(self.last_frame) if self.last_frame is not None else None

    # -- recording ----------------------------------------------------------
    def save_recording(self, path_mp4=None, path_gif=None, fps=17, gif_every=2, gif_width=256):
        """Write recorded frames to MP4 and/or GIF. Returns list of written paths."""
        import imageio.v2 as imageio

        if not self.recorded:
            return []
        frames = [np.asarray(Image.open(io.BytesIO(b)).convert("RGB")) for b in self.recorded]
        out = []
        if path_mp4:
            imageio.mimsave(path_mp4, frames, fps=fps, macro_block_size=8)
            out.append(path_mp4)
        if path_gif:
            small = []
            for f in frames[::gif_every]:
                im = Image.fromarray(f)
                if im.width != gif_width:
                    im = im.resize((gif_width, int(im.height * gif_width / im.width)))
                small.append(im)
            small = [im.quantize(colors=96, dither=Image.Dither.NONE) for im in small]
            small[0].save(path_gif, save_all=True, append_images=small[1:],
                          duration=int(1000 * gif_every / fps), loop=0, optimize=True)
            out.append(path_gif)
        return out

    def close(self):
        self.game.close()
