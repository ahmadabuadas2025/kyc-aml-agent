"""Connector plugins. Built-ins plus any package that registers an entry point:

    # in another package's pyproject.toml
    [project.entry-points."kyc_aml.connectors"]
    sftp = "my_pkg.sftp:SftpConnector"

A tenant.yaml then just says `connector: {type: sftp, ...}`: no change to this codebase.
(The same tools could also be served as MCP servers: see kyc_aml.mcp_server.)
"""
from importlib.metadata import entry_points
from typing import Any

from kyc_aml.connectors.base import Connector
from kyc_aml.connectors.csv_connector import CsvConnector
from kyc_aml.connectors.sql_connector import SqlConnector

BUILTIN = {
    "csv": lambda c: CsvConnector(c["path"], c.get("delimiter", ",")),
    "sql": lambda c: SqlConnector(c["url"], c["table"], c.get("limit")),
}


def available() -> list[str]:
    return sorted(set(BUILTIN) | {ep.name for ep in entry_points(group="kyc_aml.connectors")})


def build_connector(cfg: dict[str, Any]) -> Connector:
    kind = cfg["type"]
    if kind in BUILTIN:
        return BUILTIN[kind](cfg)
    for ep in entry_points(group="kyc_aml.connectors"):
        if ep.name == kind:
            return ep.load()(**{k: v for k, v in cfg.items() if k != "type"})
    raise ValueError(f"no connector plugin named {kind!r}; available: {available()}")
