# YAGRP (Yet Another Generic Rhythm Player)

A lightweight, custom rhythm game engine built from scratch in Python using Pygame-CE. Originally developed as a final academic project.

## Key Features

* Native osu!mania Support: No manual extraction needed. Drag and drop standard .osz beatmap archives directly into the game window. The engine automatically unpacks the archive, extracts the audio and background images, and parses the .osu charts into an optimized internal JSON structure.
* Kind-of-Accurate Difficulty Scaling: Implements the official osu!mania strain-decay algorithm. Instead of using basic Notes-Per-Second (NPS) calculations, YAGRP groups notes into 10ms windows and calculates rolling strain with exponential decay to assign accurate Star Ratings, preventing falsely inflated difficulties on charts with dense chords.
* Dynamic In-Game Settings: Features global and pause menus that allow real-time, persistent adjustments to:
  * Scroll Speed
  * Background Dim
  * Audio Offset Calibration (ms)
  * Custom Lane Keybinds
  * Early/Late Hit Indicator Toggle
  * Music & Hitsound Volume Mixing

## Installation & Setup

### Option 1: Play the Standalone Build (Windows)
1. Download the latest .zip from the Releases tab.
2. Extract the entire folder to your local drive. (Running the executable directly from inside the ZIP archive will cause audio and assets to fail to load.)
3. Run main.exe to launch the game.

### Option 2: Run from Source
If you want to run the engine from the source code:
1. Clone this repository:
   git clone https://github.com/Kommiiii/Yet-Another-Generic-Rhythm-Player.git
2. Install the required dependency:
   pip install pygame-ce>=2.5.0
3. Run the engine:
   python main.py

## How to Play
1. Launch the game.
2. Download your favorite 4-key osu!mania beatmaps (.osz format).
3. Drag and drop the .osz file directly into the YAGRP window to import it.
4. Select the song from the menu and play.

## Built With
* Python 3
* Pygame-CE (Community Edition)
