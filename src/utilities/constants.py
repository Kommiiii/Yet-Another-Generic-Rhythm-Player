"""
Global Constants and Settings Manager.
Stores screen dimensions, layout metrics, color palettes, and handles JSON settings I/O.
"""
import pygame
import json
import os
from typing import Dict, Tuple, Any

# ==========================================
# DISPLAY & PHYSICS (Native Resolution: 1080x720)
# ==========================================
WIDTH: int = 1080
HEIGHT: int = 720
FPS: int = 60

# ==========================================
# FILE PATHS
# ==========================================
ASSETS_DIR: str = "assets"
BEATMAPS_DIR: str = os.path.join(ASSETS_DIR, "beatmaps")
SKINS_DIR: str = os.path.join(ASSETS_DIR, "skins", "default")
SONGS_DIR: str = os.path.join(ASSETS_DIR, "songs")
SCORES_FILE: str = "scores.json"
SETTINGS_FILE: str = "settings.json"

# ==========================================
# TIMING & PLAYFIELD METRICS
# ==========================================
PERFECT_WIN = 0.060
GREAT_WIN = 0.120
GOOD_WIN = 0.180

LANE_WIDTH: int = 77
START_X: int = (WIDTH - (LANE_WIDTH * 4)) // 2
HIT_Y: int = 620
SPAWN_Y: int = 0
TRAVEL_DIST: int = HIT_Y - SPAWN_Y

# ==========================================
# COLORS & UI THEMES
# ==========================================
BLACK: Tuple[int, int, int] = (20, 20, 25)
WHITE: Tuple[int, int, int] = (255, 255, 255)
GRAY: Tuple[int, int, int] = (100, 100, 100)
BLUE: Tuple[int, int, int] = (100, 200, 255)
PURPLE: Tuple[int, int, int] = (150, 100, 255)
HEAD_COLOR: Tuple[int, int, int] = (200, 150, 255)
HIT_COLOR: Tuple[int, int, int] = (50, 255, 100)
RED: Tuple[int, int, int] = (255, 50, 50)
GREEN: Tuple[int, int, int] = (50, 255, 50)
HOVER_COLOR: Tuple[int, int, int] = (80, 80, 100)

JUDGMENT_COLORS: Dict[str, Tuple[int, int, int]] = {
    "PERFECT": (255, 215, 0),
    "GREAT": GREEN,
    "GOOD": (50, 50, 255),
    "MISS": RED
}

# ==========================================
# GLOBAL SETTINGS MANAGER
# ==========================================
DEFAULT_SETTINGS: Dict[str, Any] = {
    "KEYS": [pygame.K_d, pygame.K_f, pygame.K_j, pygame.K_k],
    "music_vol": 0.3,
    "sfx_vol": 0.8,
    "scroll_speed": 20,
    "audio_offset": 0,
    "show_early_late": True,
    "show_perfect": True,
    "show_great": True,
    "show_good": True,
    "hitsound_vol": 0.5,
    "bg_dim": 0.7
}


def load_settings() -> Dict[str, Any]:
    """Loads settings from JSON, falling back to defaults if corrupted or missing."""
    if not os.path.exists(SETTINGS_FILE):
        return DEFAULT_SETTINGS.copy()
    try:
        with open(SETTINGS_FILE, "r") as f:
            data = json.load(f)
            merged = DEFAULT_SETTINGS.copy()
            merged.update(data)
            return merged
    except (json.JSONDecodeError, OSError):
        return DEFAULT_SETTINGS.copy()


def save_settings() -> None:
    """Serializes the current SETTINGS dictionary directly to disk."""
    with open(SETTINGS_FILE, "w") as f:
        json.dump(SETTINGS, f, indent=4)


# Global settings dictionary loaded at startup
SETTINGS: Dict[str, Any] = load_settings()