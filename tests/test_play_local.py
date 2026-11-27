"""`pixi run play`: native window play for local dev (written test-first)."""
import importlib.util
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load():
    spec = importlib.util.spec_from_file_location("play_local", os.path.join(ROOT, "scripts", "play_local.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_parse_args_defaults():
    args = load().parse_args([])
    assert args.map == "MAP01" and args.skill == 3 and args.wad.endswith("freedoom2.wad")


def test_parse_args_custom():
    args = load().parse_args(["--wad", "DOOM1.WAD", "--map", "E1M1", "--skill", "4"])
    assert (args.wad, args.map, args.skill) == ("DOOM1.WAD", "E1M1", 4)


def test_spectator_game_can_be_created_headless():
    # the play script uses spectator mode; make sure the core supports it
    import doom_core as dc
    g = dc.make_game(spectator=True, visible=False)
    g.advance_action(1)
    assert g.get_state() is not None
    g.close()
