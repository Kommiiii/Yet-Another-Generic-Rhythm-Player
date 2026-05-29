"""
Main Entry Point for Yet Another Generic Rhythm Player (YAGRP).
Bootstraps Pygame, initializes core subsystems (audio, assets), and launches the main menu.
"""
import pygame

from src.utilities.constants import WIDTH, HEIGHT
from src.core.audio_manager import audio
from src.utilities.asset_loader import assets
from src.interface.menu_screens import main_menu


def main() -> None:
    """Initializes game components, creates the display window, and starts the game loop."""
    pygame.init()
    audio.init_audio()

    screen = pygame.display.set_mode((WIDTH, HEIGHT))
    pygame.display.set_caption("Yet Another Generic Rhythm Player")

    # Preload all fonts, sounds, and UI graphics into memory
    assets.load_all()

    # Pass control to the main menu UI state
    main_menu(screen)


if __name__ == "__main__":
    main()