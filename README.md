# Krittika Voice Studio — Android অ্যাপ + ওয়েব অ্যাপ (v3.0 · Indian & Hindu)

**Krittika Studio**-র অ্যান্ড্রয়েড অ্যাপ ও ব্রাউজার-ওয়েবসাইট — **Krittika Voice Studio**। ভিত্তি Windows-এর
LWS Voice Studio Portable; `studio.py` **এক লাইনও বদলানো হয়নি** — সব কিছু runtime-এ
যোগ করা, আর UI সম্পূর্ণ ক্লিন ও **ভারতীয় / হিন্দু (Indian & Hindu)** রূপে সাজানো।

## 🕉️ Indian & Hindu রূপ (v3.0-এ নতুন)

- **সব বিল্ট-ইন ভয়েসের হিন্দু নাম** — মেঘনা, অর্জুন, তুলসী, মাধব, Arjun, Vihaan, Rudra,
  Ishaan, Aarav, Ananya, Diya, Tara, Meera, Kavya, Rohan, Dev, Priya, Isha, आर्यन, सीता,
  গায়ত্রী / Gayatri
- **নমস্কার / Namaste প্রিভিউ** — প্রতিটি ভয়েস এবং Fish character-এর প্রিভিউ বাংলা/হিন্দিতে
  “নমস্কার! আমি …” দিয়ে শুরু হয়
- **ডিফল্ট থিম — গেরুয়া (Saffron / भगवा) + মন্দির-সোনালি**; পুরনো থিমগুলোও আছে
- **নতুন অ্যাপ আইকন** — গেরুয়া ব্যাকগ্রাউন্ডে সোনালি ॐ, ধ্বনি-তরঙ্গ ও জ্বলন্ত দীপ (দিয়া)
- **ভারতীয় সাংস্কৃতিক উদাহরণ** — Dialogue-এর উদাহরণে “অর্জুন: নমস্কার!”, “মেঘনা: …”;
  ড্রাফট, ইমপোর্ট, উচ্চারণ অভিধান, মিউজিক—সব বাংলায়
- **বিল্ট-ইন ভারতীয় মিউজিক** — 🪈 বাঁশি (Bansuri) ও 🛕 মন্দিরের ঘণ্টা (Temple Bells),
  দুটোই রয়্যালটি-ফ্রি ও অ্যাপের ভেতরে বান্ডেল করা

## ✨ v2.1 + v3.0-এর সব ফিচার

- সব ভয়েস (বাংলা, English, हिन्दी) — ফ্রি Microsoft নিউরাল ভয়েস (edge-tts), Emotion,
  Insert Pause, ভয়েস Preview, History, থিম, Google ব্যাকআপ ভয়েস
- **Dialogue মোড — ২০ স্পিকার পর্যন্ত**; **নাম দিয়েও লেখা যায়**: `অর্জুন: নমস্কার!`,
  `Arjun: ...`, `মেঘনা: ...`; অজানা এক-শব্দের নাম পেলে পরের স্পিকারের ভয়েস ব্যবহার হয়,
  ট্যাগ ছাড়া লাইন আগের স্পিকারই বলে ধরা হয়
- **Fish Audio** — API Key (একবার দিলেই অটো-সেভ), Test Key, **অনেকগুলো Character
  Voice Model** (নাম + 32-অক্ষরের Voice Model ID + ঐচ্ছিক নিজের API key), ভয়েস Clone
- **ক্যারেক্টার প্রিসেট** (⚙️) — প্রতিটি ক্যারেক্টারের নিজের Speed, Pitch, Emotion সেভ করা যায়;
  সেট করা থাকলে গ্লোবাল স্লাইডারের বদলে প্রিসেটই কাজ করে (Fish-এ Pitch প্রযোজ্য নয়)
- **Character Dialogue** — একাধিক Fish character মিশিয়ে এক অডিওতে অনেকের কথা (MP3 + SRT)
- **Native Share** — তৈরি MP3 ও SRT ফোনের Share Sheet দিয়ে সরাসরি WhatsApp/Telegram/ইত্যাদিতে পাঠান
- **ব্যাকগ্রাউন্ড মিউজিক + অটো Ducking** — ভয়েস এলে মিউজিক নিজেই নেমে যায়; নিজের
  MP3/WAV/M4A/OGG/AAC/FLAC (≤ 25 MB) আপলোডও করা যায়, সাথে প্রিভিউ ও ডিলিট
- **✨ Studio Clear** — নয়েজ ক্লিন (হাইপাস/লোপাস) + লাউডনেস নরমালাইজ (বান্ডেল FFmpeg)
- **হিস্ট্রি ম্যানেজার** — শোনা, Share, ✏️ নাম বদলানো, ডাউনলোড ও 🗑️ ডিলিট (SRT-সহ)
- **🗣️ উচ্চারণ অভিধান** — শব্দ → উচ্চারণ শিখিয়ে দিন; TTS ঠিক উচ্চারণ করবে, কিন্তু
  লেখা ও SRT-তে আগের বানানই থাকবে (ইংরেজি/বাংলা/হিন্দি শব্দের জন্য)
- **📂 TXT/MD ইমপোর্ট + অটো ড্রাফট** — ফাইল থেকে স্ক্রিপ্ট আনুন (≤ 300 KB), লেখা অটো-সেভ হয়
- **💾 ব্যাকআপ ও রিস্টোর** — API key, ক্যারেক্টার ও প্রিসেট, উচ্চারণ অভিধান, হিস্ট্রির নাম
  JSON হিসেবে কপি/পেস্ট করে অন্য ফোনে নেওয়া যায়
- Video → Audio (FFmpeg দিয়ে, MP3/WAV/M4A/OGG) · MP3 + SRT ডাউনলোড →
  **Downloads/KrittikaVoiceStudio/**
- অ্যাপের সব ডেটা প্রাইভেট স্টোরেজ `files/KrittikaStudio/`-এ (v2.1 থেকে অটো-মাইগ্রেট)

অ্যাপটা **ব্রাউজার নয়** — নিজস্ব ফুল-স্ক্রিন অ্যাপ উইন্ডোয় UI চলে, ঠিক Windows-এর
.exe-এর মতো।

---

## ⬇️ দুটি APK (GitHub Releases)

দুটি ভার্সনের APK-ই GitHub-এর **[Releases](../../releases)** পেজে আলাদা করে রাখা আছে:

| ভার্সন | APK | কী আছে |
|---|---|---|
| **v3.0** (নতুন) | `Krittika-Voice-Studio-v3.0.apk` | Indian & Hindu রূপ + উপরের সব নতুন ফিচার |
| **v2.1** (পুরনো) | `Krittika-Voice-Studio-v2.1.apk` | আগের স্থিতিশীল ভার্সন (মাল্টি-ক্যারেক্টার, ২০ স্পিকার) |

- দুটোরই প্যাকেজ `com.krittika.voicestudio` ও **একই ফিক্সড সাইনিং কী** — তাই v2.1
  ইনস্টল থাকলে নতুন **v3.0 সরাসরি তার ওপর আপডেট** হবে, আনইনস্টল করতে হবে না।
- ডেটাও থাকবে: v2.1-এর API key, ক্যারেক্টার, হিস্ট্রি v3.0 প্রথম চালুতে নিজে থেকেই
  `KrittikaStudio/` ফোল্ডারে নিয়ে আসে।

---

## 🌐 ওয়েবসাইট ভার্সন (ব্রাউজারেই চলে — GitHub Pages)

👉 **https://krittika9-das.github.io/lws-voice-studio-android/**

ফোন বা কম্পিউটারের ব্রাউজারে সরাসরি খুলুন — **কোনো ইনস্টল, লগইন বা API Key লাগে না**।
অ্যান্ড্রয়েড অ্যাপের মতোই একই UI, ভারতীয়/হিন্দু কণ্ঠ ও ফিচার:

- **২১টি Indian & Hindu কণ্ঠ** (বাংলা বাংলাদেশ/ভারত, Indian English, US/UK English, हिन्दी) —
  নমস্কার/नमस्ते প্রিভিউসহ; **১২টি Emotion**, Speed −৫০…+৫০% ও Pitch −২০…+২০ Hz
- **এক কণ্ঠ ও ডায়ালগ মোড** — ২০ স্পিকার পর্যন্ত, `S1:`/`S2:` বা নাম দিয়ে (`মেঘনা:`, `অর্জুন:`),
  প্রতিটি কণ্ঠের ⚙️ **প্রিসেট**, `[pause=500]` বিরতি, **শব্দ → উচ্চারণ অভিধান**
- **🎵 বাঁশি / মন্দিরের ঘণ্টা BGM + Auto Ducking + ✨ Studio Clear** — সম্পূর্ণ ব্রাউজারেই
  (Web Audio + bundled `lamejs`), নিজের মিউজিকও আপলোড করা যায় (≤ ২৫ MB); শুধু ভয়েস হলে
  রি-এনকোড ছাড়াই সাথে সাথে MP3 তৈরি
- **হিস্ট্রি (IndexedDB, সর্বশেষ ৩০টি)** — শোনা, শেয়ার, নাম বদল, MP3/SRT ডাউনলোড, ডিলিট;
  **📤 Share** (ফোনের Share Sheet), **💾 ব্যাকআপ/রিস্টোর**, **📂 TXT/MD ইমপোর্ট**, ড্রাফট অটো-সেভ
- **🐟 Fish Audio (ঐচ্ছিক)** — নিজের API Key ও ৩২-অক্ষরের Voice Model ID দিয়ে নিজস্ব/ক্লোন করা
  কণ্ঠ; কী শুধু আপনার ব্রাউজারে (localStorage) থাকে
- **ফ্রি কণ্ঠের ইঞ্জিন:** পাবলিক Edge-TTS রিলে (Hugging Face Space) — ভয়েস তৈরি ছাড়া
  মিক্স/Clear ইন্টারনেট ছাড়াই কাজ করে। রিলে ব্যস্ত/বন্ধ থাকলে একটু পরে “🔄 আবার যাচাই”
  চাপুন বা Fish Audio কী ব্যবহার করুন। রিলে একটি তৃতীয় পক্ষের ফ্রি সার্ভিস — এর সীমা/উপলব্ধতা
  আমাদের নিয়ন্ত্রণে নয়।

> 🔒 স্ক্রিপ্ট, সেটিংস, হিস্ট্রি, মিউজিক—সব আপনার ব্রাউজারেই থাকে। ভয়েস তৈরি করতে লেখা
> পাবলিক TTS রিলে বা (কী দিলে) Fish Audio-তে পাঠানো হয়। সোর্স ফাইল: `docs/`।

---

## ⚙️ APK নিজে বিল্ড করতে (GitHub Actions — কোনো PC লাগে না)

1. GitHub-এ নতুন রিপোজিটরি বানান (`lws-voice-studio-android`), README যোগ করবেন না।
2. এই প্রজেক্টের সব ফাইল (`.github` ফোল্ডারসহ) আপলোড করুন বা git দিয়ে push করুন:
   ```sh
   git init
   git add .
   git commit -m "Krittika Voice Studio v3.0"
   git branch -M main
   git remote add origin https://github.com/আপনার-নাম/lws-voice-studio-android.git
   git push -u origin main
   ```
3. Actions ট্যাবে **Build APK** নিজে থেকেই চলবে (প্রথমবার FFmpeg ক্যাশ না থাকলে
   ~৩০–৪০ মিনিট, পরে ~১–২ মিনিট)।
4. সবুজ ✓ হলে **Artifacts → Krittika-Voice-Studio-APK** ডাউনলোড করে `app-debug.apk`
   ইনস্টল করুন (নাম বদলে `Krittika-Voice-Studio-v3.0.apk` রাখতে পারেন)।
5. “Unknown sources / এই উৎস থেকে ইনস্টল” অনুমতি দিন → ইনস্টল → অ্যাপ খুলুন।

---

## 🧩 প্রজেক্টের গঠন

```
LWS-Voice-Studio-Android/
├─ app/
│  ├─ build.gradle              # versionCode 4 / v3.0, Chaquopy Python 3.12
│  └─ src/main/
│     ├─ AndroidManifest.xml    # INTERNET, ShareProvider, MainActivity
│     ├─ java/.../
│     │  ├─ MainActivity.java   # WebView UI, KrittikaNative.share, asset কপি, Downloads-এ সেভ
│     │  └─ ShareProvider.java  # MP3/SRT share করার নিরাপদ ContentProvider
│     ├─ python/
│     │  ├─ studio.py           # ★ Windows থেকে হুবহু, অপরিবর্তিত
│     │  ├─ branding.py         # Indian & Hindu ভয়েস নাম, নমস্কার, গেরুয়া থিম
│     │  ├─ features.py         # প্রিসেট, নাম-ডায়ালগ, মিউজিক+Clear, উচ্চারণ, হিস্ট্রি, ব্যাকআপ
│     │  └─ main.py             # লঞ্চার: ফোল্ডার/পোর্ট/ffmpeg/SSL
│     ├─ assets/                # silence_*.mp3, profile.jpg, music/bansuri.mp3, music/temple.mp3
│     └─ res/                   # গেরুয়া ॐ-দিয়া আইকন, strings, colors
├─ docs/                        # ★ ওয়েবসাইট (GitHub Pages, static): index.html, css/, js/, assets/, vendor/
├─ scripts/
│  ├─ build-ffmpeg.sh           # static FFmpeg (arm64) + libmp3lame + libvorbis
│  ├─ make-icon.py              # ॐ + দিয়া + ধ্বনি-তরঙ্গ আইকন জেনারেটর (Pillow+numpy)
│  └─ make-music.py             # বাঁশি ও মন্দিরের ঘণ্টা লুপ সিন্থেসাইজ (stdlib + ffmpeg)
├─ .github/workflows/build-apk.yml
└─ README.md
```

## 🔍 গুরুত্বপূর্ণ তথ্য

- **`studio.py` অপরিবর্তিত** — SHA-256 `53ad5178a018dc8ebc4ae9c7ac6464ac1aaadee6f01a5aa1d13ad5eb8197991c`।
- **ভয়েস, প্রিভিউ ও Fish-এ ইন্টারনেট লাগে**; মিউজিক মিক্স, Studio Clear ও
  Video → Audio এই ফোনেই বান্ডেল করা FFmpeg দিয়ে অফলাইনে হয়।
- MP3/SRT ডাউনলোড → `Downloads/KrittikaVoiceStudio/`; Share করলে Share Sheet খোলে।
- সব সেটিংস `files/KrittikaStudio/`-এ থাকে (`settings.json`, `fish_key.txt`,
  `fish_voice.json`, `output/`, `music/`) — অ্যাপ বন্ধ/আপডেটে হারায় না।
- ⚠️ ব্যাকআপ JSON-এ আপনার Fish API key সাধারণ লেখা হিসেবে থাকে — কারও সাথে শেয়ার করবেন না।
- প্রথম চালুতে ১–২ সেকেন্ড লোডিং স্ক্রিন (ॐ) দেখা যেতে পারে।

## 🛠️ সমস্যা হলে

| সমস্যা | সমাধান |
|---|---|
| বিল্ড লাল (fail) | Actions-এর লগ দেখুন; ইন্টারনেট ঠিক থাকলে আবার **Run workflow** |
| “Unknown sources” বার্তা | সেটিংসে অ্যাপ থেকে ইনস্টল অনুমতি দিন |
| ভয়েস আসছে না | ইন্টারনেট ও ফোনের তারিখ/সময় ঠিক আছে কি না দেখুন |
| Share Sheet খুলছে না | ফাইল তৈরি হওয়ার পর 📤 Share চাপুন; না হলে ⬇️ ডাউনলোড করে শেয়ার করুন |
| APK ইনস্টল হচ্ছে না | পুরনো ডাউনলোড মুছে নতুন করে নামান (v2.1 → v3.0 সরাসরি বসবে) |

---

**লাইসেন্স/কৃতজ্ঞতা:** edge-tts (GPL-3.0), FFmpeg (GPL, লাইসেন্স নোটিশ
`app/src/main/assets/Notices/`-এ), মূল সফটওয়্যার: LWS Voice Studio Portable (GPL)।
