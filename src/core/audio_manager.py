"""
Audio Subsystem Manager.
Handles initializing Pygame's mixer with optimized buffer settings to reduce latency,
and provides standardized functions for playing tracks, stopping music, and looping previews.
"""
import os
import pygame
import logging
from typing import Optional

# Configure standardized logging for the audio pipeline
logging.basicConfig(level=logging.WARNING, format="%(levelname)s - AudioManager - %(message)s")


class AudioManager:
    """Singleton class managing Pygame's music mixer and preview streams."""

    def __init__(self) -> None:
        self.current_music_path: Optional[str] = None

    def init_audio(self) -> None:
        """
        Pre-initializes the mixer with rhythm-game optimized settings.
        A smaller buffer size significantly reduces input-to-audio latency.
        """
        try:
            pygame.mixer.pre_init(frequency=44100, size=-16, channels=2, buffer=512)
            if not pygame.mixer.get_init():
                pygame.mixer.init()
        except pygame.error as e:
            logging.error(f"Failed to initialize Pygame mixer: {e}")

    def load_music(self, path: str, volume: float = 0.5) -> bool:
        """Pre-loads a music track into memory without immediately playing it."""
        if not os.path.exists(path):
            logging.error(f"Music file not found: {path}")
            return False

        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(volume)
            self.current_music_path = path
            return True
        except pygame.error as e:
            logging.error(f"Pygame failed to load music '{path}': {e}")
            return False

    def play_music(self, start_time: float = 0.0) -> None:
        """Starts the currently loaded track from a specific timestamp."""
        try:
            if self.current_music_path:
                pygame.mixer.music.play(start=start_time)
        except pygame.error as e:
            logging.error(f"Failed to play music: {e}")

    def play_preview(self, path: str, volume: float = 0.5, start_time: float = 30.0) -> None:
        """Dedicated function for handling menu previews with infinite looping."""
        if not os.path.exists(path):
            return

        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.load(path)
            pygame.mixer.music.set_volume(volume)
            pygame.mixer.music.play(loops=-1, start=start_time)
        except pygame.error as e:
            logging.warning(f"Audio preview failed for '{path}': {e}")

    def stop(self) -> None:
        """Safely halts music and releases the file lock."""
        try:
            if pygame.mixer.music.get_busy():
                pygame.mixer.music.stop()
            pygame.mixer.music.unload()
            self.current_music_path = None
        except pygame.error as e:
            logging.error(f"Error while stopping music: {e}")


# Global singleton instance accessible project-wide
audio = AudioManager()