"""
Asset Loader Pipeline.
A singleton manager that pre-loads fonts, sounds, backgrounds, and procedural UI surfaces
into memory to guarantee high-performance, stutter-free rendering during gameplay.
"""
import os
import pygame
import logging
from typing import Dict, Optional

from src.utilities.constants import WIDTH, HEIGHT

# Configure standardized logging for the asset pipeline
logging.basicConfig(level=logging.WARNING, format="%(levelname)s - AssetLoader - %(message)s")


class AssetLoader:
    """Singleton class handling the loading, caching, and serving of all game assets."""

    def __init__(self) -> None:
        self.fonts: Dict[str, pygame.font.Font] = {}
        self.sounds: Dict[str, pygame.mixer.Sound] = {}
        self.skins: Dict[str, pygame.Surface] = {}
        self.surfaces: Dict[str, pygame.Surface] = {}
        self.images: Dict[str, pygame.Surface] = {}

    def load_all(self) -> None:
        """Entry point for loading all baseline assets at game startup."""
        if not pygame.get_init():
            pygame.init()

        self.load_fonts()
        self.load_sounds()
        self.load_ui_images()
        self._create_default_surfaces()

    def load_fonts(self) -> None:
        """Loads system fonts with massive Unicode support (for stars, symbols)."""
        try:
            font_prefs = ["segoeui", "segoeuisymbol", "arial", "tahoma", "msgothic"]

            self.fonts["tiny"] = pygame.font.SysFont(font_prefs, 18)
            self.fonts["small"] = pygame.font.SysFont(font_prefs, 24)
            self.fonts["regular"] = pygame.font.SysFont(font_prefs, 28)

            self.fonts["title"] = pygame.font.SysFont(font_prefs, 48, bold=True)
            self.fonts["huge"] = pygame.font.SysFont(font_prefs, 80, bold=True)
            self.fonts["score"] = pygame.font.SysFont(font_prefs, 36, bold=True)
            self.fonts["acc"] = pygame.font.SysFont(font_prefs, 28, bold=True)
            self.fonts["grade"] = pygame.font.SysFont(font_prefs, 60, bold=True)
            self.fonts["judgment"] = pygame.font.SysFont(font_prefs, 40, bold=True, italic=True)
        except pygame.error as e:
            logging.error(f"Critical font loading failure: {e}")

    def load_sounds(self) -> None:
        """Loads essential hit and miss sound effects."""
        sound_dir = os.path.join("assets", "sounds")
        if not os.path.exists(sound_dir):
            logging.warning(f"Sound directory not found at: {sound_dir}")
            return

        expected_sounds = ["hit.wav", "miss.wav", "fail.wav", "win.wav"]
        for filename in expected_sounds:
            path = os.path.join(sound_dir, filename)
            if os.path.exists(path):
                try:
                    name = os.path.splitext(filename)[0]
                    self.sounds[name] = pygame.mixer.Sound(path)
                except pygame.error as e:
                    logging.error(f"Corrupted or invalid sound file '{filename}': {e}")
            else:
                logging.warning(f"Missing expected sound asset: {filename}")

    def load_ui_images(self) -> None:
        """Safely attempts to load and proportionally scale the custom YAGRP logo."""
        logo_path = None
        for ext in ["png", "jpg", "jpeg"]:
            test_path = os.path.join("assets", f"yagpr_logo.{ext}")
            if os.path.exists(test_path):
                logo_path = test_path
                break

        if logo_path:
            try:
                raw_logo = pygame.image.load(logo_path).convert_alpha()
                img_w, img_h = raw_logo.get_size()

                # Restrict to a maximum safe zone size
                scale = min(900 / img_w, 260 / img_h)
                if scale < 1.0:
                    new_w, new_h = int(img_w * scale), int(img_h * scale)
                    final_logo = pygame.transform.smoothscale(raw_logo, (new_w, new_h))
                else:
                    final_logo = raw_logo

                self.images["logo"] = final_logo
            except pygame.error as e:
                logging.error(f"Failed to load UI logo '{logo_path}': {e}")
        else:
            logging.warning("Custom logo not found (tried .png and .jpg). Will fallback to text.")

    @staticmethod
    def load_background(path: Optional[str]) -> Optional[pygame.Surface]:
        """Safely attempts to load and proportionally format a beatmap background dynamically."""
        if not path or not os.path.exists(path):
            return None

        try:
            raw_bg = pygame.image.load(path).convert()
            img_w, img_h = raw_bg.get_size()

            # Scale to fit the screen without distorting aspect ratio
            scale = max(WIDTH / img_w, HEIGHT / img_h)
            new_w, new_h = int(img_w * scale), int(img_h * scale)

            scaled_bg = pygame.transform.smoothscale(raw_bg, (new_w, new_h))
            final_bg = pygame.Surface((WIDTH, HEIGHT)).convert()

            bg_x = (WIDTH - new_w) // 2
            bg_y = (HEIGHT - new_h) // 2
            final_bg.blit(scaled_bg, (bg_x, bg_y))

            return final_bg
        except (pygame.error, FileNotFoundError) as e:
            logging.error(f"Failed to load beatmap background at '{path}': {e}")
            return None

    def _create_default_surfaces(self) -> None:
        """Generates procedural UI surfaces (dimmers, flashes) to save disk space and load times."""
        try:
            dimmer = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA).convert_alpha()
            dimmer.fill((0, 0, 0, 160))
            self.surfaces["dimmer"] = dimmer

            flash = pygame.Surface((77, HEIGHT), pygame.SRCALPHA).convert_alpha()
            flash.fill((255, 255, 255, 60))
            self.surfaces["lane_flash"] = flash
        except pygame.error as e:
            logging.error(f"Failed to generate procedural surfaces: {e}")


# Global singleton instance accessible project-wide
assets = AssetLoader()