"""Schedule videos/creative30.mp4 on YouTube for 8 Dec 2026 06:39 IST. Discord job posts it after it goes live."""
from datetime import datetime
from scheduler import yt, iso, load_state, save_state, FOOTER, TAGS, IST, ROOT
import os
from googleapiclient.http import MediaFileUpload

WHEN = datetime(2026, 12, 8, 6, 39, tzinfo=IST)
EN = "Nobody sees the 5 AM grind. Every rep is a vote for who you are becoming. It hurts? That's where growth begins. Don't stop. Your day is coming."
TA = "யாரும் பார்க்காத அதிகாலை உழைப்பு… வலிக்குதா? அங்கதான் வளர்ச்சி ஆரம்பம். நிறுத்தாதே. உன் நாள் வரும்."
TITLE = "Don't Stop. Your Day Is Coming 🔥 | Tamil Motivation #shorts"

st = load_state()
if any(i.get("tag") == "creative30" for i in st["items"]):
    raise SystemExit("already uploaded")
y = yt()
body = {"snippet": {"title": TITLE, "description": f"{EN}\n{TA}\n\n{FOOTER}\n\n{TAGS['motivation']}", "categoryId": "22",
                    "tags": ["tamil motivation", "motivation", "dream creators", "shorts", "gym motivation"],
                    "defaultLanguage": "en", "defaultAudioLanguage": "ta"},
        "status": {"privacyStatus": "private", "publishAt": iso(WHEN), "selfDeclaredMadeForKids": False}}
vid = y.videos().insert(part="snippet,status", body=body,
                        media_body=MediaFileUpload(os.path.join(ROOT, "videos", "creative30.mp4"), chunksize=-1, resumable=True)).execute()["id"]
st["items"].append({"at": WHEN.isoformat(), "video": vid, "en": "Don't stop. Your day is coming.",
                    "ta": "நிறுத்தாதே. உன் நாள் வரும்.", "tag": "creative30", "title": TITLE})
save_state(st)
print("SCHEDULED", vid, iso(WHEN))
