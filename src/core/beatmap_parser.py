"""
Beatmap Parser and Archive Extractor.
Processes dragged-and-dropped `.osz` archives, extracts audio/images, and decodes
standard `osu!mania` files into a clean JSON structure consumed by the rhythm engine.
"""
import json
import zipfile
import os
import shutil
from typing import Dict, List, Any, Generator

from src.utilities.constants import BEATMAPS_DIR, SONGS_DIR


def process_new_beatmaps() -> None:
    """
    Silently processes any .osz files sitting in BEATMAPS_DIR at startup.
    Reuses process_dropped_files() but silently consumes the status generator.
    """
    os.makedirs(BEATMAPS_DIR, exist_ok=True)
    existing = [
        os.path.join(BEATMAPS_DIR, f)
        for f in os.listdir(BEATMAPS_DIR)
        if f.endswith(".osz")
    ]
    for _ in process_dropped_files(existing):
        pass


def process_dropped_files(file_paths: List[str]) -> Generator[str, None, None]:
    """
    Processes a list of .osz file paths one step at a time.
    Yields human-readable status strings suitable for live UI rendering.
    """
    os.makedirs(BEATMAPS_DIR, exist_ok=True)
    os.makedirs(SONGS_DIR, exist_ok=True)

    for path in file_paths:
        filename = os.path.basename(path)

        if not filename.endswith(".osz"):
            yield f"[SKIP] '{filename}' — not a valid .osz archive."
            continue

        yield f"[ >> ] {filename}"

        # Copy to the managed beatmaps directory if dragged externally
        dest_path = os.path.join(BEATMAPS_DIR, filename)
        if os.path.abspath(path) != os.path.abspath(dest_path):
            try:
                shutil.copy2(path, dest_path)
                yield "       Copied to beatmaps directory."
            except OSError as e:
                yield f"[ERR]  Copy failed: {e}"
                continue

        song_name = filename[:-4]
        song_folder = os.path.join(SONGS_DIR, song_name)

        if os.path.exists(song_folder):
            yield f"[WARN] Overwriting '{song_name}' to recalculate difficulty..."
            shutil.rmtree(song_folder, ignore_errors=True)

        os.makedirs(song_folder)

        try:
            with zipfile.ZipFile(dest_path, "r") as archive:
                osu_files = [f for f in archive.namelist() if f.endswith(".osu")]
                audio_files = [f for f in archive.namelist() if f.lower().endswith((".mp3", ".ogg"))]
                all_files = archive.namelist()

                if not osu_files:
                    yield "[ERR]  No .osu difficulty files found inside archive."
                    shutil.rmtree(song_folder, ignore_errors=True)
                    continue

                # Extract primary audio track
                if audio_files:
                    target_audio = audio_files[0]
                    _, ext = os.path.splitext(target_audio)
                    output_audio = os.path.join(song_folder, f"audio{ext}")
                    with archive.open(target_audio) as src, open(output_audio, "wb") as tgt:
                        tgt.write(src.read())
                    yield f"       Audio extracted: '{os.path.basename(target_audio)}'"
                else:
                    yield "[WARN] No audio file found — song will be silent."

                bg_extracted = False
                diff_count = 0

                # Parse each difficulty format
                for osu_file in osu_files:
                    with archive.open(osu_file) as osu_data:
                        lines = osu_data.read().decode("utf-8", errors="replace").splitlines()

                    # Extract the background image strictly from the first valid .osu chart
                    if not bg_extracted:
                        in_events = False
                        for line in lines:
                            ls = line.strip()
                            if ls == "[Events]":
                                in_events = True
                            elif ls.startswith("["):
                                in_events = False
                            elif in_events and ls.startswith("0,"):
                                parts = ls.split(",")
                                if len(parts) >= 3:
                                    bg_filename = parts[2].strip('"')
                                    target_bg = next(
                                        (img for img in all_files if img.lower() == bg_filename.lower()), None
                                    )
                                    if target_bg:
                                        _, bg_ext = os.path.splitext(target_bg)
                                        out_bg = os.path.join(song_folder, f"background{bg_ext}")
                                        with archive.open(target_bg) as bg_src, open(out_bg, "wb") as bg_tgt:
                                            bg_tgt.write(bg_src.read())
                                        bg_extracted = True
                                break

                    chart_data = parse_osu_lines(lines)
                    diff_name = chart_data["metadata"].get("Version", "Normal")
                    yield f"       Parsed difficulty: [{diff_name}]"
                    diff_count += 1

                    # Save decoded chart to JSON
                    safe_name = osu_file.replace("/", "_").replace("\\", "_") + ".json"
                    out_json = os.path.join(song_folder, safe_name)
                    with open(out_json, "w") as json_file:
                        json.dump(chart_data, json_file, indent=4)

            # Cleanup successful archive
            os.remove(dest_path)
            noun = "difficulty" if diff_count == 1 else "difficulties"
            yield f"[DONE] '{song_name}' — {diff_count} {noun} imported successfully."

        except zipfile.BadZipFile:
            yield f"[ERR]  '{filename}' is corrupt or not a valid zip archive."
            shutil.rmtree(song_folder, ignore_errors=True)
        except Exception as e:
            yield f"[ERR]  Unexpected error on '{filename}': {e}"
            shutil.rmtree(song_folder, ignore_errors=True)

    # Final cleanup of any stray files left in BEATMAPS_DIR
    if os.path.exists(BEATMAPS_DIR):
        for filename in os.listdir(BEATMAPS_DIR):
            if filename.endswith((".osz", ".osu")):
                try:
                    os.remove(os.path.join(BEATMAPS_DIR, filename))
                except OSError:
                    pass


def calculate_fallback_star_rating(notes: List[Dict[str, Any]]) -> float:
    """
    Calculates an osu!mania-style Star Rating using a robust Strain algorithm.
    Groups dense notes/chords to prevent rating explosion on troll/LN maps.
    """
    if len(notes) < 2:
        return 0.0

    try:
        SECTION_LENGTH = 0.4
        STRAIN_DECAY_BASE = 0.125
        DECAY_WEIGHT = 0.9

        # Increased scaling factor since chords no longer falsely inflate the strain
        STAR_SCALING_FACTOR = 0.05565

        # 1. Group notes into 10ms windows (0.01s)
        # This completely prevents "chord explosion" from notes placed at the same millisecond.
        grouped_notes = {}
        for note in notes:
            window = int(note["time"] * 100) / 100.0
            if window not in grouped_notes:
                grouped_notes[window] = 0
            grouped_notes[window] += 1

        sorted_times = sorted(grouped_notes.keys())

        highest_strains = []
        current_section_end = SECTION_LENGTH
        current_section_max = 0.0
        current_strain = 1.0
        last_time = sorted_times[0]

        # 2. Iterate through the time windows
        for t in sorted_times[1:]:
            time_delta = max(0.0, float(t - last_time))

            # Move to next 400ms section if time has passed
            while t > current_section_end:
                highest_strains.append(current_section_max)
                current_section_end += SECTION_LENGTH
                current_section_max = 0.0  # Strain keeps rolling, but the section max resets

            # Decay existing strain over the time gap
            current_strain *= (STRAIN_DECAY_BASE ** time_delta)

            # Add new strain based on chord size
            # A single note adds 1.0. Each additional note in the chord adds 0.25.
            chord_size = grouped_notes[t]
            addition = 1.0 + (chord_size - 1) * 0.25
            current_strain += addition

            current_section_max = max(current_section_max, current_strain)
            last_time = t

        # Catch the final section
        highest_strains.append(current_section_max)

        # 3. Sort all sections from hardest to easiest
        highest_strains.sort(reverse=True)

        difficulty_value = 0.0
        weight = 1.0

        # 4. Weighted sum (hardest parts of the song matter most)
        for strain in highest_strains:
            difficulty_value += strain * weight
            weight *= DECAY_WEIGHT

        # 5. Final output
        star_rating = difficulty_value * STAR_SCALING_FACTOR
        return round(star_rating, 2)

    except Exception:
        return 0.0


def parse_osu_lines(lines: List[str], keys: int = 4) -> Dict[str, Any]:
    """Decodes standard .osu text lines into YAGRP's internal JSON dictionary format."""
    in_general = in_metadata = timing_points_start = hit_objects_start = False

    notes: List[Dict[str, Any]] = []
    sv_points: List[Dict[str, Any]] = []
    metadata: Dict[str, Any] = {
        "Title": "Unknown Title",
        "Artist": "Unknown Artist",
        "Version": "Normal",
        "PreviewTime": 30000,
        "StarRating": 0.0,
    }

    for line in lines:
        line = line.strip()
        if not line:
            continue

        if line == "[General]":
            in_general, in_metadata, timing_points_start, hit_objects_start = True, False, False, False
            continue
        elif line == "[Metadata]":
            in_metadata, in_general, timing_points_start, hit_objects_start = True, False, False, False
            continue
        elif line == "[TimingPoints]":
            timing_points_start, in_general, in_metadata, hit_objects_start = True, False, False, False
            continue
        elif line == "[HitObjects]":
            hit_objects_start, timing_points_start, in_general, in_metadata = True, False, False, False
            continue
        elif line.startswith("["):
            in_general = in_metadata = timing_points_start = hit_objects_start = False
            continue

        if in_general and line.startswith("PreviewTime:"):
            try:
                metadata["PreviewTime"] = int(line[12:].strip())
            except ValueError:
                pass

        if in_metadata:
            if line.startswith("Title:"):
                metadata["Title"] = line[6:].strip()
            elif line.startswith("Artist:"):
                metadata["Artist"] = line[7:].strip()
            elif line.startswith("Version:"):
                metadata["Version"] = line[8:].strip()
            elif line.startswith("StarRating:"):
                try:
                    metadata["StarRating"] = round(float(line[11:].strip()), 2)
                except ValueError:
                    pass

        if timing_points_start:
            parts = line.split(",")
            if len(parts) >= 7:
                tp_time_ms = float(parts[0])
                val = float(parts[1])
                uninherited = int(parts[6])

                if uninherited == 1:
                    sv_points.append({"time": tp_time_ms / 1000.0, "multiplier": 1.0})
                elif uninherited == 0 and val < 0:
                    multiplier = -100.0 / val
                    sv_points.append({"time": tp_time_ms / 1000.0, "multiplier": round(multiplier, 3)})

        if hit_objects_start:
            parts = line.split(",")
            if len(parts) < 5:
                continue

            x = int(parts[0])
            obj_time_ms = int(parts[2])
            obj_type = int(parts[3])

            # Pure integer math to satisfy strict linters
            lane_width = 512 // keys
            lane = max(0, min(keys - 1, x // lane_width))

            start_time = obj_time_ms / 1000.0
            duration = 0.0

            if obj_type & 128:
                try:
                    end_time_ms = int(parts[5].split(":")[0])
                    duration = (end_time_ms - obj_time_ms) / 1000.0
                except Exception:
                    pass

            notes.append({"time": start_time, "lane": lane, "duration": round(duration, 3)})

    if not sv_points:
        sv_points.append({"time": 0.0, "multiplier": 1.0})
    else:
        sv_points.sort(key=lambda pt: pt["time"])
        if sv_points[0]["time"] > 0.0:
            sv_points.insert(0, {"time": 0.0, "multiplier": 1.0})

    notes.sort(key=lambda n: n["time"])

    # Fallback to strain calculation if no custom StarRating was found in the metadata
    if notes:
        metadata["StarRating"] = calculate_fallback_star_rating(notes)
        print(f"Calculated accurate stars: {metadata['StarRating']}* for [{metadata.get('Version', 'Unknown')}]")

    return {"metadata": metadata, "notes": notes, "sv_points": sv_points}