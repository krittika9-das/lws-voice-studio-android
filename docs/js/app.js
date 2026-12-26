/* Krittika Voice Studio — Web Edition
 * app.js (part 1) : shared state, voices, editor UI, preview, Fish Audio,
 *                   background music, pronunciation dictionary, backup.
 * studio.js (part 2) adds generation, history and init.
 */
(function () {
  'use strict';
  var KAV = window.KAV, TTS = KAV.TTS, Store = KAV.Store;
  var KA = (window.KA = {});
  var BN = '০১২৩৪৫৬৭৮৯';

  KA.$ = function (id) { return document.getElementById(id); };
  KA.bnNum = function (v) { return String(v).replace(/[0-9]/g, function (d) { return BN[+d]; }); };
  KA.signed = function (v, unit) { return (v > 0 ? '+' : '') + v + (unit || ''); };

  /* ------------------------------------------------------------ state */
  KA.S = KAV.loadSettings();
  KA.voiceMap = {};
  KAV.VOICES.forEach(function (v) { KA.voiceMap[v.id] = v; });
  KA.busy = false; KA.genAbort = null;
  KA.current = null; KA.currentUrl = null;
  KA.historyItems = [];
  KA.previewBusy = false; KA.previewAbort = null; KA.previewUrl = null; KA.previewVoiceId = null;
  KA.presetVoiceId = null;
  KA.customMusicMeta = null;
  KA.builtinMusicBuf = {}; KA.musicCache = { key: null, pcm: null };
  KA.silenceCache = {};
  KA.bgmPreviewUrl = null; KA.bgmPlaying = false;
  KA.draftTimer = null; KA.toastTimer = null;
  KA.BGM_URLS = { 'builtin:bansuri': 'assets/music/bansuri.mp3', 'builtin:temple': 'assets/music/temple.mp3' };

  /* ------------------------------------------------------------ tiny helpers */
  KA.errText = function (e) {
    var m = (e && e.message) ? String(e.message) : String(e || '');
    if (m === '__TIMEOUT__') return 'সময় শেষ — ইন্টারনেট বা সার্ভার ধীর। আবার চেষ্টা করুন।';
    if (/Failed to fetch|NetworkError|Load failed/i.test(m)) return 'নেটওয়ার্ক সমস্যা — ইন্টারনেট সংযোগ দেখুন।';
    return m || 'অজানা সমস্যা হয়েছে।';
  };

  KA.toast = function (msg, kind) {
    var el = KA.$('toast');
    el.textContent = msg;
    el.className = 'toast show' + (kind ? ' ' + kind : '');
    clearTimeout(KA.toastTimer);
    KA.toastTimer = setTimeout(function () { el.className = 'toast' + (kind ? ' ' + kind : ''); }, 3800);
  };

  KA.persist = function () {
    if (!KAV.saveSettings(KA.S)) KA.toast('⚠️ সেটিংস সেভ করা যায়নি — ব্রাউজারের স্টোরেজ বন্ধ বা ভর্তি।', 'warn');
  };

  /* ------------------------------------------------------------ voices */
  KA.fishPreviewText = function () {
    return 'নমস্কার! আমি ' + (KA.S.fishName || 'আপনার Fish ভয়েস') + '। এটি আমার কণ্ঠের একটি নমুনা।';
  };

  KA.allVoices = function () {
    var out = [];
    if (KA.S.fishKey) {
      var nm = KA.S.fishName || 'আমার Fish ভয়েস';
      out.push({
        id: 'fish:custom', kind: 'fish', group: KAV.FISH_LABEL, name: nm, short: nm,
        desc: KA.S.fishModel ? 'Fish Audio · Voice Model' : 'Fish Audio · ডিফল্ট ভয়েস',
        optionLabel: '🐟 ' + nm + ' — Fish Audio' + (KA.S.fishModel ? '' : ' (ডিফল্ট)')
      });
    }
    KAV.VOICES.forEach(function (v) {
      out.push({
        id: v.id, kind: 'edge', group: v.group, name: v.name, short: v.name, desc: v.desc,
        optionLabel: v.name + ' — ' + v.desc, voice: v
      });
    });
    return out;
  };

  KA.getVoice = function (id) {
    var list = KA.allVoices();
    for (var i = 0; i < list.length; i++) if (list[i].id === id) return list[i];
    return null;
  };

  KA.labelOf = function (id) {
    if (!id) return '';
    if (id === 'fish:custom') return KA.fishVoiceAvailable() ? (KA.S.fishName || 'আমার Fish ভয়েস') : '';
    var v = KA.voiceMap[id];
    return v ? v.name : '';
  };

  KA.fishVoiceAvailable = function () { return !!KA.S.fishKey; };

  KA.ensureVoices = function () {
    var S = KA.S, changed = false;
    if (S.voice !== 'fish:custom' && !KA.voiceMap[S.voice]) { S.voice = KAV.VOICES[0].id; changed = true; }
    if (S.voice === 'fish:custom' && !KA.fishVoiceAvailable()) { S.voice = KAV.VOICES[0].id; changed = true; }
    Object.keys(S.speakers || {}).forEach(function (k) {
      var v = S.speakers[k];
      if (v === 'fish:custom' ? !KA.fishVoiceAvailable() : !KA.voiceMap[v]) { delete S.speakers[k]; changed = true; }
    });
    if (!Object.keys(S.speakers || {}).length) {
      S.speakers = { S1: S.voice, S2: KAV.VOICES[1].id }; changed = true;
    }
    Object.keys(S.presets || {}).forEach(function (k) {
      if (k !== 'fish:custom' && !KA.voiceMap[k]) { delete S.presets[k]; changed = true; }
    });
    return changed;
  };

  KA.sortedSpeakerKeys = function () {
    return Object.keys(KA.S.speakers).filter(function (k) { return KAV.SLOT_RE.test(k) && KA.S.speakers[k]; })
      .sort(function (a, b) { return KAV.slotNum(a) - KAV.slotNum(b); });
  };

  KA.lookupForParser = function () {
    return {
      defaultVoice: KAV.VOICES[0].id, labelOf: KA.labelOf,
      voices: KA.allVoices().map(function (a) { return { id: a.id, base: a.short }; })
    };
  };

  /* ------------------------------------------------------------ theme */
  KA.applyTheme = function () {
    var night = KA.S.theme === 'night';
    document.documentElement.setAttribute('data-theme', night ? 'night' : 'saffron');
    var btn = KA.$('themeBtn');
    if (btn) { btn.textContent = night ? '🪔 দিন' : '🌙 রাত'; btn.title = night ? 'উজ্জ্বল সাফরন থিমে যান' : 'রাতের থিমে যান'; }
    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute('content', night ? '#1c130d' : '#c95a0c');
  };

  /* ------------------------------------------------------------ voice pickers */
  KA.voiceOptionsHtml = function (selectedId, includeFish) {
    var list = KA.allVoices();
    if (includeFish === false) list = list.filter(function (v) { return v.kind !== 'fish'; });
    var groups = [], map = {};
    list.forEach(function (v) {
      if (!map[v.group]) { map[v.group] = []; groups.push(v.group); }
      map[v.group].push(v);
    });
    var html = '';
    groups.forEach(function (g) {
      html += '<optgroup label="' + KAV.esc(g) + '">';
      map[g].forEach(function (v) {
        html += '<option value="' + KAV.esc(v.id) + '"' + (v.id === selectedId ? ' selected' : '') + '>' + KAV.esc(v.optionLabel) + '</option>';
      });
      html += '</optgroup>';
    });
    return html;
  };

  KA.renderVoiceInfo = function () {
    var v = KA.getVoice(KA.S.voice) || KA.allVoices()[0];
    var box = KA.$('voiceInfo');
    if (!v) { box.innerHTML = ''; return; }
    if (v.kind === 'fish') {
      var model = KA.S.fishModel;
      box.innerHTML =
        '<div class="vi-head"><b>' + KAV.esc(v.name) + '</b><span class="pill fish">🐟 Fish Audio</span></div>' +
        '<p class="vi-preview">“' + KAV.esc(KA.fishPreviewText()) + '”</p>' +
        '<small class="vi-sub">' + KAV.esc(model ? ('Voice Model ID: ' + model.slice(0, 6) + '…' + model.slice(-4)) : 'Fish Audio ডিফল্ট ভয়েস') +
        ' · আপনার কী দিয়ে সরাসরি api.fish.audio-তে তৈরি হবে</small>';
    } else {
      var raw = v.voice;
      box.innerHTML =
        '<div class="vi-head"><b>' + KAV.esc(raw.name) + '</b><span class="pill">' + KAV.esc(raw.gender) + ' · ' + KAV.esc(raw.locale) + '</span></div>' +
        '<p class="vi-preview">“' + KAV.esc(raw.preview) + '”</p>' +
        '<small class="vi-sub">' + KAV.esc(raw.desc) + ' · ' + KAV.esc(v.group) + ' · ফ্রি Edge নিউরাল ভয়েস</small>';
    }
  };

  KA.renderSpeakers = function () {
    var S = KA.S, keys = KA.sortedSpeakerKeys(), box = KA.$('speakers');
    if (!keys.length) { S.speakers = { S1: S.voice, S2: KAV.VOICES[1].id }; keys = KA.sortedSpeakerKeys(); }
    var html = '';
    keys.forEach(function (slot) {
      var vid = S.speakers[slot];
      var has = !!S.presets[vid];
      html += '<div class="spk-row">' +
        '<span class="slot-badge">' + KAV.esc(slot === 'S1' ? 'S1' : slot) + '</span>' +
        '<select class="select spk-voice" data-slot="' + KAV.esc(slot) + '" aria-label="' + KAV.esc(slot) + ' কণ্ঠ">' + KA.voiceOptionsHtml(vid) + '</select>' +
        '<button type="button" class="icon-btn preset-open' + (has ? ' on' : '') + '" data-slot="' + KAV.esc(slot) + '" title="প্রিসেট (⚙️)' + (has ? ' — সেভ করা আছে' : '') + '" aria-label="' + KAV.esc(slot) + ' প্রিসেট">⚙️</button>' +
        '<button type="button" class="icon-btn danger del-spk" data-slot="' + KAV.esc(slot) + '" title="স্পিকার মুছুন" aria-label="' + KAV.esc(slot) + ' মুছুন"' + (keys.length <= 1 ? ' disabled' : '') + '>✖</button>' +
        '</div>';
    });
    box.innerHTML = html;
    KA.$('speakerCount').textContent = KA.bnNum(keys.length) + ' / ' + KA.bnNum(KAV.SPEAKERS_MAX);
    KA.$('addSpeaker').disabled = keys.length >= KAV.SPEAKERS_MAX;
  };

  KA.rebuildVoiceSelectors = function () {
    var sel = KA.$('voiceSel');
    sel.innerHTML = KA.voiceOptionsHtml(KA.S.voice);
    if (KA.getVoice(KA.S.voice)) sel.value = KA.S.voice;
    KA.renderVoiceInfo();
    if (KA.presetVoiceId && !KA.getVoice(KA.presetVoiceId)) KA.closePreset();
    KA.renderSpeakers();
    if (KA.presetVoiceId && KA.getVoice(KA.presetVoiceId)) KA.openPreset(KA.presetVoiceId, true);
  };

  KA.refreshVoicesAfterFishChange = function () {
    KA.ensureVoices();
    KA.persist();
    KA.rebuildVoiceSelectors();
  };

  /* ------------------------------------------------------------ mode / script */
  KA.applyModeUi = function () {
    var S = KA.S, dlg = S.mode === 'dialogue';
    KA.$('modeSingle').classList.toggle('active', !dlg);
    KA.$('modeDialogue').classList.toggle('active', dlg);
    KA.$('modeSingle').setAttribute('aria-pressed', String(!dlg));
    KA.$('modeDialogue').setAttribute('aria-pressed', String(dlg));
    KA.$('singleVoiceBox').hidden = dlg;
    KA.$('dialogueVoiceBox').hidden = !dlg;
    KA.$('examplesSingle').hidden = dlg;
    KA.$('examplesDialogue').hidden = !dlg;
    var ta = KA.$('script');
    if (dlg) {
      ta.placeholder = 'S1: নমস্কার! আপনি কেমন আছেন?\nS2: আমি ভালো আছি, ধন্যবাদ।\n\nঅথবা কণ্ঠের নাম লিখেও লিখতে পারেন:\nমেঘনা: নমস্কার! আমি মেঘনা বলছি।\nঅর্জুন: আর আমি অর্জুন।';
      KA.$('scriptHelp').textContent = '🎭 “নাম: কথা” আকারে লিখুন — নাম হতে পারে বিল্ট-ইন কণ্ঠের (মেঘনা, অর্জুন, তুলসী, Arjun, आर्यन …) বা স্পিকার তালিকার যেকোনো কণ্ঠের। “S1:”, “S2:” লিখলে নিচের ক্রম অনুযায়ী ভয়েস বসবে। “[pause=500]” দিয়ে বিরতি দেওয়া যায়।';
      KA.$('globalSummary').textContent = '🎚️ গ্লোবাল সেটিংস — যেসব কণ্ঠের প্রিসেট নেই তাদের জন্য';
      KA.$('globalHint').textContent = 'ডায়ালগে যে কণ্ঠের প্রিসেট (⚙️) সেভ করা আছে, তার লাইনে গ্লোবাল স্লাইডার কাজ করবে না — প্রিসেটই প্রযোজ্য হবে।';
    } else {
      ta.placeholder = 'এখানে আপনার বাংলা, हिन्दी বা English স্ক্রিপ্ট লিখুন...';
      KA.$('scriptHelp').textContent = '⏸️ “[pause=500]” লিখলে ঠিক ওই জায়গায় অর্ধেক সেকেন্ডের বিরতি বসবে (৫০–১০০০০ ms)। ফ্রি ইঞ্জিনে Speed −৫০…+৫০% ও Pitch −২০…+২০ Hz সীমার মধ্যে কাজ করে।';
      KA.$('globalSummary').textContent = '🎚️ গ্লোবাল সেটিংস — Speed, Pitch, Emotion';
      KA.$('globalHint').textContent = 'ভাব বদলালে Speed, Pitch ও Volume স্বয়ংক্রিয়ভাবে বদলে যায় (যেমন Shouting = জোরে ও দ্রুত)।';
    }
  };

  KA.updateStats = function () {
    var t = KA.$('script').value || '';
    var words = t.trim() ? t.trim().split(/\s+/).length : 0;
    var pauses = 0, m, re = /\[pause=(\d+)\]/gi;
    while ((m = re.exec(t))) pauses += Math.min(10000, parseInt(m[1], 10) || 0);
    var est = words ? Math.round(words / 2.4 + pauses / 1000) : (pauses ? Math.round(pauses / 1000) : 0);
    KA.$('scriptStats').textContent = 'অক্ষর: ' + KA.bnNum(t.length) + ' · শব্দ: ' + KA.bnNum(words) + ' · আনুমানিক সময় ~' + KA.bnNum(KAV.fmtTime(est));
  };

  KA.setOnScriptChanged = function () {
    KA.updateStats();
    var badge = KA.$('draftBadge');
    badge.textContent = '… সেভ হচ্ছে';
    badge.classList.remove('off');
    clearTimeout(KA.draftTimer);
    KA.draftTimer = setTimeout(function () {
      var ok = KAV.saveDraft(KA.$('script').value || '');
      badge.textContent = ok ? '✓ ড্রাফট সেভ হয়েছে' : '⚠️ ড্রাফট সেভ হয়নি';
    }, 350);
  };

  KA.setScript = function (text) {
    KA.$('script').value = text;
    KAV.saveDraft(text);
    KA.updateStats();
    var badge = KA.$('draftBadge');
    badge.textContent = '✓ ড্রাফট সেভ হয়েছে';
    clearTimeout(KA.draftTimer);
  };

  KA.switchMode = function (mode) {
    if (mode !== 'dialogue') mode = 'single';
    if (KA.S.mode === mode) return;
    KA.S.mode = mode; KA.persist();
    KA.previewVoiceId = null; KA.closePreset();
    if (!(KA.$('script').value || '').trim()) {
      KA.setScript(mode === 'dialogue' ? KAV.EXAMPLES.dialogue : KAV.EXAMPLES.bnSingle);
      KA.toast('উদাহরণ স্ক্রিপ্ট বসানো হয়েছে — নিজের লেখা টাইপ করে বদলে নিন।');
    }
    KA.applyModeUi();
  };

  /* ------------------------------------------------------------ sliders */
  KA.syncGlobalControls = function () {
    var S = KA.S;
    KA.$('rate').value = S.rate; KA.$('pitch').value = S.pitch; KA.$('emotion').value = S.emotion;
    KA.$('rateVal').textContent = KA.signed(S.rate, '%');
    KA.$('pitchVal').textContent = KA.signed(S.pitch, ' Hz');
  };

  /* ------------------------------------------------------------ presets (dialogue) */
  KA.updatePresetLabels = function () {
    KA.$('presetRateVal').textContent = KA.signed(parseInt(KA.$('presetRate').value, 10) || 0, '%');
    KA.$('presetPitchVal').textContent = KA.signed(parseInt(KA.$('presetPitch').value, 10) || 0, ' Hz');
  };

  KA.openPreset = function (voiceId, silent) {
    var S = KA.S, p = S.presets[voiceId];
    KA.presetVoiceId = voiceId;
    var vals = p ? { rate: p.rate, pitch: p.pitch, emotion: p.emotion } : { rate: S.rate, pitch: S.pitch, emotion: S.emotion };
    KA.$('presetRate').value = vals.rate; KA.$('presetPitch').value = vals.pitch; KA.$('presetEmo').value = vals.emotion;
    KA.$('presetTitle').textContent = '⚙️ প্রিসেট — ' + (KA.labelOf(voiceId) || 'কণ্ঠ');
    KA.$('presetDelete').disabled = !p;
    KA.updatePresetLabels();
    KA.$('presetPanel').hidden = false;
    if (!silent) { try { KA.$('presetPanel').scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {} }
  };

  KA.closePreset = function () { KA.presetVoiceId = null; KA.$('presetPanel').hidden = true; };

  /* ------------------------------------------------------------ preview */
  KA.setPreviewNote = function (msg, kind) {
    var el = KA.$('previewNote');
    el.textContent = msg;
    el.className = 'note' + (kind ? ' ' + kind : '');
  };

  KA.setPreviewBtn = function (busy) {
    var b = KA.$('previewBtn');
    b.textContent = busy ? '⏳ প্রিভিউ তৈরি হচ্ছে… (বাতিল)' : '▶️ প্রিভিউ শুনুন';
    b.classList.toggle('busy', !!busy);
  };

  KA.previewTarget = function () {
    var S = KA.S, vid;
    if (S.mode === 'single') vid = S.voice;
    else {
      var keys = KA.sortedSpeakerKeys();
      vid = (KA.previewVoiceId && keys.some(function (k) { return S.speakers[k] === KA.previewVoiceId; }))
        ? KA.previewVoiceId : (keys.length ? S.speakers[keys[0]] : S.voice);
    }
    return KA.getVoice(vid) || KA.allVoices()[0];
  };

  KA.stopPreview = function (silent) {
    if (KA.previewAbort) { try { KA.previewAbort.abort(); } catch (e) {} KA.previewAbort = null; }
    KA.previewBusy = false;
    try { KA.$('previewAudio').pause(); } catch (e) {}
    KA.setPreviewBtn(false);
    if (!silent) KA.setPreviewNote('নির্বাচিত কণ্ঠের নমস্কার প্রিভিউ শুনুন', '');
  };

  KA.doPreview = async function () {
    if (KA.previewBusy) { if (KA.previewAbort) { try { KA.previewAbort.abort(); } catch (e) {} } return; }
    var S = KA.S, target = KA.previewTarget();
    if (!target) return;
    var presetActive = S.mode === 'dialogue' && !!S.presets[target.id];
    var params = S.mode === 'dialogue' ? KAV.presetOverride(target.id, S.presets, S.rate, S.pitch, S.emotion)
      : { rate: S.rate, pitch: S.pitch, emotion: S.emotion };
    var pr = KAV.prosody(params.rate, params.pitch, params.emotion);
    var text = target.kind === 'fish' ? KA.fishPreviewText() : target.voice.preview;
    var ctrl = new AbortController();
    KA.previewAbort = ctrl; KA.previewBusy = true;
    KA.setPreviewBtn(true);
    KA.setPreviewNote('⏳ ' + target.name + '-এর প্রিভিউ তৈরি হচ্ছে…', '');
    try {
      var bytes;
      if (target.kind === 'fish') {
        bytes = await TTS.fishTTS({ key: S.fishKey, modelId: S.fishModel, text: text, speed: 1 + pr.rate / 100, emotion: params.emotion }, ctrl.signal);
      } else {
        bytes = await TTS.synthRelay({ text: text, relayLabel: target.voice.relay, rate: pr.rate, pitch: pr.pitch }, ctrl.signal);
      }
      if (ctrl.signal.aborted) return;
      if (KA.previewUrl) { try { URL.revokeObjectURL(KA.previewUrl); } catch (e) {} }
      KA.previewUrl = URL.createObjectURL(new Blob([bytes], { type: 'audio/mpeg' }));
      var au = KA.$('previewAudio');
      au.src = KA.previewUrl; au.hidden = false;
      try { await au.play(); } catch (e) {}
      if (ctrl.signal.aborted) return;
      KA.setPreviewNote('✓ প্রিভিউ প্রস্তুত — ' + target.name + (target.kind === 'fish' ? ' (Fish Audio)' : '') + (presetActive ? ' · প্রিসেট প্রযোজ্য' : ''), 'good');
    } catch (e) {
      if (ctrl.signal.aborted || (e && e.message === TTS.CANCELLED)) {
        if (KA.previewAbort === ctrl) KA.setPreviewNote('প্রিভিউ বাতিল হয়েছে।', '');
      } else {
        KA.setPreviewNote('⚠️ ' + KA.errText(e), 'bad');
      }
    } finally {
      if (KA.previewAbort === ctrl) { KA.previewAbort = null; KA.previewBusy = false; KA.setPreviewBtn(false); }
    }
  };

  /* ------------------------------------------------------------ fish audio UI */
  KA.setFishNote = function (id, msg, kind) {
    var el = KA.$(id);
    el.textContent = msg;
    el.className = 'note' + (kind ? ' ' + kind : '');
  };

  KA.fishKeySave = function () {
    var k = (KA.$('fishKey').value || '').trim();
    if (!k) { KA.setFishNote('fishKeyNote', 'কী লিখুন, অথবা “কী মুছুন” চাপুন।', 'bad'); return; }
    if (k.length > 300) { KA.setFishNote('fishKeyNote', 'কী অনেক বড় মনে হচ্ছে — সঠিক কী পেস্ট করুন।', 'bad'); return; }
    KA.S.fishKey = k; KA.persist(); KA.refreshVoicesAfterFishChange();
    KA.setFishNote('fishKeyNote', '✓ কী সেভ হয়েছে (শুধু এই ব্রাউজারে)। ভয়েস বাছতে “ভয়েস সেভ করুন” চাপুন বা “কী যাচাই” দিয়ে পরীক্ষা করুন।', 'good');
    KA.toast('✓ Fish API Key সেভ হয়েছে', 'good');
  };

  KA.fishKeyClear = function () {
    if (!KA.S.fishKey && !(KA.$('fishKey').value || '').trim()) { KA.setFishNote('fishKeyNote', 'সেভ করা কোনো কী নেই।', ''); return; }
    KA.S.fishKey = ''; KA.$('fishKey').value = ''; KA.persist(); KA.refreshVoicesAfterFishChange();
    KA.setFishNote('fishNote', '');
    KA.setFishNote('fishKeyNote', 'কী মুছে ফেলা হয়েছে।', '');
    KA.toast('Fish API Key মুছে ফেলা হয়েছে');
  };

  KA.fishKeyCheck = async function () {
    var btn = KA.$('fishKeyCheck');
    var key = (KA.$('fishKey').value || '').trim() || KA.S.fishKey;
    if (!key) { KA.setFishNote('fishKeyNote', 'আগে Fish API Key লিখুন বা সেভ করুন।', 'bad'); return; }
    btn.disabled = true; KA.setFishNote('fishKeyNote', '🔍 যাচাই হচ্ছে…', '');
    try {
      var r = await TTS.fishCheck(key);
      if (!r.tts) throw new Error('কী বৈধ, কিন্তু Text to Speech (tts:write) অনুমতি নেই।');
      if (r.limited) throw new Error('কী বৈধ, তবে ব্যবহারসীমা (spending limit) শেষ।');
      var unsaved = (KA.$('fishKey').value || '').trim() && (KA.$('fishKey').value || '').trim() !== KA.S.fishKey;
      KA.setFishNote('fishKeyNote', '✓ কী বৈধ · Text to Speech চালু' + (unsaved ? ' · ব্যবহার করতে 💾 কী সেভ করুন' : ''), 'good');
    } catch (e) {
      KA.setFishNote('fishKeyNote', '⚠️ ' + KA.errText(e), 'bad');
    } finally { btn.disabled = false; }
  };

  KA.fishSaveVoice = function () {
    var S = KA.S;
    if (!S.fishKey) { KA.setFishNote('fishNote', 'আগে উপরে Fish API Key সেভ করুন।', 'bad'); return; }
    var name = (KA.$('fishName').value || '').replace(/[\u0000-\u001f\u007f]/g, '').trim().slice(0, 30);
    var rawModel = (KA.$('fishModel').value || '').trim();
    var model = KAV.validModelId(rawModel);
    if (model === null) { KA.setFishNote('fishNote', 'Voice Model ID ৩২ অক্ষরের hex (0-9, a-f) হতে হবে — fish.audio থেকে কপি করুন। খালি রাখলে ডিফল্ট ভয়েস ব্যবহার হবে।', 'bad'); return; }
    S.fishModel = model; S.fishName = name; KA.persist(); KA.refreshVoicesAfterFishChange();
    KA.setFishNote('fishNote', '✓ Fish ভয়েস সেভ হয়েছে — কণ্ঠের তালিকায় “🐟 ' + (name || 'আমার Fish ভয়েস') + '” এসেছে' + (model ? '' : ' (ডিফল্ট ভয়েস)') + '।', 'good');
    KA.toast('✓ Fish ভয়েস সেভ হয়েছে', 'good');
  };

  /* ------------------------------------------------------------ pronunciation */
  KA.renderPron = function () {
    var S = KA.S, box = KA.$('pronList'), html = '';
    S.pron.forEach(function (it, i) {
      html += '<div class="pron-row"><span class="pron-from">' + KAV.esc(it.from) + '</span><span class="arrow">→</span>' +
        '<span class="pron-to">' + KAV.esc(it.to) + '</span>' +
        '<button type="button" class="icon-btn danger pron-del" data-idx="' + i + '" title="মুছুন" aria-label="' + KAV.esc(it.from) + ' মুছুন">🗑️</button></div>';
    });
    box.innerHTML = html;
    KA.$('pronEmpty').hidden = S.pron.length > 0;
  };

  KA.addPron = function () {
    var S = KA.S, note = KA.$('pronNote');
    note.className = 'note';
    var from = (KA.$('pronFrom').value || '').replace(/\s+/g, ' ').trim();
    var to = (KA.$('pronTo').value || '').replace(/[\r\n]+/g, ' ').trim();
    function bad(m) { note.className = 'note bad'; note.textContent = '⚠️ ' + m; }
    if (!from) return bad('যে শব্দের উচ্চারণ বদলাতে চান সেটি লিখুন।');
    if (!to) return bad('বদলে যে উচ্চারণ বসবে সেটি লিখুন।');
    if (from.length > 60 || to.length > 120) return bad('শব্দ সর্বোচ্চ ৬০ ও উচ্চারণ সর্বোচ্চ ১২০ অক্ষরের হতে পারে।');
    if (from.toLocaleLowerCase() === to.toLocaleLowerCase()) return bad('শব্দ আর উচ্চারণ একই হতে পারে না।');
    if (S.pron.some(function (p) { return p.from.toLocaleLowerCase() === from.toLocaleLowerCase(); })) return bad('এই শব্দটি আগেই যোগ করা আছে — আগে সেটি মুছুন।');
    if (S.pron.length >= 300) return bad('সর্বোচ্চ ৩০০টি শব্দ যোগ করা যায়।');
    S.pron.push({ from: from, to: to }); KA.persist(); KA.renderPron();
    KA.$('pronFrom').value = ''; KA.$('pronTo').value = '';
    note.className = 'note good'; note.textContent = '✓ যোগ হয়েছে';
    clearTimeout(KA._pronNoteTimer);
    KA._pronNoteTimer = setTimeout(function () { note.textContent = ''; note.className = 'note'; }, 2600);
    KA.$('pronFrom').focus();
  };

  /* ------------------------------------------------------------ background music */
  KA.ensureBgmSelect = function () {
    var sel = KA.$('bgmSel'), opt = sel.querySelector('option[value="upload:custom"]');
    if (KA.customMusicMeta) {
      if (!opt) { opt = document.createElement('option'); opt.value = 'upload:custom'; sel.appendChild(opt); }
      opt.textContent = '🎵 নিজের মিউজিক — ' + KA.customMusicMeta.name;
    } else if (opt) opt.parentNode.removeChild(opt);
    var has = !!sel.querySelector('option[value="' + KA.S.bgm + '"]');
    if (!has) { sel.value = 'none'; } else sel.value = KA.S.bgm;
  };

  KA.applyBgmControls = function () {
    var S = KA.S;
    KA.$('bgmVol').value = S.bgmVol; KA.$('bgmVolVal').textContent = KA.bnNum(S.bgmVol) + '%';
    KA.$('duck').checked = !!S.duck; KA.$('clean').checked = !!S.clean;
    KA.$('bgmDel').hidden = !KA.customMusicMeta;
    var fn = KA.$('bgmFileName');
    fn.hidden = !KA.customMusicMeta;
    if (KA.customMusicMeta) fn.textContent = '📁 ' + KA.customMusicMeta.name + ' · ' + KAV.fmtSize(KA.customMusicMeta.size);
    KA.$('bgmPreviewBtn').disabled = S.bgm === 'none';
  };

  KA.syncBgmUi = function () { KA.ensureBgmSelect(); KA.applyBgmControls(); };

  KA.stopBgmPreview = function () {
    try { KA.$('bgmPreviewAudio').pause(); } catch (e) {}
    KA.bgmPlaying = false;
    KA.$('bgmPreviewBtn').textContent = '▶️ মিউজিক প্রিভিউ';
  };

  KA.toggleBgmPreview = async function () {
    if (KA.bgmPlaying) { KA.stopBgmPreview(); return; }
    if (KA.S.bgm === 'none') { KA.toast('আগে মিউজিক বাছুন।', 'warn'); return; }
    var btn = KA.$('bgmPreviewBtn'), au = KA.$('bgmPreviewAudio');
    btn.textContent = '⏳ মিউজিক আনা হচ্ছে…';
    try {
      var ab = await KA.getMusicArrayBuffer(KA.S.bgm);
      if (KA.bgmPreviewUrl) { try { URL.revokeObjectURL(KA.bgmPreviewUrl); } catch (e) {} }
      KA.bgmPreviewUrl = URL.createObjectURL(new Blob([ab]));
      au.src = KA.bgmPreviewUrl; au.loop = true;
      au.volume = Math.max(0, Math.min(1, KA.S.bgmVol / 100 * 0.85));
      await au.play();
      KA.bgmPlaying = true; btn.textContent = '⏹️ প্রিভিউ বন্ধ করুন';
    } catch (e) {
      KA.bgmPlaying = false; btn.textContent = '▶️ মিউজিক প্রিভিউ';
      KA.toast('মিউজিক প্রিভিউ চালানো গেল না: ' + KA.errText(e), 'bad');
    }
  };

  KA.getMusicArrayBuffer = async function (key) {
    if (key === 'builtin:bansuri' || key === 'builtin:temple') {
      if (KA.builtinMusicBuf[key]) return KA.builtinMusicBuf[key];
      var res = await fetch(KA.BGM_URLS[key]);
      if (!res.ok) throw new Error('মিউজিক ফাইল আনা যায়নি (HTTP ' + res.status + ')');
      KA.builtinMusicBuf[key] = await res.arrayBuffer();
      return KA.builtinMusicBuf[key];
    }
    if (key === 'upload:custom') {
      var rec = await Store.musicGet('custom');
      if (!rec || !rec.data) throw new Error('আপলোড করা মিউজিক পাওয়া যায়নি — আবার আপলোড করুন।');
      return rec.data;
    }
    return null;
  };

  KA.onMusicFile = async function (file) {
    if (!file) return;
    var name = String(file.name || 'music').slice(0, 80);
    if (file.size <= 0) { KA.toast('ফাইলটি খালি।', 'bad'); return; }
    if (file.size > KAV.MUSIC_MAX) { KA.toast('মিউজিক ফাইল সর্বোচ্চ ২৫ MB হতে পারবে।', 'bad'); return; }
    if (!(/\.(mp3|wav|m4a|ogg|aac|flac)$/i.test(name) || /^audio\//i.test(file.type || ''))) {
      KA.toast('MP3, WAV, M4A, OGG, AAC বা FLAC অডিও ফাইল বাছুন।', 'bad'); return;
    }
    KA.toast('মিউজিক যাচাই করা হচ্ছে…');
    var ab;
    try {
      ab = await file.arrayBuffer();
      await KAV.Audio.decodeStereo(ab.slice(0));
    } catch (e) { KA.toast('এই অডিও ফাইলটি পড়া গেল না — অন্য ফাইল বাছুন।', 'bad'); return; }
    try {
      var saved = await Store.musicPut({ id: 'custom', name: name, type: file.type || '', size: ab.byteLength, data: ab.slice(0) });
      KA.customMusicMeta = { name: name, size: ab.byteLength, type: file.type || '' };
      KA.musicCache = { key: null, pcm: null };
      KA.S.bgm = 'upload:custom'; KA.persist(); KA.syncBgmUi();
      KA.toast(saved ? '✓ নিজের মিউজিক যোগ হয়েছে' : '⚠️ স্থায়ী স্টোরেজে সেভ হয়নি — এই সেশনেই থাকবে', saved ? 'good' : 'warn');
    } catch (e) {
      KA.toast(KAV.isQuota(e) ? 'স্টোরেজে জায়গা নেই — পুরনো হিস্ট্রি মুছে আবার চেষ্টা করুন।' : 'মিউজিক সেভ করা গেল না।', 'bad');
    }
  };

  KA.initCustomMusic = async function () {
    try {
      var rec = await Store.musicGet('custom');
      if (rec && rec.data) KA.customMusicMeta = { name: rec.name || 'আমার মিউজিক', size: rec.data.byteLength || rec.size || 0, type: rec.type || '' };
    } catch (e) {}
    if (KA.S.bgm === 'upload:custom' && !KA.customMusicMeta) { KA.S.bgm = 'none'; KA.persist(); }
    KA.syncBgmUi();
  };

  KA.deleteCustomMusic = async function () {
    if (!KA.customMusicMeta) return;
    if (!window.confirm('আপলোড করা মিউজিক “' + KA.customMusicMeta.name + '” মুছে ফেলবেন?')) return;
    await Store.musicDelete('custom');
    KA.customMusicMeta = null; KA.musicCache = { key: null, pcm: null };
    if (KA.S.bgm === 'upload:custom') KA.S.bgm = 'none';
    KA.persist(); KA.syncBgmUi(); KA.stopBgmPreview();
    KA.toast('নিজের মিউজিক মুছে ফেলা হয়েছে');
  };

  /* ------------------------------------------------------------ backup */
  KA.copyText = async function (t) {
    try { if (navigator.clipboard && navigator.clipboard.writeText) { await navigator.clipboard.writeText(t); return true; } } catch (e) {}
    try {
      var ta = document.createElement('textarea'); ta.value = t; ta.style.position = 'fixed'; ta.style.top = '-1000px';
      document.body.appendChild(ta); ta.select();
      var ok = false; try { ok = document.execCommand('copy'); } catch (e) {}
      ta.parentNode.removeChild(ta); return ok;
    } catch (e) { return false; }
  };

  KA.buildBackup = function () {
    var S = KA.S;
    return {
      app: 'Krittika Voice Studio (Web)', format: 1, exported_at: new Date().toISOString(),
      fish_key: S.fishKey || '',
      fish_model: { id: S.fishModel || '', name: S.fishName || '' },
      presets: S.presets || {},
      pronunciations: S.pron || [],
      settings: { rate: S.rate, pitch: S.pitch, emotion: S.emotion, bgmVol: S.bgmVol, duck: S.duck, clean: S.clean, theme: S.theme }
    };
  };

  KA.restoreBackupText = function (text) {
    var obj;
    try { obj = JSON.parse(String(text || '').trim()); }
    catch (e) { throw new Error('ব্যাকআপ JSON পড়া গেল না — নিয়ম মেনে কপি করেছেন কি না দেখুন।'); }
    if (!obj || typeof obj !== 'object' || Array.isArray(obj)) throw new Error('ব্যাকআপ ডেটা ঠিক নেই।');
    var known = ('fish_key' in obj) || ('fish_model' in obj) || ('presets' in obj) || ('pronunciations' in obj) || ('settings' in obj) || ('store' in obj);
    if (!known) throw new Error('এটি Krittika Voice Studio-র ব্যাকআপ নয়।');
    var S = KA.S, next = JSON.parse(JSON.stringify(S));
    if ('fish_key' in obj) {
      var k = String(obj.fish_key == null ? '' : obj.fish_key).trim();
      if (k.length > 300) throw new Error('ব্যাকআপের API key অনেক বড়।');
      if (k && k.length < 10) throw new Error('ব্যাকআপের API key খুব ছোট মনে হচ্ছে।');
      next.fishKey = k;
    }
    if (obj.fish_model && typeof obj.fish_model === 'object') {
      var mid = KAV.validModelId(obj.fish_model.id || '');
      if (mid === null) throw new Error('ব্যাকআপের Voice Model ID ঠিক নেই (৩২ অক্ষরের hex হতে হবে)।');
      next.fishModel = mid;
      next.fishName = String(obj.fish_model.name || '').replace(/[\u0000-\u001f\u007f]/g, '').trim().slice(0, 30);
    }
    if (obj.presets && typeof obj.presets === 'object') next.presets = KAV.cleanPresets(obj.presets);
    if (Array.isArray(obj.pronunciations)) next.pron = KAV.cleanPronList(obj.pronunciations);
    if (obj.settings && typeof obj.settings === 'object') {
      var st = obj.settings;
      if (st.bgmVol !== undefined) next.bgmVol = KAV.clampInt(st.bgmVol, 0, 100, next.bgmVol);
      if (typeof st.duck === 'boolean') next.duck = st.duck;
      if (typeof st.clean === 'boolean') next.clean = st.clean;
      if (st.theme === 'night' || st.theme === 'saffron') next.theme = st.theme;
    }
    Object.keys(next).forEach(function (key) { S[key] = next[key]; });
    KA.ensureVoices(); KA.persist();
    KA.$('fishKey').value = S.fishKey || '';
    KA.$('fishName').value = S.fishName || '';
    KA.$('fishModel').value = S.fishModel || '';
    KA.applyTheme(); KA.syncGlobalControls(); KA.syncBgmUi(); KA.renderPron(); KA.rebuildVoiceSelectors();
    KA.closePreset();
    KA.setPreviewNote('নির্বাচিত কণ্ঠের নমস্কার প্রিভিউ শুনুন', '');
    return true;
  };

  KA.applyBackupFromText = function (text) {
    var note = KA.$('backupNote');
    note.className = 'note'; note.textContent = '';
    try {
      /* validate first without touching state, so a bad backup never half-applies */
      var probe;
      try { probe = JSON.parse(String(text || '').trim()); }
      catch (e) { throw new Error('ব্যাকআপ JSON পড়া গেল না — নিয়ম মেনে কপি করেছেন কি না দেখুন।'); }
      if (!probe || typeof probe !== 'object' || Array.isArray(probe)) throw new Error('ব্যাকআপ ডেটা ঠিক নেই।');
      if (!window.confirm('রিস্টোর করলে বর্তমান Fish কী, প্রিসেট, উচ্চারণ অভিধান ও কিছু সেটিংস বদলে যাবে। চালিয়ে যাবেন?')) return;
      KA.restoreBackupText(text);
      note.className = 'note good'; note.textContent = '✓ রিস্টোর সম্পন্ন হয়েছে';
      KA.toast('✓ ব্যাকআপ রিস্টোর হয়েছে', 'good');
    } catch (e) {
      note.className = 'note bad'; note.textContent = '⚠️ ' + KA.errText(e);
    }
  };

  /* ------------------------------------------------------------ engine banner */
  KA.setEngineUi = function (state, title, note) {
    KA.$('engineDot').className = 'dot ' + (state || '');
    KA.$('engineText').textContent = title;
    if (note !== undefined) KA.$('engineNote').textContent = note;
  };

  KA.checkEngine = async function () {
    var btn = KA.$('engineRecheck');
    btn.disabled = true;
    KA.setEngineUi('wait', 'ফ্রি ভয়েস ইঞ্জিন যাচাই হচ্ছে…');
    var ok = false;
    try { await TTS.relayStatus(); ok = true; } catch (e) {}
    KA.engineOk = ok;
    if (ok) {
      KA.setEngineUi('ok', 'ফ্রি নিউরাল ভয়েস প্রস্তুত — ' + KA.bnNum(KAV.VOICES.length) + 'টি Indian & Hindu কণ্ঠ (কোনো কী লাগে না)',
        'ভয়েস তৈরি হতে ইন্টারনেট লাগে। ফ্রি কণ্ঠগুলো পাবলিক Edge-TTS রিলে (Hugging Face Space) দিয়ে চলে — রিলে ব্যস্ত থাকলে একটু পরে আবার চেষ্টা করুন; চাইলে নিজের Fish Audio কী-ও ব্যবহার করতে পারেন। মিউজিক মিক্স ও Studio Clear সম্পূর্ণ ব্রাউজারেই হয়।');
    } else {
      KA.setEngineUi('bad', 'ফ্রি ভয়েস রিলে এখন সাড়া দিচ্ছে না',
        'কিছুক্ষণ পরে “আবার যাচাই” চাপুন, অথবা 🐟 Fish Audio অংশে নিজের API কী দিয়ে ভয়েস তৈরি করুন। মিউজিক মিক্স ও Clear ইন্টারনেট ছাড়াই কাজ করে।');
    }
    btn.disabled = false;
  };
})();
