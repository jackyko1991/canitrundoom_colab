"""Generate doom_colab.ipynb from doom_core.py + the cells below.

Run with:  pixi run build-nb
Edit game logic in doom_core.py, UI in PLAYER_HTML, then rebuild.
"""
import os
import nbformat as nbf

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("DOOM_REPO", "jackyko1991/canitrundoom_colab")
BRANCH = os.environ.get("DOOM_BRANCH", "main")
COLAB_URL = f"https://colab.research.google.com/github/{REPO}/blob/{BRANCH}/doom_colab.ipynb"
BADGE = f"[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)]({COLAB_URL})"

CORE = open(os.path.join(ROOT, "doom_core.py")).read()

PLAYER_HTML = r"""
<div id="doom-wrap" tabindex="0" style="position:relative;display:inline-block;outline:none;
     background:#000;border:3px solid #7a1c0c;border-radius:6px;max-width:100%;">
  <img id="doom-screen" width="640" height="480"
       style="display:block;max-width:100%;height:auto;image-rendering:pixelated;image-rendering:crisp-edges;"/>
  <div id="doom-overlay" style="position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;
       justify-content:center;background:rgba(0,0,0,.72);color:#eee;font:14px/1.5 monospace;cursor:pointer;text-align:center;">
    <div style="font-size:28px;color:#e33;font-weight:bold;letter-spacing:2px;">CLICK TO PLAY</div>
    <div style="margin-top:10px;">W/S or &uarr;/&darr; move &nbsp; &larr;/&rarr; turn &nbsp; A/D strafe</div>
    <div>Ctrl / Space / F fire &nbsp; E use / open &nbsp; Shift run</div>
    <div>Q / Z next / prev weapon &nbsp; 1&ndash;7 pick weapon</div>
    <div>R record clip on/off &nbsp; Esc pause</div>
  </div>
  <div id="doom-msg" style="position:absolute;top:8px;left:0;right:0;text-align:center;color:#ff4;
       font:bold 15px monospace;text-shadow:1px 1px 0 #000;pointer-events:none;"></div>
</div>
<div id="doom-stats" style="font:12px monospace;color:#888;margin-top:4px;">connecting to the Colab VM&hellip;</div>
<script>
(() => {
  const wrap = document.getElementById('doom-wrap');
  const img = document.getElementById('doom-screen');
  const overlay = document.getElementById('doom-overlay');
  const msg = document.getElementById('doom-msg');
  const stats = document.getElementById('doom-stats');
  const keys = new Set();
  const GAME_KEYS = new Set(['KeyW','KeyA','KeyS','KeyD','KeyE','KeyF','KeyQ','KeyZ','KeyR',
    'ArrowUp','ArrowDown','ArrowLeft','ArrowRight','Space','Enter','Comma','Period',
    'ControlLeft','ControlRight','ShiftLeft','ShiftRight',
    'Digit1','Digit2','Digit3','Digit4','Digit5','Digit6','Digit7']);
  let active = false, rtt = 60, fps = 0, msgTimer = null;

  const setActive = (on) => {
    active = on; overlay.style.display = on ? 'none' : 'flex';
    if (!on) keys.clear(); else wrap.focus();
  };
  overlay.addEventListener('click', () => setActive(true));
  wrap.addEventListener('blur', () => setActive(false));
  wrap.addEventListener('keydown', (e) => {
    if (e.code === 'Escape') { setActive(false); e.preventDefault(); return; }
    if (GAME_KEYS.has(e.code)) { keys.add(e.code); e.preventDefault(); }
  });
  wrap.addEventListener('keyup', (e) => {
    if (GAME_KEYS.has(e.code)) { keys.delete(e.code); e.preventDefault(); }
  });

  const showMsg = (t) => {
    if (!t) return;
    msg.textContent = t; clearTimeout(msgTimer);
    msgTimer = setTimeout(() => msg.textContent = '', 2500);
  };

  async function step(sendKeys) {
    // Doom runs 35 tics/s; advance as many tics as wall time that passed.
    const tics = Math.max(1, Math.min(6, Math.round(rtt / 28.6)));
    const t0 = performance.now();
    const r = await google.colab.kernel.invokeFunction('doom.step', [sendKeys, tics], {});
    const dt = performance.now() - t0;
    rtt = 0.8 * rtt + 0.2 * dt;
    fps = 0.9 * fps + 0.1 * (1000 / Math.max(dt, 1));
    const d = r.data['application/json'];
    img.src = 'data:image/jpeg;base64,' + d.frame;
    showMsg(d.message);
    stats.textContent =
      `${fps.toFixed(1)} fps | round trip ${rtt.toFixed(0)} ms | ${tics} tics/step | ` +
      `${d.map} | kills ${d.kills} | deaths ${d.deaths}` +
      (d.recording ? ` | ● REC ${d.recorded} frames` : (d.recorded ? ` | ${d.recorded} frames recorded` : ''));
  }

  async function loop() {
    while (document.body.contains(wrap)) {
      try {
        if (active) await step(Array.from(keys));
        else await new Promise(res => setTimeout(res, 150));
      } catch (err) {
        stats.textContent = 'Lost the kernel (' + err + '). Re-run the game-server cell, then this one.';
        await new Promise(res => setTimeout(res, 2000));
      }
    }
  }
  step([]).then(loop).catch(err => {
    stats.textContent = 'Could not reach the game: ' + err +
      ' (run the cells above first; this player only works inside Google Colab)';
  });
})();
</script>
"""

cells = []
md = lambda s: cells.append(nbf.v4.new_markdown_cell(s.strip()))
code = lambda s, **meta: cells.append(nbf.v4.new_code_cell(s.strip(), metadata=meta))

md(f"""
# Can it run Doom? Google Colab edition

{BADGE}

**Yes.** This notebook runs a real Doom engine ([ViZDoom](https://github.com/Farama-Foundation/ViZDoom), a ZDoom fork)
**on the Google Colab VM**, headless with no display. Every frame is rendered in the cloud, JPEG-encoded and
streamed into the canvas below. Your key presses travel back to the VM through Colab's kernel bridge.

The game data is **[Freedoom: Phase 2](https://freedoom.github.io/)**, a free, Doom II-compatible IWAD.
You can also load your own `DOOM1.WAD`/`DOOM2.WAD` (see the last cell).

### How to play
1. **Runtime → Run all** (the free CPU runtime is fine; a GPU isn't needed).
2. Scroll to **Play!** and click the screen.
3. Frame rate depends on your round trip to the Colab VM (about 6 fps at 200 ms; more on a closer connection). There's no sound.
""")

md("## 1. Install the engine")
code("""
%pip install -q vizdoom imageio imageio-ffmpeg

import platform, subprocess, vizdoom
cpu = subprocess.run("lscpu | grep 'Model name' | head -1 | cut -d: -f2", shell=True,
                     capture_output=True, text=True).stdout.strip() or platform.processor()
mem_gb = int(open('/proc/meminfo').readline().split()[1]) / 1024**2 if platform.system() == 'Linux' else float('nan')
print(f"ViZDoom {vizdoom.__version__} | Python {platform.python_version()} | {platform.system()} {platform.machine()}")
print(f"CPU: {cpu} x{__import__('os').cpu_count()} | RAM: {mem_gb:.1f} GB")
""")

md("## 2. The game core\nHeadless ViZDoom session plus key mapping. Identical to `doom_core.py` in the repo.")
code("%%writefile doom_core.py\n" + CORE)

md("## 3. Proof: does it boot?\nRun 50 steps of nothing, then grab a frame straight from the VM's framebuffer.")
code("""
import importlib, doom_core
importlib.reload(doom_core)
from PIL import Image
from IPython.display import display

try:
    session.close()
except NameError:
    pass
session = doom_core.DoomSession()
for _ in range(50):
    session.step([])
display(session.screenshot().resize((640, 480), Image.NEAREST))
print("It runs Doom.")
""")

md("## 4. Game server\nThis exposes `session.step(keys, tics)` to the browser as the `doom.step` callback.")
code("""
from IPython.display import JSON
try:
    from google.colab import output
    output.register_callback('doom.step', lambda keys, tics=2: JSON(session.step(keys, tics)))
    print("doom.step callback registered. Scroll down and click the screen.")
except ImportError:
    print("Not in Colab: the in-notebook player needs google.colab. Locally, use `pixi run play`.")
""", tags=["colab-only"])

md("## 5. Play!\nClick the screen. **Esc** pauses and **R** toggles recording a clip.")
code("from IPython.display import HTML\nHTML(r'''" + PLAYER_HTML + "''')", tags=["colab-only"])

md("## 6. Save your clip\nPress **R** while playing to start and stop recording. Then run this cell to get an MP4 and a GIF.")
code("""
from IPython.display import Video, display
paths = session.save_recording('doom_colab.mp4', 'doom_colab.gif')
if not paths:
    print("Nothing recorded yet: press R while playing.")
else:
    print("Saved:", paths, f"({len(session.recorded)} frames)")
    display(Video('doom_colab.mp4', embed=True, width=640))
    try:
        from google.colab import files
        for p in paths:
            files.download(p)
    except ImportError:
        pass
""")

md("""
## 7. (Optional) Use your own WAD
Upload `DOOM1.WAD` (shareware), `DOOM.WAD` or `DOOM2.WAD`. Doom 1 maps are named `E1M1`; Doom II maps are `MAP01`.
After it loads, re-run **5. Play!**.
""")
code("""
USE_OWN_WAD = False  # set to True and run

if USE_OWN_WAD:
    from google.colab import files
    up = files.upload()
    wad = next(iter(up))
    first_map = 'MAP01' if 'DOOM2' in wad.upper() else 'E1M1'
    session.close()
    session = doom_core.DoomSession(wad=wad, doom_map=first_map)
    session.step([])
    print(f"Loaded {wad} at {first_map}. Re-run the Play! cell.")
""", tags=["colab-only"])

md("""
---
**How it works:** ViZDoom renders 320×240 frames into RAM on the Colab VM. Each browser request
calls `google.colab.kernel.invokeFunction('doom.step', [keys, tics])`, which advances the game by `tics`
(Doom runs at 35 tics/s; tics are sized to the measured round trip so game time keeps up with real time)
and returns a JPEG. No VNC, no tunnels, no X server.
""")

for i, c in enumerate(cells):
    c.id = f"cell-{i:02d}"  # deterministic so rebuilds are diff-free
nb = nbf.v4.new_notebook(cells=cells)
nb.metadata.update({
    "colab": {"provenance": [], "name": "doom_colab.ipynb"},
    "kernelspec": {"name": "python3", "display_name": "Python 3"},
    "language_info": {"name": "python"},
})
out = os.path.join(ROOT, "doom_colab.ipynb")
nbf.write(nb, out)
print("wrote", out, "|", COLAB_URL)
