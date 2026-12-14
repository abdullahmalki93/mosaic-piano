"""Data integrity checks for Mosaic Piano.

Runs without pygame, SDL or a display, so it works on any CI runner.
Verifies that the samples referenced by the source actually exist, that the
song table is complete, and that every note a song asks for can be played.
"""
from __future__ import annotations

import ast
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
MAIN = ROOT / "src" / "main.py"
NOTES_DIR = ROOT / "assets" / "notes"
EXTRAS_DIR = ROOT / "assets" / "extras"

failures: list[str] = []


def check(condition: bool, message: str) -> None:
    if not condition:
        failures.append(message)


def module_constants() -> dict[str, object]:
    tree = ast.parse(MAIN.read_text(encoding="utf-8"))
    wanted = {"NOTE_COUNT", "SONGS", "EXTRA_NOTES", "PITCH_CLASSES"}
    found: dict[str, object] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if isinstance(target, ast.Name) and target.id in wanted:
                    try:
                        found[target.id] = ast.literal_eval(node.value)
                    except ValueError:
                        pass
    return found


def main() -> int:
    check(MAIN.exists(), "src/main.py is missing")
    if not MAIN.exists():
        print("\n".join(failures))
        return 1

    # The file must at least compile; catches syntax errors before packaging.
    try:
        compile(MAIN.read_text(encoding="utf-8"), str(MAIN), "exec")
    except SyntaxError as exc:
        failures.append(f"src/main.py does not compile: {exc}")

    constants = module_constants()
    note_count = constants.get("NOTE_COUNT")
    songs = constants.get("SONGS")
    extras = constants.get("EXTRA_NOTES")

    check(note_count == 25, f"NOTE_COUNT is {note_count!r}, expected 25")
    check(isinstance(songs, list) and len(songs) == 10, "expected 10 songs")
    check(isinstance(extras, dict) and len(extras) == 6, "expected 6 extra notes")

    notes_json = NOTES_DIR / "notes.json"
    check(notes_json.exists(), "assets/notes/notes.json is missing")
    grid_midis: set[int] = set()
    if notes_json.exists():
        data = json.loads(notes_json.read_text(encoding="utf-8"))
        entries = data.get("notes", [])
        check(len(entries) == 25, f"notes.json lists {len(entries)} notes, expected 25")
        for entry in entries:
            path = NOTES_DIR / entry["file"]
            check(path.exists(), f"missing sample {entry['file']}")
            if path.exists():
                check(path.stat().st_size > 100_000, f"{entry['file']} looks truncated")
            grid_midis.add(int(entry["midi"]))
        check(data.get("sample_rate") == 44100, "sample rate is not 44100")

    extra_midis: set[int] = set()
    if isinstance(extras, dict):
        for midi, value in extras.items():
            filename = value[0] if isinstance(value, (list, tuple)) else str(value)
            check((EXTRAS_DIR / filename).exists(), f"missing extra sample {filename}")
            extra_midis.add(int(midi))

    playable = grid_midis | extra_midis
    if isinstance(songs, list):
        for song in songs:
            steps = song.get("steps", [])
            check(len(steps) == 21, f"{song.get('name')} has {len(steps)} steps")
            for step in steps:
                for midi in step:
                    check(
                        int(midi) in playable,
                        f"{song.get('name')} needs midi {midi}, which has no sample",
                    )

    icon = ROOT / "assets" / "icon.png"
    check(icon.exists(), "assets/icon.png is missing")
    if icon.exists():
        check(icon.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n", "icon.png is not a PNG")

    if failures:
        print("FAILED")
        for item in failures:
            print("  -", item)
        return 1

    print(
        f"OK: {len(grid_midis)} grid notes, {len(extra_midis)} extras, "
        f"{len(songs) if isinstance(songs, list) else 0} songs, all steps playable"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
