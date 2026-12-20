"""Core MusicXML / MXL parsing, inspection, and key transposition logic (stdlib only)."""
from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

STEP_TO_SEMI = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
SEMI_TO_SHARP = [
    ("C", 0), ("C", 1), ("D", 0), ("D", 1), ("E", 0), ("F", 0),
    ("F", 1), ("G", 0), ("G", 1), ("A", 0), ("A", 1), ("B", 0),
]
SEMI_TO_FLAT = [
    ("C", 0), ("D", -1), ("D", 0), ("E", -1), ("E", 0), ("F", 0),
    ("G", -1), ("G", 0), ("A", -1), ("A", 0), ("B", -1), ("B", 0),
]

FIFTHS_TO_MAJOR = {
    -7: "Cb major", -6: "Gb major", -5: "Db major", -4: "Ab major",
    -3: "Eb major", -2: "Bb major", -1: "F major", 0: "C major",
    1: "G major", 2: "D major", 3: "A major", 4: "E major",
    5: "B major", 6: "F# major", 7: "C# major",
}
FIFTHS_TO_MINOR = {
    -7: "Ab minor", -6: "Eb minor", -5: "Bb minor", -4: "F minor",
    -3: "C minor", -2: "G minor", -1: "D minor", 0: "A minor",
    1: "E minor", 2: "B minor", 3: "F# minor", 4: "C# minor",
    5: "G# minor", 6: "D# minor", 7: "A# minor",
}

INSTRUMENT_PRESETS: Dict[str, Dict[str, Any]] = {
    "bb_trumpet": {"label": "Bb Trumpet", "semitones": 2, "clef": "G/2"},
    "bb_clarinet": {"label": "Bb Clarinet", "semitones": 2, "clef": "G/2"},
    "bb_tenor_sax": {"label": "Bb Tenor Saxophone (written +M2, sounds 8vb)", "semitones": 2, "clef": "G/2"},
    "eb_alto_sax": {"label": "Eb Alto Saxophone (written -m3 / +M6)", "semitones": -3, "clef": "G/2"},
    "eb_bari_sax": {"label": "Eb Baritone Saxophone (written -m3, sounds 8vb)", "semitones": -3, "clef": "G/2"},
    "f_horn": {"label": "French Horn in F (written +P5 / -P4)", "semitones": 7, "clef": "G/2"},
    "a_clarinet": {"label": "Clarinet in A (written +m3)", "semitones": 3, "clef": "G/2"},
    "g_alto_flute": {"label": "Alto Flute in G (written +P4)", "semitones": 5, "clef": "G/2"},
}

TREBLE_VOCAL_KEYWORDS = ("soprano", "mezzo", "alto", "contralto", "voice", "vocal", "chant", "gesang", "voix", "canto")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1] if "}" in tag else tag


def _find_child(elem: ET.Element, name: str) -> Optional[ET.Element]:
    for ch in elem:
        if _local(ch.tag) == name:
            return ch
    return None


def _iter_desc(elem: ET.Element, name: str):
    for node in elem.iter():
        if _local(node.tag) == name:
            yield node


def _midi_to_note_name(midi: int) -> str:
    step, alt = SEMI_TO_SHARP[midi % 12]
    octave = (midi // 12) - 1
    acc = "#" if alt == 1 else ("b" if alt == -1 else "")
    return f"{step}{acc}{octave}"


def _pitch_to_midi(step: str, alter: int, octave: int) -> int:
    return (octave + 1) * 12 + STEP_TO_SEMI[step.upper()] + alter


def _midi_to_pitch(midi: int, use_flats: bool) -> Tuple[str, int, int]:
    pc = midi % 12
    octave = (midi // 12) - 1
    step, alter = (SEMI_TO_FLAT if use_flats else SEMI_TO_SHARP)[pc]
    return step, alter, octave


def _delta_fifths(semitones: int) -> int:
    """Minimal circle-of-fifths shift for a chromatic transposition."""
    df = (semitones * 7) % 12
    if df > 6:
        df -= 12
    return df


def _normalize_fifths(fifths: int) -> int:
    """Keep key signatures readable within [-6, +6] (e.g. +8 -> -4 Ab, -8 -> +4 E)."""
    while fifths > 6:
        fifths -= 12
    while fifths < -6:
        fifths += 12
    return fifths


def load_musicxml_bytes(path: Path | str) -> bytes:
    """Load raw MusicXML XML bytes from a `.musicxml`, `.xml`, or compressed `.mxl` file."""
    p = Path(path)
    raw = p.read_bytes()
    if p.suffix.lower() == ".mxl" or raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw), "r") as zf:
            # Prefer container.xml rootfile if present
            if "META-INF/container.xml" in zf.namelist():
                c_root = ET.fromstring(zf.read("META-INF/container.xml"))
                for rf in _iter_desc(c_root, "rootfile"):
                    fp = rf.attrib.get("full-path")
                    if fp and fp in zf.namelist():
                        return zf.read(fp)
            for name in zf.namelist():
                if not name.startswith("META-INF/") and name.lower().endswith((".musicxml", ".xml")):
                    return zf.read(name)
        raise ValueError(f"No MusicXML score found inside MXL archive: {p}")
    return raw


def save_musicxml_bytes(xml_bytes: bytes, out_path: Path | str) -> Path:
    """Write MusicXML bytes to `.musicxml`/`.xml` or compressed `.mxl`."""
    p = Path(out_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() == ".mxl":
        buf = io.BytesIO()
        container = (
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<container><rootfiles>'
            '<rootfile full-path="score.musicxml" media-type="application/vnd.recordare.musicxml+xml"/>'
            '</rootfiles></container>'
        ).encode("utf-8")
        with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("META-INF/container.xml", container)
            zf.writestr("score.musicxml", xml_bytes)
        p.write_bytes(buf.getvalue())
    else:
        p.write_bytes(xml_bytes)
    return p


def inspect_score(xml_bytes: bytes) -> Dict[str, Any]:
    """Inspect a MusicXML score and return structured musical metadata."""
    root = ET.fromstring(xml_bytes)
    title = ""
    composer = ""

    work = _find_child(root, "work")
    if work is not None:
        wt = _find_child(work, "work-title")
        if wt is not None and wt.text:
            title = wt.text.strip()
    if not title:
        mt = _find_child(root, "movement-title")
        if mt is not None and mt.text:
            title = mt.text.strip()

    ident = _find_child(root, "identification")
    if ident is not None:
        for cr in _iter_desc(ident, "creator"):
            if cr.attrib.get("type", "").lower() == "composer" and cr.text:
                composer = cr.text.strip()
                break

    part_names: Dict[str, str] = {}
    plist = _find_child(root, "part-list")
    if plist is not None:
        for sp in _iter_desc(plist, "score-part"):
            pid = sp.attrib.get("id", "")
            pn = _find_child(sp, "part-name")
            part_names[pid] = (pn.text or "").strip() if pn is not None else pid

    key_sigs: List[Dict[str, Any]] = []
    seen_keys = set()
    time_sigs: List[str] = []
    seen_times = set()
    parts_info: List[Dict[str, Any]] = []
    max_measures = 0

    for part in root:
        if _local(part.tag) != "part":
            continue
        pid = part.attrib.get("id", "")
        measures = [m for m in part if _local(m.tag) == "measure"]
        max_measures = max(max_measures, len(measures))
        staves = 1
        clefs: List[str] = []
        midis: List[int] = []
        has_lyrics = False

        for m in measures:
            for attr in m:
                if _local(attr.tag) != "attributes":
                    continue
                st_el = _find_child(attr, "staves")
                if st_el is not None and st_el.text and st_el.text.strip().isdigit():
                    staves = max(staves, int(st_el.text.strip()))
                for k in attr:
                    if _local(k.tag) == "key":
                        f_el = _find_child(k, "fifths")
                        mode_el = _find_child(k, "mode")
                        if f_el is not None and f_el.text:
                            fifths = int(f_el.text.strip())
                            mode = (mode_el.text or "major").strip().lower() if mode_el is not None else "major"
                            sig_key = (fifths, mode)
                            if sig_key not in seen_keys:
                                seen_keys.add(sig_key)
                                kname = FIFTHS_TO_MINOR.get(fifths, f"{fifths} fifths") if mode == "minor" else FIFTHS_TO_MAJOR.get(fifths, f"{fifths} fifths")
                                key_sigs.append({"fifths": fifths, "mode": mode, "name": kname})
                    elif _local(k.tag) == "time":
                        b_el = _find_child(k, "beats")
                        bt_el = _find_child(k, "beat-type")
                        if b_el is not None and bt_el is not None and b_el.text and bt_el.text:
                            ts = f"{b_el.text.strip()}/{bt_el.text.strip()}"
                            if ts not in seen_times:
                                seen_times.add(ts)
                                time_sigs.append(ts)
                    elif _local(k.tag) == "clef":
                        s_el = _find_child(k, "sign")
                        l_el = _find_child(k, "line")
                        if s_el is not None and s_el.text:
                            c_str = f"{s_el.text.strip()}/{l_el.text.strip()}" if (l_el is not None and l_el.text) else s_el.text.strip()
                            if c_str not in clefs:
                                clefs.append(c_str)
            for note in m:
                if _local(note.tag) != "note":
                    continue
                if _find_child(note, "lyric") is not None:
                    has_lyrics = True
                pitch = _find_child(note, "pitch")
                if pitch is not None:
                    st = _find_child(pitch, "step")
                    oc = _find_child(pitch, "octave")
                    al = _find_child(pitch, "alter")
                    if st is not None and oc is not None and st.text and oc.text:
                        alter_val = int(round(float(al.text.strip()))) if (al is not None and al.text) else 0
                        midis.append(_pitch_to_midi(st.text.strip(), alter_val, int(oc.text.strip())))

        parts_info.append({
            "id": pid,
            "name": part_names.get(pid, pid),
            "staves": staves,
            "clefs": clefs,
            "note_count": len(midis),
            "lowest_note": _midi_to_note_name(min(midis)) if midis else None,
            "highest_note": _midi_to_note_name(max(midis)) if midis else None,
            "has_lyrics": has_lyrics,
        })

    return {
        "title": title,
        "composer": composer,
        "part_count": len(parts_info),
        "measure_count": max_measures,
        "key_signatures": key_sigs,
        "time_signatures": time_sigs,
        "parts": parts_info,
    }


def _should_keep_treble_clef(part_name: str, has_lyrics: bool, voice_mode: str) -> bool:
    vm = (voice_mode or "auto").strip().lower()
    if vm in ("soprano", "mezzo", "alto", "contralto"):
        return True
    if vm in ("tenor", "baritone", "bass", "instrumental", "none"):
        return False
    low = (part_name or "").lower()
    return any(k in low for k in TREBLE_VOCAL_KEYWORDS) or has_lyrics


def transpose_score(
    xml_bytes: bytes,
    semitones: Optional[int] = None,
    *,
    instrument: Optional[str] = None,
    voice_mode: str = "auto",
    prefer_flats: Optional[bool] = None,
) -> Tuple[bytes, Dict[str, Any]]:
    """Transpose a MusicXML score cleanly and return (transposed_bytes, summary)."""
    if instrument:
        key = instrument.strip().lower()
        if key not in INSTRUMENT_PRESETS:
            raise ValueError(f"Unknown instrument preset '{instrument}'. Choose from: {', '.join(sorted(INSTRUMENT_PRESETS))}")
        shift = int(INSTRUMENT_PRESETS[key]["semitones"])
    elif semitones is not None:
        shift = int(semitones)
    else:
        raise ValueError("Provide either 'semitones' (-12..+12) or 'instrument'.")

    if shift < -12 or shift > 12:
        raise ValueError("semitones must be between -12 and +12.")

    root = ET.fromstring(xml_bytes)
    part_names: Dict[str, str] = {}
    plist = _find_child(root, "part-list")
    if plist is not None:
        for sp in _iter_desc(plist, "score-part"):
            pid = sp.attrib.get("id", "")
            pn = _find_child(sp, "part-name")
            part_names[pid] = (pn.text or "").strip() if pn is not None else pid

    df = _delta_fifths(shift)
    notes_transposed = 0
    harmonies_transposed = 0
    keys_updated: List[Dict[str, Any]] = []
    treble_clefs_preserved: List[str] = []

    for part in root:
        if _local(part.tag) != "part":
            continue
        pid = part.attrib.get("id", "")
        pname = part_names.get(pid, pid)
        part_has_lyrics = any(_find_child(n, "lyric") is not None for n in _iter_desc(part, "note"))
        keep_treble = _should_keep_treble_clef(pname, part_has_lyrics, voice_mode)
        cur_fifths = 0

        for m in part:
            if _local(m.tag) != "measure":
                continue
            for node in m:
                t = _local(node.tag)
                if t == "attributes":
                    for k in node:
                        kt = _local(k.tag)
                        if kt == "key":
                            f_el = _find_child(k, "fifths")
                            if f_el is not None and f_el.text:
                                old_f = int(f_el.text.strip())
                                new_f = _normalize_fifths(old_f + df)
                                f_el.text = str(new_f)
                                cur_fifths = new_f
                                keys_updated.append({"part": pid, "old_fifths": old_f, "new_fifths": new_f, "new_major": FIFTHS_TO_MAJOR.get(new_f, str(new_f))})
                        elif kt == "clef" and keep_treble:
                            # Ensure vocal treble staff stays strictly G/2 (never flipped to bass F/4)
                            s_el = _find_child(k, "sign")
                            l_el = _find_child(k, "line")
                            if s_el is not None and s_el.text and s_el.text.strip().upper() == "F":
                                s_el.text = "G"
                                if l_el is not None:
                                    l_el.text = "2"
                                treble_clefs_preserved.append(pid)
                elif t == "note":
                    pitch = _find_child(node, "pitch")
                    if pitch is not None:
                        st_el = _find_child(pitch, "step")
                        oc_el = _find_child(pitch, "octave")
                        al_el = _find_child(pitch, "alter")
                        if st_el is not None and oc_el is not None and st_el.text and oc_el.text:
                            old_alt = int(round(float(al_el.text.strip()))) if (al_el is not None and al_el.text) else 0
                            old_midi = _pitch_to_midi(st_el.text.strip(), old_alt, int(oc_el.text.strip()))
                            new_midi = old_midi + shift
                            use_flats = prefer_flats if prefer_flats is not None else (cur_fifths < 0)
                            n_step, n_alt, n_oct = _midi_to_pitch(new_midi, use_flats)
                            st_el.text = n_step
                            oc_el.text = str(n_oct)
                            if n_alt == 0:
                                if al_el is not None:
                                    pitch.remove(al_el)
                            else:
                                if al_el is None:
                                    al_el = ET.Element("alter")
                                    # Insert alter right after step per MusicXML DTD order
                                    idx = list(pitch).index(st_el) + 1
                                    pitch.insert(idx, al_el)
                                al_el.text = str(n_alt)
                            # Clear stale explicit <accidental> so notation engravers re-derive from pitch + key
                            acc_el = _find_child(node, "accidental")
                            if acc_el is not None:
                                node.remove(acc_el)
                            notes_transposed += 1
                elif t == "harmony":
                    use_flats = prefer_flats if prefer_flats is not None else (cur_fifths < 0)
                    for sub_tag, step_tag, alter_tag in (("root", "root-step", "root-alter"), ("bass", "bass-step", "bass-alter")):
                        sub = _find_child(node, sub_tag)
                        if sub is None:
                            continue
                        rs = _find_child(sub, step_tag)
                        ra = _find_child(sub, alter_tag)
                        if rs is not None and rs.text:
                            old_a = int(round(float(ra.text.strip()))) if (ra is not None and ra.text) else 0
                            old_pc = (STEP_TO_SEMI[rs.text.strip().upper()] + old_a) % 12
                            new_pc = (old_pc + shift) % 12
                            ns, na = (SEMI_TO_FLAT if use_flats else SEMI_TO_SHARP)[new_pc]
                            rs.text = ns
                            if na == 0:
                                if ra is not None:
                                    sub.remove(ra)
                            else:
                                if ra is None:
                                    ra = ET.SubElement(sub, alter_tag)
                                ra.text = str(na)
                            harmonies_transposed += 1

    out_bytes = ET.tostring(root, encoding="utf-8", xml_declaration=True)
    summary = {
        "semitones": shift,
        "instrument": instrument,
        "voice_mode": voice_mode,
        "notes_transposed": notes_transposed,
        "harmonies_transposed": harmonies_transposed,
        "keys_updated": keys_updated[:12],
        "treble_clefs_preserved": sorted(set(treble_clefs_preserved)),
    }
    return out_bytes, summary
