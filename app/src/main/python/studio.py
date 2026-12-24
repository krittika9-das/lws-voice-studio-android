"""LWS Voice Studio Portable - lightweight free voice generator.

ইঞ্জিন: Microsoft Edge-এর ফ্রি নিউরাল ভয়েস (edge-tts) — কোনো API key, অ্যাকাউন্ট
বা লগইন লাগে না। শুধু ইন্টারনেট লাগে। ব্যাকআপ হিসেবে Google ভয়েসও আছে।
ফিচার: কাস্টম ভয়েস পিকার, Emotion, Insert Pause, ভয়েস Preview, History,
Dialogue মোড (২-৩ স্পিকার), হেডারে নিজের ছবি + Facebook + সাপোর্ট বাটন।
চালানো: Start.bat-এ ডাবল-ক্লিক, অথবা  python app.py
"""
import asyncio
import base64
import datetime
import json
import os
import pathlib
import re
import shutil
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent
import sys
HOME = pathlib.Path(os.environ.get('LOCALAPPDATA') or pathlib.Path.home())/'LWS Voice Studio'
PROFILE = uuid.uuid5(uuid.NAMESPACE_URL, os.path.normcase(str(ROOT))).hex[:16]
HOME = HOME / 'Profiles' / PROFILE
HOME.mkdir(exist_ok=True,parents=True)
OUTPUT = HOME / "output"
PREVIEW = OUTPUT / "preview"
OUTPUT.mkdir(exist_ok=True)
PREVIEW.mkdir(exist_ok=True)
PORT = 7862
SUPPORT_URL = "https://www.supportkori.com/shohagh"
FB_FILE = ROOT / "fb_link.txt"
FB1_URL = "https://wa.me/8801904687996"
FB2_URL = "https://www.facebook.com/designlws"
FISH_BASE = "https://api.fish.audio"
FISH_KEY_FILE = HOME / "fish_key.txt"
FISH_VOICE_FILE = HOME / "fish_voice.json"
FISH_MODEL_HEADER = "s3-pro-free"

# ------------------------------------------------------------------ voices
# (group, display name, voice id, preview text) — g: দিয়ে শুরু হলে Google ব্যাকআপ
VOICES = [
    ("Bengali", "Fatima — Female (Bangladesh)", "bn-BD-NabanitaNeural", "আসসালামু আলাইকুম! আমি ফাতিমা, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।"),
    ("Bengali", "Abdullah — Male (Bangladesh)", "bn-BD-PradeepNeural", "আসসালামু আলাইকুম! আমি আবদুল্লাহ, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।"),
    ("Bengali", "Ayesha — Female (India)", "bn-IN-TanishaaNeural", "আসসালামু আলাইকুম! আমি আয়েশা, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।"),
    ("Bengali", "Ibrahim — Male (India)", "bn-IN-BashkarNeural", "আসসালামু আলাইকুম! আমি ইব্রাহিম, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।"),
    ("English (US)", "Omar — Male (US)", "en-US-ChristopherNeural", "Hi! I'm Omar. I'll read your script in a clear, natural voice."),
    ("English (US)", "Yusuf — Male (US)", "en-US-AndrewNeural", "Hi! I'm Yusuf. I'll read your script in a clear, natural voice."),
    ("English (US)", "Bilal — Male (US)", "en-US-BrianNeural", "Hi! I'm Bilal. I'll read your script in a clear, natural voice."),
    ("English (US)", "Hamza — Male (US)", "en-US-EricNeural", "Hi! I'm Hamza. I'll read your script in a calm, clear voice."),
    ("English (US)", "Ali — Male (US)", "en-US-GuyNeural", "Hi! I'm Ali. I'll read your script in a clear, natural voice."),
    ("English (US)", "Maryam — Female (US)", "en-US-AriaNeural", "Hi! I'm Maryam. I'll read your script in a clear, natural voice."),
    ("English (US)", "Khadija — Female (US)", "en-US-AvaNeural", "Hi! I'm Khadija. I'll read your script in a clear, natural voice."),
    ("English (US)", "Zainab — Female (US)", "en-US-EmmaNeural", "Hi! I'm Zainab. I'll read your script in a warm, natural voice."),
    ("English (US)", "Amina — Female (US)", "en-US-JennyNeural", "Hi! I'm Amina. I'll read your script in a clear, natural voice."),
    ("English (US)", "Hafsah — Female (US)", "en-US-MichelleNeural", "Hi! I'm Hafsah. I'll read your script in a clear, natural voice."),
    ("English (UK)", "Idris — Male (UK)", "en-GB-RyanNeural", "Hello! I'm Idris. I'll read your script in a clear British voice."),
    ("English (UK)", "Musa — Male (UK)", "en-GB-ThomasNeural", "Hello! I'm Musa. I'll read your script in a clear British voice."),
    ("English (UK)", "Safiya — Female (UK)", "en-GB-SoniaNeural", "Hello! I'm Safiya. I'll read your script in a clear British voice."),
    ("English (UK)", "Ruqayyah — Female (UK)", "en-GB-LibbyNeural", "Hello! I'm Ruqayyah. I'll read your script in a clear British voice."),
    ("हिन्दी", "Imran — Male (India)", "hi-IN-MadhurNeural", "नमस्ते! मैं इमरान हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगा।"),
    ("हिन्दी", "Sana — Female (India)", "hi-IN-SwaraNeural", "नमस्ते! मैं सना हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगी।"),
    ("Backup (Google)", "Noor — Female (Google backup)", "g:bn", "আসসালামু আলাইকুম! আমি নূর, এটি গুগলের ব্যাকআপ ভয়েস।"),
    ("Backup (Google)", "Layla — Female (Google backup)", "g:en", "Hello! I'm Layla, this is the Google backup voice."),
]
VOICE_IDS = {v[2] for v in VOICES}
VOICE_PREVIEW = {v[2]: v[3] for v in VOICES}

# ------------------------------------------------------------------ emotions
# (rate +%, pitch +Hz, volume +%) — Edge ভয়েসে সরাসরি emotion নেই, prosody বদলে আনা হয়।
EMOTIONS = {
    "Normal": (0, 0, 0), "Happy": (5, 12, 0), "Excited": (14, 18, 5), "Sad": (-14, -10, -5),
    "Angry": (8, -6, 12), "Fearful": (10, 14, 0), "Surprised": (8, 20, 5), "Sarcastic": (-5, 6, 0),
    "Curious": (0, 10, 0), "Serious": (-6, -10, 0), "Shouting": (6, 4, 30), "Disgusted": (-8, -14, 0),
}
EMOTION_EMOJI = {"Normal": "😐", "Happy": "😊", "Excited": "🤩", "Sad": "😢", "Angry": "😠",
                 "Fearful": "😨", "Surprised": "😲", "Sarcastic": "😏", "Curious": "🤔",
                 "Serious": "🧐", "Shouting": "📣", "Disgusted": "🤢"}

PAUSE_FILES = {500: "silence_500.mp3", 1000: "silence_1000.mp3", 2000: "silence_2000.mp3", 3000: "silence_3000.mp3"}

def silence_bytes(ms):
    best = min(PAUSE_FILES, key=lambda k: abs(k - ms))
    f = ROOT / PAUSE_FILES[best]
    return f.read_bytes() if f.exists() else b""

def fb_url():
    try:
        u = FB_FILE.read_text(encoding="utf-8").strip()
        return u if u.startswith("http") else ""
    except Exception:
        return ""

# ------------------------------------------------------------------ text
PAUSE_RE = re.compile(r"\[pause=(\d+)\]")

def split_segments(text):
    parts = PAUSE_RE.split(text)
    segs = []
    for i in range(0, len(parts), 2):
        t = parts[i].strip()
        pause = int(parts[i + 1]) if i + 1 < len(parts) else 0
        if t:
            segs.append((t, pause))
        elif pause and segs:
            txt, p = segs[-1]
            segs[-1] = (txt, p + pause)
    return segs

def split_chunks(text, limit=600):
    text = re.sub(r"[ \t]+", " ", text.strip())
    paras = [p.strip() for p in re.split(r"\n\s*\n", text) if p.strip()]
    sentences = []
    for para in paras:
        para = re.sub(r"\s*\n\s*", " ", para)
        sentences.extend(s.strip() for s in re.split(r"(?<=[.!?।])\s+", para) if s.strip())
    chunks, cur = [], ""
    for s in sentences:
        while len(s) > limit:
            cut = s.rfind(",", 0, limit)
            cut = cut if cut > 60 else s.rfind(" ", 0, limit)
            if cut <= 0:
                cut = limit
            piece, s = s[:cut + 1].strip(), s[cut + 1:].strip()
            if cur and len(cur) + len(piece) + 1 > limit:
                chunks.append(cur); cur = piece
            else:
                cur = (cur + " " + piece).strip() if cur else piece
        if cur and len(cur) + len(s) + 1 > limit:
            chunks.append(cur); cur = s
        else:
            cur = (cur + " " + s).strip() if cur else s
    if cur:
        chunks.append(cur)
    return chunks

TAG_RE = re.compile(r"^\s*(?:S\s*([1-9])|Speaker\s*([1-9]))\s*[:：]\s*(.*)$", re.IGNORECASE)

def parse_dialogue(script):
    """[(speaker_key, text)] — S1:/S2:/S3: ট্যাগ ধরে; ট্যাগ ছাড়া লাইন আগের স্পিকারের।"""
    blocks = []
    cur = "S1"
    for line in script.split("\n"):
        m = TAG_RE.match(line)
        if m:
            cur = "S" + (m.group(1) or m.group(2))
            rest = m.group(3).strip()
            if rest:
                blocks.append((cur, rest))
        elif line.strip():
            blocks.append((cur, line.strip()))
    merged = []
    for spk, txt in blocks:
        if merged and merged[-1][0] == spk:
            merged[-1] = (spk, merged[-1][1] + " " + txt)
        else:
            merged.append((spk, txt))
    return merged

def srt_time(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000); m, ms = divmod(ms, 60000); s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

# ------------------------------------------------------------------ engines
async def edge_generate(text, voice, rate_pct, pitch_hz, volume_pct):
    import edge_tts
    from edge_tts.network import SSL_CTX
    if not getattr(SSL_CTX,"studio_ready",False):
        SSL_CTX.load_default_certs()
        SSL_CTX.studio_ready=True
    comm = edge_tts.Communicate(text, voice, rate=f"{rate_pct:+d}%", pitch=f"{pitch_hz:+d}Hz", volume=f"{volume_pct:+d}%", boundary="WordBoundary", connect_timeout=10, receive_timeout=25)
    audio = bytearray(); words = []
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
        elif chunk["type"] == "WordBoundary":
            words.append((chunk["offset"] / 1e7, chunk["duration"] / 1e7, chunk["text"]))
    if not audio:
        raise RuntimeError("Edge returned no audio")
    return bytes(audio), words

def clean_text(t):
    """Edge আটকে যায় এমন অদৃশ্য/কন্ট্রোল অক্ষর সরানো (বাংলা যুক্তাক্ষর ঠিক থাকে)।"""
    t = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f\ufeff\u200b]", "", t)
    return t.strip()

def edge_synth(text, voice, rate, pitch, volume, depth=0):
    """NoAudioReceived এড়াতে: ৩ বার চেষ্টা (শেষবার সব সেটিংস স্বাভাবিক করে),
    তাও না হলে বাক্য ধরে ভেঙে আবার চেষ্টা।"""
    text = clean_text(text)
    if not text:
        return b"", []
    last = None
    for (r, p, v) in [(rate, pitch, volume), (rate, pitch, volume), (0, 0, 0)]:
        try:
            return asyncio.run(edge_generate(text, voice, r, p, v))
        except Exception as e:
            last = e
            time.sleep(0.8)
    if depth < 2 and type(last).__name__ == "NoAudioReceived":
        sents = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", text) if s.strip()]
        if len(sents) > 1:
            all_data = bytearray(); all_words = []; off = 0.0
            for s in sents:
                d, w = edge_synth(s, voice, rate, pitch, volume, depth + 1)
                all_data.extend(d)
                dur = (w[-1][0] + w[-1][1]) if w else max(0.5, len(d) / 6000.0)
                all_words.extend((o + off, du, t) for (o, du, t) in w)
                off += dur + 0.1
            return bytes(all_data), all_words
    raise RuntimeError(f"Edge voice could not render this part ({type(last).__name__})")

def google_generate(text, lang):
    pieces = []
    for s in [x.strip() for x in re.split(r"(?<=[.!?।])\s+", text) if x.strip()]:
        while len(s) > 180:
            cut = s.rfind(" ", 0, 180)
            cut = cut if cut > 40 else 180
            pieces.append(s[:cut]); s = s[cut:].strip()
        pieces.append(s)
    out = bytearray()
    proxies = urllib.request.getproxies()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies) if proxies else urllib.request.ProxyHandler({}))
    for p in pieces:
        if not p:
            continue
        url = "https://translate.google.com/translate_tts?" + urllib.parse.urlencode(
            {"ie": "UTF-8", "client": "tw-ob", "tl": lang, "q": p})
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
        with opener.open(req, timeout=30) as r:
            out.extend(r.read())
    if not out:
        raise RuntimeError("Google returned no audio")
    return bytes(out)

# ------------------------------------------------------------------ Fish Audio
def ffmpeg_path():
    folder = pathlib.Path(sys.executable).parent/'packages'/'imageio_ffmpeg'/'binaries'
    return next((str(f) for f in folder.glob('ffmpeg*.exe')), None) if os.name=='nt' else shutil.which('ffmpeg')

def convert_media(stream, size, fmt, bitrate):
    ff=ffmpeg_path()
    if not ff: raise RuntimeError('Missing FFmpeg. Extract the full ZIP again.')
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    src = OUTPUT / f"_conv_in_{ts}.bin"
    out = OUTPUT / f"audio_{ts}.{fmt}"
    codecs = {"mp3": ["-c:a", "libmp3lame", "-b:a", f"{bitrate}k"],
              "wav": ["-c:a", "pcm_s16le"],
              "m4a": ["-c:a", "aac", "-b:a", f"{bitrate}k"],
              "ogg": ["-c:a", "libvorbis", "-q:a", {"128":"4","192":"6","320":"9"}[bitrate]]}
    try:
        with src.open('wb') as dest:
            while size:
                data=stream.read(min(size,262144))
                if not data: raise ValueError('Incomplete file')
                dest.write(data)
                size-=len(data)
        r = subprocess.run([ff, "-nostdin", "-y", "-protocol_whitelist", "file,pipe", "-i", str(src), "-vn", *codecs[fmt], str(out)],
                           capture_output=True, timeout=900)
        if r.returncode != 0 or not out.exists():
            tail = (r.stderr or b"").decode("utf-8", "ignore")[-250:]
            raise RuntimeError("Conversion failed — the file may be unsupported or have no audio track. " + tail)
    except Exception:
        out.unlink(missing_ok=True)
        raise
    finally:
        src.unlink(missing_ok=True)
    return out.name

def fish_key():
    try:
        return FISH_KEY_FILE.read_text(encoding="utf-8").strip()
    except Exception:
        return ""

def fish_store():
    try:
        return json.loads(FISH_VOICE_FILE.read_text(encoding="utf-8"))
    except Exception:
        return {}

def fish_save_store(d):
    tmp=FISH_VOICE_FILE.with_suffix('.'+uuid.uuid4().hex+'.tmp')
    tmp.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8')
    tmp.replace(FISH_VOICE_FILE)

def fish_ref_id(voice):
    """fish:clone / fish:custom -> আসল model id"""
    store = fish_store()
    if voice == "fish:clone":
        return store.get("clone_id") or ""
    if voice == "fish:custom":
        return store.get("custom_id") or ""
    return ""

def valid_voice(v):
    if v in VOICE_IDS:
        return True
    if v in ("fish:clone", "fish:custom"):
        return bool(fish_ref_id(v))
    return False

def dynamic_voices():
    """Clone/custom থাকলে তালিকার শুরুতে Fish ভয়েসগুলো যোগ হয়।"""
    out = []
    store = fish_store()
    if store.get("clone_id"):
        out.append(("⭐ My Voice (Fish)", store.get("clone_name") or "My Own Voice (Clone)", "fish:clone",
                    "আসসালামু আলাইকুম! এটা আমার নিজের ক্লোন করা ভয়েস।"))
    if store.get("custom_id"):
        out.append(("⭐ My Voice (Fish)", "Fish Model ID Voice", "fish:custom",
                    "আসসালামু আলাইকুম! এটা Fish মডেলের ভয়েস।"))
    return out + VOICES

def _fish_request(path, data=None, headers=None, timeout=120):
    req = urllib.request.Request(FISH_BASE + path, data=data, headers=headers or {})
    proxies = urllib.request.getproxies()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler(proxies) if proxies else urllib.request.ProxyHandler({}))
    try:
        with opener.open(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")[:300]
        if "model creation limit" in body:
            raise RuntimeError("Fish FREE accounts cannot create clones through the API (limit 0). "
                               "Use Option 1: create the clone free on the fish.audio website "
                               "(Create Voice > Instant Voice Clone) and paste its Model ID in this tool.")
        if e.code==429: raise RuntimeError("Fish usage limit reached. Try later.")
        if e.code==403: raise RuntimeError("Check tts:write, voice access and account permissions.")
        if e.code==401:
            raise RuntimeError("Fish rejected the request (401) — your API key may be wrong or deleted. "
                               "If you created a new key on fish.audio, save the NEW key in the tool.")
        raise RuntimeError(f"Fish Audio ({e.code}): {body or e.reason}")
    except Exception as e:
        raise RuntimeError(f"Could not reach Fish Audio: {e}")

def fish_tts(text, ref_id, speed=1.0):
    key = fish_key()
    if not key:
        raise RuntimeError("Save your Fish API key first (Fish Audio section)")
    payload = {"text": text, "format": "mp3", "mp3_bitrate": 128, "normalize": True,
               "latency": "normal", "prosody": {"speed": clamp(speed, 0.5, 2.0)}}
    if ref_id:
        payload["reference_id"] = ref_id
    data = _fish_request("/v1/tts", data=json.dumps(payload).encode("utf-8"),
                         headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json",
                                  "model": FISH_MODEL_HEADER})
    if not data or len(data) < 500:
        raise RuntimeError("Fish Audio returned no audio — check your key or free limit")
    return data

def fish_create_model(audio_bytes, filename, transcript, title):
    key = fish_key()
    if not key:
        raise RuntimeError("Save your Fish API key first")
    boundary = "----LWS" + uuid.uuid4().hex
    parts = []

    def field(name, value):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"\r\n\r\n{value}\r\n".encode("utf-8"))

    def filefield(name, fname, content, ctype="application/octet-stream"):
        parts.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"{name}\"; filename=\"{fname}\"\r\nContent-Type: {ctype}\r\n\r\n".encode("utf-8") + content + b"\r\n")

    field("type", "tts")
    field("title", title or "My Voice")
    field("visibility", "private")
    field("train_mode", "fast")
    filefield("voices", filename or "sample.mp3", audio_bytes)
    field("texts", transcript)
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    raw = _fish_request("/model", data=body,
                        headers={"Authorization": f"Bearer {key}", "Content-Type": f"multipart/form-data; boundary={boundary}"})
    info = json.loads(raw.decode("utf-8"))
    mid = info.get("_id") or info.get("id")
    if not mid:
        raise RuntimeError(f"Fish model was created but no ID was returned: {str(info)[:200]}")
    return mid

def _render(text, voice, rate, pitch, volume, audio, srt, idx, offset, label="", stats=None, emotion="Normal"):
    """একটা ব্লক audio/srt-তে যোগ করে; (idx, offset, n_chunks) ফেরত দেয়।"""
    is_google = voice.startswith("g:")
    is_fish = voice.startswith("fish:")
    fish_ref = fish_ref_id(voice) if is_fish else ""
    n = 0
    for seg_text, pause_ms in split_segments(text):
        for ch in split_chunks(seg_text, 180 if is_google else (800 if is_fish else 600)):
            n += 1
            shown = (label + ch) if label else ch
            if is_fish:
                tag = FISH_EMOTION_TAGS.get(emotion, "")
                data = fish_tts((tag + " " + ch) if tag else ch, fish_ref, speed=1.0 + rate / 100.0)
                dur = max(1.0, len(data) / 16000.0)
                audio.extend(data)
                srt.append(f"{idx}\n{srt_time(offset)} --> {srt_time(offset + dur)}\n{shown}\n")
                idx += 1; offset += dur
            elif is_google:
                data = google_generate(ch, voice[2:])
                dur = max(1.0, len(data) / 8000.0)
                audio.extend(data)
                srt.append(f"{idx}\n{srt_time(offset)} --> {srt_time(offset + dur)}\n{shown}\n")
                idx += 1; offset += dur
            else:
                try:
                    data, words = edge_synth(ch, voice, rate, pitch, volume)
                except Exception:
                    # শেষ উপায়: ওই অংশটুকু Google ব্যাকআপ ভয়েসে (ভাষা অনুযায়ী)
                    lang = "bn" if re.search(r"[\u0980-\u09FF]", ch) else "en"
                    data = google_generate(ch, lang)
                    words = []
                    if stats is not None:
                        stats["fallback"] = True
                audio.extend(data)
                if words:
                    start = offset + words[0][0]
                    end = offset + words[-1][0] + words[-1][1]
                    srt.append(f"{idx}\n{srt_time(start)} --> {srt_time(end)}\n{shown}\n")
                    idx += 1; offset = end + 0.15
                else:
                    dur = max(1.0, len(data) / 6000.0)
                    srt.append(f"{idx}\n{srt_time(offset)} --> {srt_time(offset + dur)}\n{shown}\n")
                    idx += 1; offset += dur
        if pause_ms and not is_google and not is_fish:
            audio.extend(silence_bytes(pause_ms))
            offset += pause_ms / 1000.0
    return idx, offset, n

FISH_EMOTION_TAGS = {"Happy": "[happy]", "Excited": "[excited]", "Sad": "[sad]",
                     "Angry": "[angry]", "Fearful": "[fearful]", "Surprised": "[surprised]",
                     "Sarcastic": "[sarcastic]", "Curious": "[curious]", "Serious": "[serious]",
                     "Shouting": "[shouting]", "Disgusted": "[disgusted]"}

def _prosody(rate, pitch, emotion):
    er, ep, ev = EMOTIONS.get(emotion, (0, 0, 0))
    return clamp(rate + er, -50, 100), clamp(pitch + ep, -50, 50), clamp(ev, -50, 50)

def _save(audio, srt):
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    mp3_path = OUTPUT / f"voice_{stamp}.mp3"
    srt_path = OUTPUT / f"voice_{stamp}.srt"
    mp3_path.write_bytes(bytes(audio))
    srt_path.write_text("\n".join(srt), encoding="utf-8")
    return mp3_path.name, srt_path.name

def generate(text, voice, rate_pct, pitch_hz, emotion):
    rate, pitch, volume = _prosody(rate_pct, pitch_hz, emotion)
    audio = bytearray(); srt = []; stats = {}
    idx, offset, n = _render(text, voice, rate, pitch, volume, audio, srt, 1, 0.0, stats=stats, emotion=emotion)
    if n == 0:
        raise RuntimeError("Script is empty")
    mp3, srtf = _save(audio, srt)
    return mp3, srtf, offset, n, bool(stats.get("fallback"))

def generate_dialogue(script, speakers, rate_pct, pitch_hz, emotion):
    rate, pitch, volume = _prosody(rate_pct, pitch_hz, emotion)
    blocks = parse_dialogue(script)
    if not blocks:
        raise RuntimeError("Script is empty")
    audio = bytearray(); srt = []; stats = {}
    idx, offset, total = 1, 0.0, 0
    for spk, txt in blocks:
        voice = speakers.get(spk) or VOICES[0][2]
        idx, offset, n = _render(txt, voice, rate, pitch, volume, audio, srt, idx, offset, label=f"{spk}: ", stats=stats, emotion=emotion)
        total += n
        if not voice.startswith(("g:", "fish:")):
            audio.extend(silence_bytes(500))  # স্পিকার বদলের মাঝে ছোট্ট বিরতি
            offset += 0.5
    mp3, srtf = _save(audio, srt)
    return mp3, srtf, offset, total, bool(stats.get("fallback"))

def make_preview(voice):
    f = PREVIEW / (voice.replace(":", "_") + ".mp3")
    if not voice.startswith("fish:") and f.exists() and f.stat().st_size > 1000:
        return "preview/" + f.name
    previews = {v[2]: v[3] for v in dynamic_voices()}
    text = previews[voice]
    if voice.startswith("fish:"):
        data = fish_tts(text, fish_ref_id(voice))
    elif voice.startswith("g:"):
        data = google_generate(text, voice[2:])
    else:
        data, _ = asyncio.run(edge_generate(text, voice, 0, 0, 0))
    f.write_bytes(data)
    return "preview/" + f.name

def history():
    items = []
    for f in sorted(OUTPUT.glob("voice_*.mp3"), reverse=True)[:30]:
        items.append({"file": f.name, "size_kb": round(f.stat().st_size / 1024),
                      "time": datetime.datetime.fromtimestamp(f.stat().st_mtime).strftime("%d %b, %I:%M %p")})
    return items

# ------------------------------------------------------------------ ui
HTML = r"""<!DOCTYPE html>
<html lang="bn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>LWS Voice Studio Portable</title>
<style>:root{color-scheme:light;--ui-page:#f5f7fb;--ui-surface:#ffffff;--ui-muted:#f0f4f9;--ui-ink:#0f172a;--ui-secondary:#475569;--ui-hint:#64748b;--ui-lineSoft:#e2e8f0;--ui-strong:#cbd5e1;--ui-soft:#eaf4ff;--ui-edge:#bddcff;--ui-primary:#0181ff;--ui-button:#006ad1;--ui-deep:#0057ad;--ui-link:#006ad1;--ui-focus:#0181ff;--ui-good:#0b6e42;--ui-goodBg:#e6f7ee;--ui-goodLine:#b6e6cd;--ui-bad:#b91c1c;--ui-badBg:#fef2f2;--ui-badLine:#fecaca;--ui-header:rgba(255,255,255,.92);--ui-shadow:rgba(15,23,42,.09);--ui-glow:rgba(1,129,255,.2);}
:root[data-theme="black"]{color-scheme:dark;--ui-page:#000000;--ui-surface:#121214;--ui-muted:#202024;--ui-ink:#fafafa;--ui-secondary:#d4d4db;--ui-hint:#b4b4bf;--ui-lineSoft:#303036;--ui-strong:#484851;--ui-soft:#1b2a41;--ui-edge:#335274;--ui-primary:#2563ce;--ui-button:#194ca9;--ui-deep:#a3ceff;--ui-link:#93c5ff;--ui-focus:#60a5fa;--ui-good:#86efbd;--ui-goodBg:#10372b;--ui-goodLine:#28634d;--ui-bad:#fda4af;--ui-badBg:#421d28;--ui-badLine:#804052;--ui-header:#121214;--ui-shadow:rgba(0,0,0,.32);--ui-glow:#60a5fa33;}
:root[data-theme="pink"]{color-scheme:light;--ui-page:#fff4f9;--ui-surface:#ffffff;--ui-muted:#fdebf4;--ui-ink:#40152c;--ui-secondary:#733653;--ui-hint:#925071;--ui-lineSoft:#f6d9e8;--ui-strong:#e7b4ce;--ui-soft:#fce4f1;--ui-edge:#f5b6d7;--ui-primary:#d31b74;--ui-button:#ac1055;--ui-deep:#95104d;--ui-link:#b01459;--ui-focus:#e21c7a;--ui-good:#0b6e42;--ui-goodBg:#e6f7ee;--ui-goodLine:#b6e6cd;--ui-bad:#b91c1c;--ui-badBg:#fef2f2;--ui-badLine:#fecaca;--ui-header:rgba(255,255,255,.92);--ui-shadow:rgba(15,23,42,.09);--ui-glow:#e21c7a33;}
:root[data-theme="violet"]{color-scheme:light;--ui-page:#f7f5ff;--ui-surface:#ffffff;--ui-muted:#f0ebff;--ui-ink:#26183e;--ui-secondary:#544171;--ui-hint:#71608b;--ui-lineSoft:#e5def8;--ui-strong:#cfc1ef;--ui-soft:#eee7ff;--ui-edge:#ccbaff;--ui-primary:#7942dc;--ui-button:#6130bb;--ui-deep:#5123a0;--ui-link:#6326bc;--ui-focus:#8553dd;--ui-good:#0b6e42;--ui-goodBg:#e6f7ee;--ui-goodLine:#b6e6cd;--ui-bad:#b91c1c;--ui-badBg:#fef2f2;--ui-badLine:#fecaca;--ui-header:rgba(255,255,255,.92);--ui-shadow:rgba(15,23,42,.09);--ui-glow:#8553dd33;}
:root[data-theme="mint"]{color-scheme:light;--ui-page:#f1faf7;--ui-surface:#ffffff;--ui-muted:#e7f5f0;--ui-ink:#0d322c;--ui-secondary:#315c54;--ui-hint:#50736b;--ui-lineSoft:#d4e9e2;--ui-strong:#b4d6cc;--ui-soft:#dcf5ec;--ui-edge:#a6dfce;--ui-primary:#00846e;--ui-button:#006856;--ui-deep:#005846;--ui-link:#006956;--ui-focus:#008975;--ui-good:#0b6e42;--ui-goodBg:#e6f7ee;--ui-goodLine:#b6e6cd;--ui-bad:#b91c1c;--ui-badBg:#fef2f2;--ui-badLine:#fecaca;--ui-header:rgba(255,255,255,.92);--ui-shadow:rgba(15,23,42,.09);--ui-glow:#00897533;}
:root[data-theme="midnight"]{color-scheme:dark;--ui-page:#080f21;--ui-surface:#111d35;--ui-muted:#192944;--ui-ink:#eaf3ff;--ui-secondary:#c2d3ee;--ui-hint:#a9bfdf;--ui-lineSoft:#243a5b;--ui-strong:#39557c;--ui-soft:#132f4f;--ui-edge:#325d86;--ui-primary:#1267bd;--ui-button:#0a509f;--ui-deep:#92daff;--ui-link:#82ceff;--ui-focus:#5acaff;--ui-good:#86efbd;--ui-goodBg:#10372b;--ui-goodLine:#28634d;--ui-bad:#fda4af;--ui-badBg:#421d28;--ui-badLine:#804052;--ui-header:#111d35;--ui-shadow:rgba(0,0,0,.32);--ui-glow:#5acaff33;}

.themePicker{display:inline-flex;align-items:center;gap:6px;background:var(--ui-muted);border:1px solid var(--ui-strong);padding:0 8px;border-radius:9px;color:var(--ui-ink);font:600 13px 'Segoe UI',sans-serif}
.themePicker svg{width:16px;height:16px;fill:var(--ui-focus)}
#themeChoice{background:var(--ui-muted);color:var(--ui-deep);font:inherit;border:0;padding:9px 0;cursor:pointer}
#themeChoice:focus-visible{outline:2px solid var(--ui-focus);outline-offset:1px}
:root:is([data-theme=black],[data-theme=midnight]) :is(input,textarea)::placeholder{color:var(--ui-hint)}

*{box-sizing:border-box} body{margin:0;font-family:'Segoe UI',system-ui,sans-serif;background:linear-gradient(135deg,var(--ui-page) 0%,var(--ui-surface) 45%,var(--ui-page) 100%);background-attachment:fixed;color:var(--ui-ink)}
header{display:flex;align-items:center;gap:14px;padding:12px 22px;background:var(--ui-header);backdrop-filter:blur(8px);border-bottom:1px solid var(--ui-lineSoft);position:sticky;top:0;z-index:30;flex-wrap:wrap}
.brandL{display:flex;align-items:center;gap:12px}
.brandL img{width:46px;height:46px;border-radius:50%;object-fit:cover;border:2px solid var(--ui-button)}
.brandL .who{line-height:1.25} .brandL .who b{font-size:1rem} .brandL .who small{display:block;opacity:.75;font-size:.76rem}
.logo{font-size:1.25rem;font-weight:800;margin-left:10px} .logo span{color:var(--ui-link)}
.badge{background:var(--ui-goodBg);color:var(--ui-good);border:1px solid var(--ui-goodLine);font-size:.78rem;padding:4px 10px;border-radius:99px;font-weight:600}
.brandR{margin-left:auto;display:flex;align-items:center;gap:10px}
.fbtn{display:flex;align-items:center;gap:7px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;border:1px solid var(--ui-strong);border-radius:99px;padding:9px 16px;font-weight:700;cursor:pointer;font-size:.9rem;text-decoration:none;box-shadow:0 4px 14px var(--ui-glow)}
.fbtn:hover{filter:brightness(1.1)}
.sbtn{display:flex;align-items:center;gap:7px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;border:0;border-radius:99px;padding:9px 16px;font-weight:800;cursor:pointer;font-size:.9rem;text-decoration:none;box-shadow:0 4px 14px var(--ui-glow)}
.sbtn:hover{filter:brightness(1.06)}
.layout{display:flex;gap:18px;max-width:1180px;margin:0 auto;padding:20px 16px 50px;align-items:flex-start}
.editor{flex:1;background:var(--ui-surface);border:1px solid var(--ui-lineSoft);border-radius:16px;padding:18px;min-width:0;box-shadow:0 12px 34px var(--ui-shadow)}
.side{width:330px;background:var(--ui-surface);border:1px solid var(--ui-lineSoft);border-radius:16px;padding:18px;position:sticky;top:84px;box-shadow:0 12px 34px var(--ui-shadow)}
textarea{width:100%;min-height:300px;resize:vertical;background:var(--ui-surface);color:var(--ui-ink);border:1px solid var(--ui-strong);border-radius:12px;padding:14px;font-size:1.05rem;line-height:1.7}
textarea:focus{outline:2px solid var(--ui-focus)}
.toolbar{display:flex;gap:8px;align-items:center;margin-top:10px;flex-wrap:wrap;position:relative}
.tbtn{background:var(--ui-muted);border:1px solid var(--ui-strong);color:var(--ui-ink);border-radius:99px;padding:8px 14px;cursor:pointer;font-size:.92rem}
.tbtn:hover{border-color:var(--ui-link)}
.count{margin-left:auto;font-size:.85rem;opacity:.7}
.panel{position:absolute;bottom:48px;left:0;background:var(--ui-surface);border:1px solid var(--ui-strong);border-radius:14px;padding:10px;box-shadow:0 14px 40px var(--ui-shadow);display:none;z-index:20;min-width:210px}
.panel.open{display:block}
.panel h4{margin:4px 6px 8px;font-size:.72rem;letter-spacing:.12em;opacity:.6}
.pitem{display:flex;justify-content:space-between;gap:20px;width:100%;text-align:left;background:none;border:0;color:var(--ui-ink);padding:9px 10px;border-radius:9px;cursor:pointer;font-size:.98rem}
.pitem:hover{background:var(--ui-soft)} .pitem small{opacity:.55}
.pgrid{display:grid;grid-template-columns:1fr 1fr;gap:2px}
.side h3{margin:14px 0 10px;font-size:.8rem;letter-spacing:.1em;opacity:.65} .side h3:first-child{margin-top:2px}
.modeRow{display:flex;gap:8px}
.modeRow button{flex:1;padding:10px;border-radius:11px;border:1px solid var(--ui-strong);background:var(--ui-muted);color:var(--ui-ink);cursor:pointer;font-weight:600;font-size:.92rem}
.modeRow button.on{border-color:var(--ui-link);color:var(--ui-link);background:var(--ui-soft)}
.vpick{position:relative;margin-bottom:10px}
.vbtn{width:100%;display:flex;align-items:center;gap:8px;background:var(--ui-surface);border:1px solid var(--ui-strong);color:var(--ui-ink);border-radius:12px;padding:11px 12px;cursor:pointer;font-size:.95rem;text-align:left}
.vbtn:hover{border-color:var(--ui-link)} .vbtn .arr{margin-left:auto;opacity:.6}
.vbtn .tag{font-size:.72rem;background:var(--ui-soft);border-radius:6px;padding:2px 7px;color:var(--ui-link);font-weight:700}
.vlist{position:absolute;top:calc(100% + 6px);left:0;right:0;background:var(--ui-surface);border:1px solid var(--ui-strong);border-radius:14px;box-shadow:0 14px 40px var(--ui-shadow);display:none;z-index:25;overflow:hidden}
.vlist.open{display:block}
.vlist input{width:100%;background:var(--ui-surface);border:0;border-bottom:1px solid var(--ui-strong);color:var(--ui-ink);padding:11px 12px;font-size:.95rem;outline:none}
.vitems{max-height:290px;overflow-y:auto;padding:6px}
.vgroup{font-size:.72rem;letter-spacing:.1em;opacity:.55;padding:9px 8px 3px}
.vitem{width:100%;display:flex;gap:8px;align-items:center;text-align:left;background:none;border:0;color:var(--ui-ink);padding:9px 10px;border-radius:9px;cursor:pointer;font-size:.95rem}
.vitem:hover{background:var(--ui-soft)} .vitem.sel{background:var(--ui-soft);outline:1px solid var(--ui-button)}
.vitem .pv{margin-left:auto;background:var(--ui-muted);border:1px solid var(--ui-strong);border-radius:99px;color:var(--ui-ink);cursor:pointer;padding:3px 10px;font-size:.8rem;white-space:nowrap}
.vitem .pv:hover{border-color:var(--ui-link);color:var(--ui-link)}
.spkLabel{font-size:.85rem;font-weight:700;margin:10px 0 5px;color:var(--ui-link)}
label.sl{display:flex;justify-content:space-between;margin:16px 0 6px;font-weight:600;font-size:.93rem}
label.sl output{color:var(--ui-link)}
input[type=range]{width:100%;accent-color:var(--ui-focus)}
button#go{width:100%;margin-top:20px;padding:14px;font-size:1.08rem;font-weight:800;border:0;border-radius:12px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;cursor:pointer;box-shadow:0 6px 18px var(--ui-glow)}
button#go:hover{filter:brightness(1.05)}
button#go:disabled{opacity:.5;cursor:wait}
#status{margin-top:12px;text-align:center;min-height:1.4em;font-size:.95rem}
#result{display:none;margin-top:6px} audio{width:100%;margin:8px 0}
.dl{display:flex;gap:10px} .dl a{flex:1;text-align:center;padding:11px;border-radius:10px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;text-decoration:none;font-weight:700}
.hist{margin-top:22px} .hist h3{margin:0 0 8px;font-size:.8rem;letter-spacing:.1em;opacity:.65}
.hitem{display:flex;align-items:center;gap:10px;padding:8px 10px;border:1px solid var(--ui-lineSoft);border-radius:10px;margin-bottom:7px;background:var(--ui-muted);font-size:.88rem}
.hitem button{background:var(--ui-muted);border:1px solid var(--ui-strong);color:var(--ui-ink);border-radius:99px;padding:4px 12px;cursor:pointer}
.hitem a{color:var(--ui-link);text-decoration:none;font-weight:700}
.hitem .meta{opacity:.6;font-size:.8rem}
.note{margin-top:14px;font-size:.85rem;opacity:.65;line-height:1.65}
.hidden{display:none}
select.sel{width:100%;background:var(--ui-surface);border:1px solid var(--ui-strong);color:var(--ui-ink);border-radius:11px;padding:10px 12px;font-size:.95rem}
.convbtn{display:flex;align-items:center;gap:7px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;border:1px solid var(--ui-strong);border-radius:99px;padding:9px 16px;font-weight:700;cursor:pointer;font-size:.9rem;box-shadow:0 4px 14px var(--ui-glow)}
.convbtn:hover{filter:brightness(1.1)}
#fishBox input[type=text],#fishBox input[type=password]{background:var(--ui-surface)!important;border-color:var(--ui-strong)!important;color:var(--ui-ink)!important}

.maincol{flex:1;min-width:0;display:flex;flex-direction:column;gap:18px}
.promo{display:grid;grid-template-columns:1fr 1fr;gap:18px}
.pcard{background:var(--ui-surface);border:1px solid var(--ui-lineSoft);border-radius:16px;padding:20px;box-shadow:0 12px 34px var(--ui-shadow)}
.pcard h3{margin:0 0 8px;font-size:1.1rem;color:var(--ui-link)}
.pcard p{margin:0 0 15px;line-height:1.75;opacity:.9;font-size:.95rem}
.pbtns{display:flex;gap:10px;flex-wrap:wrap}
.ytbtn{display:flex;align-items:center;gap:7px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;border:1px solid var(--ui-strong);border-radius:99px;padding:9px 16px;font-weight:700;cursor:pointer;font-size:.9rem;text-decoration:none;box-shadow:0 4px 14px var(--ui-glow)}
.ytbtn:hover{filter:brightness(1.08)}
@media(max-width:860px){.promo{grid-template-columns:1fr}.layout{flex-direction:column}.side{width:100%;position:static}.brandR{margin-left:0}}
body{background:radial-gradient(ellipse at 24% 0,var(--ui-page),transparent 52%),var(--ui-page);color:var(--ui-ink);min-height:100vh}
header{position:static;justify-content:space-between;background:var(--ui-header);padding:18px max(3%,calc((100% - 1240px)/2));gap:18px;flex-wrap:wrap;border-color:var(--ui-lineSoft)}
.brandL img{border-color:var(--ui-focus);width:50px;height:50px}.brandL .who b{font-size:21px;letter-spacing:-.65px}.brandL small{margin-top:3px;color:var(--ui-secondary)}
nav{display:flex;gap:7px;flex-wrap:wrap}nav a,.convbtn{background:linear-gradient(rgba(255,255,255,0),transparent),var(--c,var(--ui-button));padding:10px 13px;border:1px solid var(--ui-edge);color:white;text-decoration:none;border-radius:9px;font-size:13px;font-weight:600;box-shadow:0 3px 9px var(--ui-shadow)}nav a:hover{filter:brightness(1.2)}
.layout{max-width:1272px;margin-top:8px;gap:22px}.side{width:365px;position:static}.editor,.side,.pcard{background:linear-gradient(145deg,var(--ui-surface),var(--ui-surface));border:1px solid var(--ui-lineSoft);padding:22px;box-shadow:0 10px 30px var(--ui-shadow)}
textarea,.vbtn{background:var(--ui-surface);border-color:var(--ui-strong)}textarea{padding:18px;font-size:17px;line-height:1.75;min-height:310px}
textarea:focus{outline:2px solid var(--ui-focus)}
.script{display:flex;align-items:center;gap:12px;margin-bottom:18px;font-size:20px;font-weight:650}.script small{margin-left:auto;font-size:12px;font-weight:400;color:var(--ui-hint)}.script svg{width:36px;height:36px;background:var(--ui-soft);border-radius:10px;padding:6px}
.modeRow button.on,button#go,#convGo{background:linear-gradient(110deg,var(--ui-primary),var(--ui-button))!important;color:white!important;border-color:var(--ui-edge);box-shadow:0 5px 20px var(--ui-glow)}
.tbtn,.modeRow button,.pitem{border-radius:9px;background:var(--ui-muted);border-color:var(--ui-strong);font-size:14px}
.side h3,.hist h3{color:var(--ui-deep);opacity:1;letter-spacing:1.2px}.vlist,.panel{background:var(--ui-surface)}.pcard h3,label.sl output,.vbtn .tag{color:var(--ui-deep)}input[type=range]{accent-color:var(--ui-focus)}.note{color:var(--ui-secondary);line-height:1.65}
summary{cursor:pointer;font-weight:600;color:var(--ui-deep);padding:14px 0;border-top:1px solid var(--ui-lineSoft)}#fishBox input{min-width:0}.pbtns{flex-wrap:wrap}
@media(max-width:1100px){nav{order:3;width:100%}.side{width:320px}.promo{grid-template-columns:1fr}}
@media(max-width:860px){.side,.maincol{width:100%}.maincol{display:contents}.editor{order:0;width:100%}.promo{order:2;width:100%}.side{order:1}.layout{padding:10px}.script small{display:none}.editor,.side{padding:14px}header{gap:10px}.panel{max-width:100%}}
:root{--line:var(--ui-lineSoft);--mint:var(--ui-good)}
body{background:radial-gradient(ellipse at 25% 5%,var(--ui-page),transparent 55%),var(--ui-page)}
header{padding:13px max(2%,calc((100% - 1270px)/2));gap:12px}
nav a,.convbtn{display:inline-flex;gap:7px;align-items:center;font-weight:650;transition:transform .16s,filter .16s}nav a:hover,.convbtn:hover{transform:translateY(-2px)}
nav svg{height:16px;width:16px;fill:currentColor}
#ribbon{display:flex;align-items:center;background:var(--ui-soft);border-bottom:1px solid var(--ui-edge);color:var(--ui-secondary);font-size:13px}
#ribbon>div{flex:1;display:flex;overflow:hidden;mask-image:linear-gradient(90deg,transparent,#000000 4%,#000000 97%,transparent)}
#ribbon .group{display:flex;flex:none;align-items:center;gap:32px;padding:10px 16px;white-space:nowrap;animation:glide 46s linear infinite;font-weight:600}
#ribbon .promo-note,#ribbon a,#ribbon b{color:var(--mint);text-decoration:none}
@keyframes glide{to{transform:translateX(-100%)}}
#ribbon.paused .group,#ribbon>div:hover .group,#ribbon>div:focus-within .group{animation-play-state:paused}
#pauseRoll{background:none;border:0;color:var(--ui-deep);cursor:pointer;padding:8px 18px}
@media(prefers-reduced-motion:reduce){#ribbon .group{animation:none}#ribbon>div{overflow:auto}#pauseRoll{display:none}}
.layout{max-width:1304px;margin-top:2px}.side{width:385px}.editor,.side,.pcard{border-color:var(--line);background:linear-gradient(135deg,var(--ui-surface),var(--ui-surface));box-shadow:0 12px 32px var(--ui-shadow)}
textarea{font-family:inherit;min-height:280px;font-size:17px;background:var(--ui-surface)}
#go,.modeRow button.on,#convGo{background:linear-gradient(110deg,var(--ui-primary),var(--ui-button))!important}
.promo .pcard{display:flex;flex-direction:column;align-items:flex-start;padding:19px}
.promo .pbtns{margin-top:auto;display:flex;flex-wrap:nowrap;width:100%;gap:9px}
.promo .pbtns a{justify-content:center;border-radius:9px;padding:11px 13px;font-size:14px;flex:1;white-space:nowrap;box-shadow:none}
.promo .pbtns a.wa{background:linear-gradient(115deg,var(--ui-primary),var(--ui-button))}
#fishSection summary{font-size:16px;color:var(--ui-ink)}#fishSection small{font-size:12px;color:var(--ui-hint);line-height:1.5}
#fishSection summary small{float:right;background:var(--ui-goodBg);color:var(--mint);border-radius:6px;padding:2px 8px}
#fishBox{padding:14px;border:1px solid var(--line);border-radius:13px;background:var(--ui-muted)}
#fishBox input{width:100%;padding:11px 10px;border:1px solid var(--line);border-radius:8px;font:14px 'Segoe UI',sans-serif}
#fishBox input:focus{outline:2px solid var(--ui-focus)}
#fishBox .actions,.sampler{display:flex;gap:7px;margin-top:9px;align-items:center}
#fishBox button{flex:1;cursor:pointer;color:white;padding:9px 4px;font-weight:600;background:var(--ui-button);border:1px solid var(--ui-edge);border-radius:8px}
#fishBox button:hover{filter:brightness(1.17)}#fishBox button:disabled{opacity:.55;cursor:wait}
#fishBox .clear{background:var(--ui-badBg);color:var(--ui-bad);border-color:var(--ui-badLine)}
#fishBox #fishKeySave,#fishBox #fishModelSave{background:var(--ui-primary)}#fishBox #fishCheck{background:rgb(11,110,66);border-color:var(--ui-goodLine)}
.manage{font-size:13px;color:var(--ui-link);text-decoration:none;display:inline-block;margin-top:10px}
.sampler{border-top:1px solid var(--line);padding-top:13px;color:var(--ui-secondary);font-size:12px}
#fishBox [role=status]{font-size:13px;line-height:1.4;overflow-wrap:anywhere}
#fishBox [role=status]:not(:empty){margin-top:9px}#fishBox .good,#fishKeyState{color:var(--mint)}#fishBox .bad{color:var(--ui-bad)}
#testAudio{width:100%;height:36px;margin-top:10px}#testAudio[hidden]{display:none}
@media(max-width:1140px){nav{order:3;width:100%;justify-content:center}.side{width:345px}.promo{grid-template-columns:1fr}}
@media(max-width:860px){.side{width:100%}nav a,.convbtn{padding:8px;font-size:12px}.promo{width:100%}.brandL .who b{font-size:17px}.promo .pbtns a{padding:10px 6px}.pcard{min-width:0}#fishBox{padding:10px}}

/* Brand canvas and controls */
:root[data-theme="brand"]{
 --ui-page:#0181ff;--ui-surface:#f5f7fb;--ui-muted:#eaf4ff;
 --ui-primary:#243853;--ui-button:#0f172a;--ui-focus:#0057ad;
 --ui-header:#0f172a;--ui-edge:#bddcff;--ui-strong:#a6c5e4;
 --ui-glow:rgba(15,23,42,.18);--ui-shadow:rgba(15,23,42,.19);
}
:root[data-theme="brand"] body{
 background:linear-gradient(138deg,#0181ff 0%,#006ad1 55%,#0057ad 100%) fixed;
}
[data-theme="brand"] header{color:#fff;border-color:#243853}
[data-theme="brand"] .brandL .who small{color:#bddcff;opacity:1}
[data-theme="brand"] .brandL img{border-color:#bddcff}
[data-theme="brand"] nav a,[data-theme="brand"] #convBtn{
 background:#243853;border-color:#475569;color:#fff;box-shadow:none
}
[data-theme="brand"] #convBtn{background:#eaf4ff;color:#0f172a;border-color:#bddcff}
[data-theme="brand"] nav a:hover,[data-theme="brand"] #convBtn:hover{background:#bddcff;color:#0f172a;filter:none}
[data-theme="brand"] #ribbon{background:#d9ecff;color:#243853}
[data-theme="brand"] :is(.editor,.pcard,.side){
 background:linear-gradient(145deg,#eaf4ff,#dcecff);
 border-color:#bddcff;box-shadow:0 12px 32px var(--ui-shadow)
}
[data-theme="brand"] .side,[data-theme="brand"] .promo .pcard{background:#dcecff}
[data-theme="brand"] .note{opacity:1;overflow-wrap:anywhere}
[data-theme="brand"] :is(.tbtn,.modeRow button:not(.on),.themePicker,.script svg){background:#f0f4f9}
[data-theme="brand"] #themeChoice{background:#f0f4f9}
[data-theme="brand"] .tbtn:hover{background:#bddcff}
[data-theme="brand"] #convFile::file-selector-button{
 color:#0f172a;background:#f5f7fb;border:1px solid var(--ui-strong);
 padding:8px 12px;border-radius:8px;margin-right:9px;cursor:pointer;font-weight:600
}
#convView #backBtn{
 display:inline-flex;align-items:center;gap:9px;padding:11px 16px;
 font:700 14px/1.35 'Segoe UI',system-ui,sans-serif;color:#fff;
 background:var(--ui-button);border:1px solid transparent;border-radius:10px;
 box-shadow:0 4px 10px var(--ui-glow);transition:background .15s,box-shadow .15s
}
#convView #backBtn:hover{background:var(--ui-primary);box-shadow:0 5px 14px var(--ui-glow)}
#convView #backBtn:focus-visible{outline:3px solid var(--ui-focus);outline-offset:3px}
#convView #backBtn:active{box-shadow:none}
</style><script>(() => {
 const key='lws.theme.__PROFILE__';
 const root=document.documentElement;
 const apply=v=>{root.dataset.theme=['brand','black','pink','violet','mint','midnight'].includes(v)?v:'brand'};
 try{apply(localStorage.getItem(key))}catch{apply('brand')}
 document.addEventListener('DOMContentLoaded',()=>{
   const picker=document.getElementById('themeChoice');
   picker.value=root.dataset.theme;
   picker.addEventListener('change',()=>{
      apply(picker.value);
      try{localStorage.setItem(key,root.dataset.theme)}catch{}
   });
 });
})();</script></head><body>
<header>
<div class="brandL"><img src="/profile.jpg" alt=""><div class="who"><b>LWS Voice Studio</b><small>Created by Learn With Shohagh</small></div></div>
<nav>
<a target="_blank" rel="noopener noreferrer" style="--c:var(--ui-button)" href="https://www.facebook.com/designlws"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="M14 22v-9h3l.6-4H14V7q0-2 2-2h2V1h-3q-5 0-5 6v2H7v4h3v9Z"/></svg>Facebook</a>
<a target="_blank" rel="noopener noreferrer" style="--c:var(--ui-button)" href="https://www.youtube.com/@LearnWithShohagh1"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="M5 4H19Q23 4 23 9V15Q23 20 19 20H5Q1 20 1 15V9Q1 4 5 4M10 8V16L17 12Z"/></svg>YouTube</a>
<a target="_blank" rel="noopener noreferrer" style="--c:var(--ui-button)" href="https://tools.lwshohagh.com/"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="M4 4h16v16h-7v-2h5V6H6v5H4ZM3 14h5v-3l7 5-7 5v-4H3Z"/></svg>Website</a>
<a target="_blank" rel="noopener noreferrer" style="--c:var(--ui-button)" href="__SUPPORT__">♥ Support Me</a>
<a target="_blank" rel="noopener noreferrer" style="--c:var(--ui-button)" href="https://wa.me/8801904687996"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="M2 6l5-4h10l5 4v3L12 22 2 9ZM6 9l6 9 6-9Z"/></svg>Buy Subscription</a>
</nav>
<label class="themePicker"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill-rule="evenodd" d="M12 2a10 10 0 1 0 0 20c4 0 3-3 2-4s-1-3 2-3h2c7 0 4-13-6-13ZM6 10a1.5 1.5 0 1 0 0 3 1.5 1.5 0 1 0 0-3Zm3-5a1.5 1.5 0 1 0 0 3 1.5 1.5 0 1 0 0-3Zm6 0a1.5 1.5 0 1 0 0 3 1.5 1.5 0 1 0 0-3Zm3 4a1.5 1.5 0 1 0 0 3 1.5 1.5 0 1 0 0-3Z"/></svg>Theme<select id="themeChoice"><option value="brand">Brand</option><option value="black">Black</option><option value="pink">Pink</option><option value="violet">Violet</option><option value="mint">Mint</option><option value="midnight">Midnight</option></select></label>
<button class="convbtn" id="convBtn">Video → Audio</button>
</header><div id="ribbon"><div><div class="group"><span class="promo-pill">✨ <b><span data-t="7">Explore</span></b><span data-t="8"> digital subscriptions</span></span>          <span class="promo-pill"><span data-t="9">🤖 ChatGPT Subscription</span></span>          <span class="promo-pill"><span data-t="10">💡 Gemini Subscription</span></span>          <span class="promo-pill">🎬 CapCut Pro</span>          <span class="promo-pill">🎨 Figma Pro</span>          <span class="promo-pill">🧠 Muse AI</span>          <span class="promo-pill">🔐 Premium VPN</span>          <span class="promo-note"><span data-t="11">✅ Reliable support</span></span>          <a class="promo-note promo-contact" href="https://wa.me/8801904687996" target="_blank" rel="noopener noreferrer"><span data-t="12">💬 Contact us on WhatsApp for orders and details</span></a>          <span class="promo-note"><span data-t="13">🚀 More digital services available</span></span></div><div class="group" aria-hidden="true" inert><span class="promo-pill">✨ <b><span data-t="7">Explore</span></b><span data-t="8"> digital subscriptions</span></span>          <span class="promo-pill"><span data-t="9">🤖 ChatGPT Subscription</span></span>          <span class="promo-pill"><span data-t="10">💡 Gemini Subscription</span></span>          <span class="promo-pill">🎬 CapCut Pro</span>          <span class="promo-pill">🎨 Figma Pro</span>          <span class="promo-pill">🧠 Muse AI</span>          <span class="promo-pill">🔐 Premium VPN</span>          <span class="promo-note"><span data-t="11">✅ Reliable support</span></span>          <a class="promo-note promo-contact" href="https://wa.me/8801904687996" target="_blank" rel="noopener noreferrer"><span data-t="12">💬 Contact us on WhatsApp for orders and details</span></a>          <span class="promo-note"><span data-t="13">🚀 More digital services available</span></span></div></div><button id="pauseRoll" aria-label="Pause or resume banner" aria-pressed="false">Ⅱ</button></div>
<div class="layout" id="studioView">
 <div class="maincol">
  <div class="editor">
    <div class="script"><svg viewBox="0 0 24 24" stroke="var(--ui-link)" stroke-width="2.2" stroke-linecap="round"><path d="M2 10v4M7 5v14M12 2v20M17 7v10M22 10v4"/></svg>Script editor<small>Voice generation requires internet</small></div><textarea id="text" placeholder="Type or paste your Bengali or English script here..."></textarea>
    <div class="toolbar">
      <button class="tbtn" id="emoBtn">😐 Emotion: <b id="emoName">Normal</b> ▾</button>
      <button class="tbtn" id="pauseBtn">⏸️ Insert Pause ▾</button>
      <button class="tbtn" id="clearBtn">🗑️ Clear</button>
      <div class="panel" id="emoPanel"><h4>CHOOSE EMOTION</h4><div class="pgrid" id="emoGrid"></div></div>
      <div class="panel" id="pausePanel"><h4>INSERT PAUSE</h4><div id="pauseList"></div></div>
      <div class="count"><span id="cc">0</span> characters · <span id="wc">0</span> words</div>
    </div>
    <div id="status"></div>
    <div id="result"><audio id="player" controls></audio>
      <div class="dl"><a id="dlMp3" download>⬇️ Download MP3</a><a id="dlSrt" download>⬇️ Download SRT (Subtitles)</a></div></div>
    <div class="hist"><h3>🕘 HISTORY — Previously Created Voices</h3><div id="histList"><div style="opacity:.5;font-size:.88rem">Nothing has been created yet.</div></div></div>
  </div>

  <div class="promo">
    <div class="pcard">
      <h3>🛍️ ডিজিটাল সার্ভিস কিনতে চান?</h3>
      <p>ChatGPT Plus, Gemini Advanced, Claude AI, CapCut Pro-সহ জনপ্রিয় সব প্রিমিয়াম ডিজিটাল সার্ভিস এখন এক জায়গায় — সাশ্রয়ী দামে, দ্রুত ডেলিভারি আর নির্ভরযোগ্য সাপোর্টসহ। দাম জানতে বা অর্ডার করতে সরাসরি মেসেজ করুন।</p>
      <div class="pbtns">
        <a class="fbtn wa" href="https://wa.me/8801904687996" target="_blank" rel="noopener">WhatsApp</a>
      </div>
    </div>
    <div class="pcard">
      <h3>🎨 গ্রাফিক ডিজাইন শিখতে চান?</h3>
      <p>লোগো, ব্র্যান্ডিং আর প্যাকেজিং ডিজাইন শিখতে চাইলে, কিংবা আমাদের পেইড কোর্স সম্পর্কে বিস্তারিত জানতে চাইলে যোগাযোগ করুন — একদম শুরু থেকে ধাপে ধাপে প্র্যাক্টিক্যালভাবে শেখানো হয়। ফ্রি ভিডিও টিউটোরিয়াল দেখতে YouTube চ্যানেলটাও ঘুরে আসুন।</p>
      <div class="pbtns">
        <a class="fbtn" href="https://www.facebook.com/designlws" target="_blank" rel="noopener">Facebook</a>
        <a class="ytbtn" href="https://www.youtube.com/@LearnWithShohagh1" target="_blank" rel="noopener">YouTube</a>
      </div>
    </div>
  </div>
 </div>
  <div class="side">
    <h3>MODE</h3>
    <div class="modeRow">
      <button id="modeSingle" class="on">🎙️ Single Voice</button>
      <button id="modeDlg">👥 Dialogue</button>
    </div>
    <div id="singleBox">
      <h3>VOICE</h3>
      <div id="pickMain"></div>
    </div>
    <div id="dlgBox" class="hidden">
      <div id="spkList"></div>
      <button class="tbtn" id="addSpk" style="width:100%;border-radius:11px;padding:10px;font-weight:700;margin-top:4px">➕ Add Speaker</button>
      <p class="note">Write the script like this:<br>S1: Assalamu Alaikum, how are you?<br>S2: Walaikum Assalam, I'm fine.<br>For every speaker you add, start the line with that number (S1, S2, S3, S4...). A line without a tag belongs to the previous speaker. To remove a speaker, press the ✖ next to it.</p>
    </div>
    <label class="sl">Speed <output id="rv">0%</output></label>
    <input type="range" id="rate" min="-50" max="100" value="0">
    <label class="sl">Pitch <output id="pv">0Hz</output></label>
    <input type="range" id="pitch" min="-50" max="50" value="0">
    <button id="go">🔊 Generate Voice</button>
    <p class="note">💡 Emotion is applied to the entire script at once. To add a pause, place the cursor where you need it and press Insert Pause. Audio and subtitles are saved in %LOCALAPPDATA%\LWS Voice Studio\Profiles\__PROFILE__\output. Text is sent to the selected service. Edge may use Google as backup.</p>
    <details id="fishSection"><summary>Fish Audio <small>S3 Pro Free</small></summary>
<div id="fishBox">
<label class="sl" for="fishKey">API Key <output id="fishKeyState"></output></label>
<input type="password" id="fishKey" autocomplete="off" placeholder="Enter your Fish API key">
<div class="actions"><button id="fishKeySave">Save</button><button id="fishCheck">Test Key</button><button class="clear" id="fishKeyClear">Clear</button></div>
<div id="keyNote" role="status"></div>
<a class="manage" href="https://fish.audio/app/api-keys" target="_blank" rel="noopener noreferrer">Manage API keys ↗</a>
<div class="sampler"><button id="fishTest">▶ Test voice</button><span>2 sec · Default voice</span></div>
<audio id="testAudio" controls hidden></audio><div id="sampleNote" role="status"></div>
<label class="sl" for="fishModel">Voice Model ID</label>
<input type="text" id="fishModel" autocomplete="off" spellcheck="false" placeholder="Paste 32-character Voice ID">
<div class="actions"><button id="fishModelSave">Save ID</button><button class="clear" id="fishModelClear">Clear</button></div>
<div id="fishStatus" role="status"></div>
<p class="note">For your saved ID, select <b>Fish Model ID Voice</b> above. Test voice uses the saved key and may count towards usage limits.</p>
<small>Saved keys are stored in plain text on this PC. Clear removes the local copy.</small>
</div></details>

  </div>
</div>
<div id="convView" class="hidden" style="max-width:760px;margin:0 auto;padding:20px 16px 50px">
  <div class="pcard">
    <button type="button" id="backBtn"><svg width="18" height="18" viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M20 12H4m7-7-7 7 7 7"/></svg>Back to Voice Studio</button>
    <h3 style="font-size:1.3rem;margin-top:14px">🎬 Video → Audio Converter</h3>
    <p>Pick any video file (MP4, MKV, MOV, WEBM...) — or an audio file — and extract clean audio from it. Perfect for making a Fish voice-clone sample when recording fresh audio is not possible.</p>
    <div class="spkLabel">🎞️ Choose a video / audio file</div>
    <input type="file" id="convFile" accept="video/*,audio/*" style="width:100%;font-size:.92rem">
    <div style="display:flex;gap:12px;flex-wrap:wrap">
      <div style="flex:1;min-width:150px"><div class="spkLabel">🎵 Audio format</div>
        <select id="convFmt" class="sel"><option value="mp3">MP3 (best for clone samples)</option><option value="wav">WAV (lossless)</option><option value="m4a">M4A (AAC)</option><option value="ogg">OGG (Vorbis)</option></select></div>
      <div style="flex:1;min-width:150px"><div class="spkLabel">🎚️ Quality (bitrate)</div>
        <select id="convBr" class="sel"><option value="128">128 kbps</option><option value="192" selected>192 kbps (recommended)</option><option value="320">320 kbps (highest)</option></select></div>
    </div>
    <button id="convGo" style="width:100%;margin-top:16px;padding:13px;font-size:1.02rem;font-weight:800;border:0;border-radius:12px;background:linear-gradient(180deg,var(--ui-primary),var(--ui-button));color:white;cursor:pointer">🎵 Convert to Audio</button>
    <div id="convStatus" style="margin-top:10px;font-size:.93rem;min-height:1.2em"></div>
    <div id="convResult" class="hidden">
      <audio id="convPlayer" controls style="width:100%;margin:8px 0"></audio>
      <div class="pbtns">
        <a class="fbtn" id="convDl" download>⬇️ Download Audio</a>
      </div>
    </div>
    <p class="note">Files are converted locally in %LOCALAPPDATA%\LWS Voice Studio\Profiles\__PROFILE__\output. WAV is lossless; for a clone sample, MP3 at 192 kbps is more than enough.<br>🎙️ To use it as a Fish clone sample: download the audio, upload it on fish.audio (Create Voice → Instant Voice Clone), then paste the Model ID in the Fish section of the Voice Studio.</p>
  </div>
</div>
<script>
const $=id=>document.getElementById(id);
let VOICES=[], curEmotion='Normal', MODE='single';
const EMOJIS=__EMOJIS__;
const PICKS={};
let prevAudio=null;
function closeAll(){document.querySelectorAll('.panel,.vlist').forEach(p=>p.classList.remove('open'))}
document.addEventListener('click',e=>{if(!e.target.closest('.toolbar')&&!e.target.closest('.vpick'))closeAll()});
function makePicker(mountId,key,tag){
  const mount=typeof mountId==='string'?$(mountId):mountId;
  const wrap=document.createElement('div');wrap.className='vpick';
  wrap.innerHTML='<button class="vbtn">'+(tag?'<span class="tag">'+tag+'</span>':'')+'<span class="nm">Select a voice</span><span class="arr">▾</span></button>'+
    '<div class="vlist"><input placeholder="🔍 Search voices..."><div class="vitems"></div></div>';
  mount.appendChild(wrap);
  const btn=wrap.querySelector('.vbtn'),list=wrap.querySelector('.vlist'),search=wrap.querySelector('input'),items=wrap.querySelector('.vitems');
  const pick={key,voice:null,
    render(q){
      items.innerHTML='';let last='';
      VOICES.filter(v=>v[1].toLowerCase().includes((q||'').toLowerCase())).forEach(v=>{
        if(v[0]!==last){last=v[0];const g=document.createElement('div');g.className='vgroup';g.textContent=v[0];items.appendChild(g)}
        const b=document.createElement('button');b.className='vitem'+(pick.voice&&pick.voice[2]===v[2]?' sel':'');
        b.appendChild(document.createElement('span')).textContent=v[1];
        const pv=document.createElement('span');pv.className='pv';pv.textContent='▶ Listen';
        pv.onclick=e=>{e.stopPropagation();preview(v[2],pv)};
        b.appendChild(pv);
        b.onclick=()=>{pick.set(v);closeAll()};
        items.appendChild(b);
      });
    },
    set(v){pick.voice=v;btn.querySelector('.nm').textContent=v[1];pick.render(search.value)}
  };
  btn.onclick=e=>{e.stopPropagation();const was=list.classList.contains('open');closeAll();if(!was){list.classList.add('open');search.focus()}};
  search.onclick=e=>e.stopPropagation();
  search.oninput=()=>pick.render(search.value);
  list.onclick=e=>e.stopPropagation();
  PICKS[key]=pick;
  return pick;
}
async function preview(id,el){
  const old=el.textContent;el.textContent='⏳';
  try{const r=await fetch('/api/preview',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({voice:id})});
  const d=await r.json();if(!r.ok)throw new Error(d.error||'error');
  if(prevAudio)prevAudio.pause();
  prevAudio=new Audio('/output/'+d.file);prevAudio.play();
  }catch(e){alert('Preview failed: '+e.message)}
  el.textContent=old;
}
const PICK_DEFS=[['pickMain','main',null,0]];
function buildPickers(){
  const prev={};Object.entries(PICKS).forEach(([k,p])=>{if(p.voice)prev[k]=p.voice[2]});
  Object.keys(PICKS).forEach(k=>delete PICKS[k]);
  PICK_DEFS.forEach(([mount,key,tag,defIdx])=>{
    $(mount).innerHTML='';
    const p=makePicker(mount,key,tag);
    const want=VOICES.find(v=>v[2]===prev[key])||VOICES[Math.min(defIdx,VOICES.length-1)]||VOICES[0];
    if(want)p.set(want);
    p.render('');
  });
}
let SPK_PICKS=[];
function renderSpeakers(ids){
  const list=$('spkList');list.innerHTML='';SPK_PICKS=[];
  ids.forEach((vid,i)=>{
    const row=document.createElement('div');
    row.innerHTML='<div class="spkLabel" style="display:flex;align-items:center">🗣️ Speaker '+(i+1)+' (S'+(i+1)+')<button class="tbtn" style="margin-left:auto;padding:2px 11px;font-size:.8rem" title="Remove this speaker">✖</button></div><div class="spkMount"></div>';
    list.appendChild(row);
    const pick=makePicker(row.querySelector('.spkMount'),'s'+(i+1),'S'+(i+1));
    const v=VOICES.find(x=>x[2]===vid)||VOICES[i%VOICES.length];
    if(v)pick.set(v);
    pick.render('');
    SPK_PICKS.push(pick);
    row.querySelector('button.tbtn').onclick=()=>{
      if(SPK_PICKS.length<=1){alert('At least 1 speaker must remain.');return}
      const cur=SPK_PICKS.map(x=>x.voice&&x.voice[2]);cur.splice(i,1);renderSpeakers(cur);
    };
  });
}
$('addSpk').onclick=()=>{
  if(SPK_PICKS.length>=6){alert('You can add up to 6 speakers.');return}
  const cur=SPK_PICKS.map(x=>x.voice&&x.voice[2]);
  cur.push(VOICES[(SPK_PICKS.length+1)%VOICES.length][2]);
  renderSpeakers(cur);
};
function loadVoices(){return fetch('/api/voices').then(r=>r.json()).then(vs=>{VOICES=vs;buildPickers();
  if(!SPK_PICKS.length){renderSpeakers([VOICES[1][2],VOICES[0][2],(VOICES[9]||VOICES[2])[2]])}
  else{renderSpeakers(SPK_PICKS.map(x=>x.voice&&x.voice[2]))}
})}
loadVoices();
let savedID='';
const statusFor=(id,text,type='')=>{const el=$(id);el.textContent=text;el.className=type};
const savedBadge=ok=>$('fishKeyState').textContent=ok?'✓ Saved':'Not saved';
const idBadge=()=>statusFor('fishStatus',savedID?'✓ Model ID saved':'', 'good');
function resetAudio(){
 const a=$('testAudio');a.pause();if(a.src)URL.revokeObjectURL(a.src);a.removeAttribute('src');a.hidden=true;
 statusFor('sampleNote','')
}
async function requestFish(path,data={}){
 const r=await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 if(!r.ok){const x=await r.json();throw Error((x.error||'Request failed').replace(/^(RuntimeError|ValueError): /,''))}
 return path==='fishtest'?r.blob():r.json()
}
function bindFish(id,target,fn){
 $(id).onclick=async()=>{
  const buttons=document.querySelectorAll('#fishBox button,#fishBox input');
  buttons.forEach(el=>el.disabled=true);
  statusFor(target,'Working…');
  try{await fn()}catch(e){statusFor(target,e.message,'bad')}
  finally{buttons.forEach(el=>el.disabled=false)}
 }
}
async function initFish(){
 const inputs=document.querySelectorAll('#fishBox button,#fishBox input');inputs.forEach(el=>el.disabled=true);
 try{const f=(await (await fetch('/api/config')).json()).fish;
 savedBadge(f.has_key);savedID=f.custom_id||'';$('fishModel').value=savedID;idBadge()}
 catch(e){statusFor('keyNote','Could not load saved settings.','bad')}
 finally{inputs.forEach(el=>el.disabled=false)}
}
initFish();
$('fishKey').oninput=()=>statusFor('keyNote',$('fishKey').value?'New key · not saved':'');
$('fishModel').oninput=()=>{if($('fishModel').value.trim()===savedID)idBadge();else statusFor('fishStatus','Unsaved changes')};
bindFish('fishKeySave','keyNote',async()=>{
 const key=$('fishKey').value.trim();if(!key)throw Error('Enter a new key first.');
 await requestFish('fishkey',{key});$('fishKey').value='';savedBadge(true);resetAudio();statusFor('keyNote','✓ Key saved locally. Test Key checks access.','good')
});
bindFish('fishKeyClear','keyNote',async()=>{
 await requestFish('fishkeyclear');$('fishKey').value='';savedBadge(false);resetAudio();statusFor('keyNote','Saved key cleared on this PC.')
});
bindFish('fishCheck','keyNote',async()=>{
 const key=$('fishKey').value.trim();const r=await requestFish('fishcheck',{key});
 if(!r.tts)throw Error('Key valid · Text to Speech permission missing.');
 if(r.limited)throw Error('Key valid · Spending limit reached.');
 statusFor('keyNote','✓ Key valid · Text to Speech enabled'+(key?' · Click Save to use it.':''),'good')
});
bindFish('fishTest','sampleNote',async()=>{
 if($('fishKey').value.trim())throw Error('Save the new key first.');
 resetAudio();statusFor('sampleNote','Generating sample…');
 const blob=await requestFish('fishtest'),a=$('testAudio');a.src=URL.createObjectURL(blob);a.hidden=false;statusFor('sampleNote','✓ Sample ready','good');a.play().catch(()=>{})
});
async function saveID(clear){
 const id=clear?'':$('fishModel').value.trim();
 if(!clear&&!/^[a-f0-9]{32}$/i.test(id))throw Error('Enter the 32-character Voice ID.');
 await requestFish('fishmodel',{model_id:id});savedID=id;$('fishModel').value=id;
 if(clear)statusFor('fishStatus','Model ID cleared.');else idBadge();
 try{await loadVoices()}catch(e){$('fishStatus').textContent+=' Refresh to update voices.'}
}
bindFish('fishModelSave','fishStatus',()=>saveID(false));
bindFish('fishModelClear','fishStatus',()=>saveID(true));
$('pauseRoll').onclick=()=>{const stop=$('ribbon').classList.toggle('paused');$('pauseRoll').textContent=stop?'▶':'Ⅱ';$('pauseRoll').setAttribute('aria-pressed',String(stop))};
$('modeSingle').onclick=()=>{MODE='single';$('modeSingle').classList.add('on');$('modeDlg').classList.remove('on');$('singleBox').classList.remove('hidden');$('dlgBox').classList.add('hidden');$('text').placeholder='Type or paste your Bengali or English script here...'};
$('modeDlg').onclick=()=>{MODE='dialogue';$('modeDlg').classList.add('on');$('modeSingle').classList.remove('on');$('dlgBox').classList.remove('hidden');$('singleBox').classList.add('hidden');$('text').placeholder='S1: First person\'s line...\nS2: Second person\'s reply...\nS3: Third person\'s line...\n(one number per speaker)'};
Object.keys(EMOJIS).forEach(name=>{
  const b=document.createElement('button');b.className='pitem';b.innerHTML='<span>'+EMOJIS[name]+' '+name+'</span>';
  b.onclick=()=>{curEmotion=name;$('emoName').textContent=name;$('emoBtn').firstChild.textContent=EMOJIS[name]+' Emotion: ';closeAll()};
  $('emoGrid').appendChild(b);
});
$('emoBtn').onclick=e=>{e.stopPropagation();$('pausePanel').classList.remove('open');$('emoPanel').classList.toggle('open')};
[[500,'Short'],[1000,'Medium'],[2000,'Long'],[3000,'X-Long']].forEach(([ms,label])=>{
  const b=document.createElement('button');b.className='pitem';b.innerHTML='<span>'+label+'</span><small>'+ms+'ms</small>';
  b.onclick=()=>{insertAtCursor('[pause='+ms+']');closeAll()};
  $('pauseList').appendChild(b);
});
$('pauseBtn').onclick=e=>{e.stopPropagation();$('emoPanel').classList.remove('open');$('pausePanel').classList.toggle('open')};
function insertAtCursor(tok){
  const ta=$('text'),s=ta.selectionStart,e=ta.selectionEnd;
  ta.value=ta.value.slice(0,s)+' '+tok+' '+ta.value.slice(e);
  ta.focus();ta.selectionStart=ta.selectionEnd=s+tok.length+2;updCount();
}
$('clearBtn').onclick=()=>{$('text').value='';updCount();$('text').focus()};
function updCount(){const t=$('text').value;$('cc').textContent=t.replace(/\[pause=\d+\]/g,'').length;$('wc').textContent=(t.trim().match(/\S+/g)||[]).length}
$('text').oninput=updCount;
$('rate').oninput=()=>$('rv').textContent=$('rate').value+'%';
$('pitch').oninput=()=>$('pv').textContent=$('pitch').value+'Hz';
function loadHistory(){
  fetch('/api/history').then(r=>r.json()).then(items=>{
    const box=$('histList');if(!items.length)return;box.innerHTML='';
    items.forEach(it=>{
      const d=document.createElement('div');d.className='hitem';
      d.innerHTML='<button>▶</button><span>'+it.file+'</span><span class="meta">'+it.size_kb+' KB · '+it.time+'</span><a href="/output/'+it.file+'" download style="margin-left:auto">⬇️ MP3</a>';
      d.querySelector('button').onclick=()=>{const p=$('player');p.src='/output/'+it.file;$('result').style.display='block';p.play()};
      box.appendChild(d);
    });
  });
}

$('convBtn').onclick=()=>{$('studioView').classList.add('hidden');$('convView').classList.remove('hidden');window.scrollTo(0,0)};
$('backBtn').onclick=()=>{$('convView').classList.add('hidden');$('studioView').classList.remove('hidden');window.scrollTo(0,0)};
let CONV_NAME='';
$('convGo').onclick=async()=>{
  const f=$('convFile').files[0];
  if(!f){$('convStatus').textContent='⚠️ Please choose a video (or audio) file first.';return}
  if(f.size>400*1024*1024){$('convStatus').textContent='⚠️ File is too large (max about 400 MB).';return}
  $('convGo').disabled=true;$('convResult').classList.add('hidden');
  $('convStatus').textContent='⏳ Converting... big files may take a while.';
  try{
      const r=await fetch('/api/convert',{method:'POST',headers:{'Content-Type':'application/octet-stream','X-Format':$('convFmt').value,'X-Rate':$('convBr').value},body:f});
      const d=await r.json();
      if(!r.ok)throw new Error(d.error||'Failed');
      CONV_NAME=d.file;
      $('convPlayer').src='/output/'+d.file;
      $('convDl').href='/output/'+d.file;$('convDl').setAttribute('download',d.file);
      $('convResult').classList.remove('hidden');
      $('convStatus').textContent='✅ Done! Your audio is ready.';
    }catch(e){$('convStatus').textContent='❌ Conversion failed: '+e.message}
    $('convGo').disabled=false;

};
loadHistory();
$('go').onclick=async()=>{
  const text=$('text').value.trim();
  if(!text){$('status').textContent='⚠️ Please write a script first.';return}
  const body={text,rate:+$('rate').value,pitch:+$('pitch').value,emotion:curEmotion,mode:MODE};
  if(MODE==='single'){
    if(!PICKS.main.voice){$('status').textContent='⚠️ Please select a voice first.';return}
    body.voice=PICKS.main.voice[2];
  }else{
    body.speakers={};SPK_PICKS.forEach((p,i)=>{if(p.voice)body.speakers['S'+(i+1)]=p.voice[2]});
  }
  $('go').disabled=true;$('result').style.display='none';$('status').textContent='⏳ Generating voice... long scripts may take a while.';
  try{
    const r=await fetch('/api/generate',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
    const d=await r.json();
    if(!r.ok) throw new Error(d.error||'error');
    $('player').src='/output/'+d.mp3;$('dlMp3').href='/output/'+d.mp3;$('dlSrt').href='/output/'+d.srt;
    $('result').style.display='block';$('player').play();
    $('status').textContent='✅ Done! Length about '+Math.round(d.duration)+' seconds ('+d.chunks+' parts).'+(d.fallback?' ⚠️ Some parts could not be made with Edge, so the backup (Google) voice was used for those parts.':'');
    loadHistory();
  }catch(e){$('status').textContent='❌ Failed: '+e.message+' — if Edge voices do not work, try the backup (Google) voice.'}
  $('go').disabled=false;
};
</script></body></html>"""

HTML = HTML.replace("__PROFILE__", PROFILE).replace("__EMOJIS__", json.dumps(EMOTION_EMOJI, ensure_ascii=False)).replace("__SUPPORT__", SUPPORT_URL)

# ------------------------------------------------------------------ server
class Handler(BaseHTTPRequestHandler):
    def parse_request(self):
        if not super().parse_request():return False
        if self.headers.get('Host')!=f"127.0.0.1:{self.server.server_port}":
            self.send_error(403)
            return False
        return True

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        if isinstance(body, str):
            body = body.encode("utf-8")
        self.send_response(code)
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json_body(self):
        n = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(n).decode("utf-8")) if n else {}

    def do_GET(self):
        if self.path == "/" or self.path.startswith("/index"):
            self._send(200, HTML, "text/html; charset=utf-8")
        elif self.path == "/profile.jpg":
            f = ROOT / "profile.jpg"
            if f.exists():
                self._send(200, f.read_bytes(), "image/jpeg")
            else:
                self._send(404, json.dumps({"error": "not found"}))
        elif self.path == "/api/voices":
            self._send(200, json.dumps(dynamic_voices(), ensure_ascii=False))
        elif self.path == "/api/config":
            store = fish_store()
            self._send(200, json.dumps({"fb": fb_url(), "support": SUPPORT_URL,
                                        "fish": {"has_key": bool(fish_key()),
                                                 "clone_name": store.get("clone_name") or "",
                                                 "custom_id": store.get("custom_id") or ""}}))
        elif self.path == "/api/history":
            self._send(200, json.dumps(history(), ensure_ascii=False))
        elif self.path.startswith("/output/"):
            name = pathlib.Path(urllib.parse.unquote(self.path)).name
            sub = PREVIEW if "/preview/" in self.path else OUTPUT
            f = sub / name
            if f.exists() and f.suffix in (".mp3", ".srt", ".wav", ".m4a", ".ogg"):
                ctype = {".mp3": "audio/mpeg", ".wav": "audio/wav", ".m4a": "audio/mp4",
                         ".ogg": "audio/ogg"}.get(f.suffix, "text/plain; charset=utf-8")
                with f.open('rb') as stream:
                    self.send_response(200)
                    self.send_header('Content-Type',ctype)
                    self.send_header('Content-Length',str(f.stat().st_size))
                    self.end_headers()
                    shutil.copyfileobj(stream,self.wfile,262144)
            else:
                self._send(404, json.dumps({"error": "not found"}))
        else:
            self._send(404, json.dumps({"error": "not found"}))

    def do_POST(self):
        try:
            if self.headers.get('Origin') != 'http://'+self.headers.get('Host',''):
                return self.send_error(403)
            if self.path == '/api/convert':
                fmt=self.headers.get('X-Format','mp3')
                br=self.headers.get('X-Rate','192')
                size=int(self.headers.get('Content-Length',0))
                if fmt not in ('mp3','m4a','wav','ogg') or br not in ('128','192','320') or not 0<size<=400*1024*1024:
                    raise ValueError('Invalid format or file size')
                return self._send(200,json.dumps({'file':convert_media(self.rfile,size,fmt,br)}))
            if self.headers.get_content_type()!='application/json':return self.send_error(415)
            req = self._json_body()
            if self.path == "/api/fishcheck":
                key=(req.get('key') or '').strip() or fish_key()
                if not key:raise ValueError("Enter or save a key first.")
                try:
                    info=json.loads(_fish_request('/apikey/self', headers={'Authorization':'Bearer '+key},timeout=15))
                except Exception as ex:
                    if isinstance(ex.__context__,urllib.error.HTTPError):
                        code=ex.__context__.code
                        raise RuntimeError({401:'Key rejected. Check for a revoked or expired key.',403:'Access denied by Fish Audio.',429:'Too many requests. Try later.'}.get(code,'Fish Audio returned HTTP '+str(code)))
                    raise RuntimeError('Could not verify key. Check your connection and retry.')
                scopes=info.get('effective_scopes')
                if not isinstance(scopes,list): raise RuntimeError('Could not confirm key permissions.')
                rem=info.get('spend_remaining_usd')
                return self._send(200,json.dumps(dict(tts='tts:write' in scopes,limited=rem is not None and float(rem)<=0)))
            if self.path == "/api/fishtest":
                import wave,io
                ff=ffmpeg_path()
                if not ff:raise RuntimeError('FFmpeg missing. Extract the full package.')
                data=fish_tts('Welcome to Voice Studio.', '')
                proc=subprocess.run([ff,'-v','error','-i','pipe:0','-t','2','-ar','24000','-ac','1','-f','s16le','pipe:1'],input=data,capture_output=True,timeout=20)
                if proc.returncode or not proc.stdout:raise RuntimeError('Sample decoding failed.')
                audio=io.BytesIO()
                with wave.open(audio,'wb') as f:
                    f.setparams((1,2,24000,0,'NONE','NONE'))
                    f.writeframes(proc.stdout[:96000].ljust(96000,b'\0'))
                return self._send(200,audio.getvalue(),'audio/wav')
            if self.path == "/api/preview":
                voice = req.get("voice") or ""
                if not valid_voice(voice):
                    self._send(400, json.dumps({"error": "Unknown voice"})); return
                self._send(200, json.dumps({"file": make_preview(voice)}))
            elif self.path == "/api/fishkeyclear":
                FISH_KEY_FILE.unlink(missing_ok=True)
                self._send(200, json.dumps({"ok": True}))
            elif self.path == "/api/fishkey":
                key = (req.get("key") or "").strip()
                if len(key) < 10:
                    self._send(400, json.dumps({"error": "Enter a valid API key"})); return
                FISH_KEY_FILE.write_text(key, encoding="utf-8")
                self._send(200, json.dumps({"ok": True}))
            elif self.path == "/api/fishmodel":
                mid = (req.get("model_id") or "").strip()
                if mid and not re.fullmatch('[a-fA-F0-9]{32}',mid):raise ValueError('Invalid Voice ID')
                store = fish_store()
                if mid:
                    store["custom_id"] = mid
                else:
                    store.pop("custom_id", None)
                fish_save_store(store)
                self._send(200, json.dumps({"ok": True}))
            elif self.path == "/api/fishclone":
                audio_b64 = req.get("audio_b64") or ""
                transcript = (req.get("text") or "").strip()
                title = (req.get("title") or "").strip() or "My Voice"
                if not audio_b64 or not transcript:
                    self._send(400, json.dumps({"error": "Both the audio file and its exact transcript are required"})); return
                audio_bytes = base64.b64decode(audio_b64)
                if len(audio_bytes) < 20000:
                    self._send(400, json.dumps({"error": "Audio too short — give at least 10 seconds of clear recording"})); return
                mid = fish_create_model(audio_bytes, req.get("filename") or "sample.mp3", transcript, title)
                store = fish_store()
                store["clone_id"] = mid
                store["clone_name"] = title
                fish_save_store(store)
                # আগের preview ক্যাশ বাতিল, যাতে নতুন ভয়েসে preview আসে
                for old in PREVIEW.glob("fish_*.mp3"):
                    old.unlink(missing_ok=True)
                self._send(200, json.dumps({"ok": True, "model_id": mid, "name": title}))
            elif self.path == "/api/fblink":
                url = (req.get("url") or "").strip()
                if not url.startswith("http"):
                    self._send(400, json.dumps({"error": "Enter a valid link"})); return
                FB_FILE.write_text(url, encoding="utf-8")
                self._send(200, json.dumps({"ok": True}))
            elif self.path == "/api/generate":
                text = (req.get("text") or "").strip()
                if not text:
                    self._send(400, json.dumps({"error": "Script is empty"})); return
                rate = clamp(int(req.get("rate") or 0), -50, 100)
                pitch = clamp(int(req.get("pitch") or 0), -50, 50)
                emotion = req.get("emotion") if req.get("emotion") in EMOTIONS else "Normal"
                if req.get("mode") == "dialogue":
                    speakers = {}
                    for k, v in (req.get("speakers") or {}).items():
                        if re.fullmatch(r"S[1-9]", k or "") and valid_voice(v):
                            speakers[k] = v
                    mp3, srt, dur, chunks, fb_used = generate_dialogue(text, speakers, rate, pitch, emotion)
                else:
                    voice = req.get("voice") or VOICES[0][2]
                    if not valid_voice(voice):
                        self._send(400, json.dumps({"error": "Unknown voice"})); return
                    mp3, srt, dur, chunks, fb_used = generate(text, voice, rate, pitch, emotion)
                self._send(200, json.dumps({"mp3": mp3, "srt": srt, "duration": dur, "chunks": chunks, "fallback": fb_used}))
            else:
                self._send(404, json.dumps({"error": "not found"}))
        except Exception as e:
            self._send(500, json.dumps({"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))

def main():
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    url = f"http://127.0.0.1:{server.server_port}"
    print("Open this address in Chrome or Edge:",url,flush=True)
    print("Output:",OUTPUT)
    print("Keep this window open. Press Ctrl+C to stop.")
    if '--test' not in sys.argv:
        threading.Timer(.5,lambda:webbrowser.open(url)).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    main()
