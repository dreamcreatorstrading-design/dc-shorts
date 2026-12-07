"""30-second creative motivation video: 4 scenes of real HD human clips, story arc, animated quotes, music.
Usage: python creative30.py [--frames-only]
Output: out/creative30.mp4 (not uploaded anywhere)."""
import os, re, sys, json, random, subprocess, urllib.request
from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "out"); os.makedirs(OUT, exist_ok=True)
W, H, FPS = 1080, 1920, 30
YEL, WHITE = (255, 204, 0), (255, 255, 255)

# Story: struggle -> grind -> pain -> victory. (topics, english, highlight, tamil, seconds)
SCENES = [
    (["running", "athlete"], "Nobody sees the 5 AM grind.", "5 AM grind", "யாரும் பார்க்காத அதிகாலை உழைப்பு…", 7.0),
    (["gym", "workout", "training"], "Every rep is a vote for who you are becoming.", "who you are becoming", "ஒவ்வொரு முயற்சியும் உன் எதிர்காலத்துக்கான ஓட்டு.", 7.5),
    (["boxing", "martial-arts", "fighter"], "It hurts? That's where growth begins.", "growth begins", "வலிக்குதா? அங்கதான் வளர்ச்சி ஆரம்பம்.", 7.5),
    (["athlete", "sport", "success"], "Don't stop. Your day is coming.", "Your day is coming", "நிறுத்தாதே. உன் நாள் வரும்.", 8.0),
]


def F(name, size):
    return ImageFont.truetype(os.path.join(ROOT, name), size)


def sh(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        raise SystemExit(r.stderr[-2000:])


def clip(topics, path, used):
    for _ in range(12):
        t = random.choice(topics)
        url = f"https://mixkit.co/free-stock-video/{t}/"
        try:
            html = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=60).read().decode("utf-8", "ignore")
        except Exception as e:
            print("page failed", t, e); continue
        ids = [i for i in dict.fromkeys(re.findall(r"assets\.mixkit\.co/videos/(\d+)/\1-720\.mp4", html)) if i not in used]
        random.shuffle(ids)
        for i in ids[:4]:
            for q in ("1080", "720"):
                try:
                    urllib.request.urlretrieve(f"https://assets.mixkit.co/videos/{i}/{i}-{q}.mp4", path)
                    if os.path.getsize(path) > 300_000:
                        used.add(i); print("clip", t, i, q); return
                except Exception:
                    pass
    if topics != ["running", "workout", "athlete", "fitness"]:
        return clip(["running", "workout", "athlete", "fitness"], path, used)
    raise SystemExit("no clip for " + str(topics))


def text_layer(en, hl, ta, idx, path, last=False):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    hlw = set(re.sub(r"[^\w' ]", "", hl.lower()).split())
    size = 84
    f = F("NotoSans-Bold.ttf", size)
    words = en.split(); rows, cur = [], []
    for w in words:
        if cur and d.textlength(" ".join(cur + [w]), font=f) > 920:
            rows.append(cur); cur = []
        cur.append(w)
    rows.append(cur)
    lh = int(size * 1.22)
    tf = F("NotoSansTamil-Bold.ttf", 46)
    total = len(rows) * lh + 40 + 70
    y = (H - total) // 2 - 40
    # chapter marker
    sf = F("NotoSans-Bold.ttf", 30); mark = f"0{idx}  /  04"
    d.text(((W - d.textlength(mark, font=sf)) / 2, y - 90), mark, font=sf, fill=YEL, stroke_width=2, stroke_fill=(0, 0, 0))
    d.line([(W / 2 - 60, y - 40), (W / 2 + 60, y - 40)], fill=YEL, width=4)
    for row in rows:
        widths = [d.textlength(w + " ", font=f) for w in row]
        x = (W - sum(widths) + d.textlength(" ", font=f)) / 2
        for w, wd in zip(row, widths):
            g = re.sub(r"[^\w']", "", w.lower()) in hlw
            d.text((x, y), w, font=f, fill=YEL if g else WHITE, stroke_width=5, stroke_fill=(0, 0, 0, 230))
            x += wd
        y += lh
    y += 40
    trows, cur = [], ""
    for w in ta.split():
        if cur and d.textlength(cur + " " + w, font=tf) > 880:
            trows.append(cur); cur = w
        else:
            cur = (cur + " " + w).strip()
    trows.append(cur)
    for line in trows:
        d.text(((W - d.textlength(line, font=tf)) / 2, y), line, font=tf, fill=WHITE, stroke_width=3, stroke_fill=(0, 0, 0, 230))
        y += 70
    if last:
        bf = F("NotoSerif-Bold.ttf", 40); name = "D R E A M   C R E A T O R S"
        d.text(((W - d.textlength(name, font=bf)) / 2, 1660), name, font=bf, fill=YEL, stroke_width=2, stroke_fill=(0, 0, 0))
        hf = F("NotoSans-Bold.ttf", 30); hd = "Follow @dreamcreators3827"
        d.text(((W - d.textlength(hd, font=hf)) / 2, 1722), hd, font=hf, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    else:
        bf = F("NotoSerif-Bold.ttf", 30); name = "D R E A M   C R E A T O R S"
        d.text(((W - d.textlength(name, font=bf)) / 2, 1720), name, font=bf, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    img.save(path)


def music(path, dur):
    # cinematic build: low pad, heartbeat kick that speeds up, brighter top line in last scene
    pad = "+".join(f"0.14*sin(2*PI*{f}*t)*(0.7+0.3*sin(2*PI*0.2*t))" for f in (110, 138.6, 164.8))
    kick = "+0.22*sin(2*PI*52*t)*exp(-9*mod(t,if(lt(t,15),0.8,0.5)))"
    lift = "+0.07*gt(t,22.5)*sin(2*PI*329.6*t)*(0.5+0.5*sin(2*PI*2*t))"
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{pad}{kick}{lift}':s=44100:d={dur}",
        "-af", f"aecho=0.8:0.6:140|280:0.3|0.18,lowpass=f=2600,volume=1.4,afade=in:d=1.2,afade=out:st={dur-2}:d=2",
        "-c:a", "aac", "-b:a", "192k", path])


def main():
    frames_only = "--frames-only" in sys.argv
    used, parts = set(), []
    for n, (topics, en, hl, ta, dur) in enumerate(SCENES, 1):
        tp = os.path.join(OUT, f"t{n}.png")
        text_layer(en, hl, ta, n, tp, last=(n == len(SCENES)))
        if frames_only:
            continue
        src = os.path.join(OUT, f"src{n}.mp4"); clip(topics, src, used)
        zoom = "min(zoom+0.0007,1.12)" if n % 2 else "if(eq(on,0),1.12,max(zoom-0.0007,1.0))"
        fc = (f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},"
              f"zoompan=z='{zoom}':d=1:s={W}x{H}:fps={FPS},eq=brightness=-0.12:contrast=1.08:saturation=1.1,"
              f"vignette=PI/5[bg];"
              f"[1:v]format=rgba,fade=in:st=0.5:d=0.6:alpha=1[t];[bg][t]overlay=0:0,"
              f"fade=in:d=0.35,fade=out:st={dur-0.35}:d=0.35,format=yuv420p[v]")
        tmp = os.path.join(OUT, f"p{n}.tmp.mp4"); fin = os.path.join(OUT, f"p{n}.mp4")
        sh(["ffmpeg", "-y", "-loglevel", "error", "-stream_loop", "-1", "-i", src, "-framerate", str(FPS), "-loop", "1", "-i", tp,
            "-filter_complex", fc, "-map", "[v]", "-t", str(dur), "-an",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-r", str(FPS), tmp])
        os.replace(tmp, fin); parts.append(fin)
    if frames_only:
        return
    lst = os.path.join(OUT, "list.txt")
    open(lst, "w").write("".join(f"file '{p}'\n" for p in parts))
    total = sum(s[-1] for s in SCENES)
    music(os.path.join(OUT, "m30.m4a"), total)
    sh(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", os.path.join(OUT, "v30.mp4")])
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(OUT, "v30.mp4"), "-i", os.path.join(OUT, "m30.m4a"),
        "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy", "-shortest", "-movflags", "+faststart",
        os.path.join(OUT, "creative30.mp4")])
    print("DONE", total, "s")


if __name__ == "__main__":
    main()
