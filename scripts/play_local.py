"""Play locally in a native ViZDoom window (spectator mode, engine's own controls).

Run with:  pixi run play  [-- --wad DOOM1.WAD --map E1M1 --skill 4]
The Colab player lives in doom_colab.ipynb; this is for local dev only.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import doom_core as dc  # noqa: E402


def parse_args(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--wad", default=dc.FREEDOOM2, help="IWAD path (default: Freedoom 2)")
    p.add_argument("--map", default="MAP01", help="start map, e.g. MAP01 or E1M1")
    p.add_argument("--skill", type=int, default=3, choices=range(1, 6))
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    game = dc.make_game(args.wad, args.map, args.skill, visible=True, spectator=True)
    game.set_sound_enabled(True)
    doom_map = args.map
    maps = dc.wad_maps(args.wad)
    print("Playing. Close the window or press Ctrl+C to quit.")
    try:
        while True:
            while not game.is_episode_finished():
                game.advance_action()
            if not game.is_player_dead():
                nxt = dc._next_map(doom_map)
                doom_map = nxt if nxt in maps else args.map
                game.set_doom_map(doom_map)
            game.new_episode()
    except (KeyboardInterrupt, Exception) as e:  # window closed -> ViZDoomUnexpectedExitException
        print("Bye:", type(e).__name__)
    finally:
        game.close()


if __name__ == "__main__":
    main()
