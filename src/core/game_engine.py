"""
Core Rhythm Engine.
Handles active gameplay parsing, input detection, scrolling math (Scroll Velocity integrals),
scoring matrices, and optimized frame-by-frame rendering.
"""
import os
import math
import json
import bisect
import pygame
from typing import Dict, Any, Optional, List

from src.utilities.constants import (
    WIDTH, HEIGHT, START_X, HIT_Y, SPAWN_Y, TRAVEL_DIST, LANE_WIDTH,
    BLACK, WHITE, GRAY, PURPLE, BLUE, RED, GREEN,
    PERFECT_WIN, GREAT_WIN, GOOD_WIN, JUDGMENT_COLORS, SETTINGS, save_settings
)
from src.utilities.asset_loader import assets
from src.core.audio_manager import audio


class RhythmEngine:
    """Manages the lifecycle, input detection, and visual update loop for an active beatmap."""

    def __init__(self, chart_data: Dict[str, Any], screen: pygame.Surface) -> None:
        self.screen: pygame.Surface = screen
        self.chart_data: Dict[str, Any] = chart_data
        self.notes: List[Dict[str, Any]] = []
        self.sv_points: List[Dict[str, Any]] = []
        self.sv_times: List[float] = []

        # Gameplay Configuration
        self.scroll_speed: int = SETTINGS["scroll_speed"]
        self.approach_time: float = 10.0 / self.scroll_speed
        self.speed_display_timer: float = 0.0

        # Scoring & Accuracy
        self.health: float = 100.0
        self.raw_score: int = 0
        self.max_raw_score: int = 1
        self.score: int = 0
        self.combo: int = 0
        self.max_combo: int = 0
        self.stats: Dict[str, int] = {"PERFECT": 0, "GREAT": 0, "GOOD": 0, "MISS": 0}
        self.total_hits: int = 0
        self.accuracy: float = 100.00
        self.chart_length: float = 1.0

        # State Variables
        self.lane_active: List[bool] = [False] * 4
        self.current_judgment: str = ""
        self.hit_timing_text: str = ""
        self.judgment_timer: int = 0
        self.first_active_note: int = 0
        self.current_sv_index: int = 0

        # Synchronization
        self.music_time: float = 0.0
        self.lead_in_timer: float = 1.0
        self.music_started: bool = False
        self.song_cleared: bool = False
        self.last_tick: int = pygame.time.get_ticks()
        self.music_start_ticks: int = 0


        # Intro Skips
        self.can_skip_intro: bool = False
        self.skip_target_time: float = 0.0
        self.skip_offset: float = 0.0

        # Cached Render Surfaces
        self.bg_surface: Optional[pygame.Surface] = None
        self.dim_overlay: Optional[pygame.Surface] = None
        self.track_bg: Optional[pygame.Surface] = None
        self.skip_dim_surf: Optional[pygame.Surface] = None

    def prepare(self) -> None:
        """
        Loads data, caches static UI surfaces, calculates SV integrals,
        and pre-computes visual timings for all notes to optimize the main loop.
        """
        with open(self.chart_data["chart_path"], "r") as f:
            data = json.load(f)

        self.notes = data.get("notes", [])
        self.sv_points = data.get("sv_points", [{"time": 0.0, "multiplier": 1.0}])

        if self.notes:
            self.chart_length = self.notes[-1]["time"] + self.notes[-1]["duration"]
            first_note_time = self.notes[0]["time"]
            if first_note_time > 5.0:
                self.can_skip_intro = True
                self.skip_target_time = first_note_time - 2.5

        # Cache visuals to prevent per-frame instantiations
        self.bg_surface = assets.load_background(self.chart_data.get("background_path"))

        self.dim_overlay = pygame.Surface((WIDTH, HEIGHT))
        self.dim_overlay.fill(BLACK)
        self.dim_overlay.set_alpha(int(255 * SETTINGS.get("bg_dim", 0.7)))

        self.track_bg = pygame.Surface((LANE_WIDTH * 4, HEIGHT), pygame.SRCALPHA)
        self.track_bg.fill((15, 20, 30, 90))

        self.skip_dim_surf = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        self.skip_dim_surf.fill((0, 0, 0, 160))

        # Calculate Scroll Velocity Integrals
        for i, sv in enumerate(self.sv_points):
            if i == 0:
                sv["vt"] = 0.0
            else:
                prev = self.sv_points[i - 1]
                dt = sv["time"] - prev["time"]
                sv["vt"] = prev["vt"] + (dt * prev["multiplier"])

        self.sv_times = [sv["time"] for sv in self.sv_points]

        for note in self.notes:
            note["active"] = True
            note["being_held"] = False
            note["head_vt"] = self._get_vt_at_time(note["time"])
            note["tail_vt"] = self._get_vt_at_time(note["time"] + note["duration"])

        self.max_raw_score = 0
        for note in self.notes:
            # 300 points for a Perfect hit, plus 100 points for a Perfect tail release
            self.max_raw_score += 400 if note["duration"] > 0 else 300

        if self.max_raw_score == 0:
            self.max_raw_score = 1

        if self.chart_data.get("audio_path"):
            audio.load_music(self.chart_data["audio_path"], SETTINGS["music_vol"])

    def _get_vt_at_time(self, t: float) -> float:
        """Binary search to instantly fetch SV displacement at any time (O(log N))."""
        idx = bisect.bisect_right(self.sv_times, t) - 1
        idx = max(0, idx)
        local_sv = self.sv_points[idx]
        return local_sv["vt"] + ((t - local_sv["time"]) * local_sv["multiplier"])

    def _recalc_accuracy(self) -> None:
        """Recalculates the player's overall accuracy percentage."""
        if self.total_hits == 0:
            self.accuracy = 100.0
            return
        weighted = (self.stats["PERFECT"] * 300 + self.stats["GREAT"] * 100 + self.stats["GOOD"] * 50)
        max_possible = self.total_hits * 300
        self.accuracy = (weighted / max_possible) * 100.0

    def _trigger_judgment(self, time_diff: float, raw_diff: float = 0.0) -> None:
        """Applies hit scoring, health changes, and updates judgment UI."""
        if time_diff <= PERFECT_WIN:
            j_txt, pts, hp = "PERFECT", 300, 3.0
            self.hit_timing_text = ""
        elif time_diff <= GREAT_WIN:
            j_txt, pts, hp = "GREAT", 100, 1.0
            self.hit_timing_text = "EARLY" if raw_diff > 0 else "LATE"
        else:
            j_txt, pts, hp = "GOOD", 50, 0.0
            self.hit_timing_text = "EARLY" if raw_diff > 0 else "LATE"

        self.combo += 1
        self.max_combo = max(self.max_combo, self.combo)
        self.raw_score += pts
        self.score = int((self.raw_score / self.max_raw_score) * 1000000)
        self.score += pts
        self.stats[j_txt] += 1
        self.total_hits += 1
        self.health = min(100.0, self.health + hp)
        self.current_judgment = j_txt
        self._recalc_accuracy()

        display_flags = {
            "PERFECT": SETTINGS.get("show_perfect", True),
            "GREAT": SETTINGS.get("show_great", True),
            "GOOD": SETTINGS.get("show_good", True)
        }
        self.judgment_timer = 45 if display_flags.get(j_txt, False) else 0

    def _trigger_miss(self) -> None:
        """Processes a missed note."""
        self.combo = 0
        self.stats["MISS"] += 1
        self.total_hits += 1
        self.health -= 10.0
        self.current_judgment = "MISS"
        self.hit_timing_text = ""
        self.judgment_timer = 45
        self._recalc_accuracy()

        if "miss" in assets.sounds:
            assets.sounds["miss"].set_volume(SETTINGS.get("sfx_vol", 0.8))
            assets.sounds["miss"].play()

    def handle_input(self, event: pygame.event.Event) -> Optional[str]:
        """Parses inputs for hits, holds, skips, and speed changes with precise hardware timing."""

        # Get absolute exact time of the key press, independent of frame rate
        exact_hit_time = self.music_time
        if self.music_started and self.lead_in_timer <= 0:
            # Pygame-CE provides hardware-level event timestamps
            ev_ticks = getattr(event, 'timestamp', pygame.time.get_ticks())
            raw_event_time = (ev_ticks - self.music_start_ticks) / 1000.0
            exact_hit_time = raw_event_time + (SETTINGS.get("audio_offset", 0) / 1000.0) + self.skip_offset

        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                pygame.mixer.music.pause()
                return "PAUSE"

            if event.key == pygame.K_SPACE and self.can_skip_intro:
                if self.music_time < self.skip_target_time:
                    self.can_skip_intro = False
                    self.skip_offset = self.skip_target_time
                    self.lead_in_timer = 0.0
                    pygame.mixer.music.play(start=self.skip_target_time)
                    self.music_started = True
                    self.music_start_ticks = pygame.time.get_ticks()  # Reset ticks on skip

            if event.key in (pygame.K_F3, pygame.K_F4):
                modifier = -1 if event.key == pygame.K_F3 else 1
                self.scroll_speed = max(1, min(40, self.scroll_speed + modifier))
                self.approach_time = 10.0 / self.scroll_speed
                SETTINGS["scroll_speed"] = self.scroll_speed
                self.speed_display_timer = 2.0
                save_settings()

            if event.key in SETTINGS["KEYS"]:
                if "hit" in assets.sounds:
                    assets.sounds["hit"].set_volume(SETTINGS.get("hitsound_vol", 0.5))
                    assets.sounds["hit"].play(fade_ms=5)

                lane_idx = SETTINGS["KEYS"].index(event.key)
                self.lane_active[lane_idx] = True

                for i in range(self.first_active_note, len(self.notes)):
                    note = self.notes[i]
                    if (note["time"] - exact_hit_time) > GOOD_WIN:
                        break

                    if note["active"] and note["lane"] == lane_idx and not note["being_held"]:
                        raw_diff = note["time"] - exact_hit_time
                        head_diff = abs(raw_diff)

                        if head_diff <= GOOD_WIN:
                            self._trigger_judgment(head_diff, raw_diff)
                            if note["duration"] > 0:
                                note["being_held"] = True
                            else:
                                note["active"] = False
                            break

        if event.type == pygame.KEYUP and event.key in SETTINGS["KEYS"]:
            lane_idx = SETTINGS["KEYS"].index(event.key)
            self.lane_active[lane_idx] = False

            for i in range(self.first_active_note, len(self.notes)):
                note = self.notes[i]
                if note["active"] and note["lane"] == lane_idx and note["being_held"]:
                    note["being_held"] = False
                    tail_time = note["time"] + note["duration"]

                    raw_diff = tail_time - exact_hit_time

                    if (tail_time - exact_hit_time) > GOOD_WIN:
                        self._trigger_miss()
                    else:
                        self._trigger_judgment(abs(raw_diff), raw_diff)
                        self.raw_score += 100
                        self.score = int((self.raw_score / self.max_raw_score) * 1000000)

                    note["active"] = False
                    break
        return None

    def update(self) -> Optional[str]:
        """Main orchestrator for the gameplay loop per frame."""
        current_tick = pygame.time.get_ticks()
        dt = (current_tick - self.last_tick) / 1000.0
        self.last_tick = current_tick

        if self.health <= 0:
            return self._handle_fail_state()

        current_vt = self._update_time_and_sv(dt)
        self._render_playfield()
        self._process_notes(current_vt)
        self._render_overlays_and_hud(dt)

        return self._check_clear_state()

    def _handle_fail_state(self) -> str:
        """Handles the sequence of failing the map."""
        pygame.mixer.music.stop()
        if "fail" in assets.sounds:
            assets.sounds["fail"].play()

        unplayed_notes = sum(1 for n in self.notes if n["active"])
        self.stats["MISS"] += unplayed_notes
        self.total_hits += unplayed_notes
        self._recalc_accuracy()
        return "FAIL"

    def _update_time_and_sv(self, dt: float) -> float:
        """Synchronizes logical time with the audio track using a high-precision drift-corrected clock."""
        if self.lead_in_timer > 0:
            self.lead_in_timer -= dt
            self.music_time = -self.lead_in_timer
            if self.lead_in_timer <= 0 and not self.music_started:
                pygame.mixer.music.play()
                self.music_started = True
                self.music_start_ticks = pygame.time.get_ticks()
        else:
            offset = SETTINGS.get("audio_offset", 0) / 1000.0

            # Get the chunky audio position and the perfectly smooth hardware time
            mixer_time = pygame.mixer.music.get_pos() / 1000.0
            predicted_time = (pygame.time.get_ticks() - self.music_start_ticks) / 1000.0

            # Anti-Drift: If the smooth clock drifts from the audio buffer by >50ms, softly realign it.
            # This also flawlessly handles syncing time back up after unpausing the game.
            if abs(mixer_time - predicted_time) > 0.05 and mixer_time > 0:
                self.music_start_ticks = pygame.time.get_ticks() - int(mixer_time * 1000)
                predicted_time = mixer_time

            self.music_time = predicted_time + offset + self.skip_offset

        while self.current_sv_index < len(self.sv_points) - 1:
            if self.music_time >= self.sv_points[self.current_sv_index + 1]["time"]:
                self.current_sv_index += 1
            else:
                break

        active_sv = self.sv_points[self.current_sv_index]
        return active_sv["vt"] + ((self.music_time - active_sv["time"]) * active_sv["multiplier"])

    def _render_playfield(self) -> None:
        """Draws the static elements of the game grid using cached surfaces."""
        self.screen.fill(BLACK)

        if self.bg_surface:
            self.screen.blit(self.bg_surface, (0, 0))

        if self.dim_overlay:
            self.screen.blit(self.dim_overlay, (0, 0))
        if self.track_bg:
            self.screen.blit(self.track_bg, (START_X, 0))

        flash_height = HEIGHT - HIT_Y
        flash_crop_area = pygame.Rect(0, 0, LANE_WIDTH, flash_height)

        for i in range(4):
            if self.lane_active[i]:
                self.screen.blit(assets.surfaces["lane_flash"], (START_X + i * LANE_WIDTH, HIT_Y), area=flash_crop_area)

        pygame.draw.rect(self.screen, WHITE, (START_X, HIT_Y, LANE_WIDTH * 4, 2))
        for i in range(5):
            x_pos = START_X + i * LANE_WIDTH
            pygame.draw.line(self.screen, WHITE, (x_pos, 0), (x_pos, HEIGHT), 1)

        if self.combo > 0:
            combo_surf = assets.fonts["huge"].render(str(self.combo), True, WHITE)
            combo_surf.set_alpha(80)
            track_center_x = START_X + (LANE_WIDTH * 2)
            self.screen.blit(combo_surf, combo_surf.get_rect(center=(track_center_x, (HEIGHT // 2) - 30)))

    def _process_notes(self, current_vt: float) -> None:
        """Iterates through active notes to determine their render locations or miss states."""
        for i in range(self.first_active_note, len(self.notes)):
            note = self.notes[i]
            if not note["active"]:
                if i == self.first_active_note:
                    self.first_active_note += 1
                continue

            head_vt_until = note["head_vt"] - current_vt
            tail_vt_until = note["tail_vt"] - current_vt

            if head_vt_until > self.approach_time:
                break

            # 1. Calculate actual TIME difference, not Distance (VT)
            tail_time_until = (note["time"] + note["duration"]) - self.music_time

            # 2. Punish the player if they hold the note WAY past the tail (Late Release Miss)
            if note["being_held"] and tail_time_until < -GOOD_WIN:
                note["active"] = False
                self._trigger_miss()
                continue

            # 3. Completely missed pressing the head of the note
            if not note["being_held"] and (note["time"] - self.music_time) < -GOOD_WIN:
                note["active"] = False
                self._trigger_miss()
                continue

            self._draw_single_note(note, head_vt_until, tail_vt_until)

    def _draw_single_note(self, note: Dict[str, Any], head_vt_until: float, tail_vt_until: float) -> None:
        """Renders an individual tap or hold note on the screen."""
        is_hold = note["duration"] > 0
        x_pos = START_X + (note["lane"] * LANE_WIDTH)
        lane_center_x = x_pos + (LANE_WIDTH // 2)
        lane_color = PURPLE if note["lane"] in (0, 3) else BLUE

        head_y = HIT_Y if note["being_held"] else SPAWN_Y + ((1.0 - (head_vt_until / self.approach_time)) * TRAVEL_DIST)
        tail_y = SPAWN_Y + ((1.0 - (tail_vt_until / self.approach_time)) * TRAVEL_DIST)

        if is_hold:
            if tail_y < HIT_Y and head_y > SPAWN_Y:
                body_top = max(SPAWN_Y, tail_y)
                body_height = head_y - body_top

                if "holdbody" in assets.skins:
                    dim = (int(LANE_WIDTH * 0.6), int(body_height))
                    stretched = pygame.transform.scale(assets.skins["holdbody"], dim)
                    rect = stretched.get_rect(center=(lane_center_x, body_top + body_height // 2))
                    self.screen.blit(stretched, rect)
                else:
                    pygame.draw.rect(self.screen, lane_color, (x_pos + 10, body_top, LANE_WIDTH - 20, body_height))

                if "holdcap" in assets.skins:
                    cap = assets.skins["holdcap"]
                    self.screen.blit(cap, cap.get_rect(center=(lane_center_x, head_y)))

            for y_coord in (head_y, tail_y):
                if f"note_{note['lane']}" in assets.skins:
                    sprite = assets.skins[f"note_{note['lane']}"]
                    self.screen.blit(sprite, sprite.get_rect(center=(lane_center_x, y_coord)))
                else:
                    pygame.draw.rect(self.screen, lane_color, (x_pos + 5, y_coord - 10, LANE_WIDTH - 10, 20),
                                     border_radius=5)

        elif -GOOD_WIN <= (note["time"] - self.music_time):
            if f"note_{note['lane']}" in assets.skins:
                sprite = assets.skins[f"note_{note['lane']}"]
                self.screen.blit(sprite, sprite.get_rect(center=(lane_center_x, head_y)))
            else:
                pygame.draw.rect(self.screen, lane_color, (x_pos + 5, head_y - 10, LANE_WIDTH - 10, 20),
                                 border_radius=5)

    def _render_overlays_and_hud(self, dt: float) -> None:
        """Renders dynamic HUD elements like score, accuracy, health bar, and judgement."""
        if self.can_skip_intro and self.music_time < self.skip_target_time and self.skip_dim_surf:
            self.screen.blit(self.skip_dim_surf, (0, 0))
            pulse_alpha = int((math.sin(pygame.time.get_ticks() / 150.0) + 1.0) * 127.5)
            skip_text = assets.fonts["regular"].render("Press SPACE to skip intro", True, WHITE)
            skip_text.set_alpha(max(40, pulse_alpha))
            self.screen.blit(skip_text, skip_text.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

        pad = 15
        score_surf = assets.fonts["score"].render(f"{self.score:07d}", True, WHITE)
        self.screen.blit(score_surf, (WIDTH - score_surf.get_width() - pad, pad))

        acc_surf = assets.fonts["acc"].render(f"Acc: {self.accuracy:.2f}%", True, WHITE)
        acc_y = pad + score_surf.get_height() + 5
        self.screen.blit(acc_surf, (WIDTH - acc_surf.get_width() - pad, acc_y))

        bar_w = 160
        bar_x = WIDTH - bar_w - pad
        hp_y = acc_y + acc_surf.get_height() + 15

        pygame.draw.rect(self.screen, RED, (bar_x, hp_y, bar_w, 8), border_radius=4)
        pygame.draw.rect(self.screen, GREEN, (bar_x, hp_y, int(bar_w * (self.health / 100.0)), 8), border_radius=4)

        time_y = hp_y + 16
        progress = min(1.0, max(0.0, self.music_time / self.chart_length)) if self.chart_length > 0 else 0.0
        pygame.draw.rect(self.screen, GRAY, (bar_x, time_y, bar_w, 6), border_radius=3)
        pygame.draw.rect(self.screen, WHITE, (bar_x, time_y, int(bar_w * progress), 6), border_radius=3)

        if self.speed_display_timer > 0:
            self.speed_display_timer -= dt
            speed_surf = assets.fonts["small"].render(f"Speed: {self.scroll_speed}", True, WHITE)
            alpha = 255 if self.speed_display_timer > 0.5 else int((self.speed_display_timer / 0.5) * 255)
            speed_surf.set_alpha(alpha)
            self.screen.blit(speed_surf, (WIDTH - speed_surf.get_width() - pad, time_y + 11))

        if self.judgment_timer > 0:
            track_center_x = START_X + (LANE_WIDTH * 2)
            judgement_y = HIT_Y - 120
            c = JUDGMENT_COLORS.get(self.current_judgment, WHITE)

            j_surf = assets.fonts["judgment"].render(self.current_judgment, True, c)
            self.screen.blit(j_surf, j_surf.get_rect(center=(track_center_x, judgement_y)))

            if self.hit_timing_text and SETTINGS.get("show_early_late", True):
                t_color = BLUE if self.hit_timing_text == "EARLY" else RED
                t_surf = assets.fonts["small"].render(self.hit_timing_text, True, t_color)
                self.screen.blit(t_surf, t_surf.get_rect(center=(track_center_x, judgement_y + 40)))

            self.judgment_timer -= 1

    def _check_clear_state(self) -> Optional[str]:
        """Checks if the song has ended to trigger the clear sequence."""
        if not self.song_cleared and not pygame.mixer.music.get_busy() and self.music_time > 1.0:
            self.song_cleared = True
            pygame.mixer.music.stop()

            unplayed_notes = sum(1 for n in self.notes if n["active"])
            self.stats["MISS"] += unplayed_notes
            self.total_hits += unplayed_notes
            self._recalc_accuracy()

            win_path = os.path.join("assets", "sounds", "win.wav")
            if os.path.exists(win_path):
                try:
                    pygame.mixer.music.load(win_path)
                    pygame.mixer.music.play()
                except pygame.error:
                    pass

            return "CLEAR"
        return None