"""
Reusable UI Components.
Provides modular, optimized UI elements like text truncation, Buttons, and Context Menus.
"""
import pygame
from typing import List, Tuple, Optional

from src.utilities.constants import WHITE, GRAY, WIDTH, HEIGHT
from src.utilities.asset_loader import assets


def truncate_text(text: str, font: pygame.font.Font, max_width: int) -> str:
    """Truncates text with an ellipsis if it exceeds the maximum allowable pixel width."""
    if font.size(text)[0] <= max_width:
        return text

    ellipsis = "..."
    while len(text) > 0 and font.size(text + ellipsis)[0] > max_width:
        text = text[:-1]
    return text + ellipsis


class Button:
    """A standard interactive UI Button with hover states and cached text rendering."""

    def __init__(self, x: int, y: int, w: int, h: int, text: str) -> None:
        self.rect = pygame.Rect(x, y, w, h)
        self._text = text
        self.is_hovered = False
        self.waiting_input = False

        # Cache text surface to avoid drawing strings 60 times a second
        self.text_surf = assets.fonts["regular"].render(self._text, True, WHITE)
        self.text_rect = self.text_surf.get_rect(center=self.rect.center)

    @property
    def text(self) -> str:
        return self._text

    @text.setter
    def text(self, new_text: str) -> None:
        """Dynamically updates the text surface only when the text changes."""
        self._text = new_text
        self.text_surf = assets.fonts["regular"].render(self._text, True, WHITE)
        self.text_rect = self.text_surf.get_rect(center=self.rect.center)

    def draw(self, surface: pygame.Surface) -> None:
        """Renders the button to the target surface."""
        border_color = WHITE if self.is_hovered else GRAY
        if self.waiting_input:
            border_color = (255, 255, 0)

        pygame.draw.rect(surface, (15, 15, 20), self.rect)
        pygame.draw.rect(surface, border_color, self.rect, width=2, border_radius=3)
        surface.blit(self.text_surf, self.text_rect)

    def handle_event(self, event: pygame.event.Event) -> bool:
        """Processes mouse input and returns True if clicked."""
        if event.type == pygame.MOUSEMOTION:
            self.is_hovered = self.rect.collidepoint(event.pos)
        elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            if self.is_hovered:
                return True
        return False


class ContextMenu:
    """A drop-down style Context Menu (usually opened via right-click) for secondary options."""

    def __init__(self, options: List[str], pos: Tuple[int, int], font: pygame.font.Font) -> None:
        self.options = options
        self.font = font
        self.padding = 12
        self.line_height = self.font.get_linesize() + 10
        self.width = max([self.font.size(opt)[0] for opt in options]) + self.padding * 2
        self.height = len(options) * self.line_height

        # Clamp menu position so it doesn't render off-screen
        x, y = pos
        if x + self.width > WIDTH: x = WIDTH - self.width
        if y + self.height > HEIGHT: y = HEIGHT - self.height

        self.rect = pygame.Rect(x, y, self.width, self.height)
        self.hovered_index = -1
        self.is_open = True

        # Cache text surfaces for menu options
        self.option_surfaces = []
        for opt in self.options:
            color = (255, 100, 100) if "Delete" in opt else WHITE
            surf = self.font.render(opt, True, color)
            self.option_surfaces.append(surf)

    def draw(self, surface: pygame.Surface) -> None:
        """Renders the context menu and its items."""
        if not self.is_open:
            return

        # Drop shadow effect
        shadow_rect = self.rect.copy()
        shadow_rect.x += 4
        shadow_rect.y += 4
        pygame.draw.rect(surface, (10, 10, 15), shadow_rect, border_radius=4)

        # Panel Background
        pygame.draw.rect(surface, (35, 35, 45), self.rect, border_radius=4)
        pygame.draw.rect(surface, (80, 80, 100), self.rect, width=1, border_radius=4)

        for i, opt_surf in enumerate(self.option_surfaces):
            opt_rect = pygame.Rect(
                self.rect.x + 1,
                self.rect.y + 1 + i * self.line_height,
                self.width - 2,
                self.line_height
            )
            if i == self.hovered_index:
                pygame.draw.rect(surface, (60, 60, 80), opt_rect, border_radius=3)

            surface.blit(opt_surf, (self.rect.x + self.padding, self.rect.y + 5 + i * self.line_height))

    def handle_event(self, event: pygame.event.Event) -> Optional[str]:
        """Processes hover states and option selections."""
        if not self.is_open:
            return None

        if event.type == pygame.MOUSEMOTION:
            if self.rect.collidepoint(event.pos):
                self.hovered_index = (event.pos[1] - self.rect.y) // self.line_height
            else:
                self.hovered_index = -1
        elif event.type == pygame.MOUSEBUTTONDOWN:
            if event.button == 1:
                if self.rect.collidepoint(event.pos) and self.hovered_index != -1:
                    self.is_open = False
                    return self.options[self.hovered_index]
            self.is_open = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.is_open = False

        return None