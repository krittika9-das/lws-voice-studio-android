/* Krittika Voice Studio — Web Edition
 * audio.js : browser-side audio engine (no server, no FFmpeg needed).
 *   - decode MP3 chunks with Web Audio API
 *   - Studio Clear : high-pass 80 Hz + low-pass 12 kHz + loudness normalise + limiter
 *   - Background music : loop, volume, auto-ducking side-chain, mix
 *   - encode MP3 with lamejs (bundled in vendor/lamejs.min.js)
 * The pure DSP functions work on Float32Array PCM at 44.1 kHz.
 */
(function () {
  'use strict';
  var KAV = (window.KAV = window.KAV || {});
  var SR = 44100;
  var A = (KAV.Audio = { SR: SR });

  /* ------------------------------------------------------------ bytes */
  A.concatBytes = function (parts) {
    var n = 0, i;
    for (i = 0; i < parts.length; i++) n += parts[i].length;
    var out = new Uint8Array(n), o = 0;
    for (i = 0; i < parts.length; i++) { out.set(parts[i], o); o += parts[i].length; }
    return out;
  };

  /* ------------------------------------------------------------ decode */
  var sharedCtx = null;
  function getCtx() {
    if (sharedCtx) return sharedCtx;
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) throw new Error('no Web Audio');
    try { sharedCtx = new AC({ sampleRate: SR }); } catch (e) { sharedCtx = new AC(); }
    return sharedCtx;
  }

  function decodeWith(ctx, ab) {
    return new Promise(function (resolve, reject) {
      var p;
      try {
        p = ctx.decodeAudioData(ab, resolve, reject);
      } catch (e) { reject(e); return; }
      if (p && typeof p.then === 'function') p.then(resolve, reject);
    });
  }

  async function decodeRaw(input) {
    var ab;
    var tag = Object.prototype.toString.call(input);
    if (input instanceof ArrayBuffer || tag === '[object ArrayBuffer]') ab = input;
    else if (ArrayBuffer.isView(input)) ab = input.buffer.slice(input.byteOffset, input.byteOffset + input.byteLength);
    else throw new Error('অডিও ডেটা ঠিক নেই।');
    var ctx = null;
    try { ctx = getCtx(); } catch (e) { ctx = null; }
    if (ctx) {
      try { return await decodeWith(ctx, ab.slice(0)); } catch (e) { /* try offline context below */ }
    }
    var OAC = window.OfflineAudioContext || window.webkitOfflineAudioContext;
    if (OAC) {
      try { return await decodeWith(new OAC(2, 1, SR), ab.slice(0)); } catch (e2) {}
    }
    throw new Error('অডিও ফাইলটি পড়া গেল না — ফরম্যাট সমর্থিত নয় বা ফাইলটি নষ্ট।');
  }

  function resample(src, from, to) {
    if (from === to) return src;
    var ratio = from / to, n = Math.max(1, Math.round(src.length / ratio)), out = new Float32Array(n);
    for (var i = 0; i < n; i++) {
      var x = i * ratio, i0 = Math.floor(x), f = x - i0;
      var a = src[i0 < src.length ? i0 : src.length - 1];
      var b = src[i0 + 1 < src.length ? i0 + 1 : src.length - 1];
      out[i] = a + (b - a) * f;
    }
    return out;
  }
  A.resample = resample;

  function bufferToMono(ab) {
    var ch = ab.numberOfChannels, len = ab.length, out = new Float32Array(len), c, i;
    for (c = 0; c < ch; c++) {
      var d = ab.getChannelData(c);
      for (i = 0; i < len; i++) out[i] += d[i];
    }
    if (ch > 1) for (i = 0; i < len; i++) out[i] /= ch;
    return resample(out, ab.sampleRate, SR);
  }

  function bufferToStereo(ab) {
    var ch = ab.numberOfChannels, len = ab.length;
    var L = new Float32Array(len), R = new Float32Array(len);
    if (ch === 1) { L.set(ab.getChannelData(0)); R.set(ab.getChannelData(0)); }
    else { L.set(ab.getChannelData(0)); R.set(ab.getChannelData(1)); }
    if (ab.sampleRate !== SR) { L = resample(L, ab.sampleRate, SR); R = resample(R, ab.sampleRate, SR); }
    return { L: L, R: R, length: L.length };
  }

  /* Decode voice audio (MP3 bytes) → mono Float32Array at 44.1 kHz. */
  A.decodeVoiceMono = async function (input) { return bufferToMono(await decodeRaw(input)); };
  /* Decode music / uploaded audio → stereo {L, R, length} at 44.1 kHz. */
  A.decodeStereo = async function (input) { return bufferToStereo(await decodeRaw(input)); };

  /* ------------------------------------------------------------ biquad filters */
  function biquadCoeffs(type, freq, q, sr) {
    var w0 = 2 * Math.PI * freq / sr, cw = Math.cos(w0), alpha = Math.sin(w0) / (2 * q);
    var b0, b1, b2, a0, a1, a2;
    if (type === 'lowpass') { b0 = (1 - cw) / 2; b1 = 1 - cw; b2 = (1 - cw) / 2; a0 = 1 + alpha; a1 = -2 * cw; a2 = 1 - alpha; }
    else { b0 = (1 + cw) / 2; b1 = -(1 + cw); b2 = (1 + cw) / 2; a0 = 1 + alpha; a1 = -2 * cw; a2 = 1 - alpha; }
    return { b0: b0 / a0, b1: b1 / a0, b2: b2 / a0, a1: a1 / a0, a2: a2 / a0 };
  }
  A._biquadCoeffs = biquadCoeffs;

  function biquadInPlace(x, c) {
    var x1 = 0, x2 = 0, y1 = 0, y2 = 0;
    for (var i = 0; i < x.length; i++) {
      var xi = x[i];
      var y = c.b0 * xi + c.b1 * x1 + c.b2 * x2 - c.a1 * y1 - c.a2 * y2;
      x2 = x1; x1 = xi; y2 = y1; y1 = y; x[i] = y;
    }
  }

  /* Studio Clear part 1: highpass 80 Hz + lowpass 12 kHz (like FFmpeg clean chain). */
  A.cleanVoiceInPlace = function (mono) {
    biquadInPlace(mono, biquadCoeffs('highpass', 80, 0.70710678, SR));
    biquadInPlace(mono, biquadCoeffs('lowpass', 12000, 0.70710678, SR));
    return mono;
  };

  /* Studio Clear part 2: gated loudness normalisation (approx. loudnorm I=-16 LUFS). */
  var LOUD_TARGET_RMS = 0.14;
  A.loudnormInPlace = function (L, R) {
    var n = L.length, i;
    var bl = Math.min(n, Math.round(SR * 0.4)), hop = Math.max(1, Math.round(SR * 0.1));
    if (bl < 16) return false;
    var absThr = Math.pow(10, -70 / 10), blocks = [], sum = 0;
    for (var s = 0; s + bl <= n; s += hop) {
      var e = 0;
      for (i = s; i < s + bl; i++) e += L[i] * L[i] + R[i] * R[i];
      e /= (2 * bl);
      if (e > absThr) { blocks.push(e); sum += e; }
    }
    if (!blocks.length) return false;
    var relThr = (sum / blocks.length) * 0.1, sum2 = 0, cnt = 0;
    for (i = 0; i < blocks.length; i++) if (blocks[i] > relThr) { sum2 += blocks[i]; cnt++; }
    if (!cnt) { sum2 = sum; cnt = blocks.length; }
    var gated = Math.sqrt(sum2 / cnt);
    if (!(gated > 0)) return false;
    var gain = Math.max(0.02, Math.min(20, LOUD_TARGET_RMS / gated));
    for (i = 0; i < n; i++) { L[i] *= gain; R[i] *= gain; }
    return true;
  };

  /* Brick-wall limiter with 5 ms look-ahead (guarantees |sample| ≤ ceiling). */
  A.limitInPlace = function (L, R, ceiling) {
    ceiling = ceiling || 0.95;
    var n = L.length, i;
    var la = Math.max(1, Math.round(SR * 0.005));
    var req = new Float32Array(n);
    for (i = 0; i < n; i++) {
      var p = Math.max(Math.abs(L[i]), Math.abs(R[i]));
      req[i] = p > ceiling ? ceiling / p : 1;
    }
    /* sliding minimum of req over [i, i + la] */
    var g = new Float32Array(n), dq = new Int32Array(n + 1), head = 0, tail = 0, next = 0;
    for (i = 0; i < n; i++) {
      var end = Math.min(n - 1, i + la);
      while (next <= end) {
        while (tail > head && req[dq[tail - 1]] >= req[next]) tail--;
        dq[tail++] = next; next++;
      }
      while (dq[head] < i) head++;
      g[i] = req[dq[head]];
    }
    /* slow release (80 ms) — gain can fall at once but rises gently */
    var coef = 1 - Math.exp(-1 / (SR * 0.080)), cur = 1;
    for (i = 0; i < n; i++) {
      if (g[i] < cur) cur = g[i];
      else cur += (g[i] - cur) * coef;
      g[i] = cur;
      L[i] *= cur; R[i] *= cur;
    }
  };

  /* Auto-ducking side-chain gain for the music: voice present → music dips. */
  A.duckGains = function (voiceMono, sr, opts) {
    opts = opts || {};
    var thrDb = opts.thrDb != null ? opts.thrDb : -26.02;   /* 0.05 linear, like the app */
    var ratio = opts.ratio || 8, attackMs = opts.attackMs || 15, releaseMs = opts.releaseMs || 350;
    var maxDb = opts.maxDb || 24;
    var n = voiceMono.length, bl = Math.max(1, Math.round(sr * 0.01)), nb = Math.ceil(n / bl);
    var gains = new Float32Array(n);
    var att = 1 - Math.exp(-10 / attackMs), rel = 1 - Math.exp(-10 / releaseMs), grDb = 0;
    for (var b = 0; b < nb; b++) {
      var s = b * bl, e = Math.min(n, s + bl), sum = 0, i;
      for (i = s; i < e; i++) sum += voiceMono[i] * voiceMono[i];
      var rms = Math.sqrt(sum / Math.max(1, e - s));
      var lvlDb = 20 * Math.log10(Math.max(rms, 1e-6));
      var target = 0;
      if (lvlDb > thrDb) target = Math.min(maxDb, (lvlDb - thrDb) * (1 - 1 / ratio));
      grDb += (target - grDb) * (target > grDb ? att : rel);
      var g = Math.pow(10, -grDb / 20);
      for (i = s; i < e; i++) gains[i] = g;
    }
    return gains;
  };

  /* Studio Clear + music mix (replaces FFmpeg _post_process on the web). */
  A.mixProcessed = function (opts) {
    var voice = opts.voiceMono, n = voice.length, i;
    var clean = !!opts.clean, music = opts.music || null;
    if (clean) A.cleanVoiceInPlace(voice);
    var L = new Float32Array(n), R = new Float32Array(n);
    if (music && music.length > 0) {
      var base = Math.max(0, Math.min(100, Number(opts.bgmVol) || 0)) / 100 * 0.85;
      var duck = opts.duck ? A.duckGains(voice, SR) : null;
      var mL = music.L, mR = music.R, ml = music.length;
      for (i = 0; i < n; i++) {
        var k = i % ml, g = base * (duck ? duck[i] : 1), v = voice[i];
        L[i] = v + mL[k] * g;
        R[i] = v + mR[k] * g;
      }
    } else {
      L.set(voice); R.set(voice);
    }
    if (clean) A.loudnormInPlace(L, R);
    A.limitInPlace(L, R, 0.95);
    return { L: L, R: R, length: n };
  };

  /* ------------------------------------------------------------ MP3 encode (lamejs) */
  A.encodeMp3 = async function (L, R, kbps, onProgress) {
    if (typeof lamejs === 'undefined' || !lamejs || !lamejs.Mp3Encoder)
      throw new Error('MP3 এনকোডার (lamejs) লোড হয়নি — পেজ রিফ্রেশ করুন।');
    var n = L.length, i;
    if (!n) throw new Error('এনকোড করার মতো অডিও নেই।');
    var enc = new lamejs.Mp3Encoder(2, SR, kbps || 128);
    var iL = new Int16Array(n), iR = new Int16Array(n), v;
    for (i = 0; i < n; i++) {
      v = L[i]; if (v > 1) v = 1; else if (v < -1) v = -1;
      iL[i] = Math.round(v * 32767);
      v = R[i]; if (v > 1) v = 1; else if (v < -1) v = -1;
      iR[i] = Math.round(v * 32767);
    }
    var parts = [], total = 0;
    function add(buf) {
      if (!buf || !buf.length) return;
      var u = new Uint8Array(buf.buffer, buf.byteOffset, buf.byteLength);
      parts.push(u); total += u.length;
    }
    var step = 1152 * 40;   /* ≈ 1 s of audio per slice — keeps the UI responsive */
    for (i = 0; i < n; i += step) {
      var end = Math.min(n, i + step);
      for (var j = i; j < end; j += 1152) {
        var e2 = Math.min(n, j + 1152);
        add(enc.encodeBuffer(iL.subarray(j, e2), iR.subarray(j, e2)));
      }
      if (onProgress) onProgress(end / n);
      await new Promise(function (res) { setTimeout(res, 0); });
    }
    add(enc.flush());
    return A.concatBytes(parts);
  };
})();
