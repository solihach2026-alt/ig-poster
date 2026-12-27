"""Instagram Reels poster (runs in GitHub Actions once a day, or locally).

Queue layout (inside this folder):
    queue/<account>/<NNN>.mp4   - the video
    queue/<account>/<NNN>.txt   - caption (UTF-8), optional
Each run posts the OLDEST video of every account, then deletes it from the
queue and appends a line to posted/<account>.log.

Env per account (KEY = account name upper-cased, e.g. ANICOOK, MAHALLA):
    IG_TOKEN_<KEY>, IG_USER_<KEY>

Usage:
    python post.py                 # post one video per account
    python post.py --dry           # upload + process, but do NOT publish
    python post.py --only anicook  # just one account
"""
import argparse
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import requests

GRAPH = "https://graph.facebook.com/v21.0"
ROOT = Path(__file__).resolve().parent
QUEUE = ROOT / "queue"
POSTED = ROOT / "posted"


def load_dotenv(path):
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        if "=" in line and not line.lstrip().startswith("#"):
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


def api(method, url, **kw):
    r = requests.request(method, url, timeout=120, **kw)
    try:
        data = r.json()
    except ValueError:
        data = {"raw": r.text[:300]}
    if r.status_code >= 400 or "error" in data:
        raise RuntimeError(f"{method} {url.split('?')[0]} -> {r.status_code}: {data}")
    return data


def video_url_for(video: Path):
    """Public URL of the queued file, when the queue is served from a public
    GitHub repo (set automatically inside GitHub Actions)."""
    base = os.getenv("VIDEO_BASE_URL")
    if not base and os.getenv("GITHUB_REPOSITORY") and os.getenv("GITHUB_SHA"):
        base = (f"https://raw.githubusercontent.com/{os.environ['GITHUB_REPOSITORY']}/"
                f"{os.environ['GITHUB_SHA']}/")
    if not base:
        return None
    return base.rstrip("/") + "/" + video.relative_to(ROOT).as_posix()


def create_container(user_id, token, video: Path, caption: str):
    """Returns a container id. Prefers a hosted URL (works for every account);
    falls back to uploading the bytes."""
    url = video_url_for(video)
    if url:
        data = {"media_type": "REELS", "video_url": url, "caption": caption,
                "share_to_feed": "true", "access_token": token}
        cover = video.with_suffix(".jpg")
        if cover.exists():  # custom preview picture
            data["cover_url"] = url.rsplit("/", 1)[0] + "/" + cover.name
        return api("POST", f"{GRAPH}/{user_id}/media", data=data)["id"]
    return upload_bytes(user_id, token, video, caption)


def post_reel(user_id, token, video: Path, caption: str, dry=False):
    cid = create_container(user_id, token, video, caption)
    return finish(user_id, token, cid, dry)


def upload_bytes(user_id, token, video: Path, caption: str):
    body = video.read_bytes()
    # 1) container for resumable upload, 2) send the bytes.
    # Instagram's upload host sometimes answers ProcessingFailedError: retry
    # with a fresh container.
    last = None
    for attempt in range(4):
        c = api("POST", f"{GRAPH}/{user_id}/media", data={
            "media_type": "REELS", "upload_type": "resumable",
            "caption": caption, "share_to_feed": "true", "access_token": token})
        cid, upload_uri = c["id"], c["uri"]
        try:
            api("POST", upload_uri, data=body, headers={
                "Authorization": f"OAuth {token}", "offset": "0",
                "file_size": str(len(body)),
                "Content-Type": "application/octet-stream"})
            break
        except RuntimeError as e:
            last = e
            time.sleep(15 * (attempt + 1))
    else:
        raise last
    return cid


def finish(user_id, token, cid, dry=False):
    # 3) wait until Instagram finishes processing
    for _ in range(60):
        s = api("GET", f"{GRAPH}/{cid}", params={
            "fields": "status_code,status", "access_token": token})
        code = s.get("status_code")
        if code == "FINISHED":
            break
        if code in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"processing failed: {s}")
        time.sleep(10)
    else:
        raise RuntimeError("processing timed out")
    if dry:
        return f"DRY (container {cid} ready, not published)"
    # 4) publish
    p = api("POST", f"{GRAPH}/{user_id}/media_publish", data={
        "creation_id": cid, "access_token": token})
    link = api("GET", f"{GRAPH}/{p['id']}", params={
        "fields": "permalink", "access_token": token}).get("permalink", "")
    return f"published {p['id']} {link}"


def post_fb_reel(page_id, token, video: Path, caption: str):
    """Same video as a Facebook Page Reel (hosted URL needed)."""
    url = video_url_for(video)
    if not url:
        return "skipped (no public URL)"
    g = "https://graph.facebook.com/v23.0"
    vid = api("POST", f"{g}/{page_id}/video_reels", data={
        "upload_phase": "start", "access_token": token})["video_id"]
    api("POST", f"https://rupload.facebook.com/video-upload/v23.0/{vid}",
        headers={"Authorization": f"OAuth {token}", "file_url": url})
    api("POST", f"{g}/{page_id}/video_reels", data={
        "upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
        "description": caption, "access_token": token})
    cover = video.with_suffix(".jpg")
    if cover.exists():  # same custom preview as on Instagram
        try:
            with open(cover, "rb") as f:
                api("POST", f"{g}/{vid}/thumbnails", files={"source": f},
                    data={"is_preferred": "true", "access_token": token})
        except RuntimeError as e:
            print(f"  fb cover failed: {e}")
    return f"fb reel {vid}"


def run(only=None, dry=False):
    load_dotenv(ROOT / ".env")
    load_dotenv(ROOT.parent / ".env")
    if not QUEUE.exists():
        print("queue is empty")
        return 0
    failed = 0
    for acc_dir in sorted(p for p in QUEUE.iterdir() if p.is_dir()):
        acc = acc_dir.name
        if only and acc != only:
            continue
        videos = sorted(acc_dir.glob("*.mp4"))
        if not videos:
            print(f"[{acc}] nothing queued")
            continue
        key = acc.upper()
        token, user = os.getenv(f"IG_TOKEN_{key}"), os.getenv(f"IG_USER_{key}")
        if not token or not user:
            print(f"[{acc}] missing IG_TOKEN_{key} / IG_USER_{key}")
            failed += 1
            continue
        video = videos[0]
        cap_file = video.with_suffix(".txt")
        caption = cap_file.read_text(encoding="utf-8").strip() if cap_file.exists() else ""
        try:
            result = post_reel(user, token, video, caption, dry=dry)
        except Exception as e:  # keep going with the other accounts
            print(f"[{acc}] FAILED {video.name}: {e}")
            failed += 1
            continue
        print(f"[{acc}] {video.name}: {result}")
        page, ptok = os.getenv(f"FB_PAGE_ID_{key}"), os.getenv(f"FB_PAGE_TOKEN_{key}")
        if page and ptok and not dry:
            try:
                fb = post_fb_reel(page, ptok, video, caption)
            except Exception as e:  # Facebook failure must not block Instagram
                fb = f"fb FAILED: {e}"
            print(f"[{acc}] facebook: {fb}")
            result += f" | {fb}"
        if not dry:
            POSTED.mkdir(exist_ok=True)
            stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
            with open(POSTED / f"{acc}.log", "a", encoding="utf-8") as log:
                log.write(f"{stamp}\t{video.name}\t{result}\n")
            video.unlink()
            if cap_file.exists():
                cap_file.unlink()
            if video.with_suffix(".jpg").exists():
                video.with_suffix(".jpg").unlink()
    return 1 if failed else 0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--only")
    a = ap.parse_args()
    sys.exit(run(a.only, a.dry))
