"""Kiss Kiss auto-poster.

Runs on a schedule (GitHub Actions, hourly). Posts every entry in posts.json whose
status is "approved", whose date/time (Los Angeles time) has arrived, and that has
not been posted yet. Uses Instagram's official Content Publishing API
(Instagram API via Facebook Login for Business, host graph.facebook.com,
with a never-expiring system-user token).

Environment:
  IG_TOKEN        long-lived Instagram user access token (secret)
  IG_USER_ID      Instagram professional account id (kisskisstattoo: 17841445418700004)
  IMAGE_BASE_URL  public base URL the images are served from
                  (e.g. https://raw.githubusercontent.com/<user>/<repo>/main/)
  API_HOST        default graph.facebook.com
  API_VERSION     default v25.0
  DRY_RUN         "1" to print what would be posted without posting
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo

HERE = os.path.dirname(os.path.abspath(__file__))
QUEUE = os.path.join(HERE, "posts.json")
TZ = ZoneInfo("America/Los_Angeles")
API = f"https://{os.environ.get('API_HOST', 'graph.facebook.com')}/{os.environ.get('API_VERSION', 'v25.0')}"
TOKEN = os.environ.get("IG_TOKEN", "")
BASE_URL = os.environ.get("IMAGE_BASE_URL", "").rstrip("/") + "/"
DRY_RUN = os.environ.get("DRY_RUN") == "1"


def call(method, path, params):
    params = dict(params, access_token=TOKEN)
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(f"{API}/{path}?{data.decode()}")
    else:
        req = urllib.request.Request(f"{API}/{path}", data=data, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        raise RuntimeError(f"{method} {path} failed ({e.code}): {body}") from None


def due(post, now):
    when = datetime.fromisoformat(f"{post['date']}T{post.get('time', '11:00')}").replace(tzinfo=TZ)
    return post.get("status") == "approved" and not post.get("instagram_id") and when <= now


def wait_ready(container):
    for _ in range(10):  # wait for Instagram to fetch the image (poll every 30s, up to 5 min)
        status = call("GET", container, {"fields": "status_code"}).get("status_code")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"container {container} status {status}")
        time.sleep(30)
    raise RuntimeError(f"container {container} never finished")


def publish(user_id, post):
    images = post.get("images") or [post["image"]]
    if len(images) == 1:
        container = call("POST", f"{user_id}/media",
                         {"image_url": BASE_URL + images[0], "caption": post["caption"]})["id"]
    else:  # carousel: one child container per image (2-10), then the parent
        children = []
        for img in images[:10]:
            child = call("POST", f"{user_id}/media",
                         {"image_url": BASE_URL + img, "is_carousel_item": "true"})["id"]
            wait_ready(child)
            children.append(child)
        container = call("POST", f"{user_id}/media",
                         {"media_type": "CAROUSEL", "children": ",".join(children),
                          "caption": post["caption"]})["id"]
    wait_ready(container)
    return call("POST", f"{user_id}/media_publish", {"creation_id": container})["id"]


def check():
    """Read-only test: confirm the token reaches the Kiss Kiss account. Posts nothing."""
    user_id = os.environ.get("IG_USER_ID", "17841445418700004")
    info = call("GET", user_id, {"fields": "username,media_count"})
    print(f"Connected to @{info.get('username')} ({info.get('media_count')} posts). Nothing was posted.")
    try:
        lim = call("GET", f"{user_id}/content_publishing_limit", {"fields": "quota_usage,config"})
        print("Publishing limit:", json.dumps(lim.get("data", lim)))
    except Exception as e:
        print("Could not read publishing limit:", e)
    return 0


def main():
    if "--check" in sys.argv:
        if not TOKEN:
            print("IG_TOKEN is not set", file=sys.stderr)
            return 1
        return check()
    with open(QUEUE, encoding="utf-8") as f:
        posts = json.load(f)
    now = datetime.now(TZ)
    todo = [p for p in posts if due(p, now)]
    print(f"{now:%Y-%m-%d %H:%M %Z}: {len(todo)} post(s) due")
    if not todo:
        return 0
    if DRY_RUN:
        for p in todo:
            print(f"  would post {p['id']}: {[BASE_URL + i for i in (p.get('images') or [p['image']])]}")
        return 0
    if not TOKEN:
        print("IG_TOKEN is not set", file=sys.stderr)
        return 1
    user_id = os.environ.get("IG_USER_ID", "17841445418700004")

    failures = 0
    for p in todo:
        try:
            p["instagram_id"] = publish(user_id, p)
            p["status"] = "posted"
            p["posted_at"] = datetime.now(TZ).isoformat(timespec="minutes")
            print(f"  posted {p['id']} -> {p['instagram_id']}")
        except Exception as e:  # keep going; record the error for the next look
            failures += 1
            p["last_error"] = str(e)[:500]
            print(f"  FAILED {p['id']}: {e}", file=sys.stderr)
        with open(QUEUE, "w", encoding="utf-8") as f:  # save after each post so nothing doubles
            json.dump(posts, f, ensure_ascii=False, indent=2)
            f.write("\n")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
