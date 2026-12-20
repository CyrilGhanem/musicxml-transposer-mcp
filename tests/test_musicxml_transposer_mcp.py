"""Tests for musicxml-transposer-mcp (core math, MXL zip, CLI, live stdio MCP)."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from musicxml_transposer_mcp.core import (
    inspect_score,
    load_musicxml_bytes,
    save_musicxml_bytes,
    transpose_score,
)

SAMPLE_XML = b"""<?xml version="1.0" encoding="UTF-8"?>
<score-partwise version="4.0">
  <work><work-title>Vocal Study in Bb</work-title></work>
  <identification><creator type="composer">Test Composer</creator></identification>
  <part-list>
    <score-part id="P1"><part-name>Mezzo-Soprano</part-name></score-part>
    <score-part id="P2"><part-name>Piano</part-name></score-part>
  </part-list>
  <part id="P1">
    <measure number="1">
      <attributes>
        <divisions>1</divisions>
        <key><fifths>-2</fifths><mode>major</mode></key>
        <time><beats>4</beats><beat-type>4</beat-type></time>
        <clef><sign>G</sign><line>2</line></clef>
      </attributes>
      <harmony><root><root-step>B</root-step><root-alter>-1</root-alter></root><kind>major</kind></harmony>
      <note>
        <pitch><step>B</step><alter>-1</alter><octave>4</octave></pitch>
        <duration>2</duration>
        <lyric><text>Ah</text></lyric>
      </note>
      <note>
        <pitch><step>D</step><octave>5</octave></pitch>
        <duration>2</duration>
      </note>
    </measure>
  </part>
  <part id="P2">
    <measure number="1">
      <attributes>
        <divisions>1</divisions>
        <key><fifths>-2</fifths><mode>major</mode></key>
        <staves>2</staves>
        <clef number="1"><sign>G</sign><line>2</line></clef>
        <clef number="2"><sign>F</sign><line>4</line></clef>
      </attributes>
      <note>
        <pitch><step>B</step><alter>-1</alter><octave>2</octave></pitch>
        <duration>4</duration>
        <staff>2</staff>
      </note>
    </measure>
  </part>
</score-partwise>
"""


def test_inspect_and_roundtrip_transposition() -> None:
    info = inspect_score(SAMPLE_XML)
    assert info["title"] == "Vocal Study in Bb"
    assert info["composer"] == "Test Composer"
    assert info["part_count"] == 2
    assert info["measure_count"] == 1
    assert info["key_signatures"][0]["name"] == "Bb major"
    assert info["parts"][0]["has_lyrics"] is True
    assert info["parts"][0]["lowest_note"] == "A#4"
    assert info["parts"][0]["highest_note"] == "D5"

    # Transpose down 2 semitones: Bb major (-2) -> Ab major (-4)
    down_xml, summary = transpose_score(SAMPLE_XML, semitones=-2, voice_mode="mezzo")
    assert summary["notes_transposed"] == 3
    assert summary["harmonies_transposed"] == 1
    down_info = inspect_score(down_xml)
    assert down_info["key_signatures"][0]["fifths"] == -4
    assert down_info["key_signatures"][0]["name"] == "Ab major"
    assert down_info["parts"][0]["clefs"] == ["G/2"]
    assert down_info["parts"][0]["lowest_note"] == "G#4"
    assert down_info["parts"][0]["highest_note"] == "C5"

    # Round-trip back up +2 semitones restores Bb major & exact pitches
    back_xml, _ = transpose_score(down_xml, semitones=2, voice_mode="mezzo")
    back_info = inspect_score(back_xml)
    assert back_info["key_signatures"][0]["fifths"] == -2
    assert back_info["parts"][0]["lowest_note"] == info["parts"][0]["lowest_note"]
    assert back_info["parts"][0]["highest_note"] == info["parts"][0]["highest_note"]


def test_instrument_preset_eb_alto_sax_and_mxl_zip(tmp_path: Path) -> None:
    # Concert Bb (-2 fifths) for Eb Alto Sax (-3 semitones / +9) -> Written G major (+1 fifth)
    out_bytes, summary = transpose_score(SAMPLE_XML, instrument="eb_alto_sax", voice_mode="instrumental")
    assert summary["semitones"] == -3
    mxl_path = tmp_path / "alto_sax.mxl"
    save_musicxml_bytes(out_bytes, mxl_path)
    reloaded = load_musicxml_bytes(mxl_path)
    info = inspect_score(reloaded)
    assert info["key_signatures"][0]["fifths"] == 1
    assert info["key_signatures"][0]["name"] == "G major"


def test_vocal_clef_preservation_repairs_bass_clef() -> None:
    bass_vocal = SAMPLE_XML.replace(b"<sign>G</sign><line>2</line>", b"<sign>F</sign><line>4</line>", 1)
    out_bytes, summary = transpose_score(bass_vocal, semitones=-4, voice_mode="alto")
    assert "P1" in summary["treble_clefs_preserved"]
    info = inspect_score(out_bytes)
    assert info["parts"][0]["clefs"] == ["G/2"]


def test_real_showcase_musicxml_file() -> None:
    repo_root = ROOT.parents[1]
    downloads = list((repo_root / "web-seo" / "media" / "downloads").glob("*.musicxml"))
    if not downloads:
        return
    raw = load_musicxml_bytes(downloads[0])
    info = inspect_score(raw)
    assert info["part_count"] >= 1
    assert info["measure_count"] >= 1
    out_xml, summary = transpose_score(raw, semitones=-2, voice_mode="auto")
    assert summary["notes_transposed"] > 0
    assert inspect_score(out_xml)["part_count"] == info["part_count"]


def test_live_stdio_mcp_server_roundtrip(tmp_path: Path) -> None:
    in_file = tmp_path / "in.musicxml"
    out_file = tmp_path / "out.musicxml"
    in_file.write_bytes(SAMPLE_XML)

    reqs = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2024-11-05"}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "inspect_musicxml", "arguments": {"file_path": str(in_file)}}},
        {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "transpose_musicxml", "arguments": {"input_path": str(in_file), "output_path": str(out_file), "semitones": -2, "voice_mode": "mezzo"}}},
    ]
    env = dict(os.environ, PYTHONPATH=str(SRC))
    proc = subprocess.run(
        [sys.executable, "-m", "musicxml_transposer_mcp.mcp_server"],
        input="\n".join(json.dumps(r) for r in reqs) + "\n",
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
        check=True,
    )
    resps = [json.loads(line) for line in proc.stdout.strip().splitlines()]
    assert len(resps) == 4
    assert resps[0]["result"]["serverInfo"]["name"] == "musicxml-transposer-mcp"
    tool_names = [t["name"] for t in resps[1]["result"]["tools"]]
    assert {"inspect_musicxml", "transpose_musicxml", "list_instrument_presets"} <= set(tool_names)
    inspected = json.loads(resps[2]["result"]["content"][0]["text"])
    assert inspected["title"] == "Vocal Study in Bb"
    transposed = json.loads(resps[3]["result"]["content"][0]["text"])
    assert transposed["notes_transposed"] == 3
    assert out_file.is_file()


def test_cli_presets_and_inspect(tmp_path: Path) -> None:
    in_file = tmp_path / "study.musicxml"
    in_file.write_bytes(SAMPLE_XML)
    env = dict(os.environ, PYTHONPATH=str(SRC))
    proc = subprocess.run(
        [sys.executable, "-m", "musicxml_transposer_mcp.cli", "inspect", str(in_file)],
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
        check=True,
    )
    info = json.loads(proc.stdout)
    assert info["title"] == "Vocal Study in Bb"
    assert info["part_count"] == 2
