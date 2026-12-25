"""Krittika Studio branding patch (Indian & Hindu voice studio).

studio.py (the original Windows app) is kept byte-for-byte unchanged.
At startup we clean its embedded HTML so the app shows only Krittika Studio
branding: no other person's name/photo, no social or promo links, no ads.
Everything is presented as an Indian / Hindu voice studio: Hindu names for
the built-in voices, Namaste/নমস্কার previews, a saffron (bhagwa) + temple gold
theme, Sanskrit tagline and Indian cultural defaults.
"""

APP_NAME = "Krittika Voice Studio"
STUDIO_NAME = "Krittika Studio"
TAGLINE = "🕉️ भारतीय स्वर · Indian &amp; Hindu Voice Studio"

# Built-in voices: same Microsoft neural voice IDs, now with Indian/Hindu
# names and Namaste/নমস্কার previews instead of the original names.
VOICE_CULTURE = {
    "bn-BD-NabanitaNeural": (
        "মেঘনা — Female (Bangladesh)",
        "নমস্কার! আমি মেঘনা, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।",
    ),
    "bn-BD-PradeepNeural": (
        "অর্জুন — Male (Bangladesh)",
        "নমস্কার! আমি অর্জুন, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।",
    ),
    "bn-IN-TanishaaNeural": (
        "তুলসী — Female (India)",
        "নমস্কার! আমি তুলসী, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।",
    ),
    "bn-IN-BashkarNeural": (
        "মাধব — Male (India)",
        "নমস্কার! আমি মাধব, আপনার স্ক্রিপ্ট আমি পড়ে শোনাব।",
    ),
    "en-US-ChristopherNeural": (
        "Arjun — Male (US)",
        "Namaste! I'm Arjun. I'll read your script in a clear, natural voice.",
    ),
    "en-US-AndrewNeural": (
        "Vihaan — Male (US)",
        "Namaste! I'm Vihaan. I'll read your script in a clear, natural voice.",
    ),
    "en-US-BrianNeural": (
        "Rudra — Male (US)",
        "Namaste! I'm Rudra. I'll read your script in a clear, natural voice.",
    ),
    "en-US-EricNeural": (
        "Ishaan — Male (US)",
        "Namaste! I'm Ishaan. I'll read your script in a calm, clear voice.",
    ),
    "en-US-GuyNeural": (
        "Aarav — Male (US)",
        "Namaste! I'm Aarav. I'll read your script in a clear, natural voice.",
    ),
    "en-US-AriaNeural": (
        "Ananya — Female (US)",
        "Namaste! I'm Ananya. I'll read your script in a clear, natural voice.",
    ),
    "en-US-AvaNeural": (
        "Diya — Female (US)",
        "Namaste! I'm Diya. I'll read your script in a clear, natural voice.",
    ),
    "en-US-EmmaNeural": (
        "Tara — Female (US)",
        "Namaste! I'm Tara. I'll read your script in a warm, natural voice.",
    ),
    "en-US-JennyNeural": (
        "Meera — Female (US)",
        "Namaste! I'm Meera. I'll read your script in a clear, natural voice.",
    ),
    "en-US-MichelleNeural": (
        "Kavya — Female (US)",
        "Namaste! I'm Kavya. I'll read your script in a clear, natural voice.",
    ),
    "en-GB-RyanNeural": (
        "Rohan — Male (UK)",
        "Namaste! I'm Rohan. I'll read your script in a clear British voice.",
    ),
    "en-GB-ThomasNeural": (
        "Dev — Male (UK)",
        "Namaste! I'm Dev. I'll read your script in a clear British voice.",
    ),
    "en-GB-SoniaNeural": (
        "Priya — Female (UK)",
        "Namaste! I'm Priya. I'll read your script in a clear British voice.",
    ),
    "en-GB-LibbyNeural": (
        "Isha — Female (UK)",
        "Namaste! I'm Isha. I'll read your script in a clear British voice.",
    ),
    "hi-IN-MadhurNeural": (
        "आर्यन — Male (India)",
        "नमस्ते! मैं आर्यन हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगा।",
    ),
    "hi-IN-SwaraNeural": (
        "सीता — Female (India)",
        "नमस्ते! मैं सीता हूँ, मैं आपकी स्क्रिप्ट पढ़कर सुनाऊँगी।",
    ),
    "g:bn": (
        "গায়ত্রী — Female (Google backup)",
        "নমস্কার! আমি গায়ত্রী, এটি গুগলের ব্যাকআপ ভয়েস।",
    ),
    "g:en": (
        "Gayatri — Female (Google backup)",
        "Namaste! I'm Gayatri, this is the Google backup voice.",
    ),
}

SAFFRON_CSS = r"""
/* 🪔 Indian & Hindu saffron (bhagwa) + temple gold theme — default */
:root[data-theme="saffron"]{
  color-scheme:light;
  --ui-page:#fff6e6;--ui-surface:#fffdf8;--ui-muted:#fdf0da;--ui-ink:#3a1c07;
  --ui-secondary:#6b3f1d;--ui-hint:#8a5a2b;--ui-lineSoft:#f0dcc0;--ui-strong:#e3c69f;
  --ui-soft:#ffe7c2;--ui-edge:#f2b45c;--ui-primary:#e8751a;--ui-button:#c95a0c;
  --ui-deep:#8f3605;--ui-link:#c2410c;--ui-focus:#f97316;
  --ui-good:#0b6e42;--ui-goodBg:#e9f8ee;--ui-goodLine:#b6e6cd;
  --ui-bad:#b91c1c;--ui-badBg:#fef2f2;--ui-badLine:#fecaca;
  --ui-header:rgba(255,248,236,.94);--ui-shadow:rgba(120,53,15,.13);
  --ui-glow:rgba(232,117,26,.26);
}
:root[data-theme="saffron"] body{
  background:radial-gradient(ellipse at 22% 0,#ffe1b0 0%,transparent 52%),
    linear-gradient(135deg,#fff8ed 0%,#fffdf8 48%,#fff1d6 100%) fixed;
}
[data-theme="saffron"] .brandL .who small{color:#8f3605;opacity:1;font-weight:600}
[data-theme="saffron"] .brandL img{border-color:#e8751a;box-shadow:0 0 0 3px #ffe7c2}
[data-theme="saffron"] header{border-bottom:2px solid #f2b45c}
[data-theme="saffron"] #fishSection summary,
[data-theme="saffron"] #advSection summary{color:#8f3605}
[data-theme="saffron"] .script small{color:#8f3605}
body{font-family:'Noto Sans Bengali','Noto Sans Devanagari','Segoe UI',system-ui,sans-serif}
"""


def _apply_culture(studio):
    """Hindu/Indian names + Namaste previews for every built-in voice."""
    voices = []
    for group, name, vid, preview in studio.VOICES:
        if vid in VOICE_CULTURE:
            name, preview = VOICE_CULTURE[vid]
        voices.append((group, name, vid, preview))
    studio.VOICES = voices
    studio.VOICE_IDS = {v[2] for v in voices}
    studio.VOICE_PREVIEW = {v[2]: v[3] for v in voices}


def apply(studio):
    _apply_culture(studio)

    html = studio.HTML

    # 1. Window title + saffron theme color
    html = html.replace(
        "<title>LWS Voice Studio Portable</title>",
        f"<title>{APP_NAME} — भारतीय स्वर</title>",
    )
    html = html.replace(
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        '<meta name="theme-color" content="#c95a0c">',
        1,
    )

    # 2. Header brand (the /profile.jpg avatar is now our saffron mic logo)
    html = html.replace(
        '<div class="brandL"><img src="/profile.jpg" alt=""><div class="who">'
        '<b>LWS Voice Studio</b><small>Created by Learn With Shohagh</small></div></div>',
        f'<div class="brandL"><img src="/profile.jpg" alt=""><div class="who">'
        f'<b>{APP_NAME}</b><small>{TAGLINE}</small></div></div>',
    )

    # 3. Header nav (Facebook / YouTube / Website / Support / Buy Subscription)
    start = html.find("<nav>")
    end = html.find("</nav>", start)
    if start != -1 and end != -1:
        html = html[:start] + html[end + len("</nav>"):]

    # 4. Scrolling promo ribbon (ChatGPT/Gemini/CapCut ads + WhatsApp link)
    start = html.find('<div id="ribbon">')
    layout = html.find('<div class="layout" id="studioView">')
    if start != -1 and layout != -1 and start < layout:
        html = html[:start] + "\n" + html[layout:]

    # 5. JS handler that controls the removed ribbon
    start = html.find("$('pauseRoll').onclick=")
    if start != -1:
        end = html.find("\n", start)
        html = html[:start] + html[end + 1:] if end != -1 else html[:start]

    # 6. Promo cards (digital services / graphic design courses) in main column
    start = html.find('<div class="promo">')
    if start != -1:
        side = html.find('<div class="side">', start)
        if side != -1:
            maincol_end = html.rfind("</div>", start, side)
            if maincol_end != -1:
                html = html[:start] + html[maincol_end:]

    # 7. Theme picker: new saffron default, old saved "brand" migrates to it
    html = html.replace("lws.theme.", "krittika.theme.")
    html = html.replace(
        "const apply=v=>{root.dataset.theme=['brand','black','pink','violet','mint','midnight'].includes(v)?v:'brand'};",
        "const apply=v=>{if(v==='brand')v='saffron';"
        "root.dataset.theme=['saffron','black','pink','violet','mint','midnight']"
        ".includes(v)?v:'saffron'};",
    )
    html = html.replace(
        '<option value="brand">Brand</option>',
        '<option value="saffron">🪔 भारत (Saffron)</option>',
    )

    # 8. Indian & Hindu default script text and hints
    html = html.replace(
        '<textarea id="text" placeholder="Type or paste your Bengali or English script here..."></textarea>',
        '<textarea id="text" placeholder="এখানে আপনার বাংলা, हिंदी বা English স্ক্রিপ্ট লিখুন..."></textarea>',
    )
    html = html.replace(
        "$('text').placeholder='Type or paste your Bengali or English script here...'",
        "$('text').placeholder='এখানে আপনার বাংলা, हिंदी বা English স্ক্রিপ্ট লিখুন...'",
    )
    html = html.replace(
        r"$('text').placeholder='S1: First person\'s line...\nS2: Second person\'s reply...\nS3: Third person\'s line...\n(one number per speaker)'",
        r"$('text').placeholder='S1: নমস্কার! আপনি কেমন আছেন?\nS2: আমি ভালো আছি, ধন্যবাদ।\nS3: আপনার দিন শুভ হোক।\n(অথবা character-এর নাম: অর্জুন: নমস্কার! ...)'",
    )
    old_note = (
        "<p class=\"note\">Write the script like this:<br>S1: Assalamu Alaikum, how are you?"
        "<br>S2: Walaikum Assalam, I'm fine.<br>For every speaker you add, start the line with "
        "that number (S1, S2, S3, S4...). A line without a tag belongs to the previous speaker. "
        "To remove a speaker, press the ✖ next to it.</p>"
    )
    new_note = (
        "<p class=\"note\">Write the script like this:<br>"
        "S1: নমস্কার! আপনি কেমন আছেন?<br>"
        "S2: আমি ভালো আছি, ধন্যবাদ।<br>"
        "<b>অথবা সরাসরি নাম লিখুন:</b><br>"
        "অর্জুন: নমস্কার, আমি অর্জুন বলছি।<br>"
        "মেঘনা: আর আমি মেঘনা, সবাই কেমন আছেন?<br>"
        "You can also write character/voice names directly instead of S1/S2. "
        "A line without a tag continues the previous speaker. Tap ✖ to remove a speaker.</p>"
    )
    html = html.replace(old_note, new_note)

    html = html.replace(
        "Script editor<small>Voice generation requires internet</small>",
        "📜 Script Editor <span class=\"hindiTag\">भारतीय स्वर</span>"
        "<small>🎙️ Indian &amp; Hindu voices · Internet required</small>",
    )
    html = html.replace("<h3>MODE</h3>", "<h3>MODE · মোড</h3>")
    html = html.replace("<h3>VOICE</h3>", "<h3>VOICE · কণ্ঠ</h3>")

    # 9. Clean wording for Android (no Windows paths / PC mentions)
    html = html.replace(
        "Audio and subtitles are saved in %LOCALAPPDATA%\\LWS Voice Studio"
        "\\Profiles\\" + studio.PROFILE + "\\output.",
        "অডিও ও সাবটাইটেল এই ফোনেই সেভ হয়।",
    )
    html = html.replace(
        "Files are converted locally in %LOCALAPPDATA%\\LWS Voice Studio"
        "\\Profiles\\" + studio.PROFILE + "\\output.",
        "ফাইলগুলো এই ফোনেই কনভার্ট হয়।",
    )
    html = html.replace("Saved keys are stored in plain text on this PC.",
                        "Saved keys are stored in plain text on this phone.")

    # 10. Any leftover old-brand strings
    html = html.replace("LWS Voice Studio Portable", APP_NAME)
    html = html.replace("LWS Voice Studio", APP_NAME)
    html = html.replace("Learn With Shohagh", STUDIO_NAME)
    html = html.replace("Created by " + STUDIO_NAME, STUDIO_NAME)

    # 11. Saffron/Indian styles last so they win the cascade
    css = "<style>" + SAFFRON_CSS + "</style>"
    html = html.replace("</head>", css + "</head>", 1)

    studio.HTML = html

    # 12. Server-side links: nothing points to the old author's sites.
    studio.SUPPORT_URL = ""
    studio.FB1_URL = ""
    studio.FB2_URL = ""
    try:
        studio.FB_FILE.unlink(missing_ok=True)
    except OSError:
        pass
