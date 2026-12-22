import os, json, math, random, subprocess, tempfile, textwrap
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote
import requests
from PIL import Image, ImageDraw, ImageFont, ImageFilter
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
OUT.mkdir(exist_ok=True)
W, H = 1080, 1920
WIB = timezone(timedelta(hours=7))
UTC = timezone.utc
LICENSES = {"CC0", "CC BY 4.0", "CC BY-SA 4.0", "Public domain"}

def log(msg):
    print(f"[MOZFACKTS] {msg}", flush=True)

def choose_object():
    items = json.loads((ROOT / "objects.json").read_text(encoding="utf-8"))
    today = datetime.now(WIB).date()
    # Deterministic daily rotation: no database or paid service required.
    index = (today - datetime(2026, 1, 1).date()).days % len(items)
    return items[index]

def commons_images(query, limit=12):
    api = "https://commons.wikimedia.org/w/api.php"
    params = {
        "action":"query", "format":"json", "generator":"search",
        "gsrsearch":f"filetype:bitmap {query}", "gsrnamespace":6,
        "gsrlimit":limit, "prop":"imageinfo",
        "iiprop":"url|extmetadata", "iiurlwidth":1600
    }
    r = requests.get(api, params=params, headers={"User-Agent":"MOZFACKTS-AutoEngine/1.0 (content creator workflow)"}, timeout=30)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", {})
    results = []
    for p in pages.values():
        info = (p.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata", {})
        license_name = meta.get("LicenseShortName", {}).get("value", "")
        if license_name not in LICENSES:
            continue
        url = info.get("thumburl") or info.get("url")
        if not url:
            continue
        results.append({
            "title": p.get("title",""),
            "url": url,
            "description_url": info.get("descriptionurl",""),
            "license": license_name,
            "artist": meta.get("Artist",{}).get("value","Unknown"),
        })
    return results

def download_images(item):
    found = commons_images(item["search"])
    if len(found) < 3:
        # Broaden the search once, but still require a recognized free license.
        found += commons_images(item["object"])
    # Deduplicate by source URL
    unique = []
    seen = set()
    for x in found:
        if x["url"] not in seen:
            seen.add(x["url"]); unique.append(x)
    if len(unique) < 3:
        raise RuntimeError(f"Only {len(unique)} reusable Commons images found; skip rather than use unlicensed media.")
    selected = unique[:3]
    paths = []
    for i, item_img in enumerate(selected):
        p = OUT / f"source_{i}.jpg"
        rr = requests.get(item_img["url"], headers={"User-Agent":"MOZFACKTS-AutoEngine/1.0"}, timeout=45)
        rr.raise_for_status()
        p.write_bytes(rr.content)
        paths.append(p)
    (OUT / "credits.json").write_text(json.dumps(selected, ensure_ascii=False, indent=2), encoding="utf-8")
    return paths, selected

def font(size, bold=False):
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/liberation2/LiberationSans-Regular.ttf"
    ]
    for f in candidates:
        if Path(f).exists():
            return ImageFont.truetype(f, size)
    return ImageFont.load_default()

def make_vertical_card(source, index, object_name):
    im = Image.open(source).convert("RGB")
    # Center-crop to vertical 9:16, with soft cinematic contrast.
    target_ratio = W / H
    ratio = im.width / im.height
    if ratio > target_ratio:
        nw = int(im.height * target_ratio)
        left = (im.width - nw)//2
        im = im.crop((left, 0, left+nw, im.height))
    else:
        nh = int(im.width / target_ratio)
        top = max(0, (im.height - nh)//2)
        im = im.crop((0, top, im.width, top+nh))
    im = im.resize((W,H), Image.Resampling.LANCZOS)
    # Darken edges for legible overlay.
    overlay = Image.new("RGBA", (W,H), (0,0,0,0))
    od = ImageDraw.Draw(overlay)
    for y in range(H):
        alpha = int(155 * (y / H) ** 2)
        od.line((0,y,W,y), fill=(0,0,0,alpha))
    im = Image.alpha_composite(im.convert("RGBA"), overlay)
    d = ImageDraw.Draw(im)
    d.text((70, 140), "MOZFACKTS", font=font(42, True), fill=(255,255,255,235), stroke_width=1, stroke_fill=(0,0,0,100))
    d.text((70, H-390), f"OBJEK HARI INI", font=font(32, True), fill=(160,220,255,255))
    # Wrap object name
    words = object_name.upper().split()
    lines, line = [], ""
    for word in words:
        test = (line + " " + word).strip()
        if d.textbbox((0,0), test, font=font(68, True))[2] > W-140 and line:
            lines.append(line); line = word
        else: line = test
    if line: lines.append(line)
    y = H-330
    for ln in lines[:2]:
        d.text((70,y), ln, font=font(68, True), fill=(255,255,255,255), stroke_width=3, stroke_fill=(0,0,0,170))
        y += 82
    d.text((70,H-115), f"VISUAL EXPLORATION  •  {index+1}/3", font=font(25), fill=(235,235,235,235))
    out = OUT / f"card_{index}.jpg"
    im.convert("RGB").save(out, quality=92)
    return out

def render_video(cards):
    # Three 5-second scenes, gentle zoom-in for a cinematic Ken Burns effect.
    segments = []
    for i, card in enumerate(cards):
        seg = OUT / f"segment_{i}.mp4"
        vf = (
            "scale=1200:2134:force_original_aspect_ratio=increase,"
            "crop=1200:2134,"
            "zoompan=z='min(zoom+0.0007,1.08)':d=150:s=1080x1920:fps=30,"
            "setsar=1,format=yuv420p"
        )
        subprocess.run([
            "ffmpeg","-y","-loop","1","-i",str(card),"-t","5",
            "-vf",vf,"-r","30","-an","-c:v","libx264","-preset","veryfast",
            "-crf","23",str(seg)
        ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
        segments.append(seg)
    concat = OUT / "concat.txt"
    concat.write_text("".join(f"file '{p.as_posix()}'\n" for p in segments), encoding="utf-8")
    final = OUT / "mozfackts_short.mp4"
    subprocess.run([
        "ffmpeg","-y","-f","concat","-safe","0","-i",str(concat),
        "-t","15","-c","copy","-movflags","+faststart",str(final)
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    return final

def youtube_client():
    client_id = os.environ["YT_CLIENT_ID"]
    client_secret = os.environ["YT_CLIENT_SECRET"]
    refresh_token = os.environ["YT_REFRESH_TOKEN"]
    creds = Credentials(
        None, refresh_token=refresh_token, token_uri="https://oauth2.googleapis.com/token",
        client_id=client_id, client_secret=client_secret,
        scopes=["https://www.googleapis.com/auth/youtube.upload"]
    )
    creds.refresh(Request())
    return build("youtube","v3",credentials=creds)

def make_description(obj, credits):
    lines = [
        f"Kenali {obj['object']} melalui visual cinematic singkat.",
        "",
        "Video visual edukatif MOZFACKTS. Materi gambar berasal dari Wikimedia Commons; kredit dan lisensi:"
    ]
    for c in credits:
        lines.append(f"- {c['title']} | {c['artist']} | {c['license']} | {c['description_url']}")
    lines += ["", "#Shorts #MOZFACKTS #FaktaUnik"]
    return "\n".join(lines)

def upload_and_schedule(video, obj, credits):
    now = datetime.now(UTC)
    target = now.astimezone(WIB).replace(hour=17, minute=0, second=0, microsecond=0)
    target_utc = target.astimezone(UTC)
    if now >= target_utc - timedelta(minutes=10):
        raise RuntimeError("Production missed the safe upload window; not uploading a late video.")
    youtube = youtube_client()
    title = f"Apa yang Unik dari {obj['object'].title()}? #Shorts"
    body = {
        "snippet": {
            "title": title[:100],
            "description": make_description(obj, credits)[:5000],
            "tags": ["MOZFACKTS","fakta unik","shorts",obj["object"]],
            "categoryId": "27"
        },
        "status": {
            "privacyStatus": "private",
            "publishAt": target_utc.isoformat(timespec="seconds").replace("+00:00","Z"),
            "selfDeclaredMadeForKids": False
        }
    }
    req = youtube.videos().insert(
        part="snippet,status", body=body,
        media_body=MediaFileUpload(str(video), mimetype="video/mp4", resumable=True)
    )
    response = None
    while response is None:
        status, response = req.next_chunk()
        if status:
            log(f"Upload progress: {int(status.progress()*100)}%")
    log(f"Scheduled video ID: {response.get('id')}")
    return response.get("id")

def main():
    obj = choose_object()
    log(f"Today's object: {obj['object']}")
    paths, credits = download_images(obj)
    cards = [make_vertical_card(p, i, obj["object"]) for i,p in enumerate(paths)]
    video = render_video(cards)
    log(f"Rendered: {video}")
    video_id = upload_and_schedule(video, obj, credits)
    (OUT / "result.json").write_text(json.dumps({
        "object":obj["object"],"video_id":video_id,"scheduled_for":"17:00 WIB"
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    log("DONE")

if __name__ == "__main__":
    main()
