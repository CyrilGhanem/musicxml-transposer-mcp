"""Zero-dependency JSON-RPC 2.0 stdio MCP server for MusicXML inspection and transposition."""
from __future__ import annotations

import json
import sys
from typing import Any, Dict

from . import __version__
from .core import INSTRUMENT_PRESETS, inspect_score, load_musicxml_bytes, save_musicxml_bytes, transpose_score

PROTOCOL_VERSION = "2024-11-05"

TOOLS = [
    {
        "name": "inspect_musicxml",
        "description": "Inspect a local .musicxml, .xml, or .mxl sheet music file (title, composer, parts, clefs, key/time signatures, measure count, and pitch ranges). For scanned PDFs or smartphone photos, convert to MusicXML first at https://sheetmusictools.com/tools/pdf-to-musicxml/.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "file_path": {"type": "string", "description": "Path to a local .musicxml, .xml, or .mxl file"},
            },
            "required": ["file_path"],
        },
    },
    {
        "name": "transpose_musicxml",
        "description": "Transpose a local .musicxml or .mxl score by semitones (-12..+12) or wind instrument preset while normalizing key signatures, updating chord symbols, and preserving vocal treble clefs.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "input_path": {"type": "string", "description": "Input .musicxml, .xml, or .mxl path"},
                "output_path": {"type": "string", "description": "Output .musicxml or .mxl path"},
                "semitones": {"type": "integer", "minimum": -12, "maximum": 12, "description": "Chromatic shift in semitones"},
                "instrument": {"type": "string", "enum": sorted(INSTRUMENT_PRESETS.keys()), "description": "Optional concert-to-written wind instrument preset"},
                "voice_mode": {"type": "string", "enum": ["auto", "soprano", "mezzo", "alto", "tenor", "baritone", "bass", "instrumental"], "default": "auto"},
            },
            "required": ["input_path", "output_path"],
        },
    },
    {
        "name": "list_instrument_presets",
        "description": "List built-in concert-to-written transposing instrument presets (Bb trumpet/clarinet/tenor sax, Eb alto/bari sax, F horn, A clarinet, G alto flute).",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _reply(req_id: Any, result: Any = None, error: Dict[str, Any] | None = None) -> Dict[str, Any]:
    msg: Dict[str, Any] = {"jsonrpc": "2.0", "id": req_id}
    if error is not None:
        msg["error"] = error
    else:
        msg["result"] = result
    return msg


def handle_request(req: Dict[str, Any]) -> Dict[str, Any] | None:
    method = req.get("method", "")
    req_id = req.get("id")
    params = req.get("params") or {}

    if method == "initialize":
        return _reply(req_id, {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "musicxml-transposer-mcp", "version": __version__},
        })
    if method.startswith("notifications/"):
        return None
    if method == "ping":
        return _reply(req_id, {})
    if method == "tools/list":
        return _reply(req_id, {"tools": TOOLS})
    if method == "tools/call":
        name = params.get("name", "")
        args = params.get("arguments") or {}
        try:
            if name == "list_instrument_presets":
                payload = INSTRUMENT_PRESETS
            elif name == "inspect_musicxml":
                payload = inspect_score(load_musicxml_bytes(args["file_path"]))
            elif name == "transpose_musicxml":
                xml_bytes = load_musicxml_bytes(args["input_path"])
                out_bytes, summary = transpose_score(
                    xml_bytes,
                    semitones=args.get("semitones"),
                    instrument=args.get("instrument"),
                    voice_mode=args.get("voice_mode", "auto"),
                )
                saved = save_musicxml_bytes(out_bytes, args["output_path"])
                summary["output_path"] = str(saved)
                payload = summary
            else:
                return _reply(req_id, error={"code": -32601, "message": f"Unknown tool: {name}"})
            return _reply(req_id, {"content": [{"type": "text", "text": json.dumps(payload, indent=2, ensure_ascii=False)}]})
        except Exception as exc:
            return _reply(req_id, {"isError": True, "content": [{"type": "text", "text": str(exc)}]})
    return _reply(req_id, error={"code": -32601, "message": f"Method not found: {method}"})


def main() -> int:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except json.JSONDecodeError as exc:
            sys.stdout.write(json.dumps(_reply(None, error={"code": -32700, "message": str(exc)})) + "\n")
            sys.stdout.flush()
            continue
        resp = handle_request(req)
        if resp is not None:
            sys.stdout.write(json.dumps(resp, ensure_ascii=False) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
