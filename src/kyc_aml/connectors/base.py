"""Connector interface. Every data source (CSV, Postgres, API, ...) returns raw rows.

Connectors know HOW to read a source, nothing about meaning. Meaning is the mapper's job.
In the SaaS stage these become plugins / MCP servers.
"""
from collections.abc import Iterator
from typing import Any, Protocol


class Connector(Protocol):
    def read(self) -> Iterator[dict[str, Any]]: ...
