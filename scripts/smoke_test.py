"""Headless smoke test: boot Freedoom MAP01, play a scripted route, save media.

Run with:  pixi run smoke
"""
import os
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from doom_core import DoomSession  # noqa: E402

MEDIA = os.path.join(ROOT, "media")
os.makedirs(MEDIA, exist_ok=True)

# (keys held, number of steps); one step = 2 tics ~= 1/17 s of game time
SCRIPT = [
    ([], 10),
    (["KeyW"], 25),
    (["ArrowRight"], 12),
    (["KeyW", "ShiftLeft"], 20),
    (["Space"], 15),
    (["KeyE"], 3),
    (["ArrowLeft"], 25),
    (["KeyW", "ShiftLeft"], 30),
    (["Space", "ArrowRight"], 20),
    (["KeyQ"], 1), ([], 8),
    (["KeyW", "KeyE"], 30),
    (["Space"], 20),
]


def main():
    s = DoomSession()
    s.recording = True
    n, t0 = 0, time.perf_counter()
    for keys, steps in SCRIPT:
        for _ in range(steps):
            out = s.step(keys)
            n += 1
    dt = time.perf_counter() - t0
    shot = os.path.join(MEDIA, "screenshot.png")
    s.screenshot().save(shot)
    written = s.save_recording(os.path.join(MEDIA, "demo.mp4"), os.path.join(MEDIA, "demo.gif"))
    print(f"steps={n} wall={dt:.2f}s -> {n / dt:.0f} steps/s (engine+JPEG, no network)")
    print(f"last HUD: hp={out['health']} armor={out['armor']} ammo={out['ammo']} "
          f"kills={out['kills']} map={out['map']}")
    print("wrote:", shot, *written)
    s.close()


if __name__ == "__main__":
    main()
