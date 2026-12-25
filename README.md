# Krittika Voice Studio — Android অ্যাপ (মোবাইল ভার্সন)

**Krittika Studio**-র অ্যান্ড্রয়েড অ্যাপ — **Krittika Voice Studio**। ভিত্তি Windows-এর
LWS Voice Studio Portable; `studio.py` **এক লাইনও বদলানো হয়নি** — সব ফিচার একই,
আর UI সম্পূর্ণ ক্লিন (শুধু Krittika Studio ব্র্যান্ডিং):

- সব ভয়েস (বাংলা, English, हिन्दी) — ফ্রি Microsoft নিউরাল ভয়েস (edge-tts)
- Emotion, Insert Pause, ভয়েস Preview, History, থিম
- Dialogue মোড — **২০ স্পিকার পর্যন্ত**, প্রত্যেকের জন্য আলাদা ভয়েস (Edge বা Fish character)
- Google ব্যাকআপ ভয়েস
- **Fish Audio** — API Key (একবার দিলেই অটো-সেভ), Test Key, **অনেকগুলো Character Voice Model** (নাম + Voice Model ID, ঐচ্ছিক নিজের API key), ভয়েস Clone
- Video → Audio (বান্ডেল করা FFmpeg দিয়ে, Windows-এর মতো একই ফরম্যাট: MP3/WAV/M4A/OGG)
- MP3 + SRT ডাউনলোড → ফোনের **Downloads/KrittikaVoiceStudio** ফোল্ডারে সেভ হয়
- **Character Dialogue** — একাধিক Fish character দিয়ে এক অডিওতে অনেক মানুষের কথা, এক ফাইলে (MP3 + SRT)

অ্যাপটা **ব্রাউজার নয়** — নিজস্ব ফুল-স্ক্রিন অ্যাপ উইন্ডোয় UI চলে, ঠিক Windows-এর
.exe-এর মতো।

---

## ⚙️ APK কীভাবে পাবেন (GitHub Actions দিয়ে — কোনো PC লাগে না)

### ১. GitHub অ্যাকাউন্ট বানান
- https://github.com/signup — ফ্রি অ্যাকাউন্ট বানান (ই-মেইল ভেরিফিকেশন লাগবে)।
- GitHub অ্যাপ ফোনে থাকলে ভালো: Play Store থেকে **GitHub** অ্যাপ ইনস্টল করুন।

### ২. নতুন রিপোজিটরি বানান
- GitHub-এ লগইন করে **New repository**:
  - Repository name: `lws-voice-studio-android`
  - **Private** বা **Public** — যেটা খুশি
  - "Add a README" **চেক করবেন না** (এখানে আমাদের README আছে)
- Create Repository চাপুন।

### ৩. এই প্রজেক্টের ফাইলগুলো রিপোজিটরিতে আপলোড করুন
**ফোন থেকে (GitHub অ্যাপ/ওয়েব):**
- রিপোজিটরিতে ঢুকে **Add file → Upload files**
- এই `LWS-Voice-Studio-Android` ফোল্ডারের **সব ফাইল-ফোল্ডার** (app, scripts, .github,
  build.gradle, settings.gradle, gradle.properties, gradlew, gradlew.bat, README.md ইত্যাদি)
  ড্র্যাগ করে আপলোড করুন।
- ⚠️ **`.github` ফোল্ডারটা যেন যায়, নইলে বিল্ড চালবে না।** লুকানো ফাইল দেখাতে
  Android-এর ফাইল ম্যানেজারে "Show hidden files" চালু করুন, কিংবা কম্পিউটারে git
  ব্যবহার করুন।

**কম্পিউটার থেকে (সহজ, git দিয়ে):**
```sh
cd LWS-Voice-Studio-Android
git init
git add .
git commit -m "LWS Voice Studio Android"
git branch -M main
git remote add origin https://github.com/আপনার-নাম/lws-voice-studio-android.git
git push -u origin main
```

### ৪. বিল্ড নিজে চলে যাবে
- ফাইল আপলোড/push করার পর GitHub **Actions** ট্যাবে একটা ওয়ার্কফ্লো শুরু হবে।
- প্রথমবার **৩০–৪০ মিনিট** লাগে (ক্লাউডে FFmpeg কম্পাইল + APK বানানো হয়)। পরেরবার
  অনেক দ্রুত হবে।
- কাজ শেষে সবুজ ✓ দেখাবে।

### ৫. APK ডাউনলোড করুন
- Actions → সফল ওয়ার্কফ্লো → নিচে **Artifacts** → **Krittika-Voice-Studio-APK** → Download
- ফোনে খুললে .zip আসবে; আনজিপ করে `app-debug.apk` বের করে ট্যাপ করে ইনস্টল করুন।
- "Unknown sources / এই উৎস থেকে ইনস্টল" অনুমতি দিন — ইনস্টল হয়ে যাবে।
- **পুরনো LWS Voice Studio অ্যাপ থাকলে আনইনস্টল করে দিন** — নতুন প্যাকেজ
  `com.krittika.voicestudio`। v2.0 থেকে ফিক্সড সাইনিং কী, তাই এরপরের
  আপডেটগুলো সরাসরি বসবে।
- অ্যাপ খুলুন → লোগো ট্যাপ → ভয়েস বানানো শুরু!

---

## 🧩 প্রজেক্টের গঠন

```
LWS-Voice-Studio-Android/
├─ app/
│  ├─ build.gradle              # Chaquopy + Android সেটিং, pip: edge-tts, aiohttp, certifi
│  └─ src/main/
│     ├─ AndroidManifest.xml    # INTERNET অনুমতি, PyApplication, MainActivity
│     ├─ java/.../MainActivity.java   # WebView-এ UI, Downloads-এ সেভ, ফাইল আপলোড
│     ├─ python/
│     │  ├─ studio.py           # ★ Windows থেকে হুবহু, অপরিবর্তিত
│     │  ├─ branding.py         # runtime-এ HTML ক্লিন + Krittika Studio ব্র্যান্ডিং
│     │  ├─ features.py         # একাধিক Fish character, ২০ স্পিকার Dialogue, স্থায়ী সেটিংস
│     │  └─ main.py             # লঞ্চার: ফোল্ডার/পোর্ট/ffmpeg/SSL সার্টিফিকেট
│     └─ assets/                # ffmpeg (CI-তে তৈরি), silence_*.mp3, profile.jpg
├─ scripts/build-ffmpeg.sh      # static FFmpeg (arm64) + libmp3lame + libvorbis বিল্ড
├─ scripts/make-icon.py         # নতুন মাইক লোগো + adaptive icon জেনারেটর
├─ .github/workflows/build-apk.yml  # ক্লাউডে অটো-বিল্ড
└─ README.md
```

## 🔍 গুরুত্বপূর্ণ তথ্য

- **ফিচার ১০০% একই** — `studio.py` SHA-256 মিলিয়ে Windows ফাইলের সাথে হুবহু কপি করা হয়েছে।
- **ভয়েস ও প্রিভিউতে ইন্টারনেট লাগে** (Windows-এর মতোই)। লেখা edge-tts/Fish-এ যায়।
- **Video → Audio স্থানীয়ভাবে** — অ্যাপের ভেতরের FFmpeg দিয়ে, কোনো ইন্টারনেট লাগে না।
- MP3/SRT অ্যাপের ভেতরে `Downloads/KrittikaVoiceStudio/` ফোল্ডারে সেভ হয়।
- Fish Audio-র API Key, সব Character (নাম + Voice Model ID + ঐচ্ছিক API key) ও
  History অ্যাপের প্রাইভেট স্টোরেজ `files/KrittikaStudio/`-এ স্থায়ীভাবে সেভ থাকে —
  অ্যাপ বন্ধ/রিস্টার্ট/আপডেটে হারায় না, আর আপনি Clear/🗑️ না চাপলে (বা অ্যাপ ডেটা
  ক্লিয়ার/আনইনস্টল না করলে) মুছবে না।
- প্রথম চালুতে অল্পক্ষণ "চালু হচ্ছে"-এর মতো থাকতে পারে — এক-দুই সেকেন্ডে UI খুলবে।

## 🛠️ সমস্যা হলে

| সমস্যা | সমাধান |
|---|---|
| বিল্ড লাল (fail) | Actions-এর লগ খুলে Error-টা দেখুন; ইন্টারনেট ভালো হলে আবার **Run workflow** |
| "Unknown sources" বার্তা | সেটিংসে অ্যাপ থেকে ইনস্টল অনুমতি দিন |
| ভয়েস আসছে না | ইন্টারনেট চেক করুন, তারিখ/সময় ঠিক আছে কি না দেখুন |
| APK ইনস্টল হয় না | পুরনো ডাউনলোড ডিলিট করে নতুন করে নামান |

## 💻 কম্পিউটারে নিজে বানাতে চাইলে (ঐচ্ছিক)

Android Studio দিয়ে এই ফোল্ডার খুলুন → আগে `scripts/build-ffmpeg.sh` চালিয়ে
`app/src/main/assets/ffmpeg` ফাইলটা বানান → তারপর Run/Build। Android Studio Gradle
সংস্করণ সেট করলে wrapper নিজেই চলে।

---

**লাইসেন্স/কৃতজ্ঞতা:** edge-tts (GPL-3.0), FFmpeg (GPL, লাইসেন্স নোটিশ `app/src/main/assets/Notices/`-এ),
মূল সফটওয়্যার: LWS Voice Studio Portable (GPL)।
