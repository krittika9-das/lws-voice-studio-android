/* Krittika Voice Studio — Web Edition
 * store.js : local settings, draft autosave, IndexedDB history & uploaded music.
 */
(function () {
  'use strict';
  var KAV = (window.KAV = window.KAV || {});

  var SETTINGS_KEY = 'krittika.web.v3';
  var DRAFT_KEY = 'krittika.web.v3.draft';
  KAV.SETTINGS_KEY = SETTINGS_KEY;
  KAV.DRAFT_KEY = DRAFT_KEY;

  /* ------------------------------------------------------------ helpers */
  function clamp(v, lo, hi) { return Math.max(lo, Math.min(hi, v)); }
  function clampInt(v, lo, hi, dflt) {
    var n = parseInt(v, 10);
    if (!isFinite(n)) return dflt;
    return clamp(n, lo, hi);
  }
  KAV.clamp = clamp;
  KAV.clampInt = clampInt;

  KAV.esc = function (s) {
    return String(s == null ? '' : s)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  };

  KAV.cleanText = function (t) {
    t = String(t == null ? '' : t);
    /* control / zero-width characters that break TTS (same idea as the app) */
    return t.replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f\ufeff\u200b]/g, '').trim();
  };

  KAV.SLOT_RE = /^S([1-9][0-9]?)$/;
  KAV.slotNum = function (slot) {
    var m = /^S(\d+)$/.exec(slot || '');
    return m ? parseInt(m[1], 10) : 999;
  };

  KAV.cleanPronList = function (raw) {
    var out = [], seen = {};
    if (!Array.isArray(raw)) return out;
    for (var i = 0; i < raw.length; i++) {
      var it = raw[i];
      if (!it || typeof it !== 'object') continue;
      var from = String(it.from == null ? '' : it.from).replace(/\s+/g, ' ').trim();
      var to = String(it.to == null ? '' : it.to).replace(/[\r\n]+/g, ' ').trim();
      if (!from || !to || from.length > 60 || to.length > 120) continue;
      if (from.toLocaleLowerCase() === to.toLocaleLowerCase()) continue;
      var k = from.toLocaleLowerCase();
      if (seen[k]) continue;
      seen[k] = 1;
      out.push({ from: from, to: to });
      if (out.length >= 300) break;
    }
    return out;
  };

  KAV.cleanPresets = function (raw) {
    var out = {};
    if (!raw || typeof raw !== 'object') return out;
    Object.keys(raw).forEach(function (voice) {
      var p = raw[voice];
      if (!p || typeof p !== 'object' || typeof voice !== 'string' || !voice) return;
      var emo = (typeof p.emotion === 'string' && KAV.EMOTIONS && KAV.EMOTIONS[p.emotion]) ? p.emotion : 'Normal';
      var r = clampInt(p.rate, -50, 50, 0);
      var pr = clampInt(p.pitch, -20, 20, 0);
      out[voice] = { rate: r, pitch: pr, emotion: emo };
    });
    return out;
  };

  KAV.validModelId = function (v) {
    v = String(v == null ? '' : v).trim().toLowerCase();
    if (!v) return '';
    return /^[0-9a-f]{32}$/.test(v) ? v : null;   /* null = invalid */
  };

  /* ------------------------------------------------------------ formatting */
  KAV.fmtTime = function (sec) {
    sec = Math.max(0, Math.round(Number(sec) || 0));
    var h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
    function p2(n) { return (n < 10 ? '0' : '') + n; }
    return h ? (h + ':' + p2(m) + ':' + p2(s)) : (m + ':' + p2(s));
  };

  KAV.fmtSize = function (bytes) {
    bytes = Number(bytes) || 0;
    if (bytes < 1024) return bytes + ' B';
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(bytes < 10240 ? 1 : 0) + ' KB';
    return (bytes / 1024 / 1024).toFixed(bytes < 10485760 ? 2 : 1) + ' MB';
  };

  var MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
  KAV.fmtClock = function (ts) {
    var d = new Date(Number(ts) || Date.now());
    var h = d.getHours(), ap = h >= 12 ? 'PM' : 'AM';
    h = h % 12; if (!h) h = 12;
    var mi = d.getMinutes();
    return d.getDate() + ' ' + MONTHS[d.getMonth()] + ', ' + h + ':' + (mi < 10 ? '0' : '') + mi + ' ' + ap;
  };

  KAV.timestamp = function (d) {
    d = d || new Date();
    function p2(n) { return (n < 10 ? '0' : '') + n; }
    return '' + d.getFullYear() + p2(d.getMonth() + 1) + p2(d.getDate()) + '_' +
      p2(d.getHours()) + p2(d.getMinutes()) + p2(d.getSeconds());
  };

  KAV.uid = function () {
    return Date.now().toString(36) + Math.random().toString(36).slice(2, 8);
  };

  /* ------------------------------------------------------------ settings */
  KAV.defaultSettings = function () {
    return {
      version: 3,
      theme: 'saffron',
      mode: 'single',
      voice: 'bn-BD-NabanitaNeural',
      speakers: { S1: 'bn-BD-NabanitaNeural', S2: 'bn-BD-PradeepNeural' },
      rate: 0, pitch: 0, emotion: 'Normal',
      presets: {},
      pron: [],
      fishKey: '', fishModel: '', fishName: '',
      bgm: 'none', bgmVol: 35, duck: true, clean: false
    };
  };

  function sanitizeSpeakers(raw, dflt) {
    var out = {}, n = 0;
    if (!raw || typeof raw !== 'object') return dflt;
    var keys = Object.keys(raw).filter(function (k) { return KAV.SLOT_RE.test(k); })
      .sort(function (a, b) { return KAV.slotNum(a) - KAV.slotNum(b); });
    for (var i = 0; i < keys.length && n < KAV.SPEAKERS_MAX; i++) {
      var v = raw[keys[i]];
      if (typeof v !== 'string' || !v) continue;
      out[keys[i]] = v; n++;
    }
    return n ? out : dflt;
  }

  KAV.loadSettings = function () {
    var d = KAV.defaultSettings();
    var raw = null;
    try { raw = JSON.parse(localStorage.getItem(SETTINGS_KEY) || 'null'); } catch (e) { raw = null; }
    if (!raw || typeof raw !== 'object') return d;
    d.theme = raw.theme === 'night' ? 'night' : 'saffron';
    d.mode = raw.mode === 'dialogue' ? 'dialogue' : 'single';
    if (typeof raw.voice === 'string' && raw.voice) d.voice = raw.voice;
    d.speakers = sanitizeSpeakers(raw.speakers, d.speakers);
    d.rate = clampInt(raw.rate, -50, 50, 0);
    d.pitch = clampInt(raw.pitch, -20, 20, 0);
    d.emotion = (typeof raw.emotion === 'string' && KAV.EMOTIONS[raw.emotion]) ? raw.emotion : 'Normal';
    d.presets = KAV.cleanPresets(raw.presets);
    d.pron = KAV.cleanPronList(raw.pron);
    d.fishKey = typeof raw.fishKey === 'string' ? raw.fishKey.trim().slice(0, 300) : '';
    var mid = KAV.validModelId(raw.fishModel || '');
    d.fishModel = mid || '';
    d.fishName = typeof raw.fishName === 'string' ? raw.fishName.replace(/[\u0000-\u001f\u007f]/g, '').trim().slice(0, 30) : '';
    d.bgm = (typeof raw.bgm === 'string' && (/^(none|builtin:(bansuri|temple)|upload:custom)$/.test(raw.bgm))) ? raw.bgm : 'none';
    d.bgmVol = clampInt(raw.bgmVol, 0, 100, 35);
    d.duck = raw.duck !== false;
    d.clean = raw.clean === true;
    return d;
  };

  KAV.saveSettings = function (s) {
    try { localStorage.setItem(SETTINGS_KEY, JSON.stringify(s)); return true; }
    catch (e) { return false; }
  };

  KAV.loadDraft = function () {
    try { return localStorage.getItem(DRAFT_KEY) || ''; } catch (e) { return ''; }
  };
  KAV.saveDraft = function (t) {
    try { localStorage.setItem(DRAFT_KEY, String(t || '')); return true; } catch (e) { return false; }
  };

  /* ------------------------------------------------------------ IndexedDB */
  var DB_NAME = 'krittika_web_v3', DB_VER = 1;
  var dbPromise = null;
  var mem = { history: {}, music: {} };   /* memory fallback / mirror */

  function openDB() {
    if (dbPromise) return dbPromise;
    dbPromise = new Promise(function (resolve, reject) {
      if (!window.indexedDB) { reject(new Error('IndexedDB নেই')); return; }
      var req;
      try { req = window.indexedDB.open(DB_NAME, DB_VER); } catch (e) { reject(e); return; }
      req.onupgradeneeded = function () {
        var db = req.result;
        if (!db.objectStoreNames.contains('history')) db.createObjectStore('history', { keyPath: 'id' });
        if (!db.objectStoreNames.contains('music')) db.createObjectStore('music', { keyPath: 'id' });
      };
      req.onsuccess = function () {
        var db = req.result;
        try { db.onversionchange = function () { try { db.close(); } catch (e) {} }; } catch (e) {}
        resolve(db);
      };
      req.onerror = function () { reject(req.error || new Error('IndexedDB খুলতে সমস্যা')); };
      req.onblocked = function () { reject(new Error('IndexedDB blocked')); };
    });
    dbPromise.catch(function () {});
    return dbPromise;
  }

  function idbDo(store, mode, fn) {
    return openDB().then(function (db) {
      return new Promise(function (resolve, reject) {
        var t;
        try { t = db.transaction(store, mode); } catch (e) { reject(e); return; }
        var s = t.objectStore(store), req;
        try { req = fn(s); } catch (e) { reject(e); return; }
        t.oncomplete = function () { resolve(req ? req.result : undefined); };
        t.onerror = function () { reject(t.error || (req && req.error) || new Error('ডেটাবেস সমস্যা')); };
        t.onabort = function () { reject(t.error || (req && req.error) || new Error('ডেটাবেস কাজ বাতিল হয়েছে')); };
      });
    });
  }

  function isQuota(e) {
    return !!(e && (e.name === 'QuotaExceededError' || e.code === 22 || /quota/i.test(String(e.message || ''))));
  }
  KAV.isQuota = isQuota;

  var Store = KAV.Store = {
    persistent: false,

    async histAll() {
      try {
        var rows = await idbDo('history', 'readonly', function (s) { return s.getAll(); });
        this.persistent = true;
        rows = rows || [];
        rows.sort(function (a, b) { return b.created - a.created; });
        return rows;
      } catch (e) {
        var out = Object.keys(mem.history).map(function (k) { return mem.history[k]; });
        out.sort(function (a, b) { return b.created - a.created; });
        return out;
      }
    },

    async histGet(id) {
      if (mem.history[id]) return mem.history[id];
      try {
        var rec = await idbDo('history', 'readonly', function (s) { return s.get(id); });
        return rec || null;
      } catch (e) { return null; }
    },

    async histPut(rec) {
      mem.history[rec.id] = rec;
      try {
        await idbDo('history', 'readwrite', function (s) { return s.put(rec); });
        this.persistent = true;
      } catch (e) {
        if (isQuota(e)) { delete mem.history[rec.id]; throw e; }
        /* IndexedDB unavailable → keep the in-memory copy only */
      }
    },

    async histDelete(id) {
      delete mem.history[id];
      try { await idbDo('history', 'readwrite', function (s) { return s.delete(id); }); } catch (e) {}
    },

    async histClear() {
      mem.history = {};
      try { await idbDo('history', 'readwrite', function (s) { return s.clear(); }); } catch (e) {}
    },

    async musicGet(id) {
      if (mem.music[id]) return mem.music[id];
      try {
        var rec = await idbDo('music', 'readonly', function (s) { return s.get(id); });
        return rec || null;
      } catch (e) { return null; }
    },

    async musicPut(rec) {
      mem.music[rec.id] = rec;
      try {
        await idbDo('music', 'readwrite', function (s) { return s.put(rec); });
        this.persistent = true;
        return true;
      } catch (e) {
        if (isQuota(e)) { delete mem.music[rec.id]; throw e; }
        return false;   /* saved for this session only */
      }
    },

    async musicDelete(id) {
      delete mem.music[id];
      try { await idbDo('music', 'readwrite', function (s) { return s.delete(id); }); } catch (e) {}
    }
  };
})();
