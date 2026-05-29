"""
Settings Menus.
Contains both the Global Settings (MainMenu) and Pause Settings (In-Game) classes.
"""
import pygame
import sys

from src.utilities.constants import WIDTH, BLACK, WHITE, SETTINGS, save_settings
from src.utilities.asset_loader import assets
from src.interface.ui_components import Button


def _draw_centered_text(surface: pygame.Surface, font_name: str, text: str, y: int, color: tuple = WHITE, x_center: int = WIDTH // 2) -> None:
    """Helper to draw text perfectly centered on a specific X coordinate."""
    surf = assets.fonts[font_name].render(text, True, color)
    surface.blit(surf, (x_center - surf.get_width() // 2, y))


def _draw_section_header(screen: pygame.Surface, title: str, y: int, label_x: int, panel_right: int) -> None:
    """Draws a sleek, tinted section title with a subtle horizontal line."""
    surf = assets.fonts["small"].render(title, True, (100, 200, 255))
    screen.blit(surf, (label_x, y))
    line_start = label_x + surf.get_width() + 15
    pygame.draw.line(screen, (60, 65, 80), (line_start, y + 10), (panel_right - 30, y + 10), 1)


def _draw_setting_row(screen: pygame.Surface, label: str, y: int, value_str: str, progress_ratio: float = None, val_box_w: int = 240, center_x: int = 720, label_x: int = 180) -> None:
    """Draws an individual setting label, value box, and optional progress bar."""
    label_surf = assets.fonts["small"].render(label, True, (200, 200, 220))
    screen.blit(label_surf, (label_x, y + 10))

    box_x = center_x - val_box_w // 2
    box_rect = pygame.Rect(box_x, y, val_box_w, 40)
    pygame.draw.rect(screen, (30, 32, 40), box_rect, border_radius=6)
    pygame.draw.rect(screen, (60, 65, 80), box_rect, width=1, border_radius=6)

    val_surf = assets.fonts["small"].render(value_str, True, WHITE)
    y_offset = -2 if progress_ratio is not None else 0
    screen.blit(val_surf, val_surf.get_rect(center=(box_rect.centerx, box_rect.centery + y_offset)))

    if progress_ratio is not None:
        clamped_ratio = max(0.0, min(1.0, progress_ratio))
        bar_w = val_box_w - 12
        bar_rect_bg = pygame.Rect(box_x + 6, y + 32, bar_w, 4)
        bar_rect_fg = pygame.Rect(box_x + 6, y + 32, int(bar_w * clamped_ratio), 4)
        pygame.draw.rect(screen, (20, 20, 25), bar_rect_bg, border_radius=2)
        pygame.draw.rect(screen, (100, 200, 255), bar_rect_fg, border_radius=2)


class GlobalSettingsMenu:
    """Full-screen global settings menu accessible from the Main Menu."""

    def __init__(self, screen: pygame.Surface) -> None:
        self.screen = screen
        self.waiting_for_key = -1

        # AUDIO
        self.btn_vol_dn = Button(550, 140, 40, 40, "-")
        self.btn_vol_up = Button(850, 140, 40, 40, "+")
        self.btn_hs_dn = Button(550, 190, 40, 40, "-")
        self.btn_hs_up = Button(850, 190, 40, 40, "+")

        # GAMEPLAY
        self.btn_dim_dn = Button(550, 270, 40, 40, "-")
        self.btn_dim_up = Button(850, 270, 40, 40, "+")
        self.btn_spd_dn = Button(550, 320, 40, 40, "-")
        self.btn_spd_up = Button(850, 320, 40, 40, "+")

        # Aligned perfectly with the center X (720) of the other boxes
        ind_text = "ON" if SETTINGS.get("show_early_late", True) else "OFF"
        self.btn_ind_tog = Button(640, 370, 160, 40, ind_text)

        # CALIBRATION
        self.btn_off_m5 = Button(510, 450, 50, 40, "-5")
        self.btn_off_m1 = Button(570, 450, 50, 40, "-1")
        self.btn_off_p1 = Button(820, 450, 50, 40, "+1")
        self.btn_off_p5 = Button(880, 450, 50, 40, "+5")

        # KEYBINDS
        self.key_btns = [
            Button(605, 540, 50, 40, pygame.key.name(SETTINGS["KEYS"][0]).upper()),
            Button(665, 540, 50, 40, pygame.key.name(SETTINGS["KEYS"][1]).upper()),
            Button(725, 540, 50, 40, pygame.key.name(SETTINGS["KEYS"][2]).upper()),
            Button(785, 540, 50, 40, pygame.key.name(SETTINGS["KEYS"][3]).upper())
        ]

        self.btn_back = Button(WIDTH // 2 - 100, 640, 200, 50, "Back")

        self.all_btns = [
            self.btn_vol_dn, self.btn_vol_up, self.btn_hs_dn, self.btn_hs_up,
            self.btn_dim_dn, self.btn_dim_up, self.btn_spd_dn, self.btn_spd_up, self.btn_ind_tog,
            self.btn_off_m5, self.btn_off_m1, self.btn_off_p1, self.btn_off_p5,
            self.btn_back
        ]

    def run(self) -> None:
        """Main execution loop for the Global Settings screen."""
        while True:
            self._render()
            if self._handle_events():
                return

    def _render(self) -> None:
        """Renders the settings panel and its current values."""
        self.screen.fill(BLACK)
        _draw_centered_text(self.screen, "title", "GLOBAL SETTINGS", 25)

        panel_rect = pygame.Rect(140, 90, 800, 530)
        pygame.draw.rect(self.screen, (20, 22, 28), panel_rect, border_radius=12)
        pygame.draw.rect(self.screen, (60, 65, 80), panel_rect, width=2, border_radius=12)

        _draw_section_header(self.screen, "AUDIO", 100, 180, 940)
        _draw_setting_row(self.screen, "Music Volume", 140, f"{int(SETTINGS['music_vol'] * 100)}%", progress_ratio=SETTINGS['music_vol'])
        _draw_setting_row(self.screen, "Hitsound Volume", 190, f"{int(SETTINGS.get('hitsound_vol', 0.5) * 100)}%", progress_ratio=SETTINGS.get("hitsound_vol", 0.5))

        _draw_section_header(self.screen, "GAMEPLAY", 240, 180, 940)
        _draw_setting_row(self.screen, "Background Dim", 270, f"{int(SETTINGS.get('bg_dim', 0.7) * 100)}%", progress_ratio=SETTINGS.get("bg_dim", 0.7))
        _draw_setting_row(self.screen, "Scroll Speed", 320, str(SETTINGS["scroll_speed"]), progress_ratio=SETTINGS["scroll_speed"] / 40.0)

        # Draw label manually to match the interactive toggle button row
        lbl_surf = assets.fonts["small"].render("Early/Late Indicator", True, (200, 200, 220))
        self.screen.blit(lbl_surf, (180, 380))

        _draw_section_header(self.screen, "CALIBRATION", 420, 180, 940)
        _draw_setting_row(self.screen, "Audio Offset", 450, f"{SETTINGS['audio_offset']} ms", val_box_w=160)

        _draw_section_header(self.screen, "CONTROLS", 510, 180, 940)
        lbl_surf = assets.fonts["regular"].render("Lane Keybinds", True, (200, 200, 220))
        self.screen.blit(lbl_surf, (180, 545))

        if self.waiting_for_key != -1:
            wait_surf = assets.fonts["small"].render("Press any key...", True, (255, 255, 0))
            self.screen.blit(wait_surf, (390, 550))

        for btn in self.all_btns + self.key_btns:
            btn.draw(self.screen)

        pygame.display.flip()

    def _handle_events(self) -> bool:
        """Processes input handling and updates configuration dictionary."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            # Handle Key Remapping Interception
            if self.waiting_for_key != -1:
                if event.type == pygame.KEYDOWN and event.key != pygame.K_ESCAPE:
                    SETTINGS["KEYS"][self.waiting_for_key] = event.key
                    self.key_btns[self.waiting_for_key].text = pygame.key.name(event.key).upper()
                    self.key_btns[self.waiting_for_key].waiting_input = False
                    save_settings()
                    self.waiting_for_key = -1
                continue

            # Standard Button Routing
            if self.btn_vol_up.handle_event(event):
                SETTINGS["music_vol"] = round(min(1.0, SETTINGS["music_vol"] + 0.1), 1)
                pygame.mixer.music.set_volume(SETTINGS["music_vol"])
                save_settings()
            elif self.btn_vol_dn.handle_event(event):
                SETTINGS["music_vol"] = round(max(0.0, SETTINGS["music_vol"] - 0.1), 1)
                pygame.mixer.music.set_volume(SETTINGS["music_vol"])
                save_settings()
            elif self.btn_hs_up.handle_event(event):
                SETTINGS["hitsound_vol"] = round(min(1.0, SETTINGS.get("hitsound_vol", 0.5) + 0.1), 1)
                for s in assets.sounds.values():
                    s.set_volume(SETTINGS["hitsound_vol"])
                save_settings()
            elif self.btn_hs_dn.handle_event(event):
                SETTINGS["hitsound_vol"] = round(max(0.0, SETTINGS.get("hitsound_vol", 0.5) - 0.1), 1)
                for s in assets.sounds.values():
                    s.set_volume(SETTINGS["hitsound_vol"])
                save_settings()
            elif self.btn_dim_up.handle_event(event):
                SETTINGS["bg_dim"] = round(min(1.0, SETTINGS.get("bg_dim", 0.7) + 0.1), 1)
                save_settings()
            elif self.btn_dim_dn.handle_event(event):
                SETTINGS["bg_dim"] = round(max(0.0, SETTINGS.get("bg_dim", 0.7) - 0.1), 1)
                save_settings()
            elif self.btn_spd_up.handle_event(event):
                SETTINGS["scroll_speed"] = min(40, SETTINGS["scroll_speed"] + 1)
                save_settings()
            elif self.btn_spd_dn.handle_event(event):
                SETTINGS["scroll_speed"] = max(1, SETTINGS["scroll_speed"] - 1)
                save_settings()
            elif self.btn_ind_tog.handle_event(event):
                # Instantly flip setting and update the button text
                SETTINGS["show_early_late"] = not SETTINGS.get("show_early_late", True)
                self.btn_ind_tog.text = "ON" if SETTINGS["show_early_late"] else "OFF"
                save_settings()
            elif self.btn_off_m5.handle_event(event):
                SETTINGS["audio_offset"] -= 5
                save_settings()
            elif self.btn_off_m1.handle_event(event):
                SETTINGS["audio_offset"] -= 1
                save_settings()
            elif self.btn_off_p1.handle_event(event):
                SETTINGS["audio_offset"] += 1
                save_settings()
            elif self.btn_off_p5.handle_event(event):
                SETTINGS["audio_offset"] += 5
                save_settings()
            elif self.btn_back.handle_event(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                return True
            else:
                for i, btn in enumerate(self.key_btns):
                    if btn.handle_event(event):
                        self.waiting_for_key = i
                        btn.waiting_input = True
                        break
        return False


class PauseSettingsMenu:
    """Compact settings menu overlay accessible during active gameplay."""

    def __init__(self, screen: pygame.Surface, engine) -> None:
        self.screen = screen
        self.engine = engine

        self.btn_vol_dn = Button(550, 190, 40, 40, "-")
        self.btn_vol_up = Button(770, 190, 40, 40, "+")
        self.btn_hs_dn = Button(550, 240, 40, 40, "-")
        self.btn_hs_up = Button(770, 240, 40, 40, "+")

        self.btn_dim_dn = Button(550, 320, 40, 40, "-")
        self.btn_dim_up = Button(770, 320, 40, 40, "+")
        self.btn_spd_dn = Button(550, 370, 40, 40, "-")
        self.btn_spd_up = Button(770, 370, 40, 40, "+")

        # Aligned perfectly with the center X (680) of the Pause Menu boxes
        ind_text = "ON" if SETTINGS.get("show_early_late", True) else "OFF"
        self.btn_ind_tog = Button(600, 420, 160, 40, ind_text)

        self.btn_back = Button(WIDTH // 2 - 100, 560, 200, 50, "Back")

        self.all_btns = [
            self.btn_vol_dn, self.btn_vol_up, self.btn_hs_dn, self.btn_hs_up,
            self.btn_dim_dn, self.btn_dim_up, self.btn_spd_dn, self.btn_spd_up, self.btn_ind_tog, self.btn_back
        ]

    def run(self) -> None:
        """Main execution loop for the Pause Settings menu."""
        while True:
            self._render()
            if self._handle_events():
                return

    def _render(self) -> None:
        """Renders the settings panel and its current values."""
        self.screen.fill(BLACK)
        _draw_centered_text(self.screen, "title", "PAUSE SETTINGS", 70)

        panel_rect = pygame.Rect(240, 140, 600, 390)
        pygame.draw.rect(self.screen, (20, 22, 28), panel_rect, border_radius=12)
        pygame.draw.rect(self.screen, (60, 65, 80), panel_rect, width=2, border_radius=12)

        _draw_section_header(self.screen, "AUDIO", 150, 280, 840)
        _draw_setting_row(self.screen, "Music Volume", 190, f"{int(SETTINGS['music_vol'] * 100)}%", progress_ratio=SETTINGS["music_vol"], val_box_w=160, center_x=680, label_x=280)
        _draw_setting_row(self.screen, "Hitsound Volume", 240, f"{int(SETTINGS.get('hitsound_vol', 0.5) * 100)}%", progress_ratio=SETTINGS.get("hitsound_vol", 0.5), val_box_w=160, center_x=680, label_x=280)

        _draw_section_header(self.screen, "GAMEPLAY", 290, 280, 840)
        _draw_setting_row(self.screen, "Background Dim", 320, f"{int(SETTINGS.get('bg_dim', 0.7) * 100)}%", progress_ratio=SETTINGS.get("bg_dim", 0.7), val_box_w=160, center_x=680, label_x=280)
        _draw_setting_row(self.screen, "Scroll Speed", 370, str(SETTINGS["scroll_speed"]), progress_ratio=SETTINGS["scroll_speed"] / 40.0, val_box_w=160, center_x=680, label_x=280)

        # Draw label manually to match the interactive toggle button row
        lbl_surf = assets.fonts["small"].render("Early/Late Indicator", True, (200, 200, 220))
        self.screen.blit(lbl_surf, (280, 430))

        info_surf = assets.fonts["tiny"].render("(Exit pause menu to apply gameplay changes)", True, (120, 120, 140))
        self.screen.blit(info_surf, info_surf.get_rect(center=(WIDTH // 2, 510)))

        for btn in self.all_btns:
            btn.draw(self.screen)

        pygame.display.flip()

    def _handle_events(self) -> bool:
        """Processes input and updates engine configuration directly."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                pygame.quit()
                sys.exit()

            if self.btn_back.handle_event(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                return True
            elif self.btn_vol_up.handle_event(event):
                SETTINGS["music_vol"] = round(min(1.0, SETTINGS["music_vol"] + 0.1), 1)
                pygame.mixer.music.set_volume(SETTINGS["music_vol"])
                save_settings()
            elif self.btn_vol_dn.handle_event(event):
                SETTINGS["music_vol"] = round(max(0.0, SETTINGS["music_vol"] - 0.1), 1)
                pygame.mixer.music.set_volume(SETTINGS["music_vol"])
                save_settings()
            elif self.btn_hs_up.handle_event(event):
                SETTINGS["hitsound_vol"] = round(min(1.0, SETTINGS.get("hitsound_vol", 0.5) + 0.1), 1)
                for s in assets.sounds.values():
                    s.set_volume(SETTINGS["hitsound_vol"])
                save_settings()
            elif self.btn_hs_dn.handle_event(event):
                SETTINGS["hitsound_vol"] = round(max(0.0, SETTINGS.get("hitsound_vol", 0.5) - 0.1), 1)
                for s in assets.sounds.values():
                    s.set_volume(SETTINGS["hitsound_vol"])
                save_settings()
            elif self.btn_dim_up.handle_event(event):
                SETTINGS["bg_dim"] = round(min(1.0, SETTINGS.get("bg_dim", 0.7) + 0.1), 1)
                save_settings()
            elif self.btn_dim_dn.handle_event(event):
                SETTINGS["bg_dim"] = round(max(0.0, SETTINGS.get("bg_dim", 0.7) - 0.1), 1)
                save_settings()
            elif self.btn_spd_up.handle_event(event):
                SETTINGS["scroll_speed"] = min(40, SETTINGS["scroll_speed"] + 1)
                self.engine.scroll_speed = SETTINGS["scroll_speed"]
                self.engine.approach_time = 10.0 / self.engine.scroll_speed
                save_settings()
            elif self.btn_spd_dn.handle_event(event):
                SETTINGS["scroll_speed"] = max(1, SETTINGS["scroll_speed"] - 1)
                self.engine.scroll_speed = SETTINGS["scroll_speed"]
                self.engine.approach_time = 10.0 / self.engine.scroll_speed
                save_settings()
            elif self.btn_ind_tog.handle_event(event):
                # Instantly flip setting and update the button text
                SETTINGS["show_early_late"] = not SETTINGS.get("show_early_late", True)
                self.btn_ind_tog.text = "ON" if SETTINGS["show_early_late"] else "OFF"
                save_settings()
        return False


def main_options_menu(screen: pygame.Surface) -> None:
    """Wrapper to instantiate and run the GlobalSettingsMenu."""
    GlobalSettingsMenu(screen).run()


def pause_options_menu(screen: pygame.Surface, engine) -> None:
    """Wrapper to instantiate and run the PauseSettingsMenu."""
    PauseSettingsMenu(screen, engine).run()