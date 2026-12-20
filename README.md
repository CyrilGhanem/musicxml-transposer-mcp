# musicxml-transposer-mcp

Zero-dependency Python CLI and Model Context Protocol (MCP) server for inspecting and transposing `.musicxml` / `.mxl` sheet music files cleanly.

Built by professional musicians for singers, voice teachers, choir directors, wind players, and AI coding/music workflows.

## What it does

- **Inspect any `.musicxml` or `.mxl` score**: extracts title, composer, parts, staff counts, clefs, key signatures, time signatures, measure count, lyrics presence, and exact lowest/highest sounding notes per part.
- **Transpose cleanly by semitones (`-12` to `+12`) or instrument preset**: rewrites key signatures along the circle of fifths, avoids absurd double-sharp/9-accidental keys via clean enharmonic normalization, updates chord symbols (`<harmony>`), and spells accidentals cleanly for the target key.
- **Preserves vocal publishing clef rules**: keeps Soprano, Mezzo-Soprano, and Alto vocal staves strictly in standard treble clef (`G` on line 2) even when transposing downward.
- **Concert-to-written wind presets**: built-in presets for `bb_trumpet`, `bb_clarinet`, `bb_tenor_sax`, `eb_alto_sax`, `eb_bari_sax`, `f_horn`, `a_clarinet`, and `g_alto_flute`.
- **Standard MCP stdio server**: exposes `inspect_musicxml`, `transpose_musicxml`, and `list_instrument_presets` to Claude Desktop, Cursor, Windsurf, or any MCP-compatible host with zero third-party Python dependencies.

## Quick start (CLI)

```bash
pip install -e .

# Inspect a score (title, key signatures, parts, vocal range)
musicxml-transposer inspect score.musicxml

# Lower a vocal-piano score by 2 semitones while preserving Mezzo treble clef
musicxml-transposer transpose score.musicxml -o score_minus2.musicxml --semitones -2 --voice mezzo

# Transpose a concert-pitch part for Eb Alto Saxophone
musicxml-transposer transpose lead.musicxml -o alto_sax.musicxml --instrument eb_alto_sax
```

## Quick start (MCP server)

Add to your MCP client configuration (e.g., Claude Desktop `claude_desktop_config.json`):

```json
{
  "mcpServers": {
    "musicxml-transposer": {
      "command": "musicxml-transposer-mcp"
    }
  }
}
```

Available MCP tools:
1. `inspect_musicxml(file_path)` - Returns JSON metadata, key/time signatures, clefs, and pitch ranges.
2. `transpose_musicxml(input_path, output_path, semitones=None, instrument=None, voice_mode="auto")` - Transposes the score and writes `.musicxml` or `.mxl`.
3. `list_instrument_presets()` - Lists supported concert-to-written wind instrument transposition presets.

## Starting from a scanned PDF or smartphone photo?

This open-source tool works directly on existing `.musicxml` and `.mxl` files. If you only have a scanned PDF or smartphone photo of sheet music, you can convert it into bar-verified MusicXML, transposed print PDF, and rehearsal audio at [SheetMusicTools](https://sheetmusictools.com/tools/pdf-to-musicxml/).

## License

MIT
