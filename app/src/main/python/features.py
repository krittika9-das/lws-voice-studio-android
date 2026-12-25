"""Krittika Voice Studio extras (applied at runtime; studio.py stays unchanged).

1. Persistent settings: API key, character voice models and history are stored
   in a fixed folder inside the app's private storage (survives restarts and
   updates). Old files from earlier versions are migrated automatically.
2. Multiple Fish Audio character voice models: unlimited (up to 50) named
   characters, each with its own 32-char Voice Model ID and an optional own
   API key (for models that belong to another Fish account).
3. Dialogue mode: up to 20 speakers, each pick any voice including Fish
   characters; all lines are merged into one full MP3 + SRT. Character names
   are used in the subtitle labels.
"""

import json
import re
import shutil
import threading
import uuid

APP_DATA_DIR = "KrittikaStudio"
MAX_CHARACTERS = 50
MAX_SPEAKERS = 20

_LOCK = threading.RLock()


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
    out.mkdir(parents=True, exist_ok=True)
    prev.mkdir(parents=True, exist_ok=True)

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
    try:
        if studio.FISH_KEY_FILE.exists():
            studio.FISH_KEY_FILE.chmod(0o600)
        if studio.FISH_VOICE_FILE.exists():
            studio.FISH_VOICE_FILE.chmod(0o600)
    except OSError:
        pass


def _load_chars(studio):
    store = studio.fish_store()
    chars = store.get("characters") if isinstance(store, dict) else None
    if not isinstance(chars, list):
        chars = []
    clean = []
    for c in chars:
        if not isinstance(c, dict):
            continue
        cid = str(c.get("id") or "").strip()
        name = str(c.get("name") or "").strip()
        mid = str(c.get("model_id") or "").strip().lower()
        if cid and name and re.fullmatch(r"[a-f0-9]{32}", mid):
            clean.append({
                "id": cid,
                "name": name[:40],
                "model_id": mid,
                "api_key": str(c.get("api_key") or "").strip(),
            })
    return clean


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
            chars.append({"id": uuid.uuid4().hex[:10], "name": "My Voice",
                          "model_id": legacy, "api_key": ""})
            changed = True
        store["characters"] = chars
        if changed or raw != chars:
            studio.fish_save_store(store)
        return chars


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
                        f"আসসালামু আলাইকুম! আমি {c['name']}।"))
        store = studio.fish_store()
        if store.get("clone_id"):
            out.append(("⭐ My Voice (Fish)",
                        store.get("clone_name") or "My Own Voice (Clone)",
                        "fish:clone",
                        "আসসালামু আলাইকুম! এটা আমার নিজের ক্লোন করা ভয়েস।"))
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
        payload = {"text": text, "format": "mp3", "mp3_bitrate": 128,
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


# ---------------------------------------------------------------- dialogue
def _patch_dialogue(studio):
    # Allow S1..S99 speaker tags in scripts.
    studio.TAG_RE = re.compile(
        r"^\s*(?:S\s*([1-9][0-9]?)|Speaker\s*([1-9][0-9]?))\s*[:：]\s*(.*)$",
        re.IGNORECASE)

    def _char_name(voice):
        if isinstance(voice, str) and voice.startswith("fish:char:"):
            cid = voice.split(":", 2)[2]
            for c in _load_chars(studio):
                if c["id"] == cid:
                    return c["name"]
        return None

    def generate_dialogue(script, speakers, rate_pct, pitch_hz, emotion):
        rate, pitch, volume = studio._prosody(rate_pct, pitch_hz, emotion)
        blocks = studio.parse_dialogue(script)
        if not blocks:
            raise RuntimeError("Script is empty")
        audio = bytearray()
        srt = []
        stats = {}
        idx, offset, total = 1, 0.0, 0
        for i, (spk, txt) in enumerate(blocks):
            voice = speakers.get(spk) or studio.VOICES[0][2]
            label = _char_name(voice) or spk
            idx, offset, n = studio._render(
                txt, voice, rate, pitch, volume, audio, srt, idx, offset,
                label=f"{label}: ", stats=stats, emotion=emotion)
            total += n
            if i < len(blocks) - 1:
                # Small gap between every speaker change (also works for Fish voices).
                audio.extend(studio.silence_bytes(500))
                offset += 0.5
        mp3, srtf = studio._save(audio, srt)
        return mp3, srtf, offset, total, bool(stats.get("fallback"))

    studio.generate_dialogue = generate_dialogue


# ---------------------------------------------------------------- API
def _public_chars(studio):
    return [{"id": c["id"], "name": c["name"], "model_id": c["model_id"],
             "has_own_key": bool(c.get("api_key"))} for c in _load_chars(studio)]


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
        cid = uuid.uuid4().hex[:10]
        while any(c["id"] == cid for c in chars):
            cid = uuid.uuid4().hex[:10]
        chars.append({"id": cid, "name": name, "model_id": model_id, "api_key": api_key})
        store["characters"] = chars
        studio.fish_save_store(store)
    return {"ok": True,
            "character": {"id": cid, "name": name, "model_id": model_id,
                          "has_own_key": bool(api_key)}}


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


def _generate(studio, req):
    text = (req.get("text") or "").strip()
    if not text:
        raise ValueError("Script is empty")
    rate = studio.clamp(int(req.get("rate") or 0), -50, 100)
    pitch = studio.clamp(int(req.get("pitch") or 0), -50, 50)
    emotion = req.get("emotion") if req.get("emotion") in studio.EMOTIONS else "Normal"
    if req.get("mode") == "dialogue":
        speakers = {}
        for k, v in (req.get("speakers") or {}).items():
            if isinstance(k, str) and re.fullmatch(r"S[1-9][0-9]?", k) and studio.valid_voice(v):
                speakers[k] = v
        mp3, srt, dur, chunks, fb = studio.generate_dialogue(
            text, speakers, rate, pitch, emotion)
    else:
        voice = req.get("voice") or studio.VOICES[0][2]
        if not studio.valid_voice(voice):
            raise ValueError("Unknown voice")
        mp3, srt, dur, chunks, fb = studio.generate(text, voice, rate, pitch, emotion)
    return {"mp3": mp3, "srt": srt, "duration": dur, "chunks": chunks, "fallback": fb}


def _patch_handler(studio):
    orig = studio.Handler

    class Handler(orig):
        def do_GET(self):
            if self.path == "/api/characters":
                try:
                    payload = {"has_key": bool(studio.fish_key()),
                               "characters": _public_chars(studio)}
                    self._send(200, json.dumps(payload, ensure_ascii=False))
                except Exception as e:
                    self._send(500, json.dumps(
                        {"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
                return
            return super().do_GET()

        def do_POST(self):
            if self.path not in ("/api/characters/add", "/api/characters/delete",
                                 "/api/generate"):
                return super().do_POST()
            try:
                if self.headers.get('Origin') != 'http://' + self.headers.get('Host', ''):
                    return self.send_error(403)
                if self.headers.get_content_type() != 'application/json':
                    return self.send_error(415)
                req = self._json_body()
                if self.path == "/api/characters/add":
                    data = _add_character(studio, req)
                elif self.path == "/api/characters/delete":
                    data = _delete_character(studio, req)
                else:
                    data = _generate(studio, req)
                self._send(200, json.dumps(data, ensure_ascii=False))
            except Exception as e:
                code = 400 if isinstance(e, (ValueError, KeyError)) else 500
                self._send(code, json.dumps(
                    {"error": f"{type(e).__name__}: {e}"}, ensure_ascii=False))
            return

    studio.Handler = Handler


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
<label class="sl" for="charName">Character name</label>
<input type="text" id="charName" autocomplete="off" maxlength="40" placeholder="e.g. রহিম / Rahim">
<label class="sl" for="charModel">Voice Model ID</label>
<input type="text" id="charModel" autocomplete="off" spellcheck="false" placeholder="Paste 32-character Voice ID">
<label class="sl" for="charKey">API Key for this character <small>(optional)</small></label>
<input type="password" id="charKey" autocomplete="off" placeholder="Only if this model belongs to another Fish account">
<button id="charAdd">➕ Add Character</button>
<div id="charStatus" role="status"></div>
<p class="note">Add as many characters as you want. Each character appears in the voice picker (Single &amp; Dialogue) with its own Voice Model ID. Pick different characters for S1, S2, S3… and generate one full audio with everyone’s lines together.</p>
<small>Saved on this phone in the app’s private storage. Your API key &amp; characters stay saved until you tap Clear / 🗑️ here (or clear the app data).</small>
</div></details>"""

_FISH_CSS = r"""
#fishBox .charHead{display:flex;align-items:center;gap:6px;margin-top:14px;padding-top:12px;border-top:1px solid var(--ui-lineSoft);font-weight:700;font-size:14px;color:var(--ui-ink)}
#fishBox .count-badge{background:var(--ui-soft);color:var(--ui-deep);border:1px solid var(--ui-edge);border-radius:99px;padding:1px 9px;font-size:11px;font-weight:700}
#charList{margin-top:8px;display:flex;flex-direction:column;gap:6px}
#fishBox .charRow{display:flex;align-items:center;gap:6px;background:var(--ui-surface);border:1px solid var(--ui-lineSoft);border-radius:9px;padding:8px 9px}
#fishBox .charRow .cinfo{flex:1;min-width:0;line-height:1.25}
#fishBox .charRow .cinfo b{display:block;font-size:13px;color:var(--ui-ink);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#fishBox .charRow .cinfo small{display:block;font-size:10.5px;color:var(--ui-hint);font-family:ui-monospace,monospace;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
#fishBox .charRow .cbtns{display:flex;gap:4px;flex:0 0 auto}
#fishBox .charRow .cbtns button{flex:0 0 auto;padding:6px 8px;font-size:13px;min-width:34px;margin:0}
#fishBox .charEmpty{font-size:12px;color:var(--ui-hint);padding:4px 0}
#fishBox #charAdd{margin-top:9px;width:100%;padding:10px;border-radius:8px;font-weight:700}
#fishBox .charHead + #charList + label{margin-top:10px}
#fishBox label.sl small{font-weight:400;color:var(--ui-hint);font-size:11px}
"""

_FISH_JS = r"""let CHARS=[], AUTO_KEY='';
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
 btn.dataset.armed='1';btn.dataset.label=btn.textContent;btn.textContent='Tap again to confirm';
 setTimeout(()=>{if(btn.dataset.armed==='1'){delete btn.dataset.armed;btn.textContent=btn.dataset.label}},3500);
}
async function fishBusy(target,fn){
 const els=document.querySelectorAll('#fishBox button,#fishBox input');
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
function renderChars(){
 const box=$('charList');if(!box)return;
 $('charCount').textContent=CHARS.length;
 box.innerHTML='';
 if(!CHARS.length){
   const e=document.createElement('div');e.className='charEmpty';e.textContent='No character added yet — add a name and Voice Model ID below.';box.appendChild(e);return;
 }
 CHARS.forEach(c=>{
   const row=document.createElement('div');row.className='charRow';
   const info=document.createElement('div');info.className='cinfo';
   const b=document.createElement('b');b.textContent='🎭 '+c.name;
   const s=document.createElement('small');s.textContent='ID: '+c.model_id.slice(0,8)+'…'+c.model_id.slice(-4)+(c.has_own_key?' · own key':' · main key');
   info.appendChild(b);info.appendChild(s);row.appendChild(info);
   const btns=document.createElement('div');btns.className='cbtns';
   const pv=document.createElement('button');pv.textContent='▶';pv.title='Preview this character';pv.setAttribute('aria-label','Preview '+c.name);
   pv.onclick=()=>preview('fish:char:'+c.id,pv);
   const del=document.createElement('button');del.className='clear';del.textContent='🗑️';del.title='Delete this character';del.setAttribute('aria-label','Delete '+c.name);
   del.onclick=()=>armConfirm(del,()=>fishBusy('charStatus',async()=>{
     await apiPost('/api/characters/delete',{id:c.id});
     await refreshChars();await loadVoices();
     statusFor('charStatus','Character "'+c.name+'" removed.','good');
   }));
   btns.appendChild(pv);btns.appendChild(del);row.appendChild(btns);box.appendChild(row);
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
 const inputs=document.querySelectorAll('#fishBox button,#fishBox input');inputs.forEach(el=>el.disabled=true);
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
 statusFor('charStatus','✓ Character "'+name+'" saved. Pick it in the voice list.','good');
});
['charName','charModel','charKey'].forEach(id=>$(id).addEventListener('keydown',e=>{if(e.key==='Enter'){e.preventDefault();$('charAdd').click()}}));
"""


def _patch_html(studio):
    html = studio.HTML

    # 1) Replace the single "Voice Model ID" UI with the character manager.
    start = html.find('<div id="fishBox">')
    end = html.find('</div></details>', start)
    if start == -1 or end == -1:
        raise RuntimeError("features: fishBox block not found")
    end += len('</div></details>')
    html = html[:start] + _FISH_BOX + html[end:]

    # 2) Replace the old single-model JS block with key auto-save + characters.
    js_start = html.find("let savedID='';")
    js_end = html.find("$('modeSingle').onclick=", js_start)
    if js_start == -1 or js_end == -1:
        raise RuntimeError("features: fish JS block not found")
    html = html[:js_start] + _FISH_JS + "\n" + html[js_end:]

    # 3b) Drop the CSS selector of the removed single-model save button.
    html = html.replace("#fishBox #fishKeySave,#fishBox #fishModelSave{",
                        "#fishBox #fishKeySave{")

    # 3) More speakers in dialogue (up to 20).
    old_limit = ("if(SPK_PICKS.length>=6){alert('You can add up to 6 speakers.');return}")
    new_limit = ("if(SPK_PICKS.length>=20){alert('You can add up to 20 speakers.');return}")
    if old_limit not in html:
        raise RuntimeError("features: speaker limit not found")
    html = html.replace(old_limit, new_limit)

    # 4) Dialogue hint mentions character voices.
    html = html.replace(
        '<p class="note">Write the script like this:<br>',
        '<p class="note">Pick a voice for each speaker (Edge voices or your 🎭 Fish characters).<br>Write the script like this:<br>',
        1)

    # 5) Styles for the character list.
    html = html.replace("</head>", "<style>" + _FISH_CSS + "</style></head>", 1)

    studio.HTML = html


def apply(studio):
    if getattr(studio, "_krittika_features_ready", False):
        return
    _setup_storage(studio)
    _ensure_characters(studio)
    _patch_voices(studio)
    _patch_fish(studio)
    _patch_dialogue(studio)
    _patch_handler(studio)
    _patch_html(studio)
    studio._krittika_features_ready = True
