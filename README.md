# Can it run Doom? Google Colab edition

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/jackyko1991/canitrundoom_colab/blob/main/doom_colab.ipynb)
[![tests](https://github.com/jackyko1991/canitrundoom_colab/actions/workflows/tests.yml/badge.svg)](https://github.com/jackyko1991/canitrundoom_colab/actions/workflows/tests.yml)

**Yes, Google Colab runs Doom.** You can play it in a notebook cell with your keyboard.

![Doom running in a Google Colab notebook](media/colab_screenshot.png)

The engine runs **on the Colab virtual machine**, headless. It isn't a WebAssembly port running in your browser.
Frames are rendered in the cloud and streamed into the notebook, and your key presses are sent back.

## Play it

1. Click **Open in Colab** above.
2. **Runtime → Run all.** The free CPU runtime is enough.
3. Scroll to **5. Play!** and click the screen.

| Action | Keys |
|---|---|
| Move | `W` `S` / `↑` `↓` |
| Turn | `←` `→` |
| Strafe | `A` `D` / `,` `.` |
| Fire | `Ctrl` / `Space` / `F` |
| Use / open doors | `E` / `Enter` |
| Run | `Shift` |
| Weapons | `Q` / `Z` next / prev, `1`–`7` |
| Record a clip | `R` (save it with cell 6) |
| Pause | `Esc` |

Frame rate depends on the round trip between your browser and the Colab VM: about 6 fps at a 211 ms round trip in our test, more on a closer connection. Game speed adapts to stay close to real time. There's no sound.

## How it works

```
Browser (Colab output cell)                     Colab VM (Python kernel)
 <img> + keydown/keyup on a focused div ──────►  google.colab.kernel.invokeFunction('doom.step', [keys, tics])
                                                   └─ ViZDoom: make_action(buttons, tics)   (headless, no X server)
 draw frame, measure round trip       ◄──────    screen_buffer 320×240 → JPEG → base64
```

- **Engine:** [ViZDoom](https://github.com/Farama-Foundation/ViZDoom), a ZDoom fork with a Python API, rendering into RAM.
- **Game data:** [Freedoom: Phase 2](https://freedoom.github.io/), a free Doom II-compatible IWAD shipped with ViZDoom.
  You can upload your own `DOOM1.WAD`/`DOOM2.WAD` in the notebook's last cell.
- **Real-time pacing:** Doom runs at 35 tics/s. The browser measures each round trip and asks for
  `round(rtt / 28.6 ms)` tics per step (1–6), so game time keeps up with wall time on slow links.
- **Levels:** dying restarts the map. Reaching the exit warps to the next map in the WAD, read from the WAD's lump directory.
- No VNC, SSH or tunnels are needed, so it stays within Colab's free-tier rules.

## Repo layout

| Path | What |
|---|---|
| `doom_colab.ipynb` | The notebook. **Generated**, so don't edit it by hand |
| `doom_core.py` | Game session, key mapping, recording. Inlined into the notebook |
| `scripts/build_notebook.py` | Builds the notebook from `doom_core.py` and the player HTML/JS |
| `scripts/smoke_test.py` | Headless scripted run that writes `media/screenshot.png`, `demo.mp4` and `demo.gif` |
| `scripts/play_local.py` | Plays locally in a native ViZDoom window |
| `tests/` | pytest suite: core logic, notebook consistency, notebook execution |

## Local development

Uses [pixi](https://pixi.sh) for the environment. It needs macOS 15+ on Apple silicon, or Linux x86-64 with glibc 2.28+, because those are the platforms ViZDoom has wheels for.

```bash
pixi install
pixi run test       # pytest (also executes the notebook outside Colab)
pixi run smoke      # headless run → media/
pixi run play       # native window; add: -- --wad DOOM1.WAD --map E1M1
pixi run build-nb   # regenerate doom_colab.ipynb after changing doom_core.py or the player
pixi run lab        # open the notebook in JupyterLab
```

Development is test-first. Write a failing test in `tests/`, make it pass, then `pixi run build-nb`.
`tests/test_notebook.py` fails if the committed notebook is out of date with `doom_core.py`.

The in-notebook player needs `google.colab`, so it only works in Colab. Every other cell also runs in plain Jupyter.

## Credits

[id Software](https://github.com/id-Software/DOOM) for Doom, the [ViZDoom](https://github.com/Farama-Foundation/ViZDoom) team,
and the [Freedoom](https://freedoom.github.io/) project.
