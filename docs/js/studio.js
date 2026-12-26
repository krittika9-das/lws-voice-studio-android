/* Krittika Voice Studio — Web Edition
 * studio.js (part 2) : generation pipeline, history, result, downloads, share, init.
 */
(function () {
  'use strict';
  var KAV = window.KAV, TTS = KAV.TTS, AU = KAV.Audio, Store = KAV.Store, KA = window.KA;
  var $ = KA.$, S = KA.S;

  /* ------------------------------------------------------------ progress */
  function setProgress(pct, msg) {
    pct = Math.max(0, Math.min(100, pct));
    var r = Math.round(pct);
    $('progressBar').style.width = pct + '%';
    $('progressBarWrap').setAttribute('aria-valuenow', String(r));
    $('progressPct').textContent = KA.bnNum(r) + '%';
    if (msg !== undefined) $('genStatus').textContent = msg;
  }
  function showGenError(msg) {
    var el = $('genError');
    el.textContent = '⚠️ ' + msg; el.hidden = false;
    $('progressWrap').hidden = true;
    try { el.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {}
  }
  function hideGenError() { $('genError').hidden = true; $('genError').textContent = ''; }

  /* ------------------------------------------------------------ silence (fast path) */
  async function getSilence(ms) {
    var opts = [500, 1000, 2000, 3000], best = opts[0], i;
    for (i = 1; i < opts.length; i++) if (Math.abs(opts[i] - ms) < Math.abs(best - ms)) best = opts[i];
    if (!KA.silenceCache[best]) {
      var res = await fetch('assets/silence_' + best + '.mp3');
      if (!res.ok) throw new Error('সাইলেন্স ফাইল আনা যায়নি (HTTP ' + res.status + ')');
      KA.silenceCache[best] = { bytes: new Uint8Array(await res.arrayBuffer()), dur: best / 1000 };
    }
    return KA.silenceCache[best];
  }

  /* ------------------------------------------------------------ plan */
  function buildPlan(script, mode) {
    var blocks;
    if (mode === 'single') blocks = [{ voice: S.voice, label: '', text: script }];
    else blocks = KAV.parseDialogue(script, S.speakers, KA.lookupForParser());
    if (!blocks.length) throw new Error('স্ক্রিপ্টে কোনো কথা পাওয়া যায়নি — কিছু লিখুন।');
    var items = [], bi;
    for (bi = 0; bi < blocks.length; bi++) {
      var b = blocks[bi], isFish = b.voice === 'fish:custom';
      if (!KA.getVoice(b.voice)) throw new Error('নির্বাচিত কণ্ঠটি এখন পাওয়া যাচ্ছে না — আবার বেছে নিন।');
      if (isFish && !S.fishKey) throw new Error('Fish Audio কণ্ঠ ব্যবহার করতে আগে API Key সেভ করুন।');
      var base = (mode === 'dialogue')
        ? KAV.presetOverride(b.voice, S.presets, S.rate, S.pitch, S.emotion)
        : { rate: S.rate, pitch: S.pitch, emotion: S.emotion };
      var pr = KAV.prosody(base.rate, base.pitch, base.emotion);
      var limit = isFish ? 600 : 450, prefix = b.label ? b.label + ': ' : '';
      var segs = KAV.splitSegments(b.text);
      for (var si = 0; si < segs.length; si++) {
        var seg = segs[si], chunks = KAV.splitChunks(seg.text, limit);
        for (var ci = 0; ci < chunks.length; ci++) {
          var ch = chunks[ci];
          items.push({
            type: 'chunk', voice: b.voice, isFish: isFish,
            ttsText: KAV.applyPron(ch, S.pron), srtText: prefix + ch,
            rate: pr.rate, pitch: pr.pitch, volume: isFish ? 0 : pr.volume, emotion: base.emotion
          });
        }
        if (seg.pause && !isFish) items.push({ type: 'pause', ms: seg.pause });
      }
      if (mode === 'dialogue' && bi < blocks.length - 1) items.push({ type: 'pause', ms: 500 });
    }
    items = items.filter(function (it) { return it.type !== 'chunk' || KAV.cleanText(it.ttsText); });
    if (!items.some(function (it) { return it.type === 'chunk'; }))
      throw new Error('স্ক্রিপ্টে পাঠানোর মতো কোনো লেখা পাওয়া যায়নি।');
    return { items: items, blocks: blocks };
  }

  function describeVoices(plan, mode) {
    var labels = [];
    plan.blocks.forEach(function (b) {
      var l = KA.labelOf(b.voice) || 'ভয়েস';
      if (labels.indexOf(l) < 0) labels.push(l);
    });
    if (mode === 'single') return (labels[0] ? labels[0] + ' · এক কণ্ঠ' : 'এক কণ্ঠ');
    return KA.bnNum(labels.length) + ' স্পিকার · ' + labels.join(', ');
  }

  /* ------------------------------------------------------------ fast path (no re-encode) */
  async function fastPath(items, signal, progress) {
    var parts = [], entries = [], off = 0, i;
    progress(0.1, 'অডিও জোড়া লাগানো হচ্ছে…');
    for (i = 0; i < items.length; i++) {
      if (signal && signal.aborted) throw new Error(TTS.CANCELLED);
      var it = items[i];
      if (it.type === 'chunk') {
        parts.push(it.bytes);
        var dur = it.bytes.length / 6000;   /* Edge MP3 = 24 kHz mono 48 kbps → 6000 bytes/s */
        entries.push({ start: off, end: off + dur, text: it.srtText });
        off += dur;
      } else {
        var sil = await getSilence(it.ms);
        parts.push(sil.bytes); off += sil.dur;
      }
    }
    if (!parts.length) throw new Error('কোনো অডিও তৈরি হয়নি।');
    progress(1, 'MP3 প্রস্তুত হচ্ছে…');
    return { mp3: AU.concatBytes(parts), entries: entries, duration: off };
  }

  /* ------------------------------------------------------------ processed path (Clear / BGM / volume) */
  function tick(ms) { return new Promise(function (r) { setTimeout(r, ms || 20); }); }

  async function processedPath(items, opts, signal, progress) {
    var chunks = items.filter(function (it) { return it.type === 'chunk'; });
    var totalC = chunks.length, i;
    for (i = 0; i < chunks.length; i++) {
      if (signal.aborted) throw new Error(TTS.CANCELLED);
      progress(0.02 + (i / totalC) * 0.30, 'অডিও ডিকোড হচ্ছে ' + KA.bnNum(i + 1) + '/' + KA.bnNum(totalC) + '…');
      chunks[i].pcm = await AU.decodeVoiceMono(chunks[i].bytes);
      chunks[i].bytes = null;
    }
    var total = 0;
    items.forEach(function (it) { total += (it.type === 'chunk') ? it.pcm.length : Math.round(it.ms * AU.SR / 1000); });
    if (!total) throw new Error('কোনো অডিও তৈরি হয়নি।');
    var mono = new Float32Array(total), entries = [], pos = 0, off = 0, k;
    for (k = 0; k < items.length; k++) {
      var it = items[k];
      if (it.type === 'chunk') {
        var pcm = it.pcm, gain = 1 + (it.volume || 0) / 100, j;
        for (j = 0; j < pcm.length; j++) mono[pos + j] = pcm[j] * gain;
        var dur = pcm.length / AU.SR;
        entries.push({ start: off, end: off + dur, text: it.srtText });
        pos += pcm.length; off += dur; it.pcm = null;
      } else {
        var n = Math.round(it.ms * AU.SR / 1000);
        pos += n; off += n / AU.SR;
      }
    }
    if (signal.aborted) throw new Error(TTS.CANCELLED);
    progress(0.36, 'ডিকোড সম্পন্ন');
    var music = null;
    if (opts.bgmKey !== 'none') {
      progress(0.40, 'মিউজিক আনা হচ্ছে…');
      var mab = await KA.getMusicArrayBuffer(opts.bgmKey);
      var cacheKey = opts.bgmKey + ':' + (opts.bgmKey === 'upload:custom' ? (KA.customMusicMeta ? KA.customMusicMeta.size + ':' + KA.customMusicMeta.name : '') : '');
      if (KA.musicCache.key !== cacheKey || !KA.musicCache.pcm) {
        progress(0.44, 'মিউজিক ডিকোড হচ্ছে…');
        KA.musicCache.pcm = await AU.decodeStereo(mab.slice(0));
        KA.musicCache.key = cacheKey;
      }
      music = KA.musicCache.pcm;
      if (!music || !music.length) throw new Error('মিউজিক ডিকোড করা গেল না — অন্য ফাইল ব্যবহার করুন।');
    }
    if (signal.aborted) throw new Error(TTS.CANCELLED);
    progress(0.52, (opts.clean ? '✨ Studio Clear' : 'প্রসেসিং') + (music ? ' ও মিক্স চলছে…' : ' চলছে…'));
    await tick(30);
    var mixed = AU.mixProcessed({ voiceMono: mono, music: music, clean: opts.clean, bgmVol: opts.bgmVol, duck: opts.duck });
    if (signal.aborted) throw new Error(TTS.CANCELLED);
    var kbps = (music || opts.clean) ? 160 : 128;
    progress(0.62, 'MP3 এনকোড হচ্ছে…');
    await tick(10);
    var mp3 = await AU.encodeMp3(mixed.L, mixed.R, kbps, function (p) {
      if (signal.aborted) throw new Error(TTS.CANCELLED);
      progress(0.62 + p * 0.38, 'MP3 এনকোড হচ্ছে… ' + KA.bnNum(Math.round(p * 100)) + '%');
    });
    if (signal.aborted) throw new Error(TTS.CANCELLED);
    return { mp3: mp3, entries: entries, duration: total / AU.SR, kbps: kbps };
  }

  /* ------------------------------------------------------------ result / downloads */
  function downloadBytes(data, filename, mime) {
    var blob = (data instanceof Blob) ? data : new Blob([data], { type: mime || 'application/octet-stream' });
    var url = URL.createObjectURL(blob);
    var a = document.createElement('a');
    a.href = url; a.download = filename; a.rel = 'noopener'; a.style.display = 'none';
    document.body.appendChild(a); a.click();
    setTimeout(function () { try { a.parentNode.removeChild(a); URL.revokeObjectURL(url); } catch (e) {} }, 60000);
  }
  function srtNameFor(rec) { return String(rec.filename || 'KrittikaVoice.mp3').replace(/\.mp3$/i, '') + '.srt'; }

  function bgmLabel(key) {
    if (key === 'builtin:bansuri') return 'বাঁশি';
    if (key === 'builtin:temple') return 'মন্দিরের ঘণ্টা';
    if (key === 'upload:custom') return 'নিজের মিউজিক';
    return '';
  }

  function showResult(rec, autoplay) {
    if (KA.currentUrl) { try { URL.revokeObjectURL(KA.currentUrl); } catch (e) {} KA.currentUrl = null; }
    KA.current = rec;
    KA.currentUrl = URL.createObjectURL(new Blob([rec.audio], { type: 'audio/mpeg' }));
    var au = $('audioOut'); au.src = KA.currentUrl; try { au.load(); } catch (e) {}
    $('resultBox').hidden = false;
    $('resultTitle').textContent = rec.title || '✨ আপনার অডিও তৈরি';
    var bits = [KAV.fmtTime(rec.duration || 0), KAV.fmtSize(rec.size || 0), rec.metaDesc || ''];
    var bl = bgmLabel(rec.bgm); if (bl) bits.push('🎵 ' + bl);
    if (rec.clean) bits.push('✨ Studio Clear');
    $('resultMeta').textContent = bits.filter(Boolean).join(' · ');
    var saved = $('resultSaved');
    if (rec.inHistory === false) { saved.textContent = '⚠️ হিস্ট্রিতে সেভ হয়নি'; saved.className = 'saved-badge warn'; }
    else { saved.textContent = '✓ হিস্ট্রিতে সেভ আছে'; saved.className = 'saved-badge'; }
    $('dlSrt').disabled = !rec.srt;
    if (autoplay) { try { var p = au.play(); if (p && p.catch) p.catch(function () {}); } catch (e) {} }
  }

  function clearResultBox() {
    KA.current = null;
    if (KA.currentUrl) { try { URL.revokeObjectURL(KA.currentUrl); } catch (e) {} KA.currentUrl = null; }
    var au = $('audioOut'); try { au.pause(); } catch (e) {}
    try { au.removeAttribute('src'); au.load(); } catch (e) {}
    $('resultBox').hidden = true;
  }

  async function shareRecord(rec) {
    if (!rec) return;
    var filename = rec.filename || 'KrittikaVoice.mp3', title = rec.title || 'Krittika Voice Studio';
    try {
      var file = new File([rec.audio], filename, { type: 'audio/mpeg' });
      if (navigator.share && navigator.canShare && navigator.canShare({ files: [file] })) {
        await navigator.share({ files: [file], title: title });
        return;
      }
    } catch (e) {
      if (e && e.name === 'AbortError') return;
    }
    downloadBytes(rec.audio, filename, 'audio/mpeg');
    KA.toast('এই ব্রাউজারে ফাইল শেয়ার সাপোর্ট নেই — MP3 ডাউনলোড হয়ে গেল, তারপর শেয়ার করুন।', 'warn');
  }

  /* ------------------------------------------------------------ history */
  async function loadHistory() {
    try { KA.historyItems = await Store.histAll(); } catch (e) { KA.historyItems = []; }
    $('histWarn').hidden = Store.persistent === true;
    renderHistory();
  }

  function renderHistory() {
    var list = $('histList'), html = '';
    KA.historyItems.forEach(function (it) {
      var meta = [KAV.fmtClock(it.created), KAV.fmtTime(it.duration || 0), KAV.fmtSize(it.size || 0), it.metaDesc || ''];
      var bl = bgmLabel(it.bgm); if (bl) meta.push('🎵 ' + bl);
      if (it.clean) meta.push('✨ Clear');
      html += '<div class="hist-item" data-id="' + KAV.esc(it.id) + '">' +
        '<div class="hist-main"><b class="hist-title">' + KAV.esc(it.title || 'Krittika Voice') + '</b>' +
        '<small>' + KAV.esc(meta.filter(Boolean).join(' · ')) + '</small></div>' +
        '<div class="hist-actions">' +
        '<button type="button" class="icon-btn" data-act="play" title="শুনুন" aria-label="শুনুন">▶️</button>' +
        '<button type="button" class="icon-btn" data-act="share" title="শেয়ার" aria-label="শেয়ার">📤</button>' +
        '<button type="button" class="icon-btn" data-act="mp3" title="MP3 ডাউনলোড" aria-label="MP3 ডাউনলোড">📥</button>' +
        '<button type="button" class="icon-btn" data-act="srt" title="SRT ডাউনলোড" aria-label="SRT ডাউনলোড"' + (it.srt ? '' : ' disabled') + '>📝</button>' +
        '<button type="button" class="icon-btn" data-act="rename" title="নাম বদলান" aria-label="নাম বদলান">✏️</button>' +
        '<button type="button" class="icon-btn danger" data-act="delete" title="মুছুন" aria-label="মুছুন">🗑️</button>' +
        '</div></div>';
    });
    list.innerHTML = html;
    $('histCount').textContent = KA.bnNum(KA.historyItems.length);
    $('histEmpty').hidden = KA.historyItems.length > 0;
  }

  async function saveToHistory(rec) {
    while (KA.historyItems.length >= KAV.HISTORY_MAX) {
      var old = KA.historyItems[KA.historyItems.length - 1];
      await Store.histDelete(old.id); KA.historyItems.pop();
    }
    try { await Store.histPut(rec); }
    catch (e) {
      if (!KAV.isQuota(e)) throw e;
      var n = Math.ceil(KA.historyItems.length / 2);
      for (var i = 0; i < n; i++) {
        var o = KA.historyItems.pop(); await Store.histDelete(o.id);
      }
      await Store.histPut(rec);   /* may throw quota again → caller marks the result unsaved */
    }
    KA.historyItems.unshift(rec);
    $('histWarn').hidden = Store.persistent === true;
    renderHistory();
    return rec;
  }

  async function onHistClick(ev) {
    var btn = ev.target.closest ? ev.target.closest('button[data-act]') : null; if (!btn) return;
    var row = btn.closest('.hist-item'); if (!row) return;
    var id = row.getAttribute('data-id'), act = btn.getAttribute('data-act');
    var rec = KA.historyItems.filter(function (r) { return r.id === id; })[0];
    if (!rec) rec = await Store.histGet(id);
    if (!rec) { KA.toast('আইটেমটি পাওয়া যায়নি।', 'bad'); await loadHistory(); return; }
    if (act === 'play') {
      showResult(rec, true);
      try { $('resultBox').scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {}
    } else if (act === 'share') {
      await shareRecord(rec);
    } else if (act === 'mp3') {
      downloadBytes(rec.audio, rec.filename || ('KrittikaVoice_' + KAV.timestamp(new Date(rec.created)) + '.mp3'), 'audio/mpeg');
      KA.toast('⬇️ MP3 ডাউনলোড শুরু হয়েছে');
    } else if (act === 'srt') {
      if (!rec.srt) { KA.toast('এই আইটেমে SRT নেই।', 'warn'); return; }
      downloadBytes(rec.srt, srtNameFor(rec), 'text/plain;charset=utf-8');
      KA.toast('⬇️ SRT ডাউনলোড শুরু হয়েছে');
    } else if (act === 'rename') {
      var nt = window.prompt('নতুন নাম লিখুন:', rec.title || '');
      if (nt === null) return;
      nt = String(nt).replace(/[\u0000-\u001f\u007f]/g, '').replace(/\s+/g, ' ').trim().slice(0, 80);
      if (!nt) { KA.toast('নাম খালি রাখা যাবে না।', 'warn'); return; }
      rec.title = nt;
      try { await Store.histPut(rec); } catch (e) { KA.toast('নাম সেভ করা গেল না — স্টোরেজে জায়গা নেই।', 'bad'); await loadHistory(); return; }
      if (KA.current && KA.current.id === rec.id) { KA.current.title = nt; $('resultTitle').textContent = nt; }
      renderHistory(); KA.toast('✓ নাম বদলানো হয়েছে', 'good');
    } else if (act === 'delete') {
      if (!window.confirm('“' + (rec.title || 'Krittika Voice') + '” হিস্ট্রি থেকে মুছবেন?')) return;
      await Store.histDelete(rec.id);
      KA.historyItems = KA.historyItems.filter(function (r) { return r.id !== rec.id; });
      if (KA.current && KA.current.id === rec.id) clearResultBox();
      renderHistory(); KA.toast('হিস্ট্রি থেকে মুছে ফেলা হয়েছে');
    }
  }

  /* ------------------------------------------------------------ generate */
  async function generate() {
    if (KA.busy) return;
    hideGenError();
    var script = $('script').value || '';
    if (!script.trim()) { showGenError('স্ক্রিপ্ট খালি আছে — আগে কিছু লিখুন।'); try { $('script').focus(); } catch (e) {} return; }
    if (script.length > KAV.CHAR_LIMIT) { showGenError('স্ক্রিপ্ট অনেক বড় (সর্বোচ্চ ২,০০,০০০ অক্ষর)।'); return; }
    var mode = S.mode, clean = !!S.clean, bgmKey = S.bgm, bgmVol = S.bgmVol, duck = !!S.duck;
    if (bgmKey === 'upload:custom' && !KA.customMusicMeta) { showGenError('আপলোড করা মিউজিক পাওয়া যায়নি — আবার আপলোড করুন, অথবা অন্য মিউজিক বাছুন।'); return; }
    var plan;
    try { plan = buildPlan(script, mode); } catch (e) { showGenError(KA.errText(e)); return; }

    KA.stopPreview(true); KA.stopBgmPreview();
    KA.busy = true; KA.genAbort = new AbortController();
    var signal = KA.genAbort.signal;
    $('generateBtn').disabled = true; $('generateBtn').textContent = '⏳ তৈরি হচ্ছে…';
    $('cancelBtn').hidden = false; $('cancelBtn').disabled = false; $('cancelBtn').textContent = '⏹ বাতিল করুন';
    $('progressWrap').hidden = false; $('resultBox').hidden = true;
    setProgress(0, 'প্রস্তুতি নেওয়া হচ্ছে…');
    var items = plan.items;
    var chunks = items.filter(function (it) { return it.type === 'chunk'; });
    var total = chunks.length;
    var needsProcess = clean || bgmKey !== 'none' || items.some(function (it) { return it.type === 'chunk' && (it.isFish || it.volume !== 0); });
    try {
      /* 1) synthesise every chunk (sequentially — gentle on the free relay & keeps order) */
      var done = 0, i;
      for (i = 0; i < items.length; i++) {
        var it = items[i];
        if (it.type !== 'chunk') continue;
        if (signal.aborted) throw new Error(TTS.CANCELLED);
        var label = KA.labelOf(it.voice) || 'ভয়েস';
        var span = needsProcess ? 70 : 95;
        setProgress((done / total) * span, 'ভয়েস তৈরি হচ্ছে ' + KA.bnNum(done + 1) + '/' + KA.bnNum(total) + ' · ' + label);
        if (it.isFish) {
          it.bytes = await TTS.fishTTS({ key: S.fishKey, modelId: S.fishModel, text: it.ttsText, speed: 1 + it.rate / 100, emotion: it.emotion }, signal);
        } else {
          var vobj = KA.voiceMap[it.voice];
          it.bytes = await TTS.synthRelay({ text: it.ttsText, relayLabel: vobj ? vobj.relay : '', rate: it.rate, pitch: it.pitch }, signal);
        }
        done++;
        setProgress((done / total) * span, 'ভয়েস তৈরি হয়েছে ' + KA.bnNum(done) + '/' + KA.bnNum(total));
        if (signal.aborted) throw new Error(TTS.CANCELLED);
      }

      /* 2) assemble / mix / encode */
      var out;
      if (!needsProcess) {
        out = await fastPath(items, signal, function (p, msg) { setProgress(95 + 5 * p, msg); });
      } else {
        out = await processedPath(items, { clean: clean, bgmKey: bgmKey, bgmVol: bgmVol, duck: duck }, signal,
          function (p, msg) { setProgress(72 + 28 * p, msg); });
      }
      if (signal.aborted) throw new Error(TTS.CANCELLED);

      /* 3) save to history + show */
      var srtText = KAV.buildSrt(out.entries);
      var created = Date.now(), base = 'KrittikaVoice_' + KAV.timestamp(new Date(created));
      var mp3 = out.mp3;
      var rec = {
        id: KAV.uid(), title: KAV.titleFromScript(script, 'Krittika Voice ' + KAV.fmtClock(created)), created: created,
        audio: mp3.buffer.slice(mp3.byteOffset, mp3.byteOffset + mp3.byteLength),
        srt: srtText, filename: base + '.mp3', duration: out.duration, size: mp3.length,
        metaDesc: describeVoices(plan, mode), bgm: bgmKey, clean: clean, inHistory: true
      };
      setProgress(100, '✓ তৈরি হয়েছে · ' + KAV.fmtTime(out.duration) + ' · ' + KAV.fmtSize(mp3.length));
      try {
        await saveToHistory(rec);
      } catch (e) {
        if (!(e && e.message === TTS.CANCELLED)) {
          rec.inHistory = false;
          KA.toast(KAV.isQuota(e) ? 'স্টোরেজ ভর্তি — হিস্ট্রিতে সেভ করা গেল না; ফল এখনই ডাউনলোড/শেয়ার করুন।' : 'হিস্ট্রিতে সেভ করা গেল না — ফল এখনই ডাউনলোড/শেয়ার করুন।', 'warn');
          try { await loadHistory(); } catch (e2) {}
        }
      }
      showResult(rec, false);
      KA.toast('🎉 ভয়েস তৈরি হয়েছে!', 'good');
      try { $('resultBox').scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {}
    } catch (e) {
      if (e && e.message === TTS.CANCELLED) {
        setProgress(0, 'বাতিল করা হয়েছে'); $('progressWrap').hidden = true;
        KA.toast('তৈরি করা বাতিল হয়েছে', 'warn');
      } else {
        showGenError(KA.errText(e));
      }
    } finally {
      KA.busy = false; KA.genAbort = null;
      $('generateBtn').disabled = false; $('generateBtn').textContent = '🎙️ ভয়েস তৈরি করুন';
      $('cancelBtn').hidden = true;
    }
  }

  function cancelGenerate() {
    if (!KA.busy || !KA.genAbort) return;
    $('cancelBtn').disabled = true; $('cancelBtn').textContent = '⏳ বাতিল হচ্ছে…';
    $('genStatus').textContent = 'বাতিল করা হচ্ছে…';
    try { KA.genAbort.abort(); } catch (e) {}
  }

  /* ------------------------------------------------------------ speaker add */
  function addSpeaker() {
    var keys = KA.sortedSpeakerKeys();
    if (keys.length >= KAV.SPEAKERS_MAX) return;
    var usedSlots = {}, usedVoices = {}, i;
    keys.forEach(function (k) { usedSlots[KAV.slotNum(k)] = 1; usedVoices[S.speakers[k]] = 1; });
    var n = 1; while (usedSlots[n] && n <= KAV.SPEAKERS_MAX) n++;
    if (n > KAV.SPEAKERS_MAX) return;
    var pick = null;
    for (i = 0; i < KAV.VOICES.length; i++) if (!usedVoices[KAV.VOICES[i].id]) { pick = KAV.VOICES[i]; break; }
    if (!pick) pick = KAV.VOICES[(n - 1) % KAV.VOICES.length];
    var slot = 'S' + n;
    S.speakers[slot] = pick.id; KA.previewVoiceId = pick.id; KA.persist(); KA.renderSpeakers();
    var row = $('speakers').querySelector('.spk-row[data-slot="' + slot + '"]');
    if (row) { try { row.scrollIntoView({ block: 'nearest', behavior: 'smooth' }); } catch (e) {} }
  }

  /* ------------------------------------------------------------ events */
  function bindEvents() {
    $('themeBtn').addEventListener('click', function () {
      S.theme = S.theme === 'night' ? 'saffron' : 'night'; KA.applyTheme(); KA.persist();
    });
    $('modeSingle').addEventListener('click', function () { KA.switchMode('single'); });
    $('modeDialogue').addEventListener('click', function () { KA.switchMode('dialogue'); });
    Array.prototype.forEach.call(document.querySelectorAll('[data-example]'), function (btn) {
      btn.addEventListener('click', function () {
        var ex = KAV.EXAMPLES[btn.getAttribute('data-example')]; if (!ex) return;
        var cur = ($('script').value || '').trim();
        if (cur && cur !== ex.trim() && !window.confirm('উদাহরণ বসালে বর্তমান লেখা বদলে যাবে। চালিয়ে যাবেন?')) return;
        KA.setScript(ex); KA.toast('উদাহরণ স্ক্রিপ্ট বসানো হয়েছে');
      });
    });
    $('script').addEventListener('input', KA.setOnScriptChanged);
    $('insertPause').addEventListener('click', function () {
      var ta = $('script'), s = ta.selectionStart || 0, e = ta.selectionEnd || 0, v = ta.value, ins = '[pause=500]';
      ta.value = v.slice(0, s) + ins + v.slice(e);
      var pos = s + ins.length; try { ta.focus(); ta.setSelectionRange(pos, pos); } catch (er) {}
      KA.setOnScriptChanged();
    });
    $('clearScript').addEventListener('click', function () {
      if (!(($('script').value) || '').trim()) return;
      if (!window.confirm('পুরো স্ক্রিপ্ট মুছে ফেলবেন?')) return;
      KA.setScript(''); try { $('script').focus(); } catch (e) {}
      KA.toast('স্ক্রিপ্ট খালি করা হয়েছে');
    });
    $('importBtn').addEventListener('click', function () { $('importFile').click(); });
    $('importFile').addEventListener('change', async function () {
      var inp = $('importFile'), f = inp.files && inp.files[0]; inp.value = '';
      if (!f) return;
      if (f.size > KAV.IMPORT_MAX) { KA.toast('ফাইলটি অনেক বড় — সর্বোচ্চ ৩০০ KB এর TXT/MD নিন।', 'bad'); return; }
      if (!(/\.(txt|md)$/i.test(f.name) || /^text\//i.test(f.type || ''))) { KA.toast('শুধু .txt বা .md ফাইল ইমপোর্ট করা যায়।', 'bad'); return; }
      var text;
      try { text = await f.text(); } catch (e) { KA.toast('ফাইলটি পড়া গেল না।', 'bad'); return; }
      text = String(text || '').replace(/^\ufeff/, '').replace(/\r\n?/g, '\n').trim();
      if (!text) { KA.toast('ফাইলটি খালি।', 'bad'); return; }
      if (text.length > KAV.CHAR_LIMIT) { KA.toast('ফাইলের লেখা অনেক বড় (সর্বচ্চ ২,০০,০০০ অক্ষর)।', 'bad'); return; }
      var cur = ($('script').value || '').trim();
      if (cur && cur !== text && !window.confirm('ইমপোর্ট করলে বর্তমান লেখা বদলে যাবে। চালিয়ে যাবেন?')) return;
      KA.setScript(text); KA.toast('✓ ' + f.name + ' থেকে স্ক্রিপ্ট আনা হয়েছে — ' + KA.bnNum(text.length) + ' অক্ষর', 'good');
    });
    $('voiceSel').addEventListener('change', function () {
      S.voice = $('voiceSel').value; KA.persist(); KA.renderVoiceInfo(); KA.stopPreview();
    });
    $('speakers').addEventListener('change', function (ev) {
      var sel = ev.target.closest ? ev.target.closest('select.spk-voice') : null; if (!sel) return;
      var slot = sel.getAttribute('data-slot'); if (!slot) return;
      S.speakers[slot] = sel.value; KA.previewVoiceId = sel.value; KA.persist();
      var row = sel.closest ? sel.closest('.spk-row') : null, pb = row ? row.querySelector('.preset-open') : null;
      if (pb) pb.classList.toggle('on', !!S.presets[sel.value]);
      KA.closePreset(); KA.stopPreview();
    });
    $('speakers').addEventListener('click', function (ev) {
      var b = ev.target.closest ? ev.target.closest('button') : null; if (!b) return;
      var slot = b.getAttribute('data-slot'); if (!slot) return;
      if (b.classList.contains('del-spk')) {
        if (KA.sortedSpeakerKeys().length <= 1 || !S.speakers[slot]) return;
        delete S.speakers[slot]; KA.previewVoiceId = null; KA.closePreset(); KA.persist(); KA.renderSpeakers(); KA.stopPreview();
        KA.toast('স্পিকার মুছে ফেলা হয়েছে');
      } else if (b.classList.contains('preset-open')) {
        var vid = S.speakers[slot]; if (!vid) return;
        KA.previewVoiceId = vid;
        if (KA.presetVoiceId === vid) KA.closePreset(); else KA.openPreset(vid);
      }
    });
    $('addSpeaker').addEventListener('click', addSpeaker);
    $('presetRate').addEventListener('input', KA.updatePresetLabels);
    $('presetPitch').addEventListener('input', KA.updatePresetLabels);
    $('presetClose').addEventListener('click', KA.closePreset);
    $('presetSave').addEventListener('click', function () {
      var vid = KA.presetVoiceId; if (!vid) return;
      S.presets[vid] = {
        rate: KAV.clampInt($('presetRate').value, -50, 50, 0), pitch: KAV.clampInt($('presetPitch').value, -20, 20, 0),
        emotion: KAV.EMOTIONS[$('presetEmo').value] ? $('presetEmo').value : 'Normal'
      };
      KA.persist(); KA.closePreset(); KA.renderSpeakers(); KA.stopPreview();
      KA.toast('✓ প্রিসেট সেভ হয়েছে — ' + (KA.labelOf(vid) || 'কণ্ঠ'), 'good');
    });
    $('presetDelete').addEventListener('click', function () {
      var vid = KA.presetVoiceId; if (!vid) return;
      if (S.presets[vid]) { delete S.presets[vid]; KA.persist(); KA.stopPreview(); KA.toast('প্রিসেট মুছে ফেলা হয়েছে'); }
      KA.closePreset(); KA.renderSpeakers();
    });
    $('rate').addEventListener('input', function () { S.rate = KAV.clampInt($('rate').value, -50, 50, 0); $('rateVal').textContent = KA.signed(S.rate, '%'); });
    $('pitch').addEventListener('input', function () { S.pitch = KAV.clampInt($('pitch').value, -20, 20, 0); $('pitchVal').textContent = KA.signed(S.pitch, ' Hz'); });
    ['rate', 'pitch'].forEach(function (id) { $(id).addEventListener('change', function () { KA.persist(); }); });
    $('emotion').addEventListener('change', function () { S.emotion = KAV.EMOTIONS[$('emotion').value] ? $('emotion').value : 'Normal'; KA.persist(); KA.stopPreview(); });
    $('resetSliders').addEventListener('click', function () {
      S.rate = 0; S.pitch = 0; S.emotion = 'Normal'; KA.syncGlobalControls(); KA.persist(); KA.stopPreview();
      KA.toast('Speed, Pitch ও Emotion রিসেট হয়েছে');
    });
    $('previewBtn').addEventListener('click', KA.doPreview);
    $('generateBtn').addEventListener('click', generate);
    $('cancelBtn').addEventListener('click', cancelGenerate);
    $('dlMp3').addEventListener('click', function () {
      if (!KA.current) return;
      downloadBytes(KA.current.audio, KA.current.filename || 'KrittikaVoice.mp3', 'audio/mpeg');
      KA.toast('⬇️ MP3 ডাউনলোড শুরু হয়েছে');
    });
    $('dlSrt').addEventListener('click', function () {
      var c = KA.current; if (!c || !c.srt) { KA.toast('এই আইটেমে SRT নেই।', 'warn'); return; }
      downloadBytes(c.srt, srtNameFor(c), 'text/plain;charset=utf-8');
      KA.toast('⬇️ SRT ডাউনলোড শুরু হয়েছে');
    });
    $('shareRes').addEventListener('click', function () { if (KA.current) shareRecord(KA.current); });
    $('histList').addEventListener('click', onHistClick);
    $('histClear').addEventListener('click', async function () {
      if (!KA.historyItems.length) { KA.toast('হিস্ট্রি আগে থেকেই খালি।'); return; }
      if (!window.confirm('সব হিস্ট্রি (সব অডিও ও SRT) মুছে ফেলবেন? এটি ফেরানো যাবে না।')) return;
      await Store.histClear(); KA.historyItems = []; clearResultBox(); renderHistory(); KA.toast('হিস্ট্রি খালি করা হয়েছে');
    });
    $('fishKeySave').addEventListener('click', KA.fishKeySave);
    $('fishKeyClear').addEventListener('click', KA.fishKeyClear);
    $('fishKeyCheck').addEventListener('click', KA.fishKeyCheck);
    $('fishSave').addEventListener('click', KA.fishSaveVoice);
    $('pronAdd').addEventListener('click', KA.addPron);
    $('pronTo').addEventListener('keydown', function (ev) { if (ev.key === 'Enter') { ev.preventDefault(); KA.addPron(); } });
    $('pronList').addEventListener('click', function (ev) {
      var b = ev.target.closest ? ev.target.closest('.pron-del') : null; if (!b) return;
      var i = parseInt(b.getAttribute('data-idx'), 10);
      if (!isFinite(i) || i < 0 || i >= S.pron.length) return;
      S.pron.splice(i, 1); KA.persist(); KA.renderPron(); KA.toast('উচ্চারণ মুছে ফেলা হয়েছে');
    });
    $('bgmSel').addEventListener('change', function () {
      S.bgm = $('bgmSel').value || 'none'; KA.persist(); KA.stopBgmPreview(); KA.applyBgmControls();
    });
    $('bgmVol').addEventListener('input', function () {
      S.bgmVol = KAV.clampInt($('bgmVol').value, 0, 100, 35); $('bgmVolVal').textContent = KA.bnNum(S.bgmVol) + '%';
      try { $('bgmPreviewAudio').volume = Math.max(0, Math.min(1, S.bgmVol / 100 * 0.85)); } catch (e) {}
    });
    $('bgmVol').addEventListener('change', function () { KA.persist(); });
    $('duck').addEventListener('change', function () { S.duck = $('duck').checked; KA.persist(); });
    $('clean').addEventListener('change', function () { S.clean = $('clean').checked; KA.persist(); });
    $('bgmUploadBtn').addEventListener('click', function () { $('bgmFile').click(); });
    $('bgmFile').addEventListener('change', function () {
      var inp = $('bgmFile'), f = inp.files && inp.files[0]; inp.value = ''; KA.onMusicFile(f);
    });
    $('bgmDel').addEventListener('click', KA.deleteCustomMusic);
    $('bgmPreviewBtn').addEventListener('click', KA.toggleBgmPreview);
    $('backupCopy').addEventListener('click', async function () {
      var js = JSON.stringify(KA.buildBackup(), null, 1), note = $('backupNote');
      $('backupText').value = js;
      var ok = await KA.copyText(js);
      note.className = 'note ' + (ok ? 'good' : 'warn');
      note.textContent = ok ? '📋 কপি হয়েছে — ⚠️ এতে আপনার Fish API Key আছে, কারও সাথে শেয়ার করবেন না।'
        : 'কপি করা যায়নি — JSON বক্স থেকে নিজে কপি করুন। ⚠️ এতে API Key আছে।';
      KA.toast(ok ? '📋 ব্যাকআপ কপি হয়েছে' : 'কপি করা যায়নি — বক্স থেকে কপি করুন', ok ? 'good' : 'warn');
    });
    $('backupDownload').addEventListener('click', function () {
      var js = JSON.stringify(KA.buildBackup(), null, 1);
      $('backupText').value = js;
      downloadBytes(js, 'KrittikaVoiceStudio-backup-' + KAV.timestamp() + '.json', 'application/json');
      KA.toast('⬇️ ব্যাকআপ ডাউনলোড হচ্ছে — এতে API Key আছে, সাবধানে রাখুন', 'warn');
    });
    $('backupRestoreFileBtn').addEventListener('click', function () { $('backupRestoreFile').click(); });
    $('backupRestoreFile').addEventListener('change', async function () {
      var inp = $('backupRestoreFile'), f = inp.files && inp.files[0]; inp.value = '';
      if (!f) return;
      var note = $('backupNote');
      if (f.size > 512 * 1024) { note.className = 'note bad'; note.textContent = '⚠️ ফাইলটি অনেক বড় — সঠিক ব্যাকআপ JSON নয়।'; return; }
      var text; try { text = await f.text(); } catch (e) { note.className = 'note bad'; note.textContent = '⚠️ ফাইলটি পড়া গেল না।'; return; }
      $('backupText').value = text;
      KA.applyBackupFromText(text);
    });
    $('backupApply').addEventListener('click', function () { KA.applyBackupFromText($('backupText').value); });
    $('engineRecheck').addEventListener('click', KA.checkEngine);
  }

  /* ------------------------------------------------------------ init */
  function init() {
    KA.ensureVoices();
    KA.applyTheme();
    var emoHtml = KAV.EMOTION_ORDER.map(function (e) {
      return '<option value="' + e + '">' + KAV.EMOTION_EMOJI[e] + ' ' + e + ' — ' + KAV.EMOTION_BN[e] + '</option>';
    }).join('');
    $('emotion').innerHTML = emoHtml; $('presetEmo').innerHTML = emoHtml;
    KA.syncGlobalControls();
    $('fishKey').value = S.fishKey || ''; $('fishName').value = S.fishName || ''; $('fishModel').value = S.fishModel || '';
    KA.renderPron();
    var draft = KAV.loadDraft(), firstRun = false;
    try { firstRun = localStorage.getItem(KAV.SETTINGS_KEY) === null; } catch (e) {}
    if (!draft && firstRun) { draft = KAV.EXAMPLES.bnSingle; KAV.saveDraft(draft); }
    $('script').value = draft || '';
    KA.applyModeUi();
    KA.applyBgmControls();
    KA.rebuildVoiceSelectors();
    KA.updateStats();
    bindEvents();
    loadHistory();
    KA.initCustomMusic();
    KA.checkEngine();
  }

  KA.generate = generate; KA.cancelGenerate = cancelGenerate; KA.showResult = showResult;
  KA.loadHistory = loadHistory; KA.renderHistory = renderHistory;
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init);
  else init();
})();
