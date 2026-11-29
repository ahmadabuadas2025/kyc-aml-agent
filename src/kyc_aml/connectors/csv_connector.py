import csv
from collections.abc import Iterator
from pathlib import Path
from typing import Any


class CsvConnector:
    def __init__(self, path: str | Path, delimiter: str = ","):
        self.path = Path(path)
        self.delimiter = delimiter

    def read(self) -> Iterator[dict[str, Any]]:
        with self.path.open(newline="", encoding="utf-8-sig") as f:
            yield from csv.DictReader(f, delimiter=self.delimiter)
