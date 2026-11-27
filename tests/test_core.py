import base64
import io

import pytest
import vizdoom as vzd
from PIL import Image

import doom_core as dc


def idx(button):
    return dc.BUTTONS.index(button)


# --- key mapping -----------------------------------------------------------

def test_every_mapped_button_is_available():
    for buttons in dc.KEYMAP.values():
        for b in buttons:
            assert b in dc.BUTTONS


def test_held_movement_keys_press_buttons_every_frame(session):
    for _ in range(3):
        a = session.keys_to_action(["KeyW", "ArrowLeft"])
        assert a[idx(vzd.Button.MOVE_FORWARD)] == 1
        assert a[idx(vzd.Button.TURN_LEFT)] == 1
        assert sum(a) == 2


def test_unknown_keys_are_ignored(session):
    assert sum(session.keys_to_action(["KeyX", "F13"])) == 0


def test_weapon_switch_fires_once_per_press(session):
    nxt = idx(vzd.Button.SELECT_NEXT_WEAPON)
    assert session.keys_to_action(["KeyQ"])[nxt] == 1
    assert session.keys_to_action(["KeyQ"])[nxt] == 0  # still held
    session.keys_to_action([])                          # released
    assert session.keys_to_action(["KeyQ"])[nxt] == 1   # pressed again


def test_r_toggles_recording_on_press_edge(session):
    assert not session.recording
    session.keys_to_action(["KeyR"])
    assert session.recording
    session.keys_to_action(["KeyR"])  # held: no toggle
    assert session.recording
    session.keys_to_action([])
    session.keys_to_action(["KeyR"])
    assert not session.recording


# --- stepping ---------------------------------------------------------------

def test_step_returns_jpeg_frame_and_hud(session):
    out = session.step([])
    img = Image.open(io.BytesIO(base64.b64decode(out["frame"])))
    assert img.format == "JPEG" and img.size == (320, 240)
    assert out["health"] == 100 and out["map"] == "MAP01"
    for k in ("armor", "ammo", "kills", "deaths", "message", "recording", "recorded"):
        assert k in out


@pytest.mark.parametrize("asked, expected", [(None, 2), (0, 1), (1, 1), (4, 4), (99, 6)])
def test_tics_are_clamped(session, asked, expected):
    t0 = session.game.get_episode_time()
    session.step([], asked)
    assert session.game.get_episode_time() - t0 == expected


def test_moving_changes_the_picture(session):
    before = session.step([])["frame"]
    for _ in range(15):
        after = session.step(["KeyW", "ArrowRight"])["frame"]
    assert after != before


def test_death_restarts_same_map(session):
    session.step([])
    session.game.send_game_command("kill")
    out = session.step([])
    out = session.step([]) if out["deaths"] == 0 else out
    assert out["deaths"] == 1
    assert out["map"] == "MAP01"
    assert "died" in out["message"]
    assert out["health"] == 100


def test_finishing_a_level_warps_to_next(session):
    session.step([])
    session._handle_episode_end()  # alive at episode end == exit reached
    assert session.map == "MAP02"
    assert session.step([])["map"] == "MAP02"


@pytest.mark.parametrize("name, nxt", [("MAP01", "MAP02"), ("MAP09", "MAP10"), ("MAP32", "MAP01"),
                                       ("E1M1", "E1M2"), ("E1M8", "E2M1"), ("E4M8", "E1M1"),
                                       ("weird", "weird")])
def test_next_map(name, nxt):
    assert dc._next_map(name) == nxt


# --- recording --------------------------------------------------------------

def test_recording_writes_mp4_and_gif(session, tmp_path):
    assert session.save_recording(str(tmp_path / "a.mp4")) == []  # nothing yet
    session.recording = True
    for _ in range(12):
        session.step(["KeyW"])
    assert len(session.recorded) == 12
    mp4, gif = tmp_path / "a.mp4", tmp_path / "a.gif"
    assert session.save_recording(str(mp4), str(gif)) == [str(mp4), str(gif)]
    assert mp4.stat().st_size > 1000
    g = Image.open(gif)
    assert g.n_frames == 6 and g.width == 256


def test_recording_is_capped(tmp_path):
    s = dc.DoomSession(max_recorded_frames=5)
    s.recording = True
    for _ in range(10):
        s.step([])
    assert len(s.recorded) == 5
    s.close()


def test_wad_maps_lists_levels_in_the_wad():
    maps2 = dc.wad_maps(dc.FREEDOOM2)
    assert "MAP01" in maps2 and "MAP32" in maps2 and "MAP99" not in maps2
    maps1 = dc.wad_maps(dc.FREEDOOM1)
    assert "E1M1" in maps1 and "MAP01" not in maps1


def test_wad_maps_rejects_non_wads(tmp_path):
    bad = tmp_path / "x.wad"
    bad.write_bytes(b"NOPE" + b"\0" * 20)
    with pytest.raises(ValueError):
        dc.wad_maps(str(bad))


@pytest.mark.timeout(30)
def test_missing_next_map_falls_back_to_start(session, monkeypatch):
    # e.g. shareware DOOM1.WAD has no E2M1. ViZDoom *hangs* on a missing map,
    # so the session must check the WAD directory before warping.
    monkeypatch.setattr(dc, "_next_map", lambda name: "MAP99")
    session.step([])
    session._handle_episode_end()
    out = session.step([])
    assert out["map"] == "MAP01" and out["health"] == 100
