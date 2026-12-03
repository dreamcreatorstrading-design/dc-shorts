"""Dream Creators daily motivation Short: build -> upload to YouTube -> share on Discord.
Usage: python make_short.py --slot 0936 [--voice] [--dry-run]
"""
import re, argparse, json, os, random, subprocess, textwrap, sys, glob, urllib.request, urllib.parse
from datetime import datetime, timezone, timedelta
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out"); os.makedirs(OUT, exist_ok=True)
STATE = os.path.join(ROOT, "used.json")
W, H = 1080, 1920
IST = timezone(timedelta(hours=5, minutes=30))
SEARCHES = ["sunrise mountain", "city night aerial", "ocean waves", "forest fog", "clouds timelapse",
            "man walking alone", "road trip", "night sky stars", "rain window", "running athlete",
            "office city lights", "waterfall", "desert dunes", "eagle flying", "lighthouse sea"]


def font_path(name):
    p = os.path.join(ROOT, "fonts", name)
    return p if os.path.exists(p) else os.path.join(ROOT, name)


def sh(cmd):
    print("+", " ".join(cmd)[:200]); subprocess.run(cmd, check=True)


def load_state():
    if os.path.exists(STATE):
        return json.load(open(STATE))
    return {"quotes": [], "videos": [], "music": [], "log": []}


def ai_quote(state):
    """Fresh Tamil+English trader-mindset quote from free AI (Gemini free tier, else Pollinations)."""
    recent = [t for t in state.get("texts", [])][-60:]
    topic = random.choice(["patience", "discipline", "risk management", "handling losses", "consistency", "emotional control",
                           "self belief", "process over profit", "learning from mistakes", "focus", "hard work", "waiting for the setup",
                           "confidence", "humility", "long-term vision", "journaling", "rest and health", "not overtrading"])
    prompt = (f"Write ONE short, original, positive trader-mindset motivation quote about {topic} for a Tamil forex trading channel. "
              "No currency pair names, no financial advice, max 14 English words. Also give a natural, simple spoken Tamil version "
              "(Tamil script, everyday words a trader would use, English trading words like டிரேட்/ஸ்டாப் லாஸ் allowed). "
              f"Do not repeat or paraphrase any of these: {json.dumps(recent, ensure_ascii=False)}. "
              'Reply ONLY with JSON: {"en": "...", "ta": "..."}')
    outs = []
    key = os.environ.get("GEMINI_API_KEY")
    try:
        if key:
            url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
            body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 1.1, "responseMimeType": "application/json"}}
            r = json.load(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60))
            outs.append(r["candidates"][0]["content"]["parts"][0]["text"])
        else:
            outs.append(urllib.request.urlopen("https://text.pollinations.ai/" + urllib.parse.quote(prompt) + "?json=true&seed=" + str(random.randint(1, 10**9)), timeout=90).read().decode())
        txt = outs[0].strip().strip("`").removeprefix("json").strip()
        q = json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
        if q.get("en") and q.get("ta") and q["en"] not in recent:
            return q
    except Exception as e:
        print("AI quote failed, using list:", e)
    return None


def pick_quote(state):
    q = ai_quote(state)
    if q:
        state.setdefault("texts", []).append(q["en"])
        return q, 999
    quotes = json.load(open(os.path.join(ROOT, "quotes.json")))
    free = [i for i in range(len(quotes)) if i not in state["quotes"]]
    if not free:
        sys.exit("ALL QUOTES USED - add new quotes to quotes.json")
    i = random.choice(free); state["quotes"].append(i); state.setdefault("texts", []).append(quotes[i]["en"])
    return quotes[i], len(free) - 1


def get_json(url, headers):
    req = urllib.request.Request(url, headers=headers)
    return json.load(urllib.request.urlopen(req, timeout=60))


def pick_background(state, path):
    try:
        c = stock_video(state, path)
        if c:
            return c
    except Exception as e:
        print("::warning::stock video failed, using gradient:", e)
    return gradient_bg(path)


def stock_video(state, path):
    key = os.environ.get("PIXABAY_API_KEY") or os.environ.get("PEXELS_API_KEY") or ""
    if re.fullmatch(r"\d+-[0-9a-f]+", key.strip()):  # Pixabay key (Pexels paused new keys)
        key = key.strip()
        for _ in range(6):
            q = random.choice(SEARCHES)
            url = "https://pixabay.com/api/videos/?" + urllib.parse.urlencode(
                {"key": key, "q": q, "per_page": 50, "page": random.randint(1, 2), "safesearch": "true"})
            hits = [h for h in get_json(url, {}).get("hits", []) if f"pb{h['id']}" not in state["videos"] and h.get("duration", 0) >= 8]
            random.shuffle(hits)
            for h in hits:
                v = h["videos"].get("large") or {}
                if (v.get("height") or 0) < 1080:
                    v = h["videos"].get("medium") or {}
                if v.get("url") and (v.get("height") or 0) >= 1080:
                    urllib.request.urlretrieve(v["url"], path)
                    state["videos"].append(f"pb{h['id']}")
                    return f"Video by {h.get('user', 'Pixabay')} on Pixabay"
    elif key:
        for _ in range(6):
            q = random.choice(SEARCHES)
            url = "https://api.pexels.com/videos/search?" + urllib.parse.urlencode(
                {"query": q, "orientation": "portrait", "size": "large", "per_page": 40, "page": random.randint(1, 3)})
            vids = [v for v in get_json(url, {"Authorization": key}).get("videos", []) if v["id"] not in state["videos"] and v["duration"] >= 8]
            random.shuffle(vids)
            for v in vids:
                files = [f for f in v["video_files"] if (f.get("height") or 0) >= 1600 and f.get("file_type") == "video/mp4"]
                if files:
                    f = min(files, key=lambda f: f["height"])
                    urllib.request.urlretrieve(f["link"], path)
                    state["videos"].append(v["id"])
                    return f"Video by {v['user']['name']} on Pexels"
    return ""


def gradient_bg(path):
    hue = random.randint(0, 359)
    sh(["ffmpeg", "-y", "-f", "lavfi", "-i", f"gradients=s={W}x{H}:c0=0x0b1a2e:c1=0x1d3b5c:speed=0.008:seed={random.randint(1,9999)}",
        "-t", "20", "-vf", f"hue=h={hue}", "-pix_fmt", "yuv420p", path])
    return ""


def pick_music(state, path, dur):
    tracks = sorted(glob.glob(os.path.join(ROOT, "music", "*.mp3")))
    free = [t for t in tracks if os.path.basename(t) not in state["music"]]
    if free:
        t = random.choice(free); state["music"].append(os.path.basename(t))
        sh(["ffmpeg", "-y", "-i", t, "-t", str(dur), "-af", f"afade=in:d=1,afade=out:st={dur-2}:d=2", path])
        return
    # fallback: unique soft ambient pad (random key + chord), copyright-free by construction
    root = random.choice([110, 116.5, 123.5, 130.8, 138.6, 146.8])
    chord = random.choice([(1, 1.26, 1.5), (1, 1.19, 1.5), (1, 1.5, 2), (1, 1.33, 1.68)])
    srcs = "+".join(f"0.18*sin(2*PI*{root*m:.2f}*t)*(0.6+0.4*sin(2*PI*0.{random.randint(1,4)}*t))" for m in chord)
    sh(["ffmpeg", "-y", "-f", "lavfi", "-i", f"aevalsrc='{srcs}':s=44100:d={dur}",
        "-af", f"aecho=0.8:0.7:120|240:0.4|0.25,lowpass=f=1800,afade=in:d=2,afade=out:st={dur-2}:d=2,volume=0.9", path])


def make_voice(text, path):
    sh(["edge-tts", "--voice", "ta-IN-ValluvarNeural", "--rate=-18%", "--text", text, "--write-media", path])
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def draw_card(q, path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    ta = ImageFont.truetype(font_path("NotoSansTamil-Bold.ttf"), 64)
    en = ImageFont.truetype(font_path("NotoSans-Bold.ttf"), 54)
    small = ImageFont.truetype(font_path("NotoSans-Bold.ttf"), 40)
    ta_lines = textwrap.wrap(q["ta"], 20); en_lines = textwrap.wrap(q["en"], 26)
    blocks = [(l, ta, (255, 214, 90)) for l in ta_lines] + [("", en, None)] + [(l, en, (255, 255, 255)) for l in en_lines]
    lh = lambda f: f.size + 34
    total = sum(lh(f) for _, f, _ in blocks)
    y = (H - total) // 2
    d.rounded_rectangle((60, y - 70, W - 60, y + total + 50), 40, fill=(0, 0, 0, 120))
    for text, f, col in blocks:
        if text:
            tw = d.textlength(text, font=f)
            d.text(((W - tw) / 2, y), text, font=f, fill=col, stroke_width=3, stroke_fill=(0, 0, 0))
        y += lh(f)
    tag = "DREAM CREATORS • Trader Mindset"
    d.text(((W - d.textlength(tag, font=small)) / 2, H - 260), tag, font=small, fill=(255, 214, 90), stroke_width=2, stroke_fill=(0, 0, 0))
    img.save(path)


def render(bg, card, music, voice, dur, out):
    vf = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps=30,eq=brightness=-0.08:saturation=1.1,"
          f"zoompan=z='min(zoom+0.0004,1.08)':d=1:s={W}x{H}:fps=30[bg];[bg][1:v]overlay=0:0:format=auto,"
          f"fade=in:d=0.6,fade=out:st={dur-0.8}:d=0.8,format=yuv420p[v]")
    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", bg, "-loop", "1", "-i", card, "-i", music]
    if voice:
        cmd += ["-i", voice]
        af = "[2:a]volume=0.35[m];[3:a]adelay=800|800,volume=1.6[vo];[m][vo]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        af = "[2:a]volume=0.9[a]"
    cmd += ["-filter_complex", vf + ";" + af, "-map", "[v]", "-map", "[a]", "-t", f"{dur}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    sh(cmd)


def course_text():
    p = os.path.join(ROOT, "course.txt")
    if not os.path.exists(p):
        return ""
    return "\n".join(l for l in open(p, encoding="utf-8").read().splitlines() if not l.startswith("#")).strip()


def youtube():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], client_id=os.environ["YT_CLIENT_ID"],
                        client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    return build("youtube", "v3", credentials=creds)


def upload(path, q, credit):
    from googleapiclient.http import MediaFileUpload
    yt = youtube()
    title = f"{q['en'][:60].rstrip('.')} | டிரேடர் மனநிலை 🔥 #shorts"[:100]
    course = course_text()
    desc = "\n".join(filter(None, [q["ta"], q["en"], "",
        "டிரேடிங் மனநிலை & ஒழுக்கம் — Dream Creators Tamil Trading motivation.", "", course, "", credit,
        "⚠️ Educational content only. Not financial advice.", "",
        "#shorts #tradingmotivation #tradingtamil #tradermindset #forextamil #tamiltrader #dreamcreators"]))
    tags = ["trading motivation", "trading tamil", "trader mindset", "forex tamil", "tamil trading", "dream creators", "shorts"]
    body = {"snippet": {"title": title, "description": desc[:4900], "tags": tags, "categoryId": "27",
                        "defaultLanguage": "ta", "defaultAudioLanguage": "ta"},
            "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}}
    vid = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(path, chunksize=-1, resumable=True)).execute()["id"]
    if course:  # first comment with course details (pin it in Studio; API cannot pin)
        yt.commentThreads().insert(part="snippet", body={"snippet": {"videoId": vid, "topLevelComment": {"snippet": {"textOriginal": course}}}}).execute()
    return vid


def discord(q, url):
    hook = os.environ.get("DISCORD_WEBHOOK_URL")
    if not hook:
        return
    msg = f"🔥 **இன்றைய டிரேடர் மனநிலை / Today's Trader Mindset**\n\n{q['ta']}\n*{q['en']}*\n\n▶️ {url}"
    req = urllib.request.Request(hook, data=json.dumps({"content": msg}).encode(), headers={"Content-Type": "application/json", "User-Agent": "DC-Shorts"})
    urllib.request.urlopen(req, timeout=30)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--slot", required=True); ap.add_argument("--voice", action="store_true")
    ap.add_argument("--dry-run", action="store_true"); a = ap.parse_args()
    random.seed(); state = load_state()
    q, left = pick_quote(state)
    bg, card, mus, vo, out = (os.path.join(OUT, n) for n in ("bg.mp4", "card.png", "music.m4a", "voice.mp3", f"short_{a.slot}.mp4"))
    credit = pick_background(state, bg)
    dur = 12.0
    voice = None
    if a.voice:
        dur = max(12.0, make_voice(q["ta"] + " . " + q["en"], vo) + 2.5); voice = vo
    pick_music(state, mus, dur)
    draw_card(q, card)
    render(bg, card, mus, voice, dur, out)
    if a.dry_run:
        print("DRY RUN ok:", out); json.dump(state, open(STATE, "w"), ensure_ascii=False, indent=1); return
    vid = upload(out, q, credit)
    url = f"https://youtube.com/shorts/{vid}"
    discord(q, url)
    state["log"].append({"at": datetime.now(IST).isoformat(timespec="minutes"), "slot": a.slot, "video": vid, "quotes_left": left})
    json.dump(state, open(STATE, "w"), ensure_ascii=False, indent=1)
    print("UPLOADED", url, "quotes left:", left)
    if left < 15:
        print("::warning::Only", left, "quotes left - add more to quotes.json")


if __name__ == "__main__":
    main()
