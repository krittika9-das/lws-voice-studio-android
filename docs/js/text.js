/* Krittika Voice Studio — Web Edition
 * text.js : pure text logic — pauses, chunking, pronunciation, dialogue parsing, SRT.
 * (Ported from the Android app's studio.py / features.py; no DOM dependencies.)
 */
(function () {
  'use strict';
  var KAV = (window.KAV = window.KAV || {});
  var clampInt = KAV.clampInt;

  var PAUSE_RE = /\[pause=(\d+)\]/gi;
  var MAX_PAUSE_MS = 10000;

  /* "[pause=500]" → [{text, pause}]  — a pause with no text before it is dropped,
     pauses right after another pause are added to the previous segment. */
  KAV.splitSegments = function (text) {
    text = String(text == null ? '' : text);
    var segs = [], last = 0, m;
    PAUSE_RE.lastIndex = 0;
    while ((m = PAUSE_RE.exec(text))) {
      var t = text.slice(last, m.index).trim();
      var pause = parseInt(m[1], 10) || 0;
      if (t) segs.push({ text: t, pause: pause });
      else if (pause && segs.length) segs[segs.length - 1].pause += pause;
      last = m.index + m[0].length;
    }
    var tail = text.slice(last).trim();
    if (tail) segs.push({ text: tail, pause: 0 });
    for (var i = 0; i < segs.length; i++) segs[i].pause = Math.min(MAX_PAUSE_MS, Math.max(0, segs[i].pause));
    return segs;
  };

  function sentencesOf(flat) {
    return flat.replace(/([.!?।])\s+/g, '$1\u0001').split('\u0001')
      .map(function (s) { return s.trim(); }).filter(Boolean);
  }

  /* Split a text into TTS-safe chunks (ported from studio.split_chunks). */
  KAV.splitChunks = function (text, limit) {
    limit = limit || 450;
    text = String(text == null ? '' : text).replace(/[ \t]+/g, ' ').trim();
    if (!text) return [];
    var paras = text.split(/\n\s*\n/).map(function (p) { return p.trim(); }).filter(Boolean);
    var sentences = [];
    for (var i = 0; i < paras.length; i++) {
      var flat = paras[i].replace(/\s*\n\s*/g, ' ');
      sentences = sentences.concat(sentencesOf(flat));
    }
    var chunks = [], cur = '';
    for (var si = 0; si < sentences.length; si++) {
      var s = sentences[si];
      while (s.length > limit) {
        var cut = s.lastIndexOf(',', limit - 1);
        if (!(cut > 60)) cut = s.lastIndexOf(' ', limit - 1);
        if (cut <= 0) cut = limit - 1;
        var piece = s.slice(0, cut + 1).trim();
        s = s.slice(cut + 1).trim();
        if (cur && cur.length + piece.length + 1 > limit) { chunks.push(cur); cur = piece; }
        else cur = cur ? (cur + ' ' + piece).trim() : piece;
      }
      if (cur && cur.length + s.length + 1 > limit) { chunks.push(cur); cur = s; }
      else cur = cur ? (cur + ' ' + s).trim() : s;
    }
    if (cur) chunks.push(cur);
    return chunks;
  };

  /* Pronunciation dictionary — applied ONLY to the text sent to TTS.
     Whole-word, case-insensitive, longest entries first. */
  function escRe(s) { return String(s).replace(/[.*+?^${}()|[\]\\]/g, '\\$&'); }
  var WORDISH = /[\p{L}\p{N}\p{M}_]/u;
  KAV.applyPron = function (text, items) {
    if (!items || !items.length || !text) return text;
    var sorted = items.slice().sort(function (a, b) { return b.from.length - a.from.length; });
    for (var i = 0; i < sorted.length; i++) {
      (function (it) {
        var re;
        try { re = new RegExp(escRe(it.from), 'gi'); } catch (e) { return; }
        text = text.replace(re, function (m, offset, str) {
          var before = offset > 0 ? Array.from(str.slice(0, offset)).pop() : '';
          var after = offset + m.length < str.length ? Array.from(str.slice(offset + m.length))[0] : '';
          if ((before && WORDISH.test(before)) || (after && WORDISH.test(after))) return m;
          return it.to;
        });
      })(sorted[i]);
    }
    return text;
  };

  /* Prosody = global sliders + emotion offsets (same table as the app). */
  KAV.prosody = function (rate, pitch, emotion) {
    var e = KAV.EMOTIONS[emotion] || KAV.EMOTIONS.Normal;
    return {
      rate: Math.max(-50, Math.min(100, (Number(rate) || 0) + e[0])),
      pitch: Math.max(-50, Math.min(50, (Number(pitch) || 0) + e[1])),
      volume: Math.max(-50, Math.min(50, e[2]))
    };
  };

  /* Per-voice preset override (dialogue mode). */
  KAV.presetOverride = function (voiceId, presets, rate, pitch, emotion) {
    var p = presets && presets[voiceId];
    if (p && (p.rate || p.pitch || p.emotion)) {
      return {
        rate: clampInt(p.rate, -50, 50, 0),
        pitch: clampInt(p.pitch, -20, 20, 0),
        emotion: (p.emotion && KAV.EMOTIONS[p.emotion]) ? p.emotion : emotion
      };
    }
    return { rate: rate, pitch: pitch, emotion: emotion };
  };

  /* Dialogue parser — S1../Speaker N tags, direct voice names, unknown one-word
     names take the next free speaker slot, untagged lines continue the previous
     speaker.  Returns [{voice, label, text}] (ported from features._dialogue_blocks). */
  KAV.parseDialogue = function (script, speakers, lookup) {
    var SLOT = /^\s*(?:S\s*([1-9][0-9]?)|Speaker\s*([1-9][0-9]?))\s*[:：]\s*(.*)$/i;
    var NAME = /^\s*([\p{L}\p{N}\p{M}_][\p{L}\p{N}\p{M}_ .\-]{0,31}?)\s*[:：]\s*(.*)$/u;
    var LETTER = /\p{L}/u;
    function lower(s) { return String(s).toLocaleLowerCase(); }
    speakers = speakers || {};
    var slots = Object.keys(speakers).filter(function (k) { return KAV.SLOT_RE.test(k) && speakers[k]; })
      .sort(function (a, b) { return KAV.slotNum(a) - KAV.slotNum(b); });
    var names = new Map();
    slots.forEach(function (slot) {
      var v = speakers[slot];
      var lab = lookup.labelOf(v) || slot;
      var k = lower(lab);
      if (!names.has(k)) names.set(k, { voice: v, label: lab });
    });
    (lookup.voices || []).forEach(function (v) {
      if (!v.base) return;
      var k = lower(v.base);
      if (!names.has(k)) names.set(k, { voice: v.id, label: v.base });
    });
    var defaultSlot = slots[0] || 'S1';
    var defaultVoice = speakers[defaultSlot] || lookup.defaultVoice;
    var cur = { voice: defaultVoice, label: lookup.labelOf(defaultVoice) || defaultSlot };
    var unknown = new Map(), unknownCount = 0, blocks = [];
    function push(voice, label, text) { if (text) blocks.push({ voice: voice, label: label, text: text }); }

    var lines = String(script == null ? '' : script).split('\n');
    for (var li = 0; li < lines.length; li++) {
      var s = lines[li].trim();
      if (!s) continue;
      var m = SLOT.exec(s);
      if (m) {
        var slot = 'S' + (m[1] || m[2]);
        var rest = (m[3] || '').trim();
        var voice = speakers[slot] || lookup.defaultVoice;
        cur = { voice: voice, label: lookup.labelOf(voice) || slot };
        if (rest) push(cur.voice, cur.label, rest);
        continue;
      }
      m = NAME.exec(s);
      if (m && LETTER.test(m[1])) {
        var nm = m[1].trim(), rest2 = (m[2] || '').trim();
        var key = lower(nm);
        var hit = names.get(key);
        if (hit) {
          cur = { voice: hit.voice, label: hit.label };
          if (rest2) push(cur.voice, cur.label, rest2);
          continue;
        }
        if (!/\s/.test(nm) && nm.indexOf('.') === -1 && nm.indexOf('-') === -1) {
          if (!unknown.has(key)) {
            var voice2 = defaultVoice;
            if (slots.length) {
              var slot2 = slots[unknownCount % slots.length];
              voice2 = speakers[slot2] || lookup.defaultVoice;
            }
            unknown.set(key, { voice: voice2, label: nm });
            unknownCount++;
          }
          cur = unknown.get(key);
          if (rest2) push(cur.voice, cur.label, rest2);
          continue;
        }
      }
      push(cur.voice, cur.label, s);
    }
    var merged = [];
    for (var bi = 0; bi < blocks.length; bi++) {
      var b = blocks[bi], last = merged[merged.length - 1];
      if (last && last.voice === b.voice && last.label === b.label) last.text += ' ' + b.text;
      else merged.push({ voice: b.voice, label: b.label, text: b.text });
    }
    return merged;
  };

  /* ------------------------------------------------------------ SRT */
  KAV.srtTime = function (sec) {
    var ms = Math.max(0, Math.round((Number(sec) || 0) * 1000));
    var h = Math.floor(ms / 3600000); ms -= h * 3600000;
    var m = Math.floor(ms / 60000); ms -= m * 60000;
    var s = Math.floor(ms / 1000); ms -= s * 1000;
    function p2(n, w) { var x = String(n); while (x.length < (w || 2)) x = '0' + x; return x; }
    return p2(h) + ':' + p2(m) + ':' + p2(s) + ',' + p2(ms, 3);
  };

  KAV.buildSrt = function (entries) {
    var out = [];
    for (var i = 0; i < entries.length; i++) {
      var e = entries[i];
      var txt = String(e.text || '').replace(/\s*\n\s*/g, ' ').trim();
      out.push((i + 1) + '\n' + KAV.srtTime(e.start) + ' --> ' + KAV.srtTime(e.end) + '\n' + txt + '\n');
    }
    return out.join('\n');
  };

  /* A readable default history title from the script. */
  KAV.titleFromScript = function (script, fallback) {
    var lines = String(script || '').split('\n');
    for (var i = 0; i < lines.length; i++) {
      var s = lines[i].trim();
      if (!s) continue;
      s = s.replace(/^(?:S\s*\d+|Speaker\s*\d+|[\p{L}\p{N}\p{M}_][\p{L}\p{N}\p{M}_ .\-]{0,31})\s*[:：]\s*/iu, '');
      s = s.replace(/\[pause=\d+\]/gi, ' ').replace(/\s+/g, ' ').trim();
      if (s) return s.length > 48 ? s.slice(0, 47).trim() + '…' : s;
    }
    return fallback || 'Krittika Voice';
  };
})();
