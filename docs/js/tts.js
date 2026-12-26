/* Krittika Voice Studio — Web Edition
 * tts.js : speech engines that work straight from a browser (CORS friendly).
 *   1) Free Edge neural voices through the public innoai Edge-TTS Hugging Face Space
 *   2) Fish Audio with the user's own API key + Voice Model (optional)
 */
(function () {
  'use strict';
  var KAV = (window.KAV = window.KAV || {});
  var RELAY = 'https://innoai-edge-tts-text-to-speech.hf.space';
  var FISH = 'https://api.fish.audio';
  var FISH_MODEL_HEADER = 's3-pro-free';
  var CANCELLED = '__CANCELLED__';

  function sleep(ms) { return new Promise(function (r) { setTimeout(r, ms); }); }
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }

  /* Keep one AbortController alive for the whole operation (request + body). */
  function withCtrl(timeoutMs, outer, fn) {
    var ctrl = new AbortController(), timedOut = false;
    var timer = setTimeout(function () { timedOut = true; try { ctrl.abort(); } catch (e) {} }, timeoutMs);
    var onOuter = function () { try { ctrl.abort(); } catch (e) {} };
    if (outer) {
      if (outer.aborted) onOuter();
      else outer.addEventListener('abort', onOuter, { once: true });
    }
    return Promise.resolve().then(function () { return fn(ctrl.signal); }).catch(function (e) {
      if (outer && outer.aborted) throw new Error(CANCELLED);
      if (timedOut) throw new Error('__TIMEOUT__');
      throw e;
    }).finally(function () {
      clearTimeout(timer);
      if (outer) outer.removeEventListener('abort', onOuter);
    });
  }

  /* ------------------------------------------------------------ SSE + relay */
  function parseSSE(raw, includeLast) {
    if (raw.indexOf('event:') === -1) return null;
    var blocks = raw.split(/\r?\n\r?\n/);
    var n = blocks.length - (includeLast ? 0 : 1), found = null;
    for (var i = 0; i < n; i++) {
      var lines = blocks[i].split(/\r?\n/), ev = null, data = [];
      for (var j = 0; j < lines.length; j++) {
        var L = lines[j];
        if (L.indexOf('event:') === 0) ev = L.slice(6).trim();
        else if (L.indexOf('data:') === 0) data.push(L.slice(5).trim());
      }
      if (ev === 'complete' || ev === 'error') found = { event: ev, data: data.join('\n') };
    }
    return found;
  }

  function relayWarnText(w) {
    w = String(w || '').trim();
    if (/enter text/i.test(w)) return 'লেখা খালি আছে।';
    return 'রিল: ' + (w || 'ভয়েস তৈরি করা গেল না');
  }

  function relayErrText(e) {
    var m = e && e.message ? e.message : String(e || '');
    if (m === '__TIMEOUT__') return 'সময় শেষ';
    if (/Failed to fetch|NetworkError|Load failed/i.test(m)) return 'নেটওয়ার্ক সমস্যা';
    return m || 'অজানা সমস্যা';
  }

  async function relayAttempt(args, outer) {
    /* 1) queue the job */
    var eventId = await withCtrl(30000, outer, async function (sig) {
      var res = await fetch(RELAY + '/gradio_api/call/tts_interface', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ data: [args.text, args.relayLabel, args.rate, args.pitch] }), signal: sig
      });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var j = null;
      try { j = await res.json(); } catch (e) {}
      if (!j || !j.event_id) throw new Error('রিলের উত্তর বোঝা গেল না');
      return j.event_id;
    });

    /* 2) wait for the result (SSE) */
    var ev = await withCtrl(200000, outer, async function (sig) {
      var res = await fetch(RELAY + '/gradio_api/call/tts_interface/' + encodeURIComponent(eventId),
        { headers: { 'Accept': 'text/event-stream' }, signal: sig });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var raw = '';
      if (res.body && res.body.getReader) {
        var reader = res.body.getReader(), dec = new TextDecoder();
        while (true) {
          var r = await reader.read();
          if (r.done) break;
          raw += dec.decode(r.value, { stream: true });
          var done = parseSSE(raw, false);
          if (done) { try { reader.cancel(); } catch (e) {} return done; }
        }
        raw += dec.decode();
      } else {
        raw = await res.text();
      }
      var all = parseSSE(raw, true);
      if (!all) throw new Error('রিল সময়মতো উত্তর দেয়নি');
      return all;
    });

    if (ev.event === 'error') throw new Error('ভয়েস তৈরি ব্যর্থ হয়েছে');
    var data = null;
    try { data = JSON.parse(ev.data); } catch (e) { throw new Error('রিলের উত্তর বোঝা গেল না'); }
    var audio = Array.isArray(data) ? data[0] : null;
    var warn = (Array.isArray(data) && data[1] && data[1].visible) ? String(data[1].value || '') : '';
    if (!audio || !audio.url) throw new Error(warn ? relayWarnText(warn) : 'রিল কোনো অডিও দেয়নি');

    /* 3) download the MP3 */
    return await withCtrl(90000, outer, async function (sig) {
      var r2 = await fetch(audio.url, { signal: sig });
      if (!r2.ok) throw new Error('অডিও ফাইল আনা যায়নি (HTTP ' + r2.status + ')');
      var bytes = new Uint8Array(await r2.arrayBuffer());
      if (bytes.length < 500) throw new Error('রিল খালি অডিও পাঠিয়েছে');
      var id3 = bytes.length >= 3 && bytes[0] === 0x49 && bytes[1] === 0x44 && bytes[2] === 0x33;
      var frm = bytes.length >= 2 && bytes[0] === 0xFF && (bytes[1] === 0xFB || bytes[1] === 0xF3 || bytes[1] === 0xF2);
      if (!id3 && !frm) throw new Error('রিল বৈধ MP3 দেয়নি');
      return bytes;
    });
  }

  async function synthRelay(opts, outer) {
    var text = KAV.cleanText(opts && opts.text);
    if (!text) throw new Error('এই অংশে পাঠানোর মতো কোনো লেখা নেই।');
    var args = {
      text: text,
      relayLabel: String(opts.relayLabel || ''),
      rate: clamp(Math.round(Number(opts.rate) || 0), -50, 50),
      pitch: clamp(Math.round(Number(opts.pitch) || 0), -20, 20)
    };
    if (!args.relayLabel) throw new Error('এই ভয়েসটি ফ্রি ইঞ্জিনে নেই — অন্য কণ্ঠ বাছুন।');
    var lastErr = null;
    for (var attempt = 0; attempt < 2; attempt++) {
      if (outer && outer.aborted) throw new Error(CANCELLED);
      try { return await relayAttempt(args, outer); }
      catch (e) {
        if (e && e.message === CANCELLED) throw e;
        lastErr = e;
        var m = String((e && e.message) || '');
        if (/^HTTP 4/.test(m) && m !== 'HTTP 429') break;   /* no point retrying a client error */
        if (attempt === 0) await sleep(1500);
      }
    }
    throw new Error('ফ্রি ভয়েস রিলে সাড়া দিচ্ছে না — একটু পরে আবার চেষ্টা করুন, অথবা Fish Audio কী ব্যবহার করুন। (' +
      relayErrText(lastErr) + ')');
  }

  async function relayStatus() {
    await withCtrl(20000, null, async function (sig) {
      var res = await fetch(RELAY + '/gradio_api/info', { signal: sig });
      if (!res.ok) throw new Error('HTTP ' + res.status);
      var j = null;
      try { j = await res.json(); } catch (e) {}
      if (!j || !j.named_endpoints || !j.named_endpoints['/tts_interface']) throw new Error('ইঞ্জিন পাওয়া যায়নি');
      return true;
    });
    return true;
  }

  /* ------------------------------------------------------------ Fish Audio */
  function fishErrText(status, detail) {
    if (status === 401) return 'Fish Audio কী প্রত্যাখ্যান করেছে (401) — কী সঠিক ও সক্রিয় কি না দেখুন।';
    if (status === 402) return 'Fish Audio-তে ব্যালেন্স/ক্রেডিট শেষ (402)।';
    if (status === 403) return 'Fish Audio অনুমতি দেয়নি (403) — কী-তে tts:write অনুমতি আছে কি না দেখুন।';
    if (status === 429) return 'Fish Audio-র ব্যবহারসীমা শেষ (429) — কিছুক্ষণ পরে চেষ্টা করুন।';
    if (status === 400) return 'Fish Audio অনুরোধ গ্রহণ করেনি (400)' + (detail ? ': ' + detail.slice(0, 140) : '');
    return 'Fish Audio সমস্যা (HTTP ' + status + ')' + (detail ? ': ' + detail.slice(0, 140) : '');
  }

  async function fishTTS(opts, outer) {
    var key = String((opts && opts.key) || '').trim();
    if (!key) throw new Error('Fish Audio API Key সেভ করা নেই — Fish Audio অংশে কী সেভ করুন।');
    var text = KAV.cleanText(opts.text);
    if (!text) throw new Error('এই অংশে পাঠানোর মতো কোনো লেখা নেই।');
    var tag = (KAV.FISH_TAGS && KAV.FISH_TAGS[opts.emotion]) || '';
    if (tag) text = tag + ' ' + text;
    var payload = {
      text: text, format: 'mp3', mp3_bitrate: 128, normalize: true, latency: 'normal',
      prosody: { speed: clamp(Number(opts.speed) || 1, 0.5, 2.0) }
    };
    var ref = String(opts.modelId || '').trim().toLowerCase();
    if (ref) payload.reference_id = ref;
    return await withCtrl(180000, outer || null, async function (sig) {
      var res;
      try {
        res = await fetch(FISH + '/v1/tts', {
          method: 'POST',
          headers: { 'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json', 'model': FISH_MODEL_HEADER },
          body: JSON.stringify(payload), signal: sig
        });
      } catch (e) {
        if (sig.aborted) throw e;
        throw new Error('Fish Audio-তে পৌঁছানো যাচ্ছে না — ইন্টারনেট দেখুন।');
      }
      if (!res.ok) {
        var detail = '';
        try { detail = (await res.text()).slice(0, 200); } catch (e) {}
        throw new Error(fishErrText(res.status, detail));
      }
      var bytes = new Uint8Array(await res.arrayBuffer());
      if (bytes.length < 500) throw new Error('Fish Audio কোনো অডিও দেয়নি — কী বা ফ্রি লিমিট দেখুন।');
      return bytes;
    });
  }

  async function fishCheck(key, outer) {
    key = String(key || '').trim();
    if (!key) throw new Error('আগে Fish API Key লিখুন বা সেভ করুন।');
    var info = await withCtrl(20000, outer || null, async function (sig) {
      var res;
      try {
        res = await fetch(FISH + '/apikey/self', { headers: { 'Authorization': 'Bearer ' + key }, signal: sig });
      } catch (e) {
        if (sig.aborted) throw e;
        throw new Error('Fish Audio-তে পৌঁছানো যাচ্ছে না — ইন্টারনেট দেখুন।');
      }
      if (res.status === 401) throw new Error('কী প্রত্যাখ্যাত — কী সঠিক বা মেয়াদোত্তীর্ণ কি না দেখুন।');
      if (res.status === 403) throw new Error('Fish Audio অ্যাক্সেস দেয়নি।');
      if (res.status === 429) throw new Error('অনেক বেশি অনুরোধ — কিছুক্ষণ পরে চেষ্টা করুন।');
      if (!res.ok) throw new Error('Fish Audio HTTP ' + res.status);
      return res.json();
    });
    var scopes = info && info.effective_scopes;
    if (!Array.isArray(scopes)) throw new Error('কী-র অনুমতি নিশ্চিত করা গেল না।');
    var rem = info.spend_remaining_usd;
    var limited = rem !== null && rem !== undefined && Number(rem) <= 0;
    return { tts: scopes.indexOf('tts:write') !== -1, limited: limited, remaining: rem };
  }

  KAV.TTS = {
    RELAY: RELAY, FISH: FISH, CANCELLED: CANCELLED,
    synthRelay: synthRelay, relayStatus: relayStatus,
    fishTTS: fishTTS, fishCheck: fishCheck,
    relayErrText: relayErrText, parseSSE: parseSSE
  };
})();
