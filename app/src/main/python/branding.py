"""Krittika Studio branding patch.

studio.py (the original Windows app) is kept byte-for-byte unchanged.
At startup we clean its embedded HTML so the app shows only Krittika Studio
branding: no other person's name/photo, no social or promo links, no ads.
"""

APP_NAME = "Krittika Voice Studio"
STUDIO_NAME = "Krittika Studio"


def apply(studio):
    html = studio.HTML

    # 1. Window title
    html = html.replace("<title>LWS Voice Studio Portable</title>",
                        f"<title>{APP_NAME}</title>")

    # 2. Header brand (the /profile.jpg avatar is now our mic logo)
    html = html.replace(
        '<div class="brandL"><img src="/profile.jpg" alt=""><div class="who">'
        '<b>LWS Voice Studio</b><small>Created by Learn With Shohagh</small></div></div>',
        f'<div class="brandL"><img src="/profile.jpg" alt=""><div class="who">'
        f'<b>{APP_NAME}</b><small>{STUDIO_NAME}</small></div></div>',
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
    # The promo block ends at its own closing </div> followed by maincol/side.
    if start != -1:
        side = html.find('<div class="side">', start)
        if side != -1:
            # remove from the promo opening div up to the closing maincol div
            maincol_end = html.rfind("</div>", start, side)
            if maincol_end != -1:
                html = html[:start] + html[maincol_end:]

    # 7. Local-storage key used by the theme picker
    html = html.replace("lws.theme.", "krittika.theme.")

    # 8. Clean wording for Android (no Windows paths / PC mentions)
    html = html.replace(
        "Audio and subtitles are saved in %LOCALAPPDATA%\\LWS Voice Studio"
        "\\Profiles\\" + studio.PROFILE + "\\output.",
        "Audio and subtitles are saved on this phone.",
    )
    html = html.replace(
        "Files are converted locally in %LOCALAPPDATA%\\LWS Voice Studio"
        "\\Profiles\\" + studio.PROFILE + "\\output.",
        "Files are converted locally on this phone.",
    )
    html = html.replace("Saved keys are stored in plain text on this PC.",
                        "Saved keys are stored in plain text on this phone.")

    # 9. Any leftover old-brand strings
    html = html.replace("LWS Voice Studio Portable", APP_NAME)
    html = html.replace("LWS Voice Studio", APP_NAME)
    html = html.replace("Learn With Shohagh", STUDIO_NAME)
    html = html.replace("Created by " + STUDIO_NAME, STUDIO_NAME)

    studio.HTML = html

    # 10. Server-side links: nothing points to the old author's sites.
    studio.SUPPORT_URL = ""
    studio.FB1_URL = ""
    studio.FB2_URL = ""
    try:
        studio.FB_FILE.unlink(missing_ok=True)
    except OSError:
        pass
