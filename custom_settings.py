from dataclasses import fields, replace
from pathlib import Path

from PySide6.QtCore import QSettings

from game import ROUND_DURATIONS, Difficulty, IntRange, Operation, ProblemRanges
from leaderboard import ScoreCategory


class UserSettings:
    def __init__(self, path: Path) -> None:
        self._settings = QSettings(str(path), QSettings.Format.IniFormat)

    @property
    def theme(self) -> str:
        mode = self._settings.value("appearance/theme", "light", type=str)
        return mode if mode in ("light", "dark") else "light"

    @property
    def custom_time(self) -> str:
        text = self._settings.value("round/customSeconds", "90", type=str)
        return self._normalize_custom_time(text) or "90"

    @property
    def leaderboard_category(self) -> ScoreCategory:
        name = self._settings.value("leaderboard/difficulty", Difficulty.EASY.value, type=str)
        try:
            difficulty = Difficulty(name)
        except ValueError:
            difficulty = Difficulty.EASY
        seconds = self._settings.value("leaderboard/seconds", 60, type=int)
        return ScoreCategory(difficulty, seconds if seconds in ROUND_DURATIONS else 60)

    def remember_theme(self, mode: str) -> None:
        self._settings.setValue("appearance/theme", mode)

    def remember_leaderboard_category(self, category: ScoreCategory) -> None:
        self._settings.setValue("leaderboard/difficulty", category.difficulty.value)
        self._settings.setValue("leaderboard/seconds", category.seconds)

    def remember_custom_time(self, text: str) -> bool:
        normalized = self._normalize_custom_time(text)
        if normalized is None:
            return False
        self._settings.setValue("round/customSeconds", normalized)
        return True

    def sync(self) -> bool:
        self._settings.sync()
        return self._settings.status() == QSettings.Status.NoError

    @staticmethod
    def _normalize_custom_time(text: str) -> str | None:
        try:
            seconds = int(text)
            # The round's deadline is stored as a float.
            return str(seconds) if float(seconds) > 0 else None
        except (TypeError, ValueError, OverflowError):
            return None

    def load_custom(self, defaults: ProblemRanges) -> tuple[tuple[Operation, ...], ProblemRanges] | None:
        names = self._settings.value("customDifficulty/operations", "", type=str)
        if not names:
            return None
        try:
            operations = tuple(dict.fromkeys(Operation(name.strip()) for name in names.split(",")))
            updates = {}
            for field in fields(defaults):
                key = f"customDifficulty/{field.name}"
                if not self._settings.contains(key):
                    continue
                value = self._settings.value(key, type=str)
                if isinstance(getattr(defaults, field.name), IntRange):
                    low, high = map(int, value.split(":"))
                    updates[field.name] = IntRange(low, high)
                else:
                    updates[field.name] = int(value)
            return operations, replace(defaults, **updates)
        except (AttributeError, TypeError, ValueError):
            return None

    def save_custom(self, operations: tuple[Operation, ...], ranges: ProblemRanges) -> bool:
        self._settings.setValue("customDifficulty/operations", ",".join(operation.value for operation in operations))
        for field in fields(ranges):
            value = getattr(ranges, field.name)
            text = f"{value.minimum}:{value.maximum}" if isinstance(value, IntRange) else str(value)
            self._settings.setValue(f"customDifficulty/{field.name}", text)
        return self.sync()
