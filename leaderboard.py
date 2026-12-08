import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

from game import ROUND_DURATIONS, Difficulty


@dataclass(frozen=True)
class ScoreCategory:
    difficulty: Difficulty
    seconds: int

    def __post_init__(self) -> None:
        if self.seconds not in ROUND_DURATIONS:
            raise ValueError("a leaderboard requires a preset duration")


@dataclass(frozen=True)
class ScoreEntry:
    player_name: str
    points: int


class Leaderboard:
    def __init__(self, path: Path) -> None:
        self._path = path

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self._path, timeout=0.1)) as connection, connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS scores (
                    difficulty TEXT NOT NULL,
                    duration INTEGER NOT NULL,
                    points INTEGER NOT NULL CHECK (points >= 0),
                    player_name TEXT NOT NULL DEFAULT ''
                )
            """)
            player_column = "SELECT 1 FROM pragma_table_info('scores') WHERE name = 'player_name'"
            if connection.execute(player_column).fetchone() is None:
                # Another instance may upgrade the table while this instance waits for the lock.
                connection.execute("BEGIN IMMEDIATE")
                if connection.execute(player_column).fetchone() is None:
                    connection.execute("ALTER TABLE scores ADD COLUMN player_name TEXT NOT NULL DEFAULT ''")
            connection.execute("""
                CREATE INDEX IF NOT EXISTS scores_by_category ON scores (difficulty, duration, points DESC)
            """)
            yield connection

    def record(self, category: ScoreCategory, points: int, player_name: str) -> None:
        player_name = player_name.strip()
        if not player_name:
            raise ValueError("enter a name for the scoreboard")
        with self._connection() as connection:
            connection.execute(
                "INSERT INTO scores (difficulty, duration, points, player_name) VALUES (?, ?, ?, ?)",
                (category.difficulty.value, category.seconds, points, player_name),
            )

    def top_scores(self, category: ScoreCategory) -> list[ScoreEntry]:
        with self._connection() as connection:
            rows = connection.execute(
                "SELECT player_name, points FROM scores WHERE difficulty = ? AND duration = ? "
                "ORDER BY points DESC, rowid LIMIT 10",
                (category.difficulty.value, category.seconds),
            )
            return [ScoreEntry(name, points) for name, points in rows]
