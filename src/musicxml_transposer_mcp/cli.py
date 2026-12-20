"""Command-line interface for musicxml-transposer-mcp."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .core import INSTRUMENT_PRESETS, inspect_score, load_musicxml_bytes, save_musicxml_bytes, transpose_score


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="musicxml-transposer",
        description="Inspect and transpose MusicXML / MXL scores with vocal clef preservation and wind presets.",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_in = sub.add_parser("inspect", help="Inspect score metadata, keys, clefs, and pitch ranges.")
    p_in.add_argument("input", type=Path, help="Path to .musicxml, .xml, or .mxl file")

    p_tr = sub.add_parser("transpose", help="Transpose a MusicXML / MXL score cleanly.")
    p_tr.add_argument("input", type=Path, help="Input .musicxml, .xml, or .mxl file")
    p_tr.add_argument("-o", "--output", type=Path, required=True, help="Output .musicxml or .mxl file")
    p_tr.add_argument("--semitones", type=int, default=None, help="Semitone shift (-12 to +12)")
    p_tr.add_argument("--instrument", choices=sorted(INSTRUMENT_PRESETS.keys()), default=None, help="Wind instrument preset")
    p_tr.add_argument("--voice", default="auto", choices=["auto", "soprano", "mezzo", "alto", "tenor", "baritone", "bass", "instrumental"], help="Voice clef rule (default: auto)")

    sub.add_parser("presets", help="List built-in transposing instrument presets.")

    args = parser.parse_args(argv)
    if args.cmd == "presets":
        print(json.dumps(INSTRUMENT_PRESETS, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "inspect":
        info = inspect_score(load_musicxml_bytes(args.input))
        print(json.dumps(info, indent=2, ensure_ascii=False))
        return 0
    if args.cmd == "transpose":
        xml_bytes = load_musicxml_bytes(args.input)
        out_bytes, summary = transpose_score(
            xml_bytes,
            semitones=args.semitones,
            instrument=args.instrument,
            voice_mode=args.voice,
        )
        saved = save_musicxml_bytes(out_bytes, args.output)
        summary["output_path"] = str(saved)
        print(json.dumps(summary, indent=2, ensure_ascii=False))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
