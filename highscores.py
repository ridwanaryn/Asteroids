from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import date
import json
import os
from pathlib import Path
import tempfile


@dataclass
class HighScoreEntry:
    score: int
    wave: int
    accuracy: float
    date: str


class HighScoreManager:
    """Manages persistent Top-N arcade high scores stored as JSON."""

    def __init__(self, filepath: str | Path = "highscores.json", max_entries: int = 5) -> None:
        self.filepath: Path = Path(filepath)
        self.max_entries: int = max(0, int(max_entries))
        self.entries: list[HighScoreEntry] = self.load()

    @staticmethod
    def _sort_key(entry: HighScoreEntry) -> tuple[int, int, float]:
        return (entry.score, entry.wave, entry.accuracy)

    def _sort_and_trim(self, entries: list[HighScoreEntry]) -> list[HighScoreEntry]:
        sorted_entries = sorted(entries, key=self._sort_key, reverse=True)
        return sorted_entries[: self.max_entries]

    def load(self) -> list[HighScoreEntry]:
        """Load high scores from disk, returning [] safely if missing or corrupted."""
        if not self.filepath.exists():
            self.entries = []
            return self.entries

        try:
            raw_text = self.filepath.read_text(encoding="utf-8")
            data = json.loads(raw_text)
        except (OSError, UnicodeDecodeError, json.JSONDecodeError):
            self.entries = []
            return self.entries

        if not isinstance(data, list):
            self.entries = []
            return self.entries

        loaded: list[HighScoreEntry] = []
        for item in data:
            if not isinstance(item, dict):
                continue
            try:
                score = int(item["score"])
                wave = int(item["wave"])
                accuracy = float(item["accuracy"])
                entry_date = str(item["date"])
            except (KeyError, TypeError, ValueError):
                continue
            if score <= 0:
                continue
            loaded.append(
                HighScoreEntry(
                    score=score,
                    wave=wave,
                    accuracy=accuracy,
                    date=entry_date,
                )
            )

        self.entries = self._sort_and_trim(loaded)
        return self.entries

    def save(self) -> None:
        """Atomically persist current high score entries to JSON."""
        parent = self.filepath.parent
        parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(entry) for entry in self.entries]

        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{self.filepath.name}.",
            suffix=".tmp",
            dir=str(parent),
        )
        tmp_path = Path(tmp_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(payload, handle, indent=2)
                handle.write("\n")
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_path, self.filepath)
        except BaseException:
            try:
                tmp_path.unlink(missing_ok=True)
            except OSError:
                pass
            raise

    def record(self, score: int, wave: int, accuracy: float) -> tuple[bool, int | None]:
        """Record a run score, returning (is_new_best, 0-based rank or None)."""
        if score <= 0 or self.max_entries <= 0:
            return (False, None)

        new_entry = HighScoreEntry(
            score=int(score),
            wave=int(wave),
            accuracy=float(accuracy),
            date=date.today().isoformat(),
        )
        candidate_list = [*self.entries, new_entry]
        self.entries = self._sort_and_trim(candidate_list)

        rank_index = next(
            (idx for idx, entry in enumerate(self.entries) if entry is new_entry),
            None,
        )
        if rank_index is not None:
            self.save()
        is_new_best = rank_index == 0
        return (is_new_best, rank_index)

    def best_score(self) -> int:
        """Return the highest recorded score, or 0 if no scores exist."""
        return self.entries[0].score if self.entries else 0
