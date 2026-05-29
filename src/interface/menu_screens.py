import pygame
import sys
import os
import json
import shutil
import math
from typing import Dict, Any, List, Optional

from src.utilities.constants import WIDTH, HEIGHT, BLACK, WHITE, SONGS_DIR, SETTINGS
from src.utilities.asset_loader import assets
from src.interface.ui_components import Button, ContextMenu, truncate_text
from src.interface.setting_screen import main_options_menu, pause_options_menu
from src.core.game_engine import RhythmEngine
from src.core.beatmap_parser import process_dropped_files
from src.core.audio_manager import audio
from src.utilities.score_manager import save_score, get_scores, calculate_accuracy, calculate_grade


# File System Helper
def get_grouped_charts() -> Dict[str, Any]:
    groups = {}
    if not os.path.exists(SONGS_DIR):
        return groups

    for song_name in os.listdir(SONGS_DIR):
        song_folder = os.path.join(SONGS_DIR, song_name)
        if not os.path.isdir(song_folder):
            continue

        audio_path, bg_path = None, None
        for ext in [".mp3", ".ogg"]:
            if os.path.exists(os.path.join(song_folder, f"audio{ext}")):
                audio_path = os.path.join(song_folder, f"audio{ext}")
                break

        for ext in [".jpg", ".png", ".jpeg"]:
            if os.path.exists(os.path.join(song_folder, f"background{ext}")):
                bg_path = os.path.join(song_folder, f"background{ext}")
                break

        song_title, song_artist = song_name, "Unknown"
        difficulties = []

        for file in os.listdir(song_folder):
            if file.endswith(".json"):
                chart_path = os.path.join(song_folder, file)
                try:
                    with open(chart_path, "r") as f:
                        data = json.load(f)
                        meta = data.get("metadata", {})
                        song_title = meta.get("Title", song_name)
                        song_artist = meta.get("Artist", "Unknown")
                        preview_time_sec: float = meta.get("PreviewTime", 30000) / 1000.0
                        difficulties.append({
                            "song_key": f"{song_artist} - {song_title}",
                            "difficulty": meta.get("Version", "Normal"),
                            "note_count": len(data.get("notes", [])),
                            "star_rating": meta.get("StarRating", 0.0),
                            "date_added": os.path.getctime(chart_path),
                            "chart_path": chart_path,
                            "audio_path": audio_path,
                            "background_path": bg_path,
                            "preview_time": preview_time_sec,
                        })
                except (OSError, json.JSONDecodeError):
                    pass

        if difficulties:
            difficulties.sort(key=lambda x: x["note_count"])
            groups[f"{song_artist} - {song_title}"] = {
                "title": song_title,
                "artist": song_artist,
                "difficulties": difficulties,
            }
    return groups


# Modular Class: Drag and Drop Import UI
class DragDropScreen:
    def __init__(self, screen: pygame.Surface, file_paths: List[str]) -> None:
        self.screen = screen
        self.file_paths = file_paths

        self.panel_x = 60
        self.panel_y = 70
        self.panel_w = WIDTH - 120
        self.panel_h = HEIGHT - 160
        self.log_x = self.panel_x + 24
        self.log_y_start = self.panel_y + 72
        self.log_line_h = 22
        self.max_lines = (self.panel_h - 92) // self.log_line_h

        self.log_lines = []
        self.generator = process_dropped_files(self.file_paths)
        self.is_done = False

        self.spinner = ["|", "/", "-", "\\"]
        self.spinner_idx = 0
        self.spinner_timer = 0.0
        self.clock = pygame.time.Clock()

    @staticmethod
    def _color_for(msg: str) -> tuple:
        if msg.startswith("[DONE]"): return 100, 255, 150
        if msg.startswith("[ERR]"):  return 255, 100, 80
        if msg.startswith("[WARN]"): return 255, 200, 80
        if msg.startswith("[SKIP]"): return 180, 180, 100
        if msg.startswith("[ >> ]"): return 100, 200, 255
        return 180, 180, 200

    def run(self) -> None:
        while True:
            dt = self.clock.tick(60) / 1000.0

            if not self.is_done:
                try:
                    gen_msg = next(self.generator)
                    self.log_lines.append((gen_msg, self._color_for(gen_msg)))
                except StopIteration:
                    self.is_done = True
                    self.log_lines.append(("", (0, 0, 0)))
                    self.log_lines.append(
                        ("All files processed!  Press any key or click to continue.", (140, 255, 170)))

            self.spinner_timer += dt
            if self.spinner_timer >= 0.1:
                self.spinner_timer = 0.0
                self.spinner_idx = (self.spinner_idx + 1) % len(self.spinner)

            self._render()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self.is_done and event.type in (pygame.KEYDOWN, pygame.MOUSEBUTTONDOWN):
                    return

    def _render(self) -> None:
        self.screen.fill((10, 10, 15))
        pygame.draw.rect(self.screen, (18, 18, 28), (self.panel_x, self.panel_y, self.panel_w, self.panel_h),
                         border_radius=8)
        pygame.draw.rect(self.screen, (55, 55, 85), (self.panel_x, self.panel_y, self.panel_w, self.panel_h), width=1,
                         border_radius=8)

        title_surf = assets.fonts["title"].render("IMPORTING BEATMAPS", True, WHITE)
        self.screen.blit(title_surf, (self.panel_x + 20, self.panel_y + 14))

        if not self.is_done:
            spin_surf = assets.fonts["regular"].render(self.spinner[self.spinner_idx], True, (100, 200, 255))
            self.screen.blit(spin_surf, (self.panel_x + self.panel_w - 40, self.panel_y + 18))
        else:
            done_surf = assets.fonts["regular"].render("OK", True, (100, 255, 150))
            self.screen.blit(done_surf, (self.panel_x + self.panel_w - 50, self.panel_y + 18))

        pygame.draw.line(self.screen, (55, 55, 80), (self.panel_x + 16, self.panel_y + 60),
                         (self.panel_x + self.panel_w - 16, self.panel_y + 60), 1)

        visible = self.log_lines[-self.max_lines:] if len(self.log_lines) > self.max_lines else self.log_lines
        for i, (log_text, color) in enumerate(visible):
            if log_text:
                surf = assets.fonts["small"].render(log_text, True, color)
                self.screen.blit(surf, (self.log_x, self.log_y_start + i * self.log_line_h))

        if self.is_done:
            footer = assets.fonts["small"].render("Press any key or click to return.", True, (130, 190, 140))
            self.screen.blit(footer, (WIDTH // 2 - footer.get_width() // 2, self.panel_y + self.panel_h + 18))

        pygame.display.flip()


# Modular Class: Tutorial Screen
class TutorialScreen:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.back_btn = Button(WIDTH // 2 - 100, HEIGHT - 100, 200, 50, "Got It!")

    def _draw_text_block(self, title: str, body_lines: List[str], y_start: int) -> int:
        title_surf = assets.fonts["regular"].render(title, True, (100, 200, 255))
        self.screen.blit(title_surf, (WIDTH // 2 - title_surf.get_width() // 2, y_start))

        y_offset = y_start + 45
        for line in body_lines:
            line_surf = assets.fonts["small"].render(line, True, (200, 200, 220))
            self.screen.blit(line_surf, (WIDTH // 2 - line_surf.get_width() // 2, y_offset))
            y_offset += 30
        return y_offset

    def run(self) -> None:
        while True:
            self.screen.fill((10, 12, 18))

            panel_rect = pygame.Rect(140, 60, 800, 520)
            pygame.draw.rect(self.screen, (20, 22, 28), panel_rect, border_radius=12)
            pygame.draw.rect(self.screen, (60, 65, 80), panel_rect, width=2, border_radius=12)

            header = assets.fonts["title"].render("HOW TO PLAY", True, WHITE)
            self.screen.blit(header, (WIDTH // 2 - header.get_width() // 2, 80))
            pygame.draw.line(self.screen, (60, 65, 80), (200, 135), (880, 135), 1)

            # Section 1: Gameplay
            gameplay_text = [
                "1. Default keys are D, F, J, K (these map to Lanes 1, 2, 3, and 4).",
                "2. Tap the correct key when a note perfectly aligns with the bottom hit line.",
                "3. For long notes, HOLD the key down until the tail passes the line.",
                "4. Check the Options menu to rebind your keys or adjust Scroll Speed!"
            ]
            next_y = self._draw_text_block("--- The Basics ---", gameplay_text, 160)

            # Section 2: Beatmaps
            beatmap_text = [
                "This game natively supports osu!mania format beatmaps.",
                "1. Go to the official osu! website (osu.ppy.sh/beatmapsets).",
                "2. Filter your search to 'osu!mania' and download any map (.osz file).",
                "3. To import, simply DRAG & DROP the .osz file directly into this game window!",
                "4. The game will automatically extract and convert the chart for you."
            ]
            self._draw_text_block("--- Getting New Songs ---", beatmap_text, next_y + 30)

            self.back_btn.draw(self.screen)
            pygame.display.flip()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if self.back_btn.handle_event(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    return


# Modular Class: Credits
class CreditsScreen:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.back_btn = Button(WIDTH // 2 - 100, HEIGHT - 80, 200, 50, "Back")

        # Smooth scrolling variables
        self.scroll_y = 0.0
        self.target_scroll_y = 0.0

        # Centered Panel dimensions
        self.panel_rect = pygame.Rect(140, 100, 800, 500)

        # Expandable credits data
        self.credits_data = [
            ("Developer", ["Kyle Dungo"]),
            ("Inspiration & Format", ["osu! by peppy (ppy Pty Ltd)", "osu!mania Community"]),
            ("Technology & Libraries", ["Python 3", "Pygame-CE (Community Edition)"]),
            ("Special Thanks", ["Ajim", "Hezra"]),
        ]
        self.clock = pygame.time.Clock()

    def run(self) -> None:
        while True:
            dt = self.clock.tick(60) / 1000.0

            # Smooth scrolling interpolation
            self.scroll_y += (self.target_scroll_y - self.scroll_y) * 10 * dt

            self._render()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                if event.type == pygame.MOUSEWHEEL:
                    # Scroll multiplier
                    self.target_scroll_y -= event.y * 45

                if self.back_btn.handle_event(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    return

    def _render(self) -> None:
        self.screen.fill((10, 12, 18))

        # Header
        title = assets.fonts["title"].render("CREDITS", True, WHITE)
        self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 35))

        # Panel Background
        pygame.draw.rect(self.screen, (20, 22, 28), self.panel_rect, border_radius=12)
        pygame.draw.rect(self.screen, (60, 65, 80), self.panel_rect, width=2, border_radius=12)

        # --- ENABLE CLIPPING MASK ---
        # Anything drawn after this line will strictly render inside the panel
        self.screen.set_clip(self.panel_rect)

        content_y = self.panel_rect.top + 30 - self.scroll_y

        for section_title, names in self.credits_data:
            h_surf = assets.fonts["regular"].render(section_title, True, (100, 200, 255))
            self.screen.blit(h_surf, (WIDTH // 2 - h_surf.get_width() // 2, content_y))
            content_y += 40

            for name in names:
                n_surf = assets.fonts["small"].render(name, True, WHITE)
                self.screen.blit(n_surf, (WIDTH // 2 - n_surf.get_width() // 2, content_y))
                content_y += 30

            content_y += 30  # Gap between sections

        # Calculate total content height to determine the scrolling limits
        total_content_height = (content_y + self.scroll_y) - self.panel_rect.top
        max_scroll = max(0.0, total_content_height - self.panel_rect.height + 40.0)

        # Clamp target scroll so it doesn't scroll off to infinity
        self.target_scroll_y = max(0.0, min(self.target_scroll_y, max_scroll))

        # --- DISABLE CLIPPING MASK ---
        self.screen.set_clip(None)

        # Draw Scrollbar (Only if the text actually exceeds the panel height)
        if max_scroll > 0:
            bar_rect = pygame.Rect(self.panel_rect.right - 15, self.panel_rect.top + 10, 5, self.panel_rect.height - 20)
            pygame.draw.rect(self.screen, (30, 35, 45), bar_rect, border_radius=3)

            scroll_ratio = self.scroll_y / max_scroll if max_scroll else 0
            thumb_height = max(30.0, (self.panel_rect.height / total_content_height) * self.panel_rect.height)
            thumb_y = bar_rect.top + scroll_ratio * (bar_rect.height - thumb_height)

            thumb_rect = pygame.Rect(bar_rect.x, thumb_y, bar_rect.width, thumb_height)
            pygame.draw.rect(self.screen, (100, 200, 255), thumb_rect, border_radius=3)

        # Draw Back Button
        self.back_btn.draw(self.screen)

        pygame.display.flip()

# Modular Class: Results Screen
class ResultsScreen:
    def __init__(self, screen, passed, score, max_combo, stats, song_key, diff_name, total_notes):
        self.screen = screen
        self.passed = passed
        self.score = score
        self.max_combo = max_combo
        self.stats = stats
        self.song_key = song_key
        self.diff_name = diff_name

        self.accuracy = calculate_accuracy(stats, total_notes)
        self.grade = calculate_grade(self.accuracy) if passed else "F"

        if passed:
            save_score(song_key, diff_name, score, max_combo, stats, total_notes)

        self.btn_retry = Button(WIDTH // 2 + 50, HEIGHT - 110, 160, 50, "Retry")
        self.btn_quit = Button(WIDTH // 2 + 250, HEIGHT - 110, 160, 50, "Quit")

    def run(self) -> str:
        while True:
            self._render()

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                if self.btn_retry.handle_event(event) or (
                        event.type == pygame.KEYDOWN and event.key == pygame.K_RETURN):
                    pygame.mixer.stop()
                    pygame.mixer.music.stop()
                    return "RETRY"

                elif self.btn_quit.handle_event(event) or (
                        event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    pygame.mixer.stop()
                    pygame.mixer.music.stop()
                    return "QUIT"

    def _render(self):
        self.screen.fill(BLACK)
        tint = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
        tint.fill((20, 30, 60, 180) if self.passed else (60, 20, 20, 180))
        self.screen.blit(tint, (0, 0))

        status_text = "STAGE CLEAR" if self.passed else "STAGE FAILED"
        title_color = (100, 255, 100) if self.passed else (255, 100, 100)
        self.screen.blit(assets.fonts["title"].render(status_text, True, title_color), (40, 40))
        self.screen.blit(assets.fonts["regular"].render(f"{self.song_key} [{self.diff_name}]", True, WHITE), (40, 110))

        grade_colors = {
            "SS": (220, 220, 255), "S": (255, 215, 0), "A": (100, 255, 100),
            "B": (100, 180, 255), "C": (200, 200, 100), "D": (180, 100, 60), "F": (180, 60, 60)
        }
        g_surf = assets.fonts["huge"].render(self.grade, True, grade_colors.get(self.grade, WHITE))
        g_surf = pygame.transform.scale(g_surf, (g_surf.get_width() * 2, g_surf.get_height() * 2))
        self.screen.blit(g_surf, (WIDTH // 4 - g_surf.get_width() // 2, HEIGHT // 2 - g_surf.get_height() // 2 + 30))

        panel_x, panel_y, panel_w, panel_h = WIDTH // 2 + 50, 160, 420, 360
        panel_surf = pygame.Surface((panel_w, panel_h), pygame.SRCALPHA)
        panel_surf.fill((10, 15, 20, 210))
        self.screen.blit(panel_surf, (panel_x, panel_y))
        pygame.draw.rect(self.screen, (80, 80, 100), (panel_x, panel_y, panel_w, panel_h), width=2, border_radius=4)

        stats_list = [
            ("Score", f"{self.score:,}", WHITE),
            ("Accuracy", f"{self.accuracy:.2f}%", WHITE),
            ("Max Combo", f"{self.max_combo}x", WHITE),
            ("PERFECT", str(self.stats["PERFECT"]), (255, 215, 0)),
            ("GREAT", str(self.stats["GREAT"]), (50, 255, 50)),
            ("GOOD", str(self.stats["GOOD"]), (50, 50, 255)),
            ("MISS", str(self.stats["MISS"]), (255, 50, 50)),
        ]

        y_offset = panel_y + 20
        for label, val, color in stats_list:
            l_surf = assets.fonts["regular"].render(label, True, (180, 180, 200))
            v_surf = assets.fonts["regular"].render(val, True, color)
            self.screen.blit(l_surf, (panel_x + 30, y_offset))
            self.screen.blit(v_surf, (panel_x + panel_w - v_surf.get_width() - 30, y_offset))
            y_offset += 42 if label != "Max Combo" else 60

        self.btn_retry.draw(self.screen)
        self.btn_quit.draw(self.screen)

        instr = assets.fonts["tiny"].render("Or press ENTER to Retry / ESC to Quit", True, (120, 120, 140))
        self.screen.blit(instr, (WIDTH // 2 + 125, HEIGHT - 45))
        pygame.display.flip()


# Modular Class: Gameplay Loop
class GameplayScreen:
    def __init__(self, screen: pygame.Surface, chart_data: Dict[str, Any]) -> None:
        self.screen = screen
        self.chart_data = chart_data
        self.engine = RhythmEngine(self.chart_data, self.screen)
        self.engine.prepare()

        self.original_bg = None
        if self.engine.bg_surface:
            self.original_bg = self.engine.bg_surface.copy()

        self.clock = pygame.time.Clock()
        self.state = "PLAYING"
        self.countdown_timer = 3.0
        self.last_frame_time = pygame.time.get_ticks() / 1000.0
        self.is_retry = False

        self.pause_buttons = [
            Button(WIDTH // 2 - 100, 180, 200, 50, "Continue"),
            Button(WIDTH // 2 - 100, 250, 200, 50, "Retry"),
            Button(WIDTH // 2 - 100, 320, 200, 50, "Settings"),
            Button(WIDTH // 2 - 100, 390, 200, 50, "Quit"),
        ]
        self._apply_dim()

    def _apply_dim(self) -> None:
        if self.original_bg:
            dimmed = self.original_bg.copy()
            dim_level = SETTINGS.get("bg_dim", 0.7)
            dim_overlay = pygame.Surface(dimmed.get_size())
            dim_overlay.fill(BLACK)
            dim_overlay.set_alpha(int(255 * dim_level))
            dimmed.blit(dim_overlay, (0, 0))
            self.engine.bg_surface = dimmed

    def _reset_engine(self) -> None:
        pygame.mixer.music.stop()
        self.engine = RhythmEngine(self.chart_data, self.screen)
        self.engine.prepare()
        if self.engine.bg_surface:
            self.original_bg = self.engine.bg_surface.copy()
        self._apply_dim()
        self.state, self.countdown_timer, self.is_retry = "RESUME_COUNTDOWN", 3.0, True

    def run(self) -> None:
        while True:
            current_real_time = pygame.time.get_ticks() / 1000.0
            dt = current_real_time - self.last_frame_time
            self.last_frame_time = current_real_time

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()

                if self.state == "PAUSED":
                    if self.pause_buttons[0].handle_event(event):
                        self.state, self.countdown_timer = "RESUME_COUNTDOWN", 3.0
                    elif self.pause_buttons[1].handle_event(event):
                        self._reset_engine()
                    elif self.pause_buttons[2].handle_event(event):
                        pause_options_menu(self.screen, self.engine)
                        self._apply_dim()
                    elif self.pause_buttons[3].handle_event(event):
                        pygame.mixer.stop()
                        pygame.mixer.music.stop()
                        return
                elif self.state == "PLAYING":
                    if self.engine.handle_input(event) == "PAUSE":
                        self.state = "PAUSED"

            if self.state == "RESUME_COUNTDOWN":
                self.engine.screen.fill(BLACK)
                if self.engine.bg_surface:
                    self.engine.screen.blit(self.engine.bg_surface, (0, 0))
                self.countdown_timer -= dt
                cd_text = assets.fonts["huge"].render(str(max(1, int(self.countdown_timer + 1))), True, WHITE)
                self.screen.blit(cd_text, cd_text.get_rect(center=(WIDTH // 2, HEIGHT // 2)))

                if self.countdown_timer <= 0:
                    if self.is_retry:
                        self.is_retry = False
                    else:
                        pygame.mixer.music.unpause()
                    self.engine.last_tick = pygame.time.get_ticks()
                    self.state = "PLAYING"

            elif self.state == "PAUSED":
                self.engine.screen.fill(BLACK)
                if self.engine.bg_surface:
                    self.engine.screen.blit(self.engine.bg_surface, (0, 0))
                self.screen.blit(assets.surfaces["dimmer"], (0, 0))
                self.screen.blit(assets.fonts["title"].render("PAUSED", True, WHITE), (WIDTH // 2 - 100, 100))
                for btn in self.pause_buttons:
                    btn.draw(self.screen)

            elif self.state == "PLAYING":
                engine_state = self.engine.update()
                if engine_state in ["FAIL", "CLEAR"]:
                    action = ResultsScreen(
                        self.screen, engine_state == "CLEAR",
                        self.engine.score, self.engine.max_combo, self.engine.stats,
                        self.chart_data.get("song_key", ""), self.chart_data.get("difficulty", ""),
                        len(self.engine.notes),
                    ).run()

                    if action == "RETRY":
                        self._reset_engine()
                    else:
                        return

            pygame.display.flip()
            self.clock.tick(60)


# Modular Class: Song Selection Screen
class SongSelectScreen:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.groups = get_grouped_charts()
        self.group_keys = sorted(list(self.groups.keys()))

        self.expanded_group = None
        self.selected_diff = None

        # Optimized Filtering & Layout State
        self.search_query = ""
        self.filter_options = ["Title", "Artist", "Date Added"]
        self.filter_mode = "Title"

        self.dropdown_open = False
        self.dropdown_rect = pygame.Rect(0, 0, 0, 0)
        self.dropdown_option_rects = []

        self.scroll_y = 0
        self.keyboard_index = 0
        self.mouse_active = True

        # Caches to prevent 60FPS frame drops during rendering
        self.filtered_keys = []
        self.visible_items = []
        self._update_filtered_list()

        self.preview_duration = 12.0
        self.preview_fade_timer = 0.0
        self.preview_fade_triggered = False

        self.current_bg_path = None
        self.current_bg_img = None
        self.context_menu = None
        self.target_delete_key = None

        # Left Panel Shrunk to 28%
        self.left_panel_w = int(WIDTH * 0.28)
        self.right_start = self.left_panel_w + 20
        self.list_width = WIDTH - self.right_start - 20
        self.back_btn = Button(20, HEIGHT - 70, 120, 50, "Back")

        self.clock = pygame.time.Clock()
        self.last_time = pygame.time.get_ticks() / 1000.0

    def _update_filtered_list(self) -> None:
        q = self.search_query.lower()
        self.filtered_keys = [k for k in self.group_keys if
                              q in self.groups[k]["title"].lower() or q in self.groups[k]["artist"].lower()]

        # Enhanced Sorting Logic
        if self.filter_mode == "Artist":
            self.filtered_keys.sort(key=lambda k: self.groups[k]["artist"].lower())
        elif self.filter_mode == "Date Added":
            self.filtered_keys.sort(key=lambda k: max([d["date_added"] for d in self.groups[k]["difficulties"]]),
                                    reverse=True)
        else:  # Title
            self.filtered_keys.sort(key=lambda k: self.groups[k]["title"].lower())

        self.visible_items = []
        for key in self.filtered_keys:
            self.visible_items.append({"type": "group", "key": key})
            if key == self.expanded_group:
                for diff in self.groups[key]["difficulties"]:
                    self.visible_items.append({"type": "chart", "key": key, "chart": diff})

        self.keyboard_index = max(0, min(self.keyboard_index, len(self.visible_items) - 1)) if self.visible_items else 0

    @staticmethod
    def _start_preview(diff: Optional[Dict[str, Any]]) -> None:
        if diff and diff.get("audio_path"):
            audio.play_preview(diff["audio_path"], SETTINGS["music_vol"], diff.get("preview_time", 30.0))

    def _toggle_group(self, group_key: str) -> None:
        if self.expanded_group == group_key:
            self.expanded_group = None
            self.selected_diff = None
            pygame.mixer.music.stop()
            self.preview_fade_timer = 0.0
            self.preview_fade_triggered = False
        else:
            self.expanded_group = group_key
            self.selected_diff = None
            if self.groups[group_key]["difficulties"]:
                self._start_preview(self.groups[group_key]["difficulties"][0])
                self.preview_fade_timer = self.preview_duration
                self.preview_fade_triggered = False
        self._update_filtered_list()

    def _select_chart(self, chart: Dict[str, Any]) -> None:
        if self.selected_diff == chart:
            pygame.mixer.music.stop()
            GameplayScreen(self.screen, chart).run()
            pygame.mixer.music.stop()
            if self.expanded_group and self.groups[self.expanded_group]["difficulties"]:
                self._start_preview(self.groups[self.expanded_group]["difficulties"][0])
            self.preview_fade_timer = self.preview_duration
            self.preview_fade_triggered = False
        else:
            self.selected_diff = chart

    def run(self) -> None:
        while True:
            now = pygame.time.get_ticks() / 1000.0
            dt = now - self.last_time
            self.last_time = now

            if self.preview_fade_timer > 0:
                self.preview_fade_timer -= dt

                # Trigger the fadeout 2 seconds before the timer ends
                if self.preview_fade_timer <= 2.0 and not self.preview_fade_triggered:
                    pygame.mixer.music.fadeout(2000)
                    self.preview_fade_triggered = True

                # When the timer runs out, loop the preview back to the start!
                if self.preview_fade_timer <= 0:
                    if self.expanded_group:
                        self._start_preview(self.groups[self.expanded_group]["difficulties"][0])
                    self.preview_fade_timer = self.preview_duration
                    self.preview_fade_triggered = False

            self._render()
            if self._handle_events():
                return

    def _render(self) -> None:
        self.screen.fill((15, 15, 20))
        mouse_pos = pygame.mouse.get_pos()

        # Dynamic Background
        if self.expanded_group:
            diffs = self.groups[self.expanded_group]["difficulties"]
            bg_path = diffs[0].get("background_path") if diffs else None

            if bg_path != self.current_bg_path:
                self.current_bg_path = bg_path
                self.current_bg_img = assets.load_background(bg_path)

            if self.current_bg_img:
                self.screen.blit(self.current_bg_img, (0, 0))
                dim = pygame.Surface((WIDTH, HEIGHT))
                dim.fill(BLACK)
                dim.set_alpha(200)
                self.screen.blit(dim, (0, 0))
        else:
            self.current_bg_path = None
            self.current_bg_img = None

        # Left Panel (Leaderboard)
        left_surf = pygame.Surface((self.left_panel_w, HEIGHT), pygame.SRCALPHA)
        left_surf.fill((20, 20, 30, 230))
        self.screen.blit(left_surf, (0, 0))
        pygame.draw.line(self.screen, (60, 60, 80), (self.left_panel_w, 0), (self.left_panel_w, HEIGHT), 1)

        if self.selected_diff:
            leaderboard_y_start = 40
            scores = get_scores(self.selected_diff.get("song_key", ""), self.selected_diff.get("difficulty", ""))

            self.screen.blit(assets.fonts["regular"].render("LOCAL RANKING", True, (255, 215, 0)),
                             (20, leaderboard_y_start))
            diff_label = truncate_text(f"[{self.selected_diff.get('difficulty', '')}]", assets.fonts["small"],
                                       self.left_panel_w - 40)
            self.screen.blit(assets.fonts["small"].render(diff_label, True, (150, 150, 170)),
                             (20, leaderboard_y_start + 30))

            if not scores:
                self.screen.blit(assets.fonts["small"].render("No scores yet.", True, (80, 80, 100)),
                                 (20, leaderboard_y_start + 70))
                self.screen.blit(assets.fonts["small"].render("Set a new record!", True, (80, 80, 100)),
                                 (20, leaderboard_y_start + 95))
            else:
                for i, entry in enumerate(scores[:5]):
                    y = leaderboard_y_start + 70 + (i * 75)
                    pygame.draw.rect(self.screen, (30, 30, 45) if i % 2 == 0 else (25, 25, 38),
                                     (10, y, self.left_panel_w - 20, 70), border_radius=4)
                    self.screen.blit(
                        assets.fonts["regular"].render(f"#{i + 1}", True, (255, 215, 0) if i == 0 else (180, 180, 200)),
                        (20, y + 15))

                    grade_colors = {"SS": (220, 220, 255), "S": (255, 215, 0), "A": (100, 255, 100),
                                    "B": (100, 180, 255), "C": (200, 200, 100), "D": (180, 100, 60), "F": (180, 60, 60)}
                    self.screen.blit(assets.fonts["grade"].render(entry["grade"], True,
                                                                  grade_colors.get(entry["grade"], (200, 200, 200))),
                                     (self.left_panel_w - 65, y + -10))

                    self.screen.blit(assets.fonts["small"].render(f"{entry['score']:,}", True, WHITE), (70, y + 8))
                    self.screen.blit(
                        assets.fonts["tiny"].render(f"{entry['max_combo']}x  |  {entry['accuracy']:.2f}%", True,
                                                    (160, 200, 255)), (70, y + 30))
                    self.screen.blit(assets.fonts["tiny"].render(entry["date"], True, (100, 100, 120)), (70, y + 48))
        else:
            txt1 = assets.fonts["small"].render("Select a beatmap", True, (80, 80, 100))
            txt2 = assets.fonts["small"].render("to view scores", True, (80, 80, 100))
            self.screen.blit(txt1, (self.left_panel_w // 2 - txt1.get_width() // 2, HEIGHT // 2 - 20))
            self.screen.blit(txt2, (self.left_panel_w // 2 - txt2.get_width() // 2, HEIGHT // 2 + 10))

        # Right Panel Header (Search Bar)
        search_rect = pygame.Rect(self.right_start, 20, self.list_width - 220, 40)
        pygame.draw.rect(self.screen, (30, 32, 40), search_rect, border_radius=6)
        pygame.draw.rect(self.screen, (100, 150, 255) if search_rect.collidepoint(mouse_pos) else (60, 65, 80),
                         search_rect, width=1, border_radius=6)

        display_text = self.search_query + "_" if self.search_query else "Type to search..."
        color = WHITE if self.search_query else (120, 120, 140)
        self.screen.blit(assets.fonts["small"].render(display_text, True, color),
                         (search_rect.x + 15, search_rect.y + 4))

        # Render Closed Dropdown Box
        self.dropdown_rect = pygame.Rect(self.right_start + search_rect.width + 10, 20, 200, 40)
        pygame.draw.rect(self.screen, (30, 32, 40), self.dropdown_rect, border_radius=6)
        pygame.draw.rect(self.screen, (100, 150, 255) if getattr(self, "dropdown_open", False) else (60, 65, 80),
                         self.dropdown_rect, width=1, border_radius=6)

        drop_text = f"Sort: {self.filter_mode}"
        self.screen.blit(assets.fonts["small"].render(drop_text, True, WHITE),
                         (self.dropdown_rect.x + 10, self.dropdown_rect.y + 4))

        # Right Panel (Beatmap List)
        self.click_zones = []
        # Song List rendering (Inside _render method)
        y_offset = 80 + self.scroll_y
        current_item_idx = 0

        for key in self.filtered_keys:
            is_expanded = key == self.expanded_group
            group_data = self.groups[key]

            if -60 < y_offset < HEIGHT:
                row_rect = pygame.Rect(self.right_start, y_offset, self.list_width, 64)  # Increased height to 64
                if row_rect.collidepoint(mouse_pos) and self.mouse_active and not self.dropdown_open:
                    self.keyboard_index = current_item_idx

                bg_color = (40, 45, 60) if is_expanded else (35, 38,
                                                             50) if current_item_idx == self.keyboard_index else (20,
                                                                                                                  22,
                                                                                                                  30)
                pygame.draw.rect(self.screen, bg_color, row_rect, border_radius=6)
                pygame.draw.rect(self.screen, (60, 65, 80), row_rect, width=1, border_radius=6)

                t_color = WHITE if is_expanded or current_item_idx == self.keyboard_index else (200, 200, 220)

                # Title & Artist placement
                self.screen.blit(assets.fonts["regular"].render(
                    truncate_text(group_data["title"], assets.fonts["regular"], self.list_width - 30), True, t_color),
                                 (self.right_start + 15, y_offset + 0))
                # Push Artist down to +38 so it never touches the Title
                self.screen.blit(assets.fonts["tiny"].render(
                    truncate_text(group_data["artist"], assets.fonts["tiny"], self.list_width - 30), True,
                    (130, 130, 160)), (self.right_start + 15, y_offset + 36))

                self.click_zones.append({"type": "group", "key": key, "rect": row_rect})

            y_offset += 70  # Increased row spacing to 70

            if is_expanded:
                for diff in group_data["difficulties"]:
                    if -30 < y_offset < HEIGHT:
                        # Increased difficulty row height from 34 to 42
                        diff_rect = pygame.Rect(self.right_start + 25, y_offset, self.list_width - 25, 42)
                        if diff_rect.collidepoint(mouse_pos) and self.mouse_active and not self.dropdown_open:
                            self.keyboard_index = current_item_idx

                        pygame.draw.rect(self.screen,
                                         (50, 60, 85) if current_item_idx == self.keyboard_index else (28, 30, 42),
                                         diff_rect, border_radius=4)

                        d_color = (255, 230, 120) if self.selected_diff == diff else (220, 220,
                                                                                      240) if current_item_idx == self.keyboard_index else (
                            150, 150, 170)

                        # Difficulty text centered vertically in the new 42px height
                        diff_text = f"[{diff['difficulty']}]"
                        self.screen.blit(assets.fonts["small"].render(diff_text, True, d_color),
                                         (self.right_start + 35, y_offset + 4))

                        star_val = diff.get("star_rating", 0.0)
                        rating_str = f"{star_val:.1f} *"
                        n_surf = assets.fonts["tiny"].render(rating_str, True, (255, 215, 0))
                        self.screen.blit(n_surf, (diff_rect.right - n_surf.get_width() - 15, y_offset + 4))

                        self.click_zones.append({"type": "chart", "key": key, "chart": diff, "rect": diff_rect})

                    y_offset += 46  # Increased spacing between difficulties
                    current_item_idx += 1

        if not self.group_keys:
            drop_hint = assets.fonts["regular"].render("Drop .osz files here to import beatmaps!", True,
                                                       (150, 150, 170))
            drop_x = self.right_start + (self.list_width // 2) - (drop_hint.get_width() // 2)
            self.screen.blit(drop_hint, (drop_x, HEIGHT // 2))

        self.back_btn.draw(self.screen)

        # Render Opened Dropdown Overlay
        if self.dropdown_open:
            drop_bg_rect = pygame.Rect(self.dropdown_rect.x, self.dropdown_rect.bottom + 2, self.dropdown_rect.width,
                                       len(self.filter_options) * 35)
            pygame.draw.rect(self.screen, (25, 28, 35), drop_bg_rect, border_radius=6)
            pygame.draw.rect(self.screen, (100, 150, 255), drop_bg_rect, width=1, border_radius=6)

            self.dropdown_option_rects = []
            for i, opt in enumerate(self.filter_options):
                opt_rect = pygame.Rect(drop_bg_rect.x, drop_bg_rect.y + i * 35, drop_bg_rect.width, 35)
                self.dropdown_option_rects.append({"opt": opt, "rect": opt_rect})

                if opt_rect.collidepoint(mouse_pos):
                    pygame.draw.rect(self.screen, (50, 60, 85), opt_rect, border_radius=4)

                opt_surf = assets.fonts["small"].render(opt, True,
                                                        WHITE if opt == self.filter_mode else (180, 180, 200))
                self.screen.blit(opt_surf, (opt_rect.x + 15, opt_rect.y + 8))

        if self.context_menu and self.context_menu.is_open:
            self.context_menu.draw(self.screen)

        pygame.display.flip()

    def _delete_beatmap(self, group_key: str) -> None:
        target_diff = self.groups[group_key]["difficulties"][0]
        target_folder = os.path.abspath(os.path.dirname(target_diff["chart_path"]))
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
        try:
            shutil.rmtree(target_folder)
        except OSError as e:
            print(f"Deletion Error: {e}")

        self.groups = get_grouped_charts()
        self.group_keys = sorted(list(self.groups.keys()))
        self._update_filtered_list()

    def _check_dropdown_click(self, pos) -> bool:
        for opt_data in self.dropdown_option_rects:
            if opt_data["rect"].collidepoint(pos):
                self.filter_mode = opt_data["opt"]
                self._update_filtered_list()
                self.dropdown_open = False
                return True
        return False

    def _handle_events(self) -> bool:
        pending_drops: List[str] = []
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if self.context_menu and self.context_menu.is_open:
                action = self.context_menu.handle_event(event)
                if action == "Delete Beatmap" and self.target_delete_key:
                    self._delete_beatmap(self.target_delete_key)
                    if self.expanded_group == self.target_delete_key:
                        self.expanded_group = None
                        self.selected_diff = None
                    self.context_menu = None
                    self.target_delete_key = None
                if event.type in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEMOTION):
                    continue

            if self.back_btn.handle_event(event):
                pygame.mixer.music.stop()
                return True

            if event.type == pygame.DROPFILE:
                pending_drops.append(event.file)

            elif event.type == pygame.MOUSEMOTION:
                self.mouse_active = True

            elif event.type == pygame.MOUSEWHEEL:
                self.mouse_active = True
                if not self.dropdown_open:
                    self.scroll_y = min(0, self.scroll_y + event.y * 35)

            elif event.type == pygame.MOUSEBUTTONUP:
                if event.button == 1 and self.dropdown_open:
                    if not self._check_dropdown_click(event.pos):
                        if not self.dropdown_rect.collidepoint(event.pos):
                            self.dropdown_open = False

            elif event.type == pygame.MOUSEBUTTONDOWN:
                if event.button == 1:
                    self.mouse_active = True

                    if self.dropdown_open:
                        if not self._check_dropdown_click(event.pos):
                            self.dropdown_open = False
                        continue

                    if self.dropdown_rect.collidepoint(event.pos):
                        self.dropdown_open = True
                        continue

                    for zone in self.click_zones:
                        if zone["rect"].collidepoint(event.pos):
                            if zone["type"] == "group":
                                self._toggle_group(zone["key"])
                            elif zone["type"] == "chart":
                                self._select_chart(zone["chart"])
                            break

                elif event.button == 3:
                    for zone in self.click_zones:
                        if zone["rect"].collidepoint(event.pos) and zone["type"] in ("group", "chart"):
                            self.context_menu = ContextMenu(["Delete Beatmap"], event.pos, assets.fonts["small"])
                            self.target_delete_key = zone["key"]
                            break

            elif event.type == pygame.KEYDOWN:
                self.mouse_active = False

                if event.key == pygame.K_DELETE and self.expanded_group:
                    self._delete_beatmap(self.expanded_group)
                    self.expanded_group = None
                    self.selected_diff = None
                    continue

                if event.key == pygame.K_ESCAPE:
                    if self.expanded_group:
                        self._toggle_group(self.expanded_group)
                    else:
                        pygame.mixer.music.stop()
                        return True
                elif event.key == pygame.K_UP:
                    self.keyboard_index -= 1
                elif event.key == pygame.K_DOWN:
                    self.keyboard_index += 1
                elif event.key == pygame.K_RETURN and self.visible_items:
                    item = self.visible_items[self.keyboard_index]
                    if item["type"] == "group":
                        self._toggle_group(item["key"])
                    elif item["type"] == "chart":
                        self._select_chart(item["chart"])
                elif event.key == pygame.K_TAB:
                    idx = self.filter_options.index(self.filter_mode)
                    self.filter_mode = self.filter_options[(idx + 1) % len(self.filter_options)]
                    self._update_filtered_list()
                elif event.key == pygame.K_BACKSPACE:
                    self.search_query = self.search_query[:-1]
                    self._update_filtered_list()
                elif event.unicode.isprintable():
                    self.search_query += event.unicode
                    self._update_filtered_list()

        if pending_drops:
            pygame.mixer.music.stop()
            DragDropScreen(self.screen, pending_drops).run()
            self.groups = get_grouped_charts()
            self.group_keys = sorted(list(self.groups.keys()))
            self.expanded_group = None
            self.selected_diff = None
            self._update_filtered_list()

        self.clock.tick(60)
        return False

# Modular Class: Title Screen Entry Point
class MainMenuScreen:
    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen

        # 5 precisely spaced buttons
        self.buttons = [
            Button(WIDTH // 2 - 100, 300, 200, 50, "Play"),
            Button(WIDTH // 2 - 100, 370, 200, 50, "Options"),
            Button(WIDTH // 2 - 100, 440, 200, 50, "How to Play"),
            Button(WIDTH // 2 - 100, 510, 200, 50, "Credits"),
            Button(WIDTH // 2 - 100, 580, 200, 50, "Leave"),
        ]

    def _draw_dynamic_background(self) -> None:
        # Fills the screen with a deep rhythm-game blue
        self.screen.fill((10, 15, 25))
        now = pygame.time.get_ticks() / 1000.0
        grid_size = 60
        offset_y = int(now * 30) % grid_size
        offset_x = int(now * 15) % grid_size

        # Draws a slow-moving, procedural grid
        for x in range(0, WIDTH + grid_size, grid_size):
            pygame.draw.line(self.screen, (20, 28, 45), (x - offset_x, 0), (x - offset_x, HEIGHT))
        for y in range(0, HEIGHT + grid_size, grid_size):
            pygame.draw.line(self.screen, (20, 28, 45), (0, y - offset_y), (WIDTH, y - offset_y))

    def run(self) -> None:
        while True:
            self._draw_dynamic_background()

            # Sleek translucent back-panel for the buttons
            panel_rect = pygame.Rect(WIDTH // 2 - 140, 270, 280, 400)
            pygame.draw.rect(self.screen, (15, 20, 30, 200), panel_rect, border_radius=15)
            pygame.draw.rect(self.screen, (40, 50, 70), panel_rect, width=2, border_radius=15)

            # Logo rendering logic with sine-wave floating animation
            now = pygame.time.get_ticks() / 1000.0
            logo = assets.images.get("logo")
            if logo:
                # Moved the starting anchor up to 15 (from 60) to fit the newly enlarged image
                float_y = 15 + math.sin(now * 2) * 15
                self.screen.blit(logo, (WIDTH // 2 - logo.get_width() // 2, float_y))
            else:
                title = assets.fonts["title"].render("Yet Another Generic Rhythm Player", True, WHITE)
                self.screen.blit(title, (WIDTH // 2 - title.get_width() // 2, 100))

            for btn in self.buttons:
                btn.draw(self.screen)

            pygame.display.flip()
            pending_drops: List[str] = []

            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    pygame.quit()
                    sys.exit()
                if event.type == pygame.DROPFILE:
                    pending_drops.append(event.file)

                # Routing for the 5 buttons
                elif self.buttons[0].handle_event(event):
                    SongSelectScreen(self.screen).run()
                elif self.buttons[1].handle_event(event):
                    main_options_menu(self.screen)
                elif self.buttons[2].handle_event(event):
                    TutorialScreen(self.screen).run()
                elif self.buttons[3].handle_event(event):
                    CreditsScreen(self.screen).run()
                elif self.buttons[4].handle_event(event):
                    pygame.quit()
                    sys.exit()

            if pending_drops:
                DragDropScreen(self.screen, pending_drops).run()

# Public accessor to prevent breaking external dependencies like main.py
def main_menu(screen: pygame.Surface) -> None:
    MainMenuScreen(screen).run()