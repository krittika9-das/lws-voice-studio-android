"""Krittika Voice Studio v3.0 extras (applied at runtime; studio.py stays unchanged).

1. Persistent settings in a fixed app-private folder (survives restarts/updates):
   API key, character voice models with own presets, pronunciation dictionary,
   uploaded background music, output & history.
2. Many Fish Audio character voice models (name + 32-char Voice Model ID +
   optional own API key + own speed/pitch/emotion preset).
3. Dialogue mode up to 20 speakers, S1..S20 tags or direct character/voice names
   like "অর্জুন: ...", each character's own preset applied automatically, all
   lines merged into one MP3 + SRT.
4. Advanced studio (all offline on the phone, using the bundled FFmpeg):
   background music with auto ducking (built-in bansuri / temple bells + own
   uploaded music), Studio Clear (noise clean + loudness normalise),
   pronunciation dictionary, history manager (play/share/rename/delete),
   TXT import + auto-saved draft, JSON settings backup/restore, native Share.
"""

import datetime
import json
import pathlib
import re
import shutil
import subprocess
import threading
import urllib.parse
import uuid

APP_DATA_DIR = "KrittikaStudio"
MAX_CHARACTERS = 50
MAX_SPEAKERS = 20
MAX_PRONUNCIATIONS = 300
MAX_MUSIC_BYTES = 25 * 1024 * 1024
MAX_SCRIPT_CHARS = 200000
MAX_TITLE_CHARS = 80
MUSIC_EXTS = (".mp3", ".wav", ".m4a", ".ogg", ".aac", ".flac")
BUILTIN_MUSIC = [
    ("bansuri", "🪈 বাঁশি — Bansuri Flute"),
    ("temple", "🛕 মন্দিরের ঘণ্টা — Temple Bells"),
]

_LOCK = threading.RLock()
_PRON_CACHE = {"key": None, "items": []}

_SPEAKER_SLOT_RE = re.compile(r"^(?:S\s*([1-9][0-9]?)|Speaker\s*([1-9][0-9]?))$", re.I)
_SLOT_LINE_RE = re.compile(
    r"^\s*(?:S\s*([1-9][0-9]?)|Speaker\s*([1-9][0-9]?))\s*[:：]\s*(.*)$", re.I)
_NAME_LINE_RE = re.compile(r"^\s*([\w\u0980-\u09FF\u0900-\u097F][\w\u0980-\u09FF\u0900-\u097F .\-]{0,31}?)\s*[:：]\s*(.*)$")
_LETTER_RE = re.compile(r"[^\W\d_]", re.UNICODE)
_AUDIO_NAME_RE = re.compile(r"^voice_[A-Za-z0-9_\-]+\.mp3$")
_STAMP_RE = re.compile(r"^voice_(\d{8}_\d{6}_\d{6})")
_MUSIC_NAME_RE = re.compile(r"^[^/\\\x00-\x1f]{1,90}\.(?:mp3|wav|m4a|ogg|aac|flac)$", re.I)


# ---------------------------------------------------------------- storage
def _setup_storage(studio):
    """Move settings/output to a fixed app-private folder and migrate old data."""
    old_home = studio.HOME
    try:
        base = old_home.parents[2]           # <app files dir>
    except IndexError:
        base = old_home.parent

    stable = base / APP_DATA_DIR
    out = stable / "output"
    prev = out / "preview"
    music = stable / "music"
    out.mkdir(parents=True, exist_ok=True)
    prev.mkdir(parents=True, exist_ok=True)
    music.mkdir(parents=True, exist_ok=True)

    # Collect legacy profile folders (old versions / older layouts).
    legacy = []
    profiles = base / "LWS Voice Studio" / "Profiles"
    try:
        for p in sorted(profiles.iterdir(), key=lambda x: x.stat().st_mtime, reverse=True):
            if p.is_dir():
                legacy.append(p)
    except OSError:
        pass
    if old_home not in legacy:
        legacy.append(old_home)

    # 1) Migrate API key + voice store if not present in the stable folder yet.
    for fname in ("fish_key.txt", "fish_voice.json"):
        dst = stable / fname
        if dst.exists():
            continue
        for d in legacy:
            src = d / fname
            try:
                if src.is_file() and src.stat().st_size > 0:
                    data = src.read_bytes()
                    if fname.endswith(".json"):
                        json.loads(data.decode("utf-8"))
                    dst.write_bytes(data)
                    break
            except Exception:
                continue

    # 2) Migrate previously generated audio/subtitles/previews (if any).
    for d in legacy:
        for sub, target in (("output", out), ("output/preview", prev)):
            sd = d / sub
            if not sd.is_dir():
                continue
            try:
                for f in sd.iterdir():
                    if (f.is_file()
                            and f.suffix.lower() in (".mp3", ".srt", ".wav", ".m4a", ".ogg")):
                        t = target / f.name
                        if not t.exists():
                            shutil.copy2(f, t)
            except OSError:
                pass

    # 3) Point studio.py's module globals at the stable paths.
    studio.HOME = stable
    studio.OUTPUT = out
    studio.PREVIEW = prev
    studio.FISH_KEY_FILE = stable / "fish_key.txt"
    studio.FISH_VOICE_FILE = stable / "fish_voice.json"
    studio.KR_MUSIC_DIR = music
    try:
        if studio.FISH_KEY_FILE.exists():
            studio.FISH_KEY_FILE.chmod(0o600)
        if studio.FISH_VOICE_FILE.exists():
            studio.FISH_VOICE_FILE.chmod(0o600)
    except OSError:
        pass


def _clamp_int(v, lo, hi, default=0):
    try:
        n = int(round(float(v)))
    except (TypeError, ValueError):
        n = default
    return max(lo, min(hi, n))


# ---------------------------------------------------------------- settings
def _settings_path(studio):
    return studio.HOME / "settings.json"


def _load_settings(studio):
    try:
        d = json.loads(_settings_path(studio).read_text(encoding="utf-8"))
    except Exception:
        return {}
    return d if isinstance(d, dict) else {}


def _save_settings(studio, d):
    path = _settings_path(studio)
    with _LOCK:
        tmp = path.with_suffix("." + uuid.uuid4().hex + ".tmp")
        try:
            tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
            tmp.replace(path)
            try:
                path.chmod(0o600)
            except OSError:
                pass
        finally:
            tmp.unlink(missing_ok=True)
    _PRON_CACHE["key"] = None


def _clean_pron(src, dst):
    src = re.sub(r"\s+", " ", str(src or "").strip())
    dst = str(dst or "").strip()
    if not src:
        raise ValueError("যে শব্দের উচ্চারণ বদলাতে চান সেটি লিখুন।")
    if not dst:
        raise ValueError("বদলে যে উচ্চারণ বসবে সেটি লিখুন।")
    if len(src) > 60 or len(dst) > 120:
        raise ValueError("শব্দ সর্বোচ্চ ৬০ ও উচ্চারণ সর্বোচ্চ ১২০ অক্ষরের হতে পারে।")
    if any(c in src for c in "\r\n") or any(c in dst for c in "\r\n"):
        raise ValueError("শব্দ ও উচ্চারণ এক লাইনে লিখুন।")
    if src.casefold() == dst.casefold():
        raise ValueError("শব্দ আর উচ্চারণ একই হতে পারে না।")
    return src, dst


def _clean_pron_list(raw):
    items, seen = [], set()
    if not isinstance(raw, list):
        return items
    for it in raw:
        if not isinstance(it, dict):
            continue
        try:
            src, dst = _clean_pron(it.get("from"), it.get("to"))
        except ValueError:
            continue
        k = src.casefold()
        if k in seen:
            continue
        seen.add(k)
        items.append({"from": src, "to": dst})
        if len(items) >= MAX_PRONUNCIATIONS:
            break
    return items


def _pron_items(studio):
    return _clean_pron_list(_load_settings(studio).get("pronunciations"))


def _pron_cached(studio):
    path = _settings_path(studio)
    try:
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
    except OSError:
        return []
    if _PRON_CACHE["key"] != key:
        _PRON_CACHE["items"] = _pron_items(studio)
        _PRON_CACHE["key"] = key
    return _PRON_CACHE["items"]


def _apply_pron(studio, text):
    """Apply the pronunciation dictionary only to the text sent to TTS.

    The subtitle (SRT) text is built before this step, so subtitles always keep
    the original script wording.
    """
    items = _pron_cached(studio)
    if not items or not isinstance(text, str) or not text:
        return text
    for it in items:
        try:
            pat = r"(?<![\w\u0300-\u036f\u0900-\u0dff])" + re.escape(it["from"]) + r"(?![\w\u0300-\u036f\u0900-\u0dff])"
            text = re.sub(pat, lambda m, d=it["to"]: d, text, flags=re.IGNORECASE)
        except re.error:
            continue
    return text


def _title_list(studio):
    raw = _load_settings(studio).get("history_titles")
    out = {}
    if isinstance(raw, dict):
        for k, v in list(raw.items())[:500]:
            if isinstance(k, str) and _AUDIO_NAME_RE.fullmatch(k):
                t = re.sub(r"[\x00-\x1f\x7f]", "", str(v or "")).strip()[:MAX_TITLE_CHARS]
                if t:
                    out[k] = t
    return out


# ---------------------------------------------------------------- characters
def _load_chars(studio):
    store = studio.fish_store()
    chars = store.get("characters") if isinstance(store, dict) else None
    if not isinstance(chars, list):
        chars = []
    clean = []
    seen_ids, seen_names = set(), set()
    for c in chars:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "").strip()
        name = str(c.get("name") or "").strip()
        mid = str(c.get("model_id") or "").strip().lower()
        if not cid or not name or not re.fullmatch(r"[a-f0-9]{32}", mid):
            continue
        if cid in seen_ids or name.casefold() in seen_names:
            continue
        seen_ids.add(cid)
        seen_names.add(name.casefold())
        emo = str(c.get("emotion") or "").strip()
        if emo not in getattr(studio, "EMOTIONS", {}):
            emo = ""
        clean.append({
            "id": cid,
            "name": name[:40],
            "model_id": mid,
            "api_key": str(c.get("api_key") or "").strip(),
            "speed": _clamp_int(c.get("speed"), -50, 100, 0),
            "pitch": _clamp_int(c.get("pitch"), -50, 50, 0),
            "emotion": emo,
        })
    return clean[:MAX_CHARACTERS]


def _legacy_custom_id(studio):
    store = studio.fish_store()
    cid = str(store.get("custom_id") or "").strip().lower() if isinstance(store, dict) else ""
    return cid if re.fullmatch(r"[a-f0-9]{32}", cid) else ""


def _ensure_characters(studio):
    """Create the characters list and migrate the old single Voice Model ID."""
    with _LOCK:
        store = studio.fish_store()
        if not isinstance(store, dict):
            store = {}
        changed = False
        raw = store.get("characters")
        if not isinstance(raw, list):
            raw = []
            changed = True
        chars = _load_chars(studio)
        legacy = _legacy_custom_id(studio)
        if legacy and not any(c["model_id"] == legacy for c in chars):
            if len(chars) < MAX_CHARACTERS:
                chars.append({"id": uuid.uuid4().hex[:10], "name": "আমার কণ্ঠ",
                              "model_id": legacy, "api_key": "",
                              "speed": 0, "pitch": 0, "emotion": ""})
                changed = True
        store["characters"] = chars
        if changed or raw != chars:
            studio.fish_save_store(store)
        return chars


def _char_preset(studio, voice):
    if isinstance(voice, str) and voice.startswith("fish:char:"):
        cid = voice.split(":", 2)[2]
        for c in _load_chars(studio):
            if c["id"] == cid:
                return c
    return None


def _preset_override(studio, voice, rate, pitch, emotion):
    """Per-character preset replaces global speed/pitch/emotion when set."""
    c = _char_preset(studio, voice)
    if not c:
        return rate, pitch, emotion
    if c.get("speed") or c.get("pitch") or c.get("emotion"):
        return (_clamp_int(c.get("speed"), -50, 100, 0),
                _clamp_int(c.get("pitch"), -50, 50, 0),
                c.get("emotion") or emotion)
    return rate, pitch, emotion


# ---------------------------------------------------------------- voices
def _patch_voices(studio):
    def fish_ref_id(voice):
        """Map a picker voice id to the real Fish model id."""
        if not isinstance(voice, str):
            return ""
        if voice.startswith("fish:char:"):
            cid = voice.split(":", 2)[2]
            for c in _load_chars(studio):
                if c["id"] == cid:
                    return c["model_id"]
            return ""
        if voice == "fish:clone":
            return studio.fish_store().get("clone_id") or ""
        if voice == "fish:custom":
            store = studio.fish_store()
            if store.get("custom_id"):
                return str(store["custom_id"]).lower()
            chars = _load_chars(studio)
            return chars[0]["model_id"] if chars else ""
        return ""

    def valid_voice(v):
        if v in studio.VOICE_IDS:
            return True
        if v in ("fish:clone", "fish:custom"):
            return bool(fish_ref_id(v))
        if isinstance(v, str) and v.startswith("fish:char:"):
            return bool(fish_ref_id(v))
        return False

    def dynamic_voices():
        out = []
        for c in _load_chars(studio):
            out.append(("🎭 Fish Characters", c["name"], "fish:char:" + c["id"],
                        f"নমস্কার! আমি {c['name']}।"))
        store = studio.fish_store()
        if store.get("clone_id"):
            out.append(("⭐ My Voice (Fish)",
                        store.get("clone_name") or "আমার কণ্ঠ (ক্লোন)",
                        "fish:clone",
                        "নমস্কার! এটি আমার নিজের ক্লোন করা কণ্ঠ।"))
        out.extend(studio.VOICES)
        return out

    studio.fish_ref_id = fish_ref_id
    studio.valid_voice = valid_voice
    studio.dynamic_voices = dynamic_voices


def _key_for_ref(studio, ref_id):
    """Character's own API key if it has one, else the main saved key."""
    if ref_id:
        for c in _load_chars(studio):
            if c["model_id"] == ref_id and c.get("api_key"):
                return c["api_key"]
    return studio.fish_key()


def _patch_fish(studio):
    def fish_tts(text, ref_id, speed=1.0):
        key = _key_for_ref(studio, ref_id)
        if not key:
            raise RuntimeError("Save your Fish API key first (Fish Audio section)")
        payload = {"text": _apply_pron(studio, text), "format": "mp3", "mp3_bitrate": 128,
                   "normalize": True, "latency": "normal",
                   "prosody": {"speed": studio.clamp(speed, 0.5, 2.0)}}
        if ref_id:
            payload["reference_id"] = ref_id
        data = studio._fish_request(
            "/v1/tts", data=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {key}",
                     "Content-Type": "application/json",
                     "model": studio.FISH_MODEL_HEADER})
        if not data or len(data) < 500:
            raise RuntimeError("Fish Audio returned no audio — check your key or free limit")
        return data

    studio.fish_tts = fish_tts


def _patch_text(studio):
    """Pronunciation dictionary wrapper around the TTS engines."""
    orig_edge = studio.edge_synth
    orig_google = studio.google_generate

    def edge_synth(text, *a, **kw):
        return orig_edge(_apply_pron(studio, text), *a, **kw)

    def google_generate(text, *a, **kw):
        return orig_google(_apply_pron(studio, text), *a, **kw)

    studio.edge_synth = edge_synth
    studio.google_generate = google_generate


# ---------------------------------------------------------------- dialogue
def _canon_slot(k):
    if not isinstance(k, str):
        return ""
    m = _SPEAKER_SLOT_RE.fullmatch(k.strip())
    if not m:
        return ""
    n = int(m.group(1) or m.group(2))
    return f"S{n}" if 1 <= n <= 99 else ""


def _slot_number(slot):
    m = re.fullmatch(r"S(\d+)", slot or "")
    return int(m.group(1)) if m else 999


def _voice_label(studio, voice):
    """Human name used in subtitles / name-based scripts for a voice id."""
    if isinstance(voice, str) and voice.startswith("fish:char:"):
        c = _char_preset(studio, voice)
        return c["name"] if c else ""
    if voice == "fish:clone":
        return studio.fish_store().get("clone_name") or "আমার কণ্ঠ"
    if voice == "fish:custom":
        return "আমার কণ্ঠ"
    for v in studio.VOICES:
        if v[2] == voice:
            return v[1].split(" — ")[0].strip()
    return ""


def _name_map(studio, speakers):
    """casefolded name -> (voice, display label). Characters win over built-ins."""
    names = {}
    for c in _load_chars(studio):
        names[c["name"].casefold()] = ("fish:char:" + c["id"], c["name"])
    ordered = sorted(speakers.items(), key=lambda kv: _slot_number(kv[0]))
    for slot, voice in ordered:
        label = _voice_label(studio, voice) or slot
        names.setdefault(label.casefold(), (voice, label))
    for group, name, vid, preview in studio.dynamic_voices():
        base = name.split(" — ")[0].strip()
        if base:
            names.setdefault(base.casefold(), (vid, base))
    return names


def _dialogue_blocks(studio, script, speakers):
    """Parse a dialogue script into [(voice, label, text)].

    Supports S1..S99 / Speaker N tags as well as direct names of characters or
    voices ("অর্জুন: ...", "Arjun: ...", "মেঘনা: ..."). An unknown one-word name
    gets the next free speaker slot's voice. Untagged lines continue the
    previous speaker.
    """
    slots = sorted([s for s in speakers if _canon_slot(s)], key=_slot_number)
    names = _name_map(studio, speakers)
    default_slot = slots[0] if slots else "S1"
    default_voice = speakers.get(default_slot) or studio.VOICES[0][2]
    default_label = _voice_label(studio, default_voice) or default_slot
    cur_voice, cur_label = default_voice, default_label
    unknown = {}
    blocks = []

    for line in script.split("\n"):
        s = line.strip()
        if not s:
            continue
        m = _SLOT_LINE_RE.match(s)
        if m:
            slot = "S" + (m.group(1) or m.group(2))
            rest = (m.group(3) or "").strip()
            voice = speakers.get(slot) or studio.VOICES[0][2]
            cur_voice, cur_label = voice, (_voice_label(studio, voice) or slot)
            if rest:
                blocks.append((cur_voice, cur_label, rest))
            continue
        m = _NAME_LINE_RE.match(s)
        if m and _LETTER_RE.search(m.group(1)):
            nm = m.group(1).strip()
            rest = (m.group(2) or "").strip()
            hit = names.get(nm.casefold())
            if hit:
                cur_voice, cur_label = hit
                if rest:
                    blocks.append((cur_voice, cur_label, rest))
                continue
            # Unknown name: accept single-word names only (avoids splitting
            # normal sentences like "He said: hello").
            if " " not in nm and "." not in nm and "-" not in nm:
                key = nm.casefold()
                if key not in unknown:
                    if slots:
                        slot = slots[len(unknown) % len(slots)]
                        voice = speakers.get(slot) or studio.VOICES[0][2]
                    else:
                        voice = default_voice
                    unknown[key] = (voice, nm)
                cur_voice, cur_label = unknown[key]
                if rest:
                    blocks.append((cur_voice, cur_label, rest))
                continue
        blocks.append((cur_voice, cur_label, s))

    merged = []
    for voice, label, txt in blocks:
        if merged and merged[-1][0] == voice and merged[-1][1] == label:
            merged[-1] = (voice, label, merged[-1][2] + " " + txt)
        else:
            merged.append((voice, label, txt))
    return merged


def _patch_dialogue(studio):
    # Allow S1..S99 speaker tags in scripts (public name regex too).
    studio.TAG_RE = re.compile(
        r"^\s*(?:S\s*([1-9][0-9]?)|Speaker\s*([1-9][0-9]?))\s*[:：]\s*(.*)$",
        re.IGNORECASE)

    def generate_dialogue(script, speakers, rate_pct, pitch_hz, emotion):
        blocks = _dialogue_blocks(studio, script, speakers)
        if not blocks:
            raise RuntimeError("Script is empty")
        audio = bytearray()
        srt = []
        stats = {}
        idx, offset, total = 1, 0.0, 0
        for i, (voice, label, txt) in enumerate(blocks):
            eff_rate, eff_pitch, eff_emo = _preset_override(
                studio, voice, rate_pct, pitch_hz, emotion)
            rate, pitch, volume = studio._prosody(eff_rate, eff_pitch, eff_emo)
            idx, offset, n = studio._render(
                txt, voice, rate, pitch, volume, audio, srt, idx, offset,
                label=f"{label}: ", stats=stats, emotion=eff_emo)
            total += n
            if i < len(blocks) - 1:
                # Small gap between every speaker change (also works for Fish voices).
                audio.extend(studio.silence_bytes(500))
                offset += 0.5
        mp3, srtf = studio._save(audio, srt)
        return mp3, srtf, offset, total, bool(stats.get("fallback"))

    studio.generate_dialogue = generate_dialogue


# ---------------------------------------------------------------- history
def _stamp(name):
    m = _STAMP_RE.match(name or "")
    return m.group(1) if m else ""


def _history(studio):
    titles = _title_list(studio)
    out_dir = studio.OUTPUT
    files = []
    try:
        for f in out_dir.glob("voice_*.mp3"):
            if _AUDIO_NAME_RE.fullmatch(f.name):
                try:
                    files.append((f.stat().st_mtime, f))
                except OSError:
                    pass
    except OSError:
        return []
    files.sort(key=lambda t: (t[0], t[1].name), reverse=True)
    items = []
    for mtime, f in files[:120]:
        stamp = _stamp(f.name)
        srt = f"voice_{stamp}.srt" if stamp else ""
        if srt and not (out_dir / srt).is_file():
            srt = ""
        items.append({
            "file": f.name,
            "srt": srt,
            "size_kb": round(f.stat().st_size / 1024),
            "time": datetime.datetime.fromtimestamp(mtime).strftime("%d %b, %I:%M %p"),
            "mtime": mtime,
            "title": titles.get(f.name, ""),
        })
    return items


def _history_delete(studio, req):
    name = str(req.get("file") or "").strip()
    if not _AUDIO_NAME_RE.fullmatch(name):
        raise ValueError("Invalid file name.")
    path = studio.OUTPUT / name
    if not path.is_file():
        raise ValueError("ফাইলটি পাওয়া যায়নি (হয়তো আগেই মুছে গেছে)।")
    stamp = _stamp(name)
    with _LOCK:
        path.unlink(missing_ok=True)
        if stamp:
            others = [p for p in studio.OUTPUT.glob(f"voice_{stamp}*.mp3")
                      if _AUDIO_NAME_RE.fullmatch(p.name)]
            if not others:
                (studio.OUTPUT / f"voice_{stamp}.srt").unlink(missing_ok=True)
        st = _load_settings(studio)
        titles = _title_list(studio)
        if name in titles:
            titles.pop(name, None)
            st["history_titles"] = titles
            _save_settings(studio, st)
    return {"ok": True}


def _history_rename(studio, req):
    name = str(req.get("file") or "").strip()
    if not _AUDIO_NAME_RE.fullmatch(name):
        raise ValueError("Invalid file name.")
    path = studio.OUTPUT / name
    if not path.is_file():
        raise ValueError("ফাইলটি পাওয়া যায়নি।")
    title = re.sub(r"[\x00-\x1f\x7f]", "", str(req.get("title") or "")).strip()
    if len(title) > MAX_TITLE_CHARS:
        raise ValueError(f"নাম সর্বোচ্চ {MAX_TITLE_CHARS} অক্ষরের হতে পারে।")
    with _LOCK:
        st = _load_settings(studio)
        titles = _title_list(studio)
        if title:
            titles[name] = title
        else:
            titles.pop(name, None)
        st["history_titles"] = titles
        _save_settings(studio, st)
    return {"ok": True, "file": name, "title": title}


# ---------------------------------------------------------------- music
def _music_dir(studio):
    d = studio.HOME / "music"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _builtin_music_path(studio, mid):
    if mid not in {m[0] for m in BUILTIN_MUSIC}:
        return None
    cands = []
    root = getattr(studio, "ROOT", None)
    if root:
        cands.append(pathlib.Path(root) / "music" / f"{mid}.mp3")
    cands.append(studio.HOME.parent / "assets" / "music" / f"{mid}.mp3")
    cands.append(studio.HOME / "music_builtin" / f"{mid}.mp3")
    for p in cands:
        try:
            if p.is_file():
                return p
        except OSError:
            continue
    return None


def _valid_upload_name(name):
    if not isinstance(name, str) or not _MUSIC_NAME_RE.fullmatch(name):
        return False
    return name == pathlib.Path(name).name and not name.startswith(".")


def _music_payload(studio):
    builtin = [{"id": mid, "name": label} for mid, label in BUILTIN_MUSIC]
    uploads = []
    try:
        mdir = _music_dir(studio)
        for f in sorted(mdir.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            if f.is_file() and _valid_upload_name(f.name):
                try:
                    uploads.append({"file": f.name, "name": f.stem,
                                    "size_kb": round(f.stat().st_size / 1024)})
                except OSError:
                    pass
    except OSError:
        pass
    return {"builtin": builtin, "uploads": uploads[:100]}


def _save_music_upload(studio, raw_name, data):
    if not data or len(data) < 512:
        raise ValueError("Music file is empty or too small.")
    if len(data) > MAX_MUSIC_BYTES:
        raise ValueError("Music file is too large (max 25 MB).")
    try:
        original = urllib.parse.unquote(raw_name or "")
    except Exception:
        original = raw_name or ""
    base = pathlib.Path(original.replace("\\", "/")).name
    stem = pathlib.Path(base).stem
    ext = pathlib.Path(base).suffix.lower()
    if ext not in MUSIC_EXTS:
        raise ValueError("Unsupported music format — use MP3, WAV, M4A, OGG, AAC or FLAC.")
    stem = re.sub(r"[^\w.\- \u0300-\u036f\u0900-\u0dff]", "_", stem, flags=re.UNICODE).strip(" ._")[:60] or "music"
    mdir = _music_dir(studio)
    name = stem + ext
    i = 2
    with _LOCK:
        while (mdir / name).exists():
            if i > 999:
                name = f"{stem}_{uuid.uuid4().hex[:6]}{ext}"
                break
            name = f"{stem}_{i}{ext}"
            i += 1
        tmp = mdir / ("." + uuid.uuid4().hex + ".part")
        try:
            tmp.write_bytes(data)
            tmp.replace(mdir / name)
        finally:
            tmp.unlink(missing_ok=True)
    return {"ok": True, "file": name, "name": pathlib.Path(name).stem}


def _delete_music_upload(studio, req):
    name = str(req.get("file") or "").strip()
    if not _valid_upload_name(name):
        raise ValueError("Invalid music file name.")
    path = _music_dir(studio) / name
    if not path.is_file():
        raise ValueError("মিউজিক ফাইলটি পাওয়া যায়নি।")
    with _LOCK:
        path.unlink(missing_ok=True)
    return {"ok": True}


def _normalize_music(studio, raw):
    val = str(raw or "").strip()
    if not val or val in ("none", "off"):
        return None
    if val.startswith("builtin:"):
        mid = val.split(":", 1)[1]
        p = _builtin_music_path(studio, mid)
        if not p:
            raise ValueError("Built-in music file is missing.")
        return {"key": val, "path": p}
    if val.startswith("upload:"):
        fn = val.split(":", 1)[1]
        path = _music_dir(studio) / fn
        if not _valid_upload_name(fn) or not path.is_file():
            raise ValueError("Selected music file was not found. Upload it again.")
        return {"key": val, "path": path}
    raise ValueError("Unknown music selection.")


def _post_process(studio, mp3, srt, clean, music, music_volume, duck):
    """Studio Clear + background music mix (with ducking) using bundled FFmpeg."""
    if not clean and not music:
        return mp3
    ff = studio.ffmpeg_path()
    if not ff:
        raise RuntimeError("FFmpeg পাওয়া যায়নি — Studio Clear / মিউজিক মিক্স করা যাচ্ছে না।")
    out_dir = studio.OUTPUT
    raw = out_dir / mp3
    if not raw.is_file():
        raise RuntimeError("Generated audio file not found.")
    stamp = _stamp(mp3) or uuid.uuid4().hex[:12]
    suffix = ("_clean" if clean else "") + ("_bgm" if music else "")
    out = out_dir / f"voice_{stamp}{suffix}.mp3"
    if out == raw:
        out = out_dir / f"voice_{stamp}{suffix}_mix.mp3"

    if music:
        vol = max(0.0, min(100.0, float(music_volume))) / 100.0 * 0.85
        voice_chain = "aformat=sample_rates=44100:channel_layouts=stereo"
        if clean:
            voice_chain += ",highpass=f=80,lowpass=f=12000"
        music_chain = (f"[1:a]aformat=sample_rates=44100:channel_layouts=stereo,"
                       f"volume={vol:.3f}[music];")
        if duck:
            fc = (f"[0:a]{voice_chain}[voice];{music_chain}"
                  f"[music][voice]sidechaincompress=threshold=0.05:ratio=8:"
                  f"attack=15:release=350[duck];"
                  f"[voice][duck]amix=inputs=2:duration=first:"
                  f"dropout_transition=2:normalize=0")
        else:
            fc = (f"[0:a]{voice_chain}[voice];{music_chain}"
                  f"[voice][music]amix=inputs=2:duration=first:"
                  f"dropout_transition=2:normalize=0")
        if clean:
            fc += ",loudnorm=I=-16:TP=-1.5:LRA=11"
        fc += ",alimiter=limit=0.95[out]"
        cmd = [ff, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
               "-protocol_whitelist", "file,pipe",
               "-i", str(raw), "-stream_loop", "-1", "-i", str(music["path"]),
               "-filter_complex", fc, "-map", "[out]", "-ar", "44100", "-ac", "2",
               "-c:a", "libmp3lame", "-b:a", "160k", str(out)]
    else:
        af = ("highpass=f=80,lowpass=f=12000,"
              "loudnorm=I=-16:TP=-1.5:LRA=11,alimiter=limit=0.95")
        cmd = [ff, "-nostdin", "-y", "-hide_banner", "-loglevel", "error",
               "-protocol_whitelist", "file,pipe",
               "-i", str(raw), "-af", af, "-ar", "44100", "-ac", "2",
               "-c:a", "libmp3lame", "-b:a", "160k", str(out)]

    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=300)
        if proc.returncode != 0 or not out.is_file() or out.stat().st_size < 500:
            tail = (proc.stderr or b"").decode("utf-8", "ignore").strip()[-260:]
            raise RuntimeError("Studio Clear / music mix failed: " + (tail or "FFmpeg error"))
    except subprocess.TimeoutExpired:
        out.unlink(missing_ok=True)
        raise RuntimeError("Studio Clear / music mix timed out.")
    except Exception:
        out.unlink(missing_ok=True)
        raise
    raw.unlink(missing_ok=True)
    return out.name


# ---------------------------------------------------------------- backup
def _backup_data(studio):
    store = studio.fish_store()
    if not isinstance(store, dict):
        store = {}
    clean_store = {"characters": _load_chars(studio)}
    for k in ("custom_id", "clone_id", "clone_name"):
        if store.get(k):
            clean_store[k] = store[k]
    return {
        "app": "Krittika Voice Studio",
        "format": 1,
        "exported_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "fish_key": studio.fish_key(),
        "store": clean_store,
        "settings": {
            "pronunciations": _pron_items(studio),
            "history_titles": _title_list(studio),
        },
    }


def _import_backup(studio, obj):
    if not isinstance(obj, dict):
        raise ValueError("ব্যাকআপ ডেটা ঠিক নেই।")
    if not any(k in obj for k in ("store", "settings", "fish_key")):
        raise ValueError("এটি Krittika Voice Studio-র ব্যাকআপ ফাইল নয়।")

    with _LOCK:
        # 1) API key (only if the backup has the field)
        if "fish_key" in obj:
            key = str(obj.get("fish_key") or "").strip()
            if len(key) > 300:
                raise ValueError("API key in the backup is too long.")
            if key and len(key) < 10:
                raise ValueError("API key in the backup looks too short.")
            if key:
                studio.FISH_KEY_FILE.write_text(key, encoding="utf-8")
                try:
                    studio.FISH_KEY_FILE.chmod(0o600)
                except OSError:
                    pass
            else:
                studio.FISH_KEY_FILE.unlink(missing_ok=True)

        # 2) Character voices
        n_chars = 0
        if "store" in obj:
            raw_store = obj.get("store") if isinstance(obj.get("store"), dict) else {}
            raw_chars = raw_store.get("characters") if isinstance(raw_store.get("characters"), list) else []
            chars = []
            seen_ids, seen_names, seen_models = set(), set(), set()
            for c in raw_chars[:200]:
                if not isinstance(c, dict):
                    continue
                cid = str(c.get("id") or "").strip() or uuid.uuid4().hex[:10]
                name = str(c.get("name") or "").strip()[:40]
                mid = str(c.get("model_id") or "").strip().lower()
                if not name or not re.fullmatch(r"[a-f0-9]{32}", mid):
                    continue
                if cid in seen_ids:
                    cid = uuid.uuid4().hex[:10]
                if cid in seen_ids or name.casefold() in seen_names or mid in seen_models:
                    continue
                seen_ids.add(cid)
                seen_names.add(name.casefold())
                seen_models.add(mid)
                emo = str(c.get("emotion") or "").strip()
                if emo not in studio.EMOTIONS:
                    emo = ""
                chars.append({
                    "id": cid, "name": name, "model_id": mid,
                    "api_key": str(c.get("api_key") or "").strip(),
                    "speed": _clamp_int(c.get("speed"), -50, 100, 0),
                    "pitch": _clamp_int(c.get("pitch"), -50, 50, 0),
                    "emotion": emo,
                })
                if len(chars) >= MAX_CHARACTERS:
                    break
            new_store = {"characters": chars}
            for k in ("custom_id", "clone_id"):
                v = str(raw_store.get(k) or "").strip().lower()
                if re.fullmatch(r"[a-f0-9]{32}", v):
                    new_store[k] = v
            cn = str(raw_store.get("clone_name") or "").strip()[:40]
            if cn:
                new_store["clone_name"] = cn
            studio.fish_save_store(new_store)
            n_chars = len(chars)
            # Character ids may have changed; drop old Fish preview cache.
            try:
                for f in studio.PREVIEW.glob("fish_*.mp3"):
                    f.unlink(missing_ok=True)
            except OSError:
                pass

        # 3) Settings (pronunciation dictionary + history titles)
        n_pron = 0
        if "settings" in obj:
            raw_settings = obj.get("settings") if isinstance(obj.get("settings"), dict) else {}
            st = _load_settings(studio)
            if "pronunciations" in raw_settings:
                prons = _clean_pron_list(raw_settings.get("pronunciations"))
                st["pronunciations"] = prons
                n_pron = len(prons)
            if "history_titles" in raw_settings:
                raw_titles = raw_settings.get("history_titles")
                titles = {}
                if isinstance(raw_titles, dict):
                    for k, v in list(raw_titles.items())[:500]:
                        if isinstance(k, str) and _AUDIO_NAME_RE.fullmatch(k):
                            t = re.sub(r"[\x00-\x1f\x7f]", "", str(v or "")).strip()[:MAX_TITLE_CHARS]
                            if t:
                                titles[k] = t
                st["history_titles"] = titles
            _save_settings(studio, st)

    return {"ok": True, "characters": n_chars, "pronunciations": n_pron,
            "has_key": bool(studio.fish_key())}


# ---------------------------------------------------------------- generation
def _generate(studio, req):
    text = (req.get("text") or "").strip()
    if not text:
        raise ValueError("Script is empty")
    if len(text) > MAX_SCRIPT_CHARS:
        raise ValueError("Script is too long (max 200,000 characters).")
    rate = studio.clamp(_clamp_int(req.get("rate"), -50, 100, 0), -50, 100)
    pitch = studio.clamp(_clamp_int(req.get("pitch"), -50, 50, 0), -50, 50)
    emotion = req.get("emotion") if req.get("emotion") in studio.EMOTIONS else "Normal"
    clean = bool(req.get("clean"))
    music = _normalize_music(studio, req.get("music"))
    music_volume = _clamp_int(req.get("music_volume"), 0, 100, 25)
    duck = req.get("duck") is not False

    if req.get("mode") == "dialogue":
        speakers = {}
        for k, v in (req.get("speakers") or {}).items():
            slot = _canon_slot(k)
            if slot and studio.valid_voice(v):
                speakers[slot] = v
        mp3, srt, dur, chunks, fb = studio.generate_dialogue(
            text, speakers, rate, pitch, emotion)
    else:
        voice = req.get("voice") or studio.VOICES[0][2]
        if not studio.valid_voice(voice):
            raise ValueError("Unknown voice")
        rate, pitch, emotion = _preset_override(studio, voice, rate, pitch, emotion)
        mp3, srt, dur, chunks, fb = studio.generate(text, voice, rate, pitch, emotion)

    final = _post_process(studio, mp3, srt, clean, music, music_volume, duck)
    return {"mp3": final, "srt": srt, "duration": dur, "chunks": chunks,
            "fallback": fb, "clean": clean, "music": bool(music)}


# ---------------------------------------------------------------- API
def _public_chars(studio):
    return [{"id": c["id"], "name": c["name"], "model_id": c["model_id"],
             "has_own_key": bool(c.get("api_key")),
             "speed": c.get("speed", 0), "pitch": c.get("pitch", 0),
             "emotion": c.get("emotion", "")} for c in _load_chars(studio)]


def _add_character(studio, req):
    name = str(req.get("name") or "").strip()
    model_id = str(req.get("model_id") or "").strip().lower()
    api_key = str(req.get("api_key") or "").strip()
    if not name:
        raise ValueError("Enter a character name.")
    if len(name) > 40:
        raise ValueError("Character name is too long (max 40 characters).")
    if not re.fullmatch(r"[a-f0-9]{32}", model_id):
        raise ValueError("Voice Model ID must be exactly 32 hex characters.")
    if api_key and len(api_key) < 10:
        raise ValueError("API key looks too short.")
    emo = str(req.get("emotion") or "").strip()
    if emo and emo not in studio.EMOTIONS:
        raise ValueError("Invalid emotion.")
    speed = _clamp_int(req.get("speed"), -50, 100, 0)
    pitch = _clamp_int(req.get("pitch"), -50, 50, 0)
    with _LOCK:
        store = studio.fish_store()
        if not isinstance(store, dict):
            store = {}
        chars = _load_chars(studio)
        if len(chars) >= MAX_CHARACTERS:
            raise ValueError(f"Maximum {MAX_CHARACTERS} characters reached — delete one first.")
        dup = next((c for c in chars if c["model_id"] == model_id), None)
        if dup:
            raise ValueError(f'This Voice Model ID is already added as "{dup["name"]}".')
        if any(c["name"].casefold() == name.casefold() for c in chars):
            raise ValueError(f'"{name}" নামে আরেকটি ক্যারেক্টার আছে — অন্য নাম দিন।')
        cid = uuid.uuid4().hex[:10]
        while any(c["id"] == cid for c in chars):
            cid = uuid.uuid4().hex[:10]
        chars.append({"id": cid, "name": name, "model_id": model_id, "api_key": api_key,
                      "speed": speed, "pitch": pitch, "emotion": emo})
        store["characters"] = chars
        studio.fish_save_store(store)
    return {"ok": True,
            "character": {"id": cid, "name": name, "model_id": model_id,
                          "has_own_key": bool(api_key),
                          "speed": speed, "pitch": pitch, "emotion": emo}}


def _update_character(studio, req):
    cid = str(req.get("id") or "").strip()
    if not cid:
        raise ValueError("Missing character id.")
    with _LOCK:
        store = studio.fish_store()
        if not isinstance(store, dict):
            store = {}
        chars = _load_chars(studio)
        idx = next((i for i, c in enumerate(chars) if c["id"] == cid), -1)
        if idx < 0:
            raise ValueError("Character not found (it may already be deleted).")
        cur = chars[idx]
        name = str(req.get("name", cur["name"]) or "").strip()
        if not name:
            raise ValueError("Enter a character name.")
        if len(name) > 40:
            raise ValueError("Character name is too long (max 40 characters).")
        if any(i != idx and c["name"].casefold() == name.casefold()
               for i, c in enumerate(chars)):
            raise ValueError(f'"{name}" নামে আরেকটি ক্যারেক্টার আছে — অন্য নাম দিন।')
        emo = str(req.get("emotion", cur.get("emotion", "")) or "").strip()
        if emo and emo not in studio.EMOTIONS:
            raise ValueError("Invalid emotion.")
        speed = _clamp_int(req.get("speed", cur.get("speed", 0)), -50, 100, 0)
        pitch = _clamp_int(req.get("pitch", cur.get("pitch", 0)), -50, 50, 0)
        api_key = cur.get("api_key", "")
        if req.get("clear_key"):
            api_key = ""
        new_key = str(req.get("api_key") or "").strip()
        if new_key:
            if len(new_key) < 10:
                raise ValueError("API key looks too short.")
            api_key = new_key
        renamed = name != cur["name"]
        chars[idx] = {"id": cid, "name": name, "model_id": cur["model_id"],
                      "api_key": api_key, "speed": speed, "pitch": pitch, "emotion": emo}
        store["characters"] = chars
        studio.fish_save_store(store)
    if renamed:
        try:
            (studio.PREVIEW / f"fish_char_{cid}.mp3").unlink(missing_ok=True)
        except OSError:
            pass
    item = next((c for c in _public_chars(studio) if c["id"] == cid), None)
    return {"ok": True, "character": item}


def _delete_character(studio, req):
    cid = str(req.get("id") or "").strip()
    if not cid:
        raise ValueError("Missing character id.")
    with _LOCK:
        store = studio.fish_store()
        if not isinstance(store, dict):
            store = {}
        chars = _load_chars(studio)
        removed = next((c for c in chars if c["id"] == cid), None)
        if not removed:
            raise ValueError("Character not found (it may already be deleted).")
        store["characters"] = [c for c in chars if c["id"] != cid]
        if str(store.get("custom_id") or "").lower() == removed["model_id"]:
            store.pop("custom_id", None)
        studio.fish_save_store(store)
    try:
        for pattern in (f"fish_char_{cid}*.mp3", f"fish_{cid}*.mp3"):
            for f in studio.PREVIEW.glob(pattern):
                f.unlink(missing_ok=True)
    except OSError:
        pass
    return {"ok": True, "deleted": removed["name"]}


def _pron_add(studio, req):
    src, dst = _clean_pron(req.get("from"), req.get("to"))
    with _LOCK:
        st = _load_settings(studio)
        items = _pron_items(studio)
        if not any(it["from"].casefold() == src.casefold() for it in items):
            if len(items) >= MAX_PRONUNCIATIONS:
                raise ValueError(f"Maximum {MAX_PRONUNCIATIONS} pronunciation entries reached.")
        items = [it for it in items if it["from"].casefold() != src.casefold()]
        items.append({"from": src, "to": dst})
        st["pronunciations"] = items
        _save_settings(studio, st)
    return {"ok": True, "items": items}


def _pron_delete(studio, req):
    src = str(req.get("from") or "").strip()
    if not src:
        raise ValueError("Missing word.")
    with _LOCK:
        st = _load_settings(studio)
        items = _pron_items(studio)
        new_items = [it for it in items if it["from"].casefold() != src.casefold()]
        if len(new_items) == len(items):
            raise ValueError("শব্দটি তালিকায় নেই।")
        st["pronunciations"] = new_items
        _save_settings(studio, st)
    return {"ok": True, "items": new_items}


def _music_file_response(studio, music_id):
    mid = str(music_id or "").strip()
    if mid.startswith("builtin:"):
        p = _builtin_music_path(studio, mid.split(":", 1)[1])
    elif mid.startswith("upload:"):
        fn = mid.split(":", 1)[1]
        p = (_music_dir(studio) / fn) if _valid_upload_name(fn) else None
    else:
        p = None
    if not p or not p.is_file():
        return None, None
    ctype = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
             ".ogg": "audio/ogg", ".aac": "audio/aac", ".flac": "audio/flac"
             }.get(p.suffix.lower(), "application/octet-stream")
    return p.read_bytes(), ctype


def _read_exact(rfile, size):
    buf = bytearray()
    while len(buf) < size:
        chunk = rfile.read(min(size - len(buf), 262144))
        if not chunk:
            break
        buf.extend(chunk)
    return bytes(buf)


def _patch_handler(studio):
    orig = studio.Handler

    class Handler(orig):
        def _api_error(self, e):
            code = 400 if isinstance(e, (ValueError, KeyError, json.JSONDecodeError)) else 500
            self._send(code, json.dumps(
                {"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))

        def do_GET(self):
            try:
                if self.path == "/api/characters":
                    payload = {"has_key": bool(studio.fish_key()),
                               "characters": _public_chars(studio)}
                    self._send(200, json.dumps(payload, ensure_ascii=False))
                    return
                if self.path == "/api/pronunciation":
                    self._send(200, json.dumps({"items": _pron_items(studio)}, ensure_ascii=False))
                    return
                if self.path == "/api/music":
                    self._send(200, json.dumps(_music_payload(studio), ensure_ascii=False))
                    return
                if self.path == "/api/backup":
                    self._send(200, json.dumps(_backup_data(studio), ensure_ascii=False, indent=1))
                    return
                if self.path.startswith("/api/music/file"):
                    q = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
                    data, ctype = _music_file_response(studio, (q.get("id") or [""])[0])
                    if data is None:
                        self._send(404, json.dumps({"error": "not found"}))
                    else:
                        self._send(200, data, ctype)
                    return
            except Exception as e:
                self._api_error(e)
                return
            return super().do_GET()

        def do_POST(self):
            if self.path == "/api/music/upload":
                try:
                    if self.headers.get('Origin') != 'http://' + self.headers.get('Host', ''):
                        return self.send_error(403)
                    if self.headers.get_content_type() != 'application/octet-stream':
                        return self.send_error(415)
                    size = int(self.headers.get('Content-Length', 0))
                    if size <= 0 or size > MAX_MUSIC_BYTES:
                        raise ValueError("Music file must be between 1 byte and 25 MB.")
                    data = _read_exact(self.rfile, size)
                    if len(data) != size:
                        raise ValueError("Incomplete upload — try again.")
                    res = _save_music_upload(studio, self.headers.get('X-Filename', ''), data)
                    self._send(200, json.dumps(res, ensure_ascii=False))
                except Exception as e:
                    self._api_error(e)
                return

            json_routes = {
                "/api/characters/add", "/api/characters/update", "/api/characters/delete",
                "/api/generate",
                "/api/pronunciation/add", "/api/pronunciation/delete",
                "/api/music/delete",
                "/api/history/delete", "/api/history/rename",
                "/api/backup/import",
            }
            if self.path not in json_routes:
                return super().do_POST()
            try:
                if self.headers.get('Origin') != 'http://' + self.headers.get('Host', ''):
                    return self.send_error(403)
                if self.headers.get_content_type() != 'application/json':
                    return self.send_error(415)
                req = self._json_body()
                if not isinstance(req, dict):
                    raise ValueError("Invalid request")
                if self.path == "/api/characters/add":
                    data = _add_character(studio, req)
                elif self.path == "/api/characters/update":
                    data = _update_character(studio, req)
                elif self.path == "/api/characters/delete":
                    data = _delete_character(studio, req)
                elif self.path == "/api/pronunciation/add":
                    data = _pron_add(studio, req)
                elif self.path == "/api/pronunciation/delete":
                    data = _pron_delete(studio, req)
                elif self.path == "/api/music/delete":
                    data = _delete_music_upload(studio, req)
                elif self.path == "/api/history/delete":
                    data = _history_delete(studio, req)
                elif self.path == "/api/history/rename":
                    data = _history_rename(studio, req)
                elif self.path == "/api/backup/import":
                    data = _import_backup(studio, req)
                else:
                    data = _generate(studio, req)
                self._send(200, json.dumps(data, ensure_ascii=False))
            except Exception as e:
                self._api_error(e)
            return

    studio.Handler = Handler


def _patch_history(studio):
    studio.history = lambda: _history(studio)


# ---------------------------------------------------------------- HTML/JS
_FISH_BOX = r"""<div id="fishBox">
<label class="sl" for="fishKey">API Key <output id="fishKeyState"></output></label>
<input type="password" id="fishKey" autocomplete="off" placeholder="Enter your Fish API key">
<div class="actions"><button id="fishKeySave">Save</button><button id="fishCheck">Test Key</button><button class="clear" id="fishKeyClear">Clear</button></div>
<div id="keyNote" role="status"></div>
<a class="manage" href="https://fish.audio/app/api-keys" target="_blank" rel="noopener noreferrer">Manage API keys ↗</a>
<div class="sampler"><button id="fishTest">▶ Test voice</button><span>2 sec · Default voice</span></div>
<audio id="testAudio" controls hidden></audio><div id="sampleNote" role="status"></div>
<div class="charHead">🎭 Character Voice Models <span id="charCount" class="count-badge">0</span></div>
<div id="charList"></div>
<label class="sl" for="charName">Character name <small>(ডায়ালগে সরাসরি ব্যবহার করা যায়)</small></label>
<input type="text" id="charName" autocomplete="off" maxlength="40" placeholder="e.g. অর্জুন / Arjun">
<label class="sl" for="charModel">Voice Model ID</label>
<input type="text" id="charModel" autocomplete="off" spellcheck="false" placeholder="Paste 32-character Voice ID">
<label class="sl" for="charKey">API Key for this character <small>(optional)</small></label>
<input type="password" id="charKey" autocomplete="off" placeholder="Only if this model belongs to another Fish account">
<button id="charAdd">➕ Add Character</button>
<div id="charStatus" role="status"></div>
<p class="note">Add as many characters as you want. প্রতিটি ক্যারেক্টার Single &amp; Dialogue দুই জায়গাতেই পাবেন। Dialogue স্ক্রিপ্টে <b>S1/S2…</b> ব্যবহার করুন অথবা সরাসরি নাম লিখুন — যেমন <b>অর্জুন: নমস্কার!</b>। ⚙️ চেপে ক্যারেক্টারের নিজস্ব Speed, Pitch ও Emotion প্রিসেটও সেট করা যায়।</p>
<small>Saved on this phone in the app’s private storage. Your API key &amp; characters stay saved until you tap Clear / 🗑️ here (or clear the app data).</small>
</div></details>"""

_PRON_BOX = r"""<details id="pronSection"><summary>🗣️ উচ্চারণ অভিধান · Pronunciation</summary>
<div id="pronBox">
<p class="note" style="margin-top:0">কোনো শব্দ বা নাম ভয়েস ভুল উচ্চারণ করলে এখানে বানান → উচ্চারণ শিখিয়ে দিন। লেখায় ও SRT সাবটাইটেলে আগের শব্দই থাকবে, শুধু ভয়েস ঠিক উচ্চারণ করবে। (ইংরেজি শব্দে পুরো শব্দ মিললেই বদলায়)</p>
<div class="prForm">
<input type="text" id="pronFrom" maxlength="60" autocomplete="off" placeholder="শব্দ: যেমন Krittika / কৃষ্ণ">
<input type="text" id="pronTo" maxlength="120" autocomplete="off" placeholder="উচ্চারণ: যেমন Kritika / Krishno">
<button type="button" class="panelBtn" id="pronAdd">➕ উচ্চারণ যোগ করুন</button>
</div>
<div id="pronStatus" role="status"></div>
<div id="pronList"></div>
</div></details>"""

_BACKUP_BOX = r"""<details id="backupSection"><summary>💾 ব্যাকআপ ও রিস্টোর · Backup</summary>
<div id="backupBox">
<p class="note" style="margin-top:0">API key, ক্যারেক্টার ও তাদের প্রিসেট, উচ্চারণ অভিধান ও হিস্ট্রির নাম একসাথে ব্যাকআপ নিন। ⚠️ ব্যাকআপ টেক্সটে আপনার Fish API key সাধারণ লেখা হিসেবে থাকে — কারও সাথে শেয়ার করবেন না।</p>
<div class="actions"><button type="button" id="backupBtn">⬇️ ব্যাকআপ তৈরি</button><button type="button" id="backupCopy">📋 কপি</button><button type="button" id="backupRestore" class="clear">♻️ রিস্টোর</button></div>
<textarea id="backupText" spellcheck="false" placeholder="⬇️ ব্যাকআপ তৈরি চাপলে এখানে JSON আসবে। রিস্টোর করতে পুরনো ব্যাকআপের JSON এখানে পেস্ট করে ♻️ রিস্টোর চাপুন।"></textarea>
<div id="backupStatus" role="status"></div>
</div></details>"""

_FX_BOX = r"""<details id="fxSection"><summary>🎵 মিউজিক ও ক্লিয়ার · Music &amp; Clear</summary>
<div class="fxBox">
<label class="sl" for="bgmSel">ব্যাকগ্রাউন্ড মিউজিক</label>
<select id="bgmSel" class="sel"><option value="">🔇 কোনো মিউজিক নেই</option></select>
<label class="sl">মিউজিক ভলিউম <output id="bgmVolOut">25%</output></label>
<input type="range" id="bgmVol" min="0" max="100" value="25">
<label class="chk"><input type="checkbox" id="bgmDuck" checked> <span>ভয়েস এলে মিউজিক অটো-কম (Ducking)</span></label>
<label class="chk"><input type="checkbox" id="cleanChk"> <span>✨ Studio Clear — নয়েজ ক্লিন + লাউডনেস ঠিক</span></label>
<div class="fxRow"><button type="button" class="panelBtn ghost" id="bgmPlayBtn" disabled>▶ শুনুন</button><button type="button" class="panelBtn" id="bgmUploadBtn">⬆️ নিজের মিউজিক</button><button type="button" class="panelBtn clear" id="bgmDelBtn" hidden>🗑️ মুছুন</button></div>
<input type="file" id="bgmFile" accept="audio/*,.mp3,.wav,.m4a,.ogg,.aac,.flac" hidden>
<audio id="bgmPrev" controls hidden></audio>
<div id="fxStatus" role="status"></div>
<small>মিউজিক মিক্স ও ক্লিয়ার এই ফোনেই বান্ডেল করা FFmpeg দিয়ে হয়। মিউজিক ফাইল সর্বোচ্চ ২৫ MB · বিল্ট-ইন বাঁশি ও মন্দিরের ঘণ্টা রয়্যালটি-ফ্রি।</small>
</div></details>"""

_HISTORY_BOX = r"""<div class="hist"><h3>🕘 হিস্ট্রি · History</h3><div id="histList"><div style="opacity:.5;font-size:.88rem">এখনো কিছু তৈরি হয়নি।</div></div></div>"""

_V3_CSS = r"""
.hindiTag{display:inline-block;background:var(--ui-soft);color:var(--ui-deep);border:1px solid var(--ui-edge);border-radius:99px;padding:1px 10px;font-size:12px;font-weight:700;vertical-align:middle}
#charList{margin-top:8px;display:flex;flex-direction:column;gap:6px}
#fishBox .charRow{display:flex;align-items:center;gap:6px;background:var(--ui-surface);border:1px solid var(--ui-lineSoft);border-radius:9px;padding:8px 9px}
#fishBox .charRow .cinfo{flex:1;min-width:0;line-height:1.25}
#fishBox .charRow .cinfo b{display:block;font-size:13px;color:var(--ui-ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#fishBox .charRow .cinfo small{display:block;font-size:10.5px;color:var(--ui-hint);font-family:ui-monospace,monospace;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#fishBox .charRow .cinfo .cpre{display:block;font-size:10.5px;color:var(--ui-link);margin-top:2px;font-weight:600}
#fishBox .charRow .cbtns{display:flex;gap:4px;flex:0 0 auto}
#fishBox .charRow .cbtns button{flex:0 0 auto;padding:6px 8px;font-size:13px;min-width:34px;margin:0}
#fishBox .charRow .cbtns button.gear{background:var(--ui-muted);color:var(--ui-ink);border:1px solid var(--ui-strong)}
#fishBox .charEmpty{font-size:12px;color:var(--ui-hint);padding:4px 0}
#fishBox #charAdd{margin-top:9px;width:100%;padding:10px;border-radius:8px;font-weight:700}
#fishBox .charHead{display:flex;align-items:center;gap:6px;margin-top:14px;padding-top:12px;border-top:1px solid var(--ui-lineSoft);font-weight:700;font-size:14px;color:var(--ui-ink)}
#fishBox .count-badge{background:var(--ui-soft);color:var(--ui-deep);border:1px solid var(--ui-edge);border-radius:99px;padding:1px 9px;font-size:11px;font-weight:700}
#fishBox .charHead + #charList + label{margin-top:10px}
#fishBox label.sl small{font-weight:400;color:var(--ui-hint);font-size:11px}
#fishBox #charStatus.good,#fishBox #charStatus.bad,#fishBox .charEdit .good,#fishBox .charEdit .bad{font-weight:600}
#fishBox .charEdit{margin-top:2px;padding:10px;border:1px dashed var(--ui-edge);border-radius:10px;background:var(--ui-surface)}
#fishBox .charEdit label.sl{margin:8px 0 4px;font-size:12px}
#fishBox .charEdit .erow{display:grid;grid-template-columns:1fr;gap:2px}
#fishBox .charEdit select{width:100%;padding:9px 10px;border:1px solid var(--line);border-radius:8px;font-family:inherit;font-size:13.5px;background:var(--ui-surface);color:var(--ui-ink)}
#fishBox .charEdit input[type=range]{width:100%;accent-color:var(--ui-focus)}
#fishBox .charEdit .eact{display:flex;gap:6px;margin-top:10px}
#fishBox .charEdit .eact button{flex:1;margin:0;padding:9px 6px}
#fishBox .charEdit small{display:block;font-size:11px;color:var(--ui-hint);line-height:1.45;margin-top:6px}
#fxSection summary,#pronSection summary,#backupSection summary{font-size:15px;color:var(--ui-ink);border-top:1px solid var(--ui-lineSoft);margin-top:12px}
#fxSection small{display:block;font-size:11.5px;color:var(--ui-hint);line-height:1.5;margin-top:6px}
.fxBox,#pronBox,#backupBox{padding:12px;border:1px solid var(--line);border-radius:12px;background:var(--ui-muted)}
.fxBox .sel,#pronBox input[type=text],#backupBox textarea,#fishBox select{width:100%;padding:10px;border:1px solid var(--ui-strong);border-radius:9px;background:var(--ui-surface);color:var(--ui-ink);font-family:inherit;font-size:13.5px}
#pronBox input[type=text]:focus,#backupBox textarea:focus,.fxBox .sel:focus{outline:2px solid var(--ui-focus)}
#backupBox textarea{min-height:110px;font-family:ui-monospace,monospace;font-size:11.5px;line-height:1.45;padding:9px;margin-top:8px;resize:vertical}
.prForm{display:grid;grid-template-columns:1fr;gap:6px;margin-top:8px}
.panelBtn{display:inline-flex;align-items:center;justify-content:center;gap:6px;cursor:pointer;color:#fff;padding:9px 12px;font-weight:600;font-size:13px;font-family:inherit;background:var(--ui-button);border:1px solid var(--ui-edge);border-radius:9px}
.panelBtn:hover{filter:brightness(1.12)}
.panelBtn:disabled{opacity:.55;cursor:wait}
.panelBtn.clear{background:var(--ui-badBg);color:var(--ui-bad);border-color:var(--ui-badLine)}
.panelBtn.ghost{background:var(--ui-muted);color:var(--ui-ink);border-color:var(--ui-strong)}
.fxBox .actions,#backupBox .actions,#pronBox .actions{display:flex;gap:6px;flex-wrap:wrap;margin-top:9px}
.fxBox .actions button,#backupBox .actions button,#pronBox .actions button{flex:1;min-width:90px}
.chk{display:flex;align-items:flex-start;gap:8px;margin:9px 0;font-size:13px;font-weight:600;color:var(--ui-ink);cursor:pointer;line-height:1.4}
.chk input{margin:2px 0 0;accent-color:var(--ui-focus);width:17px;height:17px;flex:0 0 auto}
.fxRow{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px}
.fxRow .panelBtn{flex:1;min-width:100px}
#fxStatus,#pronStatus,#backupStatus{font-size:12.5px;margin-top:6px;line-height:1.45;overflow-wrap:anywhere}
.fxBox .good,#pronBox .good,#backupBox .good{color:var(--ui-good);font-weight:600}
.fxBox .bad,#pronBox .bad,#backupBox .bad{color:var(--ui-bad);font-weight:600}
#pronList{margin-top:8px;display:flex;flex-direction:column;gap:5px}
.prow{display:flex;align-items:center;gap:6px;padding:7px 9px;border:1px solid var(--ui-lineSoft);border-radius:8px;background:var(--ui-surface);font-size:13px}
.prow .ptxt{flex:1;min-width:0;line-height:1.35;overflow-wrap:anywhere}
.prow .ptxt b{color:var(--ui-deep)}
.prow .panelBtn{flex:0 0 auto;padding:5px 9px;font-size:12px}
#draftState{font-size:11.5px;color:var(--ui-hint);margin-left:2px;white-space:nowrap}
.dl.shareRow{margin-top:8px}
.dl button{flex:1;text-align:center;padding:11px;border-radius:10px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:#fff;border:0;font-weight:700;font-size:14px;cursor:pointer;font-family:inherit}
.dl button:hover{filter:brightness(1.07)}
.hitem{align-items:center}
.hitem .hinfo{flex:1;min-width:0;line-height:1.3}
.hitem .hinfo b{display:block;font-size:13.5px;overflow-wrap:anywhere}
.hitem .hinfo .meta{display:block;overflow-wrap:anywhere}
.hitem .hacts{display:flex;gap:4px;flex-wrap:wrap;justify-content:flex-end;flex:0 0 auto}
.hitem .hacts button,.hitem .hacts a{padding:4px 8px;font-size:12px;border-radius:8px;border:1px solid var(--ui-strong);background:var(--ui-muted);color:var(--ui-ink);cursor:pointer;font-family:inherit;font-weight:600;text-decoration:none;display:inline-flex;align-items:center}
.hitem .hacts button.danger{color:var(--ui-bad);background:var(--ui-badBg);border-color:var(--ui-badLine)}
.hitem>button{padding:6px 11px;font-size:13px;flex:0 0 auto;font-weight:700}
@media(max-width:420px){.hitem{flex-wrap:wrap}.hitem .hinfo{flex-basis:60%}.hitem .hacts{width:100%;justify-content:flex-start}}
"""

_FISH_JS = r"""let CHARS=[], AUTO_KEY='', EDIT_ID='';
const statusFor=(id,text,type='')=>{const el=$(id);if(!el)return;el.textContent=text;el.className=type};
const savedBadge=ok=>{const el=$('fishKeyState');if(el)el.textContent=ok?'✓ Saved':'Not saved'};
function resetAudio(){
 const a=$('testAudio');if(!a)return;a.pause();if(a.src)URL.revokeObjectURL(a.src);a.removeAttribute('src');a.hidden=true;
 statusFor('sampleNote','');
}
async function readJsonResponse(r){
 let d={};try{d=await r.json()}catch(e){}
 if(!r.ok)throw Error((d.error||'Request failed').replace(/^(RuntimeError|ValueError): /,''));
 return d;
}
async function requestFish(path,data={}){
 const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(path==='fishtest'){if(!r.ok)await readJsonResponse(r);return r.blob()}
 return readJsonResponse(r);
}
async function apiPost(path,data={}){
 const r=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 return readJsonResponse(r);
}
function armConfirm(btn,action){
 if(btn.dataset.armed==='1'){delete btn.dataset.armed;btn.textContent=btn.dataset.label||btn.textContent;action();return}
 btn.dataset.armed='1';btn.dataset.label=btn.textContent;btn.textContent='নিশ্চিত করতে আবার চাপুন';
 setTimeout(()=>{if(btn.dataset.armed==='1'){delete btn.dataset.armed;btn.textContent=btn.dataset.label}},3500);
}
async function fishBusy(target,fn){
 const els=document.querySelectorAll('#fishBox button,#fishBox input,#fishBox select');
 els.forEach(el=>el.disabled=true);
 statusFor(target,'Working…');
 try{await fn()}catch(e){statusFor(target,e.message,'bad')}
 finally{els.forEach(el=>el.disabled=false)}
}
function bindFish(id,target,fn){$(id).onclick=()=>fishBusy(target,fn)}
async function saveKeyValue(raw){
 const key=(raw||'').trim();
 if(key.length<10)throw Error('Enter a valid API key first.');
 await apiPost('/api/fishkey',{key});
 return key;
}
function presetSummary(c){
 const parts=[];
 if(c.speed)parts.push((c.speed>0?'+':'')+c.speed+'%');
 if(c.pitch)parts.push((c.pitch>0?'+':'')+c.pitch+'Hz');
 if(c.emotion)parts.push(c.emotion);
 return parts.length?('⚙️ প্রিসেট: '+parts.join(' · ')):'';
}
function buildCharEditor(c){
 const box=document.createElement('div');box.className='charEdit';box.id='charEdit';
 const nameL=document.createElement('label');nameL.className='sl';nameL.htmlFor='edName';nameL.textContent='ক্যারেক্টারের নাম (ডায়ালগে এই নামেই ডাকবেন)';
 const nameI=document.createElement('input');nameI.type='text';nameI.id='edName';nameI.maxLength=40;nameI.autocomplete='off';nameI.value=c.name;
 const row=document.createElement('div');row.className='erow';
 const emoL=document.createElement('label');emoL.className='sl';emoL.htmlFor='edEmotion';emoL.textContent='Emotion';
 const emoSel=document.createElement('select');emoSel.id='edEmotion';
 const o0=document.createElement('option');o0.value='';o0.textContent='🌐 গ্লোবাল ইমোশন ব্যবহার করবে';emoSel.appendChild(o0);
 Object.keys(EMOJIS).forEach(n=>{const o=document.createElement('option');o.value=n;o.textContent=EMOJIS[n]+' '+n;emoSel.appendChild(o)});
 emoSel.value=c.emotion||'';
 const keyL=document.createElement('label');keyL.className='sl';keyL.htmlFor='edKey';keyL.textContent='নতুন API key (ঐচ্ছিক)';
 const keyI=document.createElement('input');keyI.type='password';keyI.id='edKey';keyI.autocomplete='off';keyI.placeholder=c.has_own_key?'এই ক্যারেক্টারের নিজের key সেভ আছে':'খালি = মেইন key ব্যবহার করবে';
 row.append(emoL,emoSel,keyL,keyI);
 const speedL=document.createElement('label');speedL.className='sl';speedL.htmlFor='edSpeed';speedL.appendChild(document.createTextNode('Speed '));
 const speedOut=document.createElement('output');speedOut.id='edSpeedOut';speedL.appendChild(speedOut);
 const speedI=document.createElement('input');speedI.type='range';speedI.id='edSpeed';speedI.min='-50';speedI.max='100';speedI.value=String(c.speed||0);
 const showSpeed=()=>{const v=+speedI.value;speedOut.textContent=(v>0?'+':'')+v+'%'};
 speedI.addEventListener('input',showSpeed);
 const pitchL=document.createElement('label');pitchL.className='sl';pitchL.htmlFor='edPitch';pitchL.appendChild(document.createTextNode('Pitch '));
 const pitchOut=document.createElement('output');pitchOut.id='edPitchOut';pitchL.appendChild(pitchOut);
 const pitchI=document.createElement('input');pitchI.type='range';pitchI.id='edPitch';pitchI.min='-50';pitchI.max='50';pitchI.value=String(c.pitch||0);
 const showPitch=()=>{const v=+pitchI.value;pitchOut.textContent=(v>0?'+':'')+v+'Hz'};
 pitchI.addEventListener('input',showPitch);
 let clearKeyWrap=null;
 if(c.has_own_key){
  clearKeyWrap=document.createElement('label');clearKeyWrap.className='chk';
  const ck=document.createElement('input');ck.type='checkbox';ck.id='edClearKey';
  const cs=document.createElement('span');cs.textContent='এই ক্যারেক্টারের নিজের API key মুছে দাও (মেইন key ব্যবহার করবে)';
  clearKeyWrap.append(ck,cs);
 }
 const note=document.createElement('small');note.textContent='প্রিসেট সেট করলে (Speed/Pitch/Emotion-এর যেকোনো একটি বদলালে) এই ক্যারেক্টারের জন্য গ্লোবাল স্লাইডারের বদলে এই প্রিসেটই ব্যবহার হবে। Fish ভয়েসে Pitch প্রযোজ্য নয়; Emotion Fish-এর ট্যাগ হিসেবে যায়।';
 const act=document.createElement('div');act.className='eact';
 const save=document.createElement('button');save.type='button';save.id='edSave';save.textContent='💾 সেভ করুন';
 const cancel=document.createElement('button');cancel.type='button';cancel.id='edCancel';cancel.className='clear';cancel.textContent='বাতিল';
 act.append(save,cancel);
 const status=document.createElement('div');status.id='edStatus';status.setAttribute('role','status');
 box.append(nameL,nameI,row,speedL,speedI,pitchL,pitchI);
 if(clearKeyWrap)box.appendChild(clearKeyWrap);
 box.append(note,act,status);
 box.querySelectorAll('select,input[type=range]').forEach(el=>el.addEventListener('input',()=>statusFor('edStatus','')));
 save.onclick=()=>fishBusy('edStatus',async()=>{
  const nm=$('edName').value.trim();
  if(!nm)throw Error('ক্যারেক্টারের নাম লিখুন।');
  const body={id:c.id,name:nm,speed:+$('edSpeed').value,pitch:+$('edPitch').value,emotion:$('edEmotion').value};
  const k=$('edKey').value.trim();if(k)body.api_key=k;
  if($('edClearKey')&&$('edClearKey').checked)body.clear_key=true;
  await apiPost('/api/characters/update',body);
  EDIT_ID='';await refreshChars();await loadVoices();
  statusFor('charStatus','✓ "'+nm+'" আপডেট হয়েছে।','good');
 });
 cancel.onclick=()=>{EDIT_ID='';renderChars()};
 showSpeed();showPitch();
 return box;
}
function renderChars(){
 const box=$('charList');if(!box)return;
 $('charCount').textContent=CHARS.length;
 box.innerHTML='';
 if(EDIT_ID&&!CHARS.some(c=>c.id===EDIT_ID))EDIT_ID='';
 if(!CHARS.length){
  const e=document.createElement('div');e.className='charEmpty';e.textContent='No character added yet — add a name and Voice Model ID below.';box.appendChild(e);return;
 }
 CHARS.forEach(c=>{
  const row=document.createElement('div');row.className='charRow';
  const info=document.createElement('div');info.className='cinfo';
  const b=document.createElement('b');b.textContent='🎭 '+c.name;
  const s=document.createElement('small');s.textContent='ID: '+c.model_id.slice(0,8)+'…'+c.model_id.slice(-4)+(c.has_own_key?' · own key':' · main key');
  info.appendChild(b);info.appendChild(s);
  const ps=presetSummary(c);if(ps){const pre=document.createElement('span');pre.className='cpre';pre.textContent=ps;info.appendChild(pre)}
  row.appendChild(info);
  const btns=document.createElement('div');btns.className='cbtns';
  const pv=document.createElement('button');pv.textContent='▶';pv.title='Preview this character';pv.setAttribute('aria-label','Preview '+c.name);
  pv.onclick=()=>preview('fish:char:'+c.id,pv);
  const gear=document.createElement('button');gear.className='gear';gear.textContent='⚙️';gear.title='প্রিসেট ও নাম এডিট';gear.setAttribute('aria-label','Edit '+c.name);
  gear.onclick=()=>{EDIT_ID=(EDIT_ID===c.id?'':c.id);renderChars()};
  const del=document.createElement('button');del.className='clear';del.textContent='🗑️';del.title='Delete this character';del.setAttribute('aria-label','Delete '+c.name);
  del.onclick=()=>armConfirm(del,()=>fishBusy('charStatus',async()=>{
    await apiPost('/api/characters/delete',{id:c.id});
    if(EDIT_ID===c.id)EDIT_ID='';
    await refreshChars();await loadVoices();
    statusFor('charStatus','Character "'+c.name+'" removed.','good');
  }));
  btns.appendChild(pv);btns.appendChild(gear);btns.appendChild(del);row.appendChild(btns);box.appendChild(row);
  if(EDIT_ID===c.id)box.appendChild(buildCharEditor(c));
 });
}
async function refreshChars(){
 const r=await fetch('/api/characters');const d=await readJsonResponse(r);
 savedBadge(!!d.has_key);CHARS=d.characters||[];renderChars();return d;
}
async function autoSaveKey(){
 const el=$('fishKey');if(!el)return;
 const key=el.value.trim();
 if(key.length<10||key===AUTO_KEY)return;
 AUTO_KEY=key;
 try{
   await saveKeyValue(key);
   if(el.value.trim()===key){el.value='';savedBadge(true);resetAudio();statusFor('keyNote','✓ Saved on this phone — you will not need to enter it again.','good')}
 }catch(e){AUTO_KEY='';statusFor('keyNote','Save failed: '+e.message,'bad')}
}
async function initFish(){
 const inputs=document.querySelectorAll('#fishBox button,#fishBox input,#fishBox select');inputs.forEach(el=>el.disabled=true);
 try{await refreshChars()}
 catch(e){statusFor('keyNote','Could not load saved settings.','bad')}
 finally{inputs.forEach(el=>el.disabled=false)}
}
initFish();
$('fishKey').addEventListener('paste',()=>setTimeout(autoSaveKey,350));
$('fishKey').addEventListener('change',autoSaveKey);
bindFish('fishKeySave','keyNote',async()=>{
 const key=$('fishKey').value.trim();if(!key)throw Error('Enter a new key first.');
 await saveKeyValue(key);AUTO_KEY=key;$('fishKey').value='';savedBadge(true);resetAudio();
 statusFor('keyNote','✓ Saved on this phone. It stays saved until you tap Clear.','good');
});
$('fishKeyClear').onclick=()=>armConfirm($('fishKeyClear'),()=>fishBusy('keyNote',async()=>{
 await requestFish('fishkeyclear');$('fishKey').value='';AUTO_KEY='';savedBadge(false);resetAudio();
 statusFor('keyNote','Saved key removed from this phone.','good');
}));
bindFish('fishCheck','keyNote',async()=>{
 const typed=$('fishKey').value.trim();
 const r=await requestFish('fishcheck',{key:typed});
 if(!r.tts)throw Error('Key valid · Text to Speech permission missing.');
 if(r.limited)throw Error('Key valid · Spending limit reached.');
 if(typed){await saveKeyValue(typed);AUTO_KEY=typed;$('fishKey').value='';savedBadge(true);resetAudio()}
 statusFor('keyNote','✓ Key valid · Text to Speech enabled'+(typed?' · Saved on this phone':''),'good');
});
bindFish('fishTest','sampleNote',async()=>{
 if($('fishKey').value.trim())throw Error('Save the new key first.');
 resetAudio();statusFor('sampleNote','Generating sample…');
 const blob=await requestFish('fishtest'),a=$('testAudio');a.src=URL.createObjectURL(blob);a.hidden=false;statusFor('sampleNote','✓ Sample ready','good');a.play().catch(()=>{})
});
$('charAdd').onclick=()=>fishBusy('charStatus',async()=>{
 const name=$('charName').value.trim(),model_id=$('charModel').value.trim(),api_key=$('charKey').value.trim();
 if(!name)throw Error('Enter a character name.');
 if(!/^[a-fA-F0-9]{32}$/.test(model_id))throw Error('Voice Model ID must be 32 hex characters.');
 await apiPost('/api/characters/add',{name,model_id,api_key});
 $('charName').value='';$('charModel').value='';$('charKey').value='';
 await refreshChars();await loadVoices();
 statusFor('charStatus','✓ Character "'+name+'" saved. Pick it in the voice list, or write "'+name+': ..." in Dialogue.','good');
});
['charName','charModel','charKey'].forEach(id=>$(id).addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('charAdd').click()}}));
"""

_V3_GO_JS = r"""let CUR={mp3:'',srt:''};
function shareUrl(url,name){
 if(!url)return;
 if(window.KrittikaNative&&typeof KrittikaNative.share==='function'){
  try{KrittikaNative.share(url,name||'');return}catch(e){}
 }
 (async()=>{
  try{
   const r=await fetch(url);const blob=await r.blob();
   const fn=name||decodeURIComponent(url.split('/').pop()||'audio.mp3');
   const f=new File([blob],fn,{type:blob.type||'application/octet-stream'});
   if(navigator.canShare&&navigator.canShare({files:[f]})){await navigator.share({files:[f],title:fn});return}
   if(navigator.share){await navigator.share({title:fn,url:location.origin+url});return}
  }catch(e){}
  statusFor('status','ℹ️ এই ব্রাউজারে সরাসরি শেয়ার সাপোর্ট নেই — ডাউনলোড করে শেয়ার করুন।');
 })();
}
$('shareMp3').onclick=()=>{if(CUR.mp3)shareUrl('/output/'+CUR.mp3,CUR.mp3)};
$('shareSrt').onclick=()=>{if(CUR.srt)shareUrl('/output/'+CUR.srt,CUR.srt)};
let draftTimer=null;
const DRAFT_KEY='krittika.draft.text';
function setDraftState(t){const el=$('draftState');if(el)el.textContent=t||''}
function saveDraft(show){
 const v=$('text').value;
 try{
  if(v.trim())localStorage.setItem(DRAFT_KEY,v);else localStorage.removeItem(DRAFT_KEY);
  if(show)setDraftState('✓ ড্রাফট সেভ হয়েছে');
 }catch(e){if(show)setDraftState('ড্রাফট সেভ করা যায়নি')}
}
$('text').addEventListener('input',()=>{clearTimeout(draftTimer);draftTimer=setTimeout(()=>saveDraft(false),700)});
$('clearBtn').addEventListener('click',()=>{clearTimeout(draftTimer);setTimeout(()=>{try{localStorage.removeItem(DRAFT_KEY)}catch(e){}setDraftState('')},0)});
$('saveDraftBtn').onclick=()=>saveDraft(true);
$('importTxtBtn').onclick=()=>$('txtFile').click();
$('txtFile').addEventListener('change',()=>{
 const f=$('txtFile').files[0];if(!f)return;
 if(f.size>300*1024){alert('ফাইলটি অনেক বড় (সর্বোচ্চ ৩০০ KB)।');$('txtFile').value='';return}
 if($('text').value.trim()&&!confirm('বর্তমান লেখা মুছে ফাইলের লেখা বসবে। ঠিক আছে?')){$('txtFile').value='';return}
 const rd=new FileReader();
 rd.onload=()=>{$('text').value=String(rd.result||'').replace(/^\uFEFF/,'');updCount();saveDraft(false);setDraftState('✓ '+f.name+' ইমপোর্ট হয়েছে');$('txtFile').value=''};
 rd.onerror=()=>{alert('ফাইল পড়া যায়নি।');$('txtFile').value=''};
 rd.readAsText(f,'utf-8');
});
(function restoreDraft(){
 try{
  const v=localStorage.getItem(DRAFT_KEY);
  if(v&&!$('text').value.trim()){$('text').value=v;updCount();setDraftState('📝 আগের ড্রাফট ফিরে এসেছে')}
 }catch(e){}
})();
let PRONS=[];
function renderProns(){
 const box=$('pronList');if(!box)return;box.innerHTML='';
 if(!PRONS.length){
  const e=document.createElement('div');e.style.cssText='font-size:12px;color:var(--ui-hint);padding:4px 0';
  e.textContent='এখনো কোনো উচ্চারণ যোগ করা হয়নি।';box.appendChild(e);return;
 }
 PRONS.forEach(it=>{
  const row=document.createElement('div');row.className='prow';
  const txt=document.createElement('div');txt.className='ptxt';
  const b=document.createElement('b');b.textContent=it.from;
  txt.appendChild(b);txt.appendChild(document.createTextNode(' → '+it.to));
  const del=document.createElement('button');del.type='button';del.className='panelBtn clear';del.textContent='🗑️';del.title='মুছুন';
  del.onclick=()=>armConfirm(del,async()=>{
   try{const d=await apiPost('/api/pronunciation/delete',{from:it.from});PRONS=d.items||[];renderProns();statusFor('pronStatus','মুছে ফেলা হয়েছে।','good')}
   catch(e){statusFor('pronStatus',e.message,'bad')}
  });
  row.append(txt,del);box.appendChild(row);
 });
}
async function loadProns(){
 try{const r=await fetch('/api/pronunciation');const d=await readJsonResponse(r);PRONS=d.items||[];renderProns()}
 catch(e){statusFor('pronStatus','উচ্চারণ তালিকা লোড হয়নি।','bad')}
}
$('pronAdd').onclick=async()=>{
 const src=$('pronFrom').value.trim(),dst=$('pronTo').value.trim();
 if(!src||!dst){statusFor('pronStatus','শব্দ ও উচ্চারণ দুটোই লিখুন।','bad');return}
 $('pronAdd').disabled=true;
 try{
  const d=await apiPost('/api/pronunciation/add',{from:src,to:dst});
  PRONS=d.items||[];renderProns();$('pronFrom').value='';$('pronTo').value='';
  statusFor('pronStatus','✓ যোগ হয়েছে: '+src+' → '+dst,'good');
 }catch(e){statusFor('pronStatus',e.message,'bad')}
 finally{$('pronAdd').disabled=false}
};
['pronFrom','pronTo'].forEach(id=>$(id).addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('pronAdd').click()}}));
let MUSIC={builtin:[],uploads:[]};
function updateBgmDel(){
 const v=$('bgmSel').value;
 $('bgmDelBtn').hidden=!v.startsWith('upload:');
 $('bgmPlayBtn').disabled=!v;
}
function renderMusicSelect(keep){
 const sel=$('bgmSel');const cur=keep!==undefined?keep:sel.value;
 sel.innerHTML='';
 const o0=document.createElement('option');o0.value='';o0.textContent='🔇 কোনো মিউজিক নেই';sel.appendChild(o0);
 const bg=document.createElement('optgroup');bg.label='🎼 বিল্ট-ইন (রয়্যালটি-ফ্রি)';
 (MUSIC.builtin||[]).forEach(m=>{const o=document.createElement('option');o.value='builtin:'+m.id;o.textContent=m.name;bg.appendChild(o)});
 sel.appendChild(bg);
 if((MUSIC.uploads||[]).length){
  const ug=document.createElement('optgroup');ug.label='⬆️ আমার আপলোড';
  (MUSIC.uploads||[]).forEach(m=>{const o=document.createElement('option');o.value='upload:'+m.file;o.textContent='🎵 '+m.name+' ('+m.size_kb+' KB)';ug.appendChild(o)});
  sel.appendChild(ug);
 }
 if([...sel.options].some(o=>o.value===cur))sel.value=cur;
 updateBgmDel();
}
async function loadMusic(keep){
 try{const r=await fetch('/api/music');const d=await readJsonResponse(r);MUSIC=d;renderMusicSelect(keep)}
 catch(e){statusFor('fxStatus','মিউজিক তালিকা লোড হয়নি।','bad')}
}
$('bgmSel').addEventListener('change',()=>{const a=$('bgmPrev');a.pause();a.hidden=true;a.removeAttribute('src');updateBgmDel()});
$('bgmVol').addEventListener('input',()=>{$('bgmVolOut').textContent=$('bgmVol').value+'%'});
$('bgmPlayBtn').onclick=()=>{
 const id=$('bgmSel').value;if(!id)return;
 const a=$('bgmPrev');
 if(!a.paused){a.pause();return}
 a.hidden=false;a.src='/api/music/file?id='+encodeURIComponent(id);
 a.play().catch(()=>statusFor('fxStatus','এই ফরম্যাট প্রিভিউ চালাতে পারেনি।','bad'));
};
$('bgmDelBtn').onclick=()=>armConfirm($('bgmDelBtn'),async()=>{
 const v=$('bgmSel').value;if(!v.startsWith('upload:'))return;
 try{await apiPost('/api/music/delete',{file:v.slice(7)});await loadMusic('');statusFor('fxStatus','আপলোড করা মিউজিক মুছে ফেলা হয়েছে।','good')}
 catch(e){statusFor('fxStatus',e.message,'bad')}
});
$('bgmUploadBtn').onclick=()=>$('bgmFile').click();
$('bgmFile').addEventListener('change',async()=>{
 const f=$('bgmFile').files[0];if(!f)return;$('bgmFile').value='';
 if(f.size>25*1024*1024){statusFor('fxStatus','মিউজিক ফাইল সর্বোচ্চ ২৫ MB হতে পারে।','bad');return}
 if(f.size<512){statusFor('fxStatus','ফাইলটি খুব ছোট।','bad');return}
 statusFor('fxStatus','⏳ আপলোড হচ্ছে…');
 try{
  const r=await fetch('/api/music/upload',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Filename':encodeURIComponent(f.name)},body:f});
  const d=await readJsonResponse(r);
  await loadMusic('upload:'+d.file);
  statusFor('fxStatus','✓ "'+d.name+'" যোগ হয়েছে এবং সিলেক্ট করা আছে।','good');
 }catch(e){statusFor('fxStatus','আপলোড ব্যর্থ: '+e.message,'bad')}
});
$('backupBtn').onclick=async()=>{
 try{
  const r=await fetch('/api/backup');const d=await readJsonResponse(r);
  $('backupText').value=JSON.stringify(d,null,2);
  statusFor('backupStatus','✓ ব্যাকআপ তৈরি — 📋 কপি করে নিরাপদ জায়গায় রাখুন।','good');
 }catch(e){statusFor('backupStatus','ব্যাকআপ ব্যর্থ: '+e.message,'bad')}
};
$('backupCopy').onclick=async()=>{
 const t=$('backupText');
 if(!t.value.trim()){statusFor('backupStatus','আগে ⬇️ ব্যাকআপ তৈরি করুন।','bad');return}
 t.focus();t.select();let ok=false;
 try{await navigator.clipboard.writeText(t.value);ok=true}catch(e){}
 if(!ok){try{ok=document.execCommand('copy')}catch(e){}}
 statusFor('backupStatus',ok?'✓ কপি হয়েছে।':'কপি করা যায়নি — টেক্সট সিলেক্ট করে ম্যানুয়ালি কপি করুন।',ok?'good':'bad');
};
$('backupRestore').onclick=()=>armConfirm($('backupRestore'),async()=>{
 try{
  const raw=$('backupText').value.trim();
  if(!raw)throw Error('আগে ব্যাকআপ JSON পেস্ট করুন।');
  let obj;try{obj=JSON.parse(raw)}catch(e){throw Error('JSON ফরম্যাট ঠিক নেই।')}
  const d=await apiPost('/api/backup/import',obj);
  await refreshChars();await loadVoices();await loadProns();loadHistoryV3();
  statusFor('backupStatus','✓ রিস্টোর সম্পন্ন: '+d.characters+' ক্যারেক্টার, '+d.pronunciations+' উচ্চারণ'+(d.has_key?' · API key সেভ আছে':' · API key নেই')+'.','good');
 }catch(e){statusFor('backupStatus','রিস্টোর ব্যর্থ: '+e.message,'bad')}
});
async function loadHistoryV3(){
 try{
  const r=await fetch('/api/history');const items=await readJsonResponse(r);
  const box=$('histList');if(!box)return;box.innerHTML='';
  if(!items.length){
   const e=document.createElement('div');e.style.cssText='opacity:.5;font-size:.88rem';
   e.textContent='এখনো কিছু তৈরি হয়নি।';box.appendChild(e);return;
  }
  items.forEach(it=>{
   const d=document.createElement('div');d.className='hitem';
   const play=document.createElement('button');play.type='button';play.textContent='▶';play.title='শুনুন';
   play.onclick=()=>{const p=$('player');p.src='/output/'+it.file;$('result').style.display='block';p.play().catch(()=>{})};
   const info=document.createElement('div');info.className='hinfo';
   const b=document.createElement('b');b.textContent=it.title||it.file;
   const m=document.createElement('span');m.className='meta';
   m.textContent=(it.title?it.file+' · ':'')+it.size_kb+' KB · '+it.time;
   info.append(b,m);
   const acts=document.createElement('div');acts.className='hacts';
   const sh=document.createElement('button');sh.type='button';sh.textContent='📤';sh.title='শেয়ার করুন';
   sh.onclick=()=>shareUrl('/output/'+it.file,it.file);
   const rn=document.createElement('button');rn.type='button';rn.textContent='✏️';rn.title='নাম বদলান';
   rn.onclick=()=>{
    const t=prompt('নতুন নাম লিখুন (খালি রাখলে আগের নাম ফিরে আসবে):',it.title||'');
    if(t===null)return;
    apiPost('/api/history/rename',{file:it.file,title:t.trim()}).then(()=>loadHistoryV3()).catch(e=>alert(e.message));
   };
   const dl=document.createElement('a');dl.href='/output/'+it.file;dl.setAttribute('download',it.file);dl.textContent='⬇️';dl.title='MP3 ডাউনলোড';
   acts.append(sh,rn,dl);
   if(it.srt){const sl=document.createElement('a');sl.href='/output/'+it.srt;sl.setAttribute('download',it.srt);sl.textContent='SRT';sl.title='সাবটাইটেল ডাউনলোড';acts.appendChild(sl)}
   const del=document.createElement('button');del.type='button';del.className='danger';del.textContent='🗑️';del.title='মুছে ফেলুন';
   del.onclick=()=>armConfirm(del,()=>{apiPost('/api/history/delete',{file:it.file}).then(()=>{if(CUR.mp3===it.file){$('result').style.display='none';CUR={mp3:'',srt:''}}loadHistoryV3()}).catch(e=>alert(e.message))});
   acts.appendChild(del);
   d.append(play,info,acts);box.appendChild(d);
  });
 }catch(e){}
}
window.KRLoadHistory=loadHistoryV3;
$('go').onclick=async()=>{
 const text=$('text').value.trim();
 if(!text){$('status').textContent='⚠️ আগে স্ক্রিপ্ট লিখুন।';return}
 const body={text,rate:+$('rate').value,pitch:+$('pitch').value,emotion:curEmotion,mode:MODE};
 if(MODE==='single'){
  if(!PICKS.main.voice){$('status').textContent='⚠️ আগে একটি ভয়েস সিলেক্ট করুন।';return}
  body.voice=PICKS.main.voice[2];
 }else{
  body.speakers={};SPK_PICKS.forEach((p,i)=>{if(p.voice)body.speakers['S'+(i+1)]=p.voice[2]});
 }
 const bgm=$('bgmSel').value;
 if(bgm){body.music=bgm;body.music_volume=+$('bgmVol').value;body.duck=$('bgmDuck').checked}
 if($('cleanChk').checked)body.clean=true;
 $('go').disabled=true;$('result').style.display='none';
 $('status').textContent='⏳ ভয়েস তৈরি হচ্ছে... লম্বা স্ক্রিপ্টে একটু সময় লাগতে পারে।';
 try{
  const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  const d=await readJsonResponse(r);
  CUR={mp3:d.mp3,srt:d.srt};
  $('player').src='/output/'+d.mp3;
  $('dlMp3').href='/output/'+d.mp3;$('dlMp3').setAttribute('download',d.mp3);
  $('dlSrt').href='/output/'+d.srt;$('dlSrt').setAttribute('download',d.srt);
  $('result').style.display='block';$('player').play().catch(()=>{});
  const extra=(d.clean?' · ✨ Studio Clear':'')+(d.music?' · 🎵 BGM mix':'');
  $('status').textContent='✅ তৈরি! দৈর্ঘ্য প্রায় '+Math.round(d.duration)+' সেকেন্ড ('+d.chunks+' অংশ)।'+extra+(d.fallback?' ⚠️ কিছু অংশ ব্যাকআপ (Google) ভয়েসে হয়েছে।':'');
  loadHistoryV3();
 }catch(e){$('status').textContent='❌ ব্যর্থ: '+e.message}
 $('go').disabled=false;
};
loadProns();loadMusic();loadHistoryV3();
"""


def _rep(html, old, new, label, count=1):
    if old not in html:
        raise RuntimeError(f"features v3: HTML marker not found ({label})")
    return html.replace(old, new, count)


def _patch_html(studio):
    html = studio.HTML

    # 1) Replace the single "Voice Model ID" UI with the character manager
    #    + pronunciation dictionary + backup/restore panels.
    start = html.find('<div id="fishBox">')
    end = html.find('</div></details>', start)
    if start == -1 or end == -1:
        raise RuntimeError("features: fishBox block not found")
    end += len('</div></details>')
    html = html[:start] + _FISH_BOX + "\n" + _PRON_BOX + "\n" + _BACKUP_BOX + html[end:]

    # 2) Replace the old single-model JS block with key auto-save + characters.
    js_start = html.find("let savedID='';")
    js_end = html.find("$('modeSingle').onclick=", js_start)
    if js_start == -1 or js_end == -1:
        raise RuntimeError("features: fish JS block not found")
    html = html[:js_start] + _FISH_JS + "\n" + html[js_end:]

    # 2b) Drop the CSS selector of the removed single-model save button.
    html = html.replace("#fishBox #fishKeySave,#fishBox #fishModelSave{",
                        "#fishBox #fishKeySave{")

    # 3) More speakers in dialogue (up to 20).
    html = _rep(html,
                "if(SPK_PICKS.length>=6){alert('You can add up to 6 speakers.');return}",
                "if(SPK_PICKS.length>=20){alert('You can add up to 20 speakers.');return}",
                "speaker limit")

    # 4) Dialogue hint mentions character voices and direct names.
    html = _rep(html,
                '<p class="note">Write the script like this:<br>',
                '<p class="note">Pick a voice for each speaker (Edge voices or your 🎭 Fish characters). '
                'নাম দিয়েও লিখতে পারেন — যেমন <b>অর্জুন: নমস্কার!</b><br>Write the script like this:<br>',
                "dialogue note")

    # 5) Toolbar: TXT import + draft save buttons; hidden file input.
    html = _rep(html,
                '<button class="tbtn" id="clearBtn">🗑️ Clear</button>',
                '<button class="tbtn" id="clearBtn">🗑️ Clear</button>'
                '<button class="tbtn" id="importTxtBtn" type="button">📂 TXT Import</button>'
                '<button class="tbtn" id="saveDraftBtn" type="button">💾 ড্রাফট সেভ</button>'
                '<span id="draftState" role="status"></span>',
                "toolbar buttons")
    html = _rep(html,
                '</textarea>\n    <div class="toolbar">',
                '</textarea>\n    <input type="file" id="txtFile" accept=".txt,.md,text/plain,text/markdown" hidden>\n'
                '    <div class="toolbar">',
                "txt file input")

    # 6) Result area: native Share buttons for MP3 + SRT.
    html = _rep(html,
                '<div class="dl"><a id="dlMp3" download>⬇️ Download MP3</a>'
                '<a id="dlSrt" download>⬇️ Download SRT (Subtitles)</a></div></div>',
                '<div class="dl"><a id="dlMp3" download>⬇️ Download MP3</a>'
                '<a id="dlSrt" download>⬇️ Download SRT (Subtitles)</a></div>'
                '<div class="dl shareRow"><button type="button" id="shareMp3">📤 Share MP3</button>'
                '<button type="button" id="shareSrt">📤 Share SRT</button></div></div>',
                "result share buttons")

    # 7) History box.
    old_hist = ('<div class="hist"><h3>🕘 HISTORY — Previously Created Voices</h3>'
                '<div id="histList"><div style="opacity:.5;font-size:.88rem">'
                'Nothing has been created yet.</div></div></div>')
    html = _rep(html, old_hist, _HISTORY_BOX, "history box")

    # 8) Music & Studio Clear panel before the Generate button.
    html = _rep(html,
                '<button id="go">🔊 Generate Voice</button>',
                _FX_BOX + '\n    <button id="go">🔊 Generate Voice</button>',
                "fx panel")

    # 9) Stub the old history renderer; our v3 renderer replaces it.
    s = html.find("function loadHistory(){")
    e = html.find("\n$('convBtn').onclick", s)
    if s == -1 or e == -1:
        raise RuntimeError("features: loadHistory block not found")
    html = (html[:s]
            + "function loadHistory(){ if(window.KRLoadHistory) window.KRLoadHistory(); }"
            + html[e:])

    # 10) Replace the Generate click handler with the v3 one (music/clear/share/
    #     draft/pronunciation/history) and run v3 init.
    s = html.find("$('go').onclick=async()=>{")
    e = html.find("</script>", s)
    if s == -1 or e == -1:
        raise RuntimeError("features: go handler block not found")
    html = html[:s] + _V3_GO_JS + "\n" + html[e:]

    # 11) Styles last.
    html = html.replace("</head>", "<style>" + _V3_CSS + "</style></head>", 1)

    studio.HTML = html


def apply(studio):
    if getattr(studio, "_krittika_features_ready", False):
        return
    _setup_storage(studio)
    _ensure_characters(studio)
    _patch_voices(studio)
    _patch_fish(studio)
    _patch_text(studio)
    _patch_dialogue(studio)
    _patch_history(studio)
    _patch_handler(studio)
    _patch_html(studio)
    studio._krittika_features_ready = True

