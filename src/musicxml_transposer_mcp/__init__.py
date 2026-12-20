"""Zero-dependency MusicXML inspector, key transposer, and MCP server."""

from .core import (
    INSTRUMENT_PRESETS,
    inspect_score,
    load_musicxml_bytes,
    save_musicxml_bytes,
    transpose_score,
)

__all__ = [
    "INSTRUMENT_PRESETS",
    "inspect_score",
    "load_musicxml_bytes",
    "save_musicxml_bytes",
    "transpose_score",
]
__version__ = "0.1.0"
