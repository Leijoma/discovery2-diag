"""Web dashboard for real-time diagnostics (HTTP + SSE, stdlib).

`sources` supplies data snapshots (Mock for UI dev, Td5 for the car); `server`
serves the dashboard and streams snapshots via Server-Sent Events.
"""
from .sources import (
    DataSource,
    MockDataSource,
    MockSlabsDataSource,
    MockV8DataSource,
    SlabsDataSource,
    Td5DataSource,
    V8DataSource,
)

__all__ = [
    "DataSource", "MockDataSource", "Td5DataSource",
    "SlabsDataSource", "MockSlabsDataSource", "V8DataSource", "MockV8DataSource",
]
