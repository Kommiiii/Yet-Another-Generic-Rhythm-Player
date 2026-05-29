"""
Score Management System.
Handles calculating accuracy, determining letter grades, and persisting local scores to a JSON file.
"""
import json
import os
from datetime import datetime
from typing import List, Dict, Any

from src.utilities.constants import SCORES_FILE


def _load_all() -> Dict[str, Any]:
    """Internal helper to load all locally saved scores from disk safely."""
    if not os.path.exists(SCORES_FILE):
        return {}
    try:
        with open(SCORES_FILE, "r") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def calculate_accuracy(stats: Dict[str, int], total_notes: int) -> float:
    """Calculates the weighted accuracy percentage based on hit judgments."""
    if total_notes == 0:
        return 0.0
    weighted = (stats["PERFECT"] * 300 + stats["GREAT"] * 100 + stats["GOOD"] * 50)
    max_score = total_notes * 300
    return (weighted / max_score) * 100.0


def calculate_grade(accuracy: float) -> str:
    """Determines the letter grade (SS to D) based on the accuracy percentage."""
    if accuracy == 100.0:
        return "SS"
    elif accuracy >= 95.0:
        return "S"
    elif accuracy >= 90.0:
        return "A"
    elif accuracy >= 80.0:
        return "B"
    elif accuracy >= 70.0:
        return "C"
    else:
        return "D"


def save_score(song_key: str, diff_name: str, score: int, max_combo: int, stats: Dict[str, int], total_notes: int) -> None:
    """Generates a score entry and appends it to the local leaderboard JSON file."""
    data = _load_all()
    key = f"{song_key}||{diff_name}"

    accuracy = calculate_accuracy(stats, total_notes)
    grade = calculate_grade(accuracy)

    entry = {
        "score": score,
        "grade": grade,
        "max_combo": max_combo,
        "accuracy": round(accuracy, 2),
        "stats": stats,
        "date": datetime.now().strftime("%Y-%m-%d %H:%M")
    }

    if key not in data:
        data[key] = []

    data[key].append(entry)
    data[key].sort(key=lambda x: x["score"], reverse=True)
    # Maintain only the top 10 local scores per difficulty to save space
    data[key] = data[key][:10]

    try:
        with open(SCORES_FILE, "w") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass


def get_scores(song_key: str, diff_name: str) -> List[Dict[str, Any]]:
    """Retrieves the list of top scores for a specific beatmap difficulty."""
    data = _load_all()
    key = f"{song_key}||{diff_name}"
    return data.get(key, [])