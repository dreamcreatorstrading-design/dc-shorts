"""Dream Creators Shorts scheduler (old-Claude style).
  python scheduler.py make N      -> create N Shorts, upload as scheduled (private + publishAt) into next free slots
  python scheduler.py discord     -> post newly-published channel Shorts to Discord
Slots (IST): 09:36, 15:33, 18:39  — same as the existing schedule.
"""
import json, os, random, re, subprocess, sys, textwrap, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out"); os.makedirs(OUT, exist_ok=True)
STATE = os.path.join(ROOT, "sched.json")
IST = timezone(timedelta(hours=5, minutes=30))
SLOTS = [(9, 36), (15, 33), (18, 39)]
W, H = 1080, 1920
GOLD, WHITE, GREY = (232, 184, 74), (245, 245, 245), (150, 150, 150)
CARD = (90, 560, 990, 1360)  # x0,y0,x1,y1
MAX_AHEAD_DAYS = 120
OLD_SCHEDULE_UNTIL = (2026, 12, 22, 18, 39)  # old Shorts already scheduled up to here (IST)
VIDEO_TOPICS = ["ocean", "sunrise", "sunset", "mountain", "forest", "city", "clouds", "road", "rain", "sky",
                "waterfall", "desert", "river", "snow", "lake", "beach", "night", "nature", "running", "sport"]
FOOTER = ("Follow Dream Creators for daily motivation & trader mindset 🔥\n"
          "📲 Learn trading in Tamil – WhatsApp: 9842407109\n🔗 https://linktr.ee/dreamcreatorstrading")
TAGS = {"motivation": "#shorts #motivation #tamilmotivation #mindset #selfimprovement #success #dreamcreators",
        "trader": "#shorts #tradermindset #trading #tamiltrading #forex #smc #motivation #dreamcreators"}


def F(name, size):
    return ImageFont.truetype(os.path.join(ROOT, name), size)


def sh(cmd):
    print("+", " ".join(cmd)[:160]); subprocess.run(cmd, check=True)


def load_state():
    s = json.load(open(STATE)) if os.path.exists(STATE) else {}
    for k, v in {"items": [], "videos": [], "posted": [], "titles": []}.items():
        s.setdefault(k, v)
    return s


def save_state(s):
    json.dump(s, open(STATE, "w"), ensure_ascii=False, indent=1)


# ---------------- YouTube ----------------
def yt():
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    c = Credentials(None, refresh_token=os.environ["YT_REFRESH_TOKEN"], client_id=os.environ["YT_CLIENT_ID"],
                    client_secret=os.environ["YT_CLIENT_SECRET"], token_uri="https://oauth2.googleapis.com/token")
    return build("youtube", "v3", credentials=c, cache_discovery=False)


def uploads_id(y):
    return y.channels().list(part="contentDetails", mine=True).execute()["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]


def scan_channel(y, pages=40):
    """Return (all titles, set of occupied scheduled slots {iso: videoId})."""
    pl, tok, titles, ids = uploads_id(y), None, [], []
    for _ in range(pages):
        r = y.playlistItems().list(part="snippet", playlistId=pl, maxResults=50, pageToken=tok).execute()
        for it in r["items"]:
            titles.append(it["snippet"]["title"]); ids.append(it["snippet"]["resourceId"]["videoId"])
        tok = r.get("nextPageToken")
        if not tok:
            break
    occupied = {}
    for i in range(0, len(ids), 50):
        for v in y.videos().list(part="status", id=",".join(ids[i:i + 50])).execute()["items"]:
            p = v["status"].get("publishAt")
            if p and v["status"].get("privacyStatus") == "private":
                d = datetime.fromisoformat(p.replace("Z", "+00:00")).astimezone(IST)
                occupied.setdefault(d.strftime("%Y-%m-%dT%H:%M"), []).append(v["id"])
    return titles, occupied


def free_slot(after, occupied):
    s = next_slot(after)
    while s.strftime("%Y-%m-%dT%H:%M") in occupied:
        s = next_slot(s)
    return s


def next_slot(after):
    a = after.astimezone(IST)
    for add in range(0, 3):
        day = (a + timedelta(days=add)).date()
        for hh, mm in SLOTS:
            s = datetime(day.year, day.month, day.day, hh, mm, tzinfo=IST)
            if s > a:
                return s
    raise RuntimeError("no slot")


# ---------------- content ----------------
KINDS = [("quote", 45), ("they_me", 20), ("pov", 20), ("lessons", 15)]


def ai_content(recent):
    kind = random.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
    cat = "trader" if random.random() < 0.25 else "motivation"
    topic = "trading discipline, risk, patience, losses, consistency" if cat == "trader" else \
        random.choice(["discipline", "hard work", "self belief", "consistency", "patience", "failure and comeback",
                       "habits", "focus", "dreams and goals", "early mornings", "growth", "courage", "gratitude"])
    fmt = {"quote": "a short two-part quote; line1 is the setup, line2 the punch",
           "they_me": 'line1 starts with "They: " (a question people ask), line2 starts with "Me: " (a strong answer)',
           "pov": 'line1 is "POV:" plus the scene, line2 continues it (one sentence split in two)',
           "lessons": 'line1 is a list title like "Habits That Build Discipline:", line2 is exactly 5 numbered items "1. ... 2. ... 3. ... 4. ... 5. ..." each 2-4 words'}[kind]
    prompt = (f"Create ONE original Tamil-audience motivation Short text about {topic}. Format: {fmt}. "
              "English must be simple and powerful, total under 22 words (lessons may be longer). No currency pairs, no financial advice. "
              "Also give: title (catchy Title Case, under 60 chars, no emoji; for lessons end with ' (5 Lessons)'), "
              "highlight (2-4 words copied exactly from line2 to show in gold; for lessons copy from line1), "
              "ta (natural Tamil translation of the core message in Tamil script, short, literary like 'நம்பு… பிறகு கட்டியெழுப்பு.'), "
              "emoji (one fitting emoji). "
              f"It must be different from all of these existing titles: {json.dumps(recent[-80:], ensure_ascii=False)}. "
              'Reply ONLY JSON: {"line1":"","line2":"","title":"","highlight":"","ta":"","emoji":""}')
    raw = None
    key = os.environ.get("GEMINI_API_KEY")
    for attempt in range(4):
        try:
            if key:
                url = f"https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent?key={key}"
                body = {"contents": [{"parts": [{"text": prompt}]}], "generationConfig": {"temperature": 1.1, "responseMimeType": "application/json"}}
                r = json.load(urllib.request.urlopen(urllib.request.Request(url, json.dumps(body).encode(), {"Content-Type": "application/json"}), timeout=60))
                raw = r["candidates"][0]["content"]["parts"][0]["text"]
            else:
                raw = urllib.request.urlopen("https://text.pollinations.ai/" + urllib.parse.quote(prompt) +
                                             f"?json=true&seed={random.randint(1, 10**9)}", timeout=120).read().decode()
            q = json.loads(raw[raw.find("{"): raw.rfind("}") + 1])
            if all(q.get(k) for k in ("line1", "line2", "title", "ta")) and q["title"].lower() not in {t.lower() for t in recent}:
                q.update(kind=kind, cat=cat); q.setdefault("emoji", "🔥"); q.setdefault("highlight", "")
                return q
        except Exception as e:
            print("AI attempt failed:", e)
    raise RuntimeError("AI content failed")


# ---------------- media ----------------
def mixkit_video(state, path):
    for _ in range(8):
        topic = random.choice(VIDEO_TOPICS)
        page = random.randint(1, 3)
        url = f"https://mixkit.co/free-stock-video/{topic}/" + (f"?page={page}" if page > 1 else "")
        try:
            html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
        except Exception as e:
            print("mixkit page failed", e); continue
        ids = [i for i in dict.fromkeys(re.findall(r"assets\.mixkit\.co/videos/(\d+)/\1-720\.mp4", html)) if f"mk{i}" not in state["videos"]]
        random.shuffle(ids)
        for i in ids:
            try:
                urllib.request.urlretrieve(f"https://assets.mixkit.co/videos/{i}/{i}-720.mp4", path)
                if os.path.getsize(path) > 200_000:
                    state["videos"].append(f"mk{i}")
                    return True
            except Exception as e:
                print("mixkit dl failed", e)
    return False


def music(path, dur):
    root = random.choice([110, 116.5, 123.5, 130.8, 138.6, 146.8, 155.6])
    chord = random.choice([(1, 1.26, 1.5), (1, 1.19, 1.5), (1, 1.5, 2), (1, 1.33, 1.68), (1, 1.26, 1.68)])
    src = "+".join(f"0.17*sin(2*PI*{root*m:.2f}*t)*(0.6+0.4*sin(2*PI*0.{random.randint(1,4)}*t))" for m in chord)
    beat = f"+0.10*sin(2*PI*55*t)*exp(-8*mod(t,{random.choice([0.5,0.6,0.75])}))"
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{src}{beat}':s=44100:d={dur}",
        "-af", f"aecho=0.8:0.6:120|240:0.35|0.2,lowpass=f=2200,afade=in:d=1.5,afade=out:st={dur-1.5}:d=1.5", path])


def wrap_words(draw, words, font, maxw):
    lines, cur = [], []
    for w in words:
        test = " ".join(x for x, _ in cur + [(w[0], 0)])
        if cur and draw.textlength(test, font=font) > maxw:
            lines.append(cur); cur = []
        cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def text_layer(text, highlight, path, size=58, top=200, bottom=520, gold_all=False):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    reg, bold = F("NotoSerif-Regular.ttf", size), F("NotoSerif-Bold.ttf", size)
    hl = set(re.sub(r"[^\w' ]", "", highlight.lower()).split())
    paras = text.split("\n")
    rows = []
    for p in paras:
        words = [(w, gold_all or re.sub(r"[^\w']", "", w.lower()) in hl) for w in p.split()]
        rows += wrap_words(d, words, bold, 860)
    lh = int(size * 1.35)
    while len(rows) * lh > bottom - top and size > 34:  # shrink if too tall
        return text_layer(text, highlight, path, size - 4, top, bottom, gold_all)
    y = top + ((bottom - top) - len(rows) * lh) // 2
    for row in rows:
        widths = [d.textlength(w + " ", font=bold if g else reg) for w, g in row]
        x = (W - sum(widths)) / 2
        for (w, g), wd in zip(row, widths):
            d.text((x, y), w, font=bold if g else reg, fill=GOLD if g else WHITE)
            x += wd
        y += lh
    img.save(path)


def static_layer(ta, path):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    tf = F("NotoSansTamil-Regular.ttf", 38)
    y = CARD[3] + 40
    for line in textwrap.wrap(ta, 34)[:3]:
        d.text(((W - d.textlength(line, font=tf)) / 2, y), line, font=tf, fill=WHITE); y += 58
    d.line([(W / 2 - 40, 1690), (W / 2 + 40, 1690)], fill=GOLD, width=3)
    bf = F("NotoSerif-Bold.ttf", 34); name = "D R E A M   C R E A T O R S"
    d.text(((W - d.textlength(name, font=bf)) / 2, 1712), name, font=bf, fill=WHITE)
    hf = F("NotoSans-Regular.ttf", 24); hd = "@dreamcreators3827"
    d.text(((W - d.textlength(hd, font=hf)) / 2, 1766), hd, font=hf, fill=GREY)
    img.save(path)
    m = Image.new("L", (CARD[2] - CARD[0], CARD[3] - CARD[1]), 0)
    ImageDraw.Draw(m).rounded_rectangle((0, 0, m.width - 1, m.height - 1), 36, fill=255)
    m.save(os.path.join(OUT, "mask.png"))


def render(q, bg, out):
    dur, sw = 11.0, 4.5
    if q["kind"] == "lessons":
        a_txt, b_txt = q["line1"], q["line2"].replace(" 2.", "\n2.").replace(" 3.", "\n3.").replace(" 4.", "\n4.").replace(" 5.", "\n5.")
        text_layer(a_txt, "", os.path.join(OUT, "A.png"), 62, gold_all=True)
        text_layer(q["line1"] + "\n" + b_txt, q["line1"], os.path.join(OUT, "B.png"), 40, 120, 540)
        dur = 14.0
    else:
        text_layer(q["line1"], "", os.path.join(OUT, "A.png"))
        text_layer(q["line2"], q.get("highlight", ""), os.path.join(OUT, "B.png"))
    static_layer(q["ta"], os.path.join(OUT, "S.png"))
    music(os.path.join(OUT, "m.m4a"), dur)
    cw, ch = CARD[2] - CARD[0], CARD[3] - CARD[1]
    fc = (f"color=c=black:s={W}x{H}:r=30:d={dur}[base];"
          f"[0:v]scale={cw}:{ch}:force_original_aspect_ratio=increase,crop={cw}:{ch},fps=30,"
          f"scale=iw*1.06:-1,crop={cw}:{ch}:(iw-{cw})/2+20*sin(t/3):(ih-{ch})/2,eq=saturation=1.05,format=rgba[vid];"
          f"[1:v]format=gray,scale={cw}:{ch}[mask];[vid][mask]alphamerge[card];"
          f"[base][card]overlay={CARD[0]}:{CARD[1]}[b1];"
          f"[2:v]format=rgba,fade=in:st=0.2:d=0.6:alpha=1,fade=out:st={sw-0.4}:d=0.4:alpha=1[ta];"
          f"[3:v]format=rgba,fade=in:st={sw}:d=0.6:alpha=1[tb];"
          f"[b1][ta]overlay=0:0[b2];[b2][tb]overlay=0:0[b3];[b3][4:v]overlay=0:0,"
          f"fade=out:st={dur-0.6}:d=0.6,format=yuv420p[v]")
    sh(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", bg,
        "-loop", "1", "-i", os.path.join(OUT, "mask.png"), "-loop", "1", "-i", os.path.join(OUT, "A.png"),
        "-loop", "1", "-i", os.path.join(OUT, "B.png"), "-loop", "1", "-i", os.path.join(OUT, "S.png"),
        "-i", os.path.join(OUT, "m.m4a"), "-filter_complex", fc, "-map", "[v]", "-map", "5:a", "-t", str(dur),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out])


def meta(q):
    label = "Trader Mindset in Tamil" if q["cat"] == "trader" else "Tamil Motivation"
    title = f"{q['title'].rstrip('.')} {q['emoji']} | {label} #shorts"[:100]
    en = q["line1"] + " " + q["line2"] if q["kind"] != "lessons" else q["line1"] + " " + q["line2"]
    desc = f"{en} {q['ta']}\n\n{FOOTER}\n\n{TAGS[q['cat']]}"
    return title, desc


def upload(y, path, q, when):
    from googleapiclient.http import MediaFileUpload
    title, desc = meta(q)
    body = {"snippet": {"title": title, "description": desc, "categoryId": "22",
                        "tags": ["tamil motivation", "trader mindset", "motivation", "dream creators", "shorts"],
                        "defaultLanguage": "en", "defaultAudioLanguage": "ta"},
            "status": {"privacyStatus": "private", "publishAt": iso(when),
                       "selfDeclaredMadeForKids": False}}
    return y.videos().insert(part="snippet,status", body=body,
                             media_body=MediaFileUpload(path, chunksize=-1, resumable=True)).execute()["id"], title


def iso(d):
    return d.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def make(n, dry=False):
    st = load_state()
    y = None if dry else yt()
    titles, occ = (st["titles"], {}) if dry else scan_channel(y)
    known = list(dict.fromkeys(titles + st["titles"]))
    now = datetime.now(IST)
    floor = datetime(*OLD_SCHEDULE_UNTIL, tzinfo=IST)
    t = next_slot(now)
    while t <= floor:
        occ.setdefault(t.strftime("%Y-%m-%dT%H:%M"), []).append("old"); t = next_slot(t)
    for it in st["items"]:
        k = datetime.fromisoformat(it["at"]).strftime("%Y-%m-%dT%H:%M")
        if it["video"] not in occ.get(k, []):
            occ.setdefault(k, []).append(it["video"])
    # fix-up: move any of our pending Shorts that share a slot with another video
    for it in st["items"]:
        d = datetime.fromisoformat(it["at"]); key = d.strftime("%Y-%m-%dT%H:%M")
        if d > now and len(occ.get(key, [])) > 1 and not dry:
            occ[key].remove(it["video"])
            ns = free_slot(now + timedelta(minutes=30), occ)
            y.videos().update(part="status", body={"id": it["video"], "status": {"privacyStatus": "private",
                              "publishAt": iso(ns), "selfDeclaredMadeForKids": False}}).execute()
            print("MOVED", it["video"], key, "->", ns.isoformat()); it["at"] = ns.isoformat()
            occ.setdefault(ns.strftime("%Y-%m-%dT%H:%M"), []).append(it["video"])
    save_state(st)
    last = now + timedelta(minutes=30)
    for k in range(n):
        slot = free_slot(last, occ)
        if slot > now + timedelta(days=MAX_AHEAD_DAYS):
            print("Schedule full for", MAX_AHEAD_DAYS, "days"); break
        q = ai_content([re.sub(r" [^\w\s]* ?\|.*$", "", t) for t in known])
        bg = os.path.join(OUT, "bg.mp4")
        if not mixkit_video(st, bg):
            raise RuntimeError("no real stock video available")
        out = os.path.join(OUT, f"short_{k}.mp4")
        render(q, bg, out)
        if dry:
            print("DRY", slot, meta(q)[0]); last = slot; continue
        vid, title = upload(y, out, q, slot)
        occ.setdefault(slot.strftime("%Y-%m-%dT%H:%M"), []).append(vid)
        st["items"].append({"at": slot.isoformat(), "video": vid, "title": title, "en": q["line1"] + " " + q["line2"], "ta": q["ta"]})
        st["titles"].append(q["title"]); known.append(q["title"]); last = slot
        save_state(st)
        print("SCHEDULED", slot.strftime("%Y-%m-%d %H:%M IST"), vid, title)


def discord():
    hook = os.environ.get("DISCORD_WEBHOOK_URL")
    st = load_state(); y = yt()
    r = y.playlistItems().list(part="snippet,contentDetails", playlistId=uploads_id(y), maxResults=15).execute()
    ids = [i["contentDetails"]["videoId"] for i in r["items"]]
    now = datetime.now(timezone.utc)
    mine = {i["video"]: i for i in st["items"]}
    for v in reversed(y.videos().list(part="status,snippet", id=",".join(ids)).execute()["items"]):
        vid = v["id"]
        if vid in st["posted"] or v["status"]["privacyStatus"] != "public":
            continue
        pub = datetime.fromisoformat(v["snippet"]["publishedAt"].replace("Z", "+00:00"))
        if now - pub > timedelta(hours=6) or "#shorts" not in v["snippet"]["title"].lower():
            continue
        it = mine.get(vid)
        body = (f"🔥 **இன்றைய டிரேடர் மனநிலை / Today's Trader Mindset**\n\n{it['ta']}\n*{it['en']}*" if it
                else f"🔥 **இன்றைய டிரேடர் மனநிலை / Today's Trader Mindset**\n\n{v['snippet']['title'].split(' | ')[0]}")
        msg = body + f"\n\n▶️ https://youtube.com/shorts/{vid}"
        if hook:
            urllib.request.urlopen(urllib.request.Request(hook, json.dumps({"content": msg}).encode(),
                                   {"Content-Type": "application/json", "User-Agent": "DC-Shorts"}), timeout=30)
        st["posted"].append(vid); print("DISCORD", vid)
    st["posted"] = st["posted"][-300:]
    save_state(st)


if __name__ == "__main__":
    if sys.argv[1] == "make":
        make(int(sys.argv[2]) if len(sys.argv) > 2 else 5, dry="--dry" in sys.argv)
    else:
        discord()
