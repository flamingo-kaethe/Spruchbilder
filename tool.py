#!/usr/bin/env python3
"""Spruchbild-Automatik. Befehle: render | post | pinterest | all"""
import csv, hashlib, io, json, os, re, sys, time
from datetime import date, datetime, timedelta
from pathlib import Path

import requests
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageStat

ROOT = Path(__file__).parent
CSV_PATH = ROOT / "quotes.csv"
CFG = json.loads((ROOT / "config.json").read_text(encoding="utf-8"))
FIELDS = ["text", "author", "background", "platforms", "date", "status"]
FORMATS = {"feed": (1080, 1350), "pin": (1000, 1500)}
GRAPH = "https://graph.facebook.com/v21.0"
ALIASES = {"facebook": "fb", "fb": "fb", "instagram": "ig", "insta": "ig",
           "ig": "ig", "pinterest": "pin", "pin": "pin"}


# ---------- Tabelle lesen/schreiben ----------
def read_rows():
    raw = CSV_PATH.read_text(encoding="utf-8-sig")
    first = raw.split("\n", 1)[0]
    delim = ";" if first.count(";") > first.count(",") else ","
    rows = []
    for r in csv.DictReader(io.StringIO(raw), delimiter=delim):
        r = {(k or "").strip().lower(): (v or "").strip() for k, v in r.items()}
        row = {k: r.get(k, "") for k in FIELDS}
        if row["text"]:
            rows.append(row)
    return rows, delim


def write_rows(rows, delim):
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=FIELDS, delimiter=delim)
        w.writeheader()
        w.writerows(rows)


def parse_date(s):
    for f in ("%Y-%m-%d", "%d.%m.%Y", "%d.%m.%y"):
        try:
            return datetime.strptime(s, f).date()
        except ValueError:
            pass
    return None


def platforms(row):
    return {ALIASES[p] for p in re.split(r"[,;/+\s]+", row["platforms"].lower()) if p in ALIASES}


def formats(row):
    p, f = platforms(row), set()
    if p & {"fb", "ig"}:
        f.add("feed")
    if "pin" in p:
        f.add("pin")
    return f


def rid(row):
    key = "|".join([row["text"], row["author"], row["background"]])
    return hashlib.sha1(key.encode()).hexdigest()[:10]


def img_path(row, fmt):
    return ROOT / "images" / f"{rid(row)}-{fmt}.jpg"


def raw_url(path):
    repo = os.environ.get("GITHUB_REPOSITORY") or CFG.get("github_repo", "DEIN-NAME/DEIN-REPO")
    branch = os.environ.get("GITHUB_REF_NAME", "main")
    return f"https://raw.githubusercontent.com/{repo}/{branch}/images/{path.name}"


def caption(r):
    parts = [r["text"]]
    if r["author"]:
        parts.append("— " + r["author"])
    if CFG.get("hashtags"):
        parts.append(CFG["hashtags"])
    return "\n\n".join(parts)


# ---------- Bilder ----------
def load_font(size):
    for p in (ROOT / "fonts" / "font.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try:
            return ImageFont.truetype(str(p), size)
        except OSError:
            pass
    return ImageFont.load_default()


def wrap(draw, text, font, max_w):
    lines = []
    for para in text.split("\n"):
        cur = ""
        for w in para.split():
            t = (cur + " " + w).strip()
            if draw.textlength(t, font=font) <= max_w:
                cur = t
            else:
                if cur:
                    lines.append(cur)
                cur = w
        lines.append(cur)
    return lines


def render(row, fmt):
    W, H = FORMATS[fmt]
    bg = ROOT / "backgrounds" / row["background"]
    if not bg.exists():
        raise FileNotFoundError(f"Hintergrund fehlt: backgrounds/{row['background']}")
    img = ImageOps.fit(Image.open(bg).convert("RGB"), (W, H), Image.LANCZOS)
    fg = (255, 255, 255) if ImageStat.Stat(img.convert("L")).mean[0] < 140 else (35, 35, 35)
    d = ImageDraw.Draw(img)
    max_w, max_h = int(W * 0.8), int(H * 0.55)
    size = 110
    while True:
        font = load_font(size)
        lines = wrap(d, row["text"], font, max_w)
        lh = int(size * 1.3)
        if len(lines) * lh <= max_h or size <= 28:
            break
        size -= 4
    total = len(lines) * lh
    y = (H - total) // 2 - (int(size * 0.6) if row["author"] else 0)
    for line in lines:
        d.text(((W - d.textlength(line, font=font)) / 2, y), line, font=font, fill=fg)
        y += lh
    if row["author"]:
        af = load_font(max(28, int(size * 0.5)))
        t = "— " + row["author"]
        d.text(((W - d.textlength(t, font=af)) / 2, y + int(size * 0.3)), t, font=af, fill=fg)
    return img


def cmd_render():
    rows, _ = read_rows()
    (ROOT / "images").mkdir(exist_ok=True)
    errors = 0
    for r in rows:
        for fmt in formats(r):
            p = img_path(r, fmt)
            if p.exists():
                continue
            try:
                render(r, fmt).save(p, quality=92)
                print("Bild erstellt:", p.name)
            except Exception as e:
                errors += 1
                print(f"FEHLER Bild '{r['text'][:30]}': {e}")
    return errors


# ---------- Posten ----------
def api_post(url, **kw):
    resp = requests.post(url, timeout=90, **kw)
    try:
        data = resp.json()
    except ValueError:
        data = {"raw": resp.text[:300]}
    if resp.status_code >= 400 or "error" in data:
        raise RuntimeError(json.dumps(data.get("error", data), ensure_ascii=False))
    return data


def post_fb(r):
    with img_path(r, "feed").open("rb") as f:
        api_post(f"{GRAPH}/{os.environ['FB_PAGE_ID']}/photos",
                 data={"caption": caption(r), "access_token": os.environ["FB_PAGE_TOKEN"]},
                 files={"source": f})


def post_ig(r):
    tok, uid = os.environ["FB_PAGE_TOKEN"], os.environ["IG_USER_ID"]
    url, last = raw_url(img_path(r, "feed")), None
    for _ in range(5):  # Bild-URL kann kurz nach dem Push noch nicht abrufbar sein
        try:
            c = api_post(f"{GRAPH}/{uid}/media",
                         data={"image_url": url, "caption": caption(r), "access_token": tok})
            break
        except RuntimeError as e:
            last = e
            time.sleep(10)
    else:
        raise last
    for _ in range(5):
        try:
            api_post(f"{GRAPH}/{uid}/media_publish",
                     data={"creation_id": c["id"], "access_token": tok})
            return
        except RuntimeError as e:
            last = e
            time.sleep(10)
    raise last


def cmd_post():
    rows, delim = read_rows()
    today, errors = date.today(), 0
    for r in rows:
        d = parse_date(r["date"])
        if not d or d > today:
            continue
        done = set(r["status"].split())
        for p in sorted(platforms(r) - {"pin"}):
            if p in done:
                continue
            if d < today - timedelta(days=CFG.get("max_nachholen_tage", 7)):
                print(f"Übersprungen (zu alt): {r['text'][:30]} [{p}]")
                continue
            try:
                {"fb": post_fb, "ig": post_ig}[p](r)
                done.add(p)
                r["status"] = " ".join(sorted(done))
                write_rows(rows, delim)  # sofort sichern, verhindert Doppelposts
                print(f"Gepostet [{p}]: {r['text'][:40]}")
            except Exception as e:
                errors += 1
                print(f"FEHLER [{p}] '{r['text'][:30]}': {e}")
    return errors


# ---------- Pinterest (Bulk-CSV) ----------
def cmd_pinterest():
    rows, _ = read_rows()
    today, out = date.today(), []
    for r in rows:
        d = parse_date(r["date"])
        if "pin" in platforms(r) and d and today <= d <= today + timedelta(days=30):
            out.append([r["text"][:100], raw_url(img_path(r, "pin")), CFG.get("pinterest_board", ""),
                        "", caption(r)[:500], CFG.get("link", ""),
                        f"{d.isoformat()}T{CFG.get('pinterest_time', '09:00')}:00", ""])
    with (ROOT / "pinterest_bulk.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["Title", "Media URL", "Pinterest board", "Thumbnail", "Description",
                    "Link", "Publish date", "Keywords"])
        w.writerows(out)
    print(f"Pinterest-Datei: {len(out)} Pins")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    err = 0
    if cmd in ("render", "all"):
        err += cmd_render()
    if cmd in ("pinterest", "all"):
        cmd_pinterest()
    if cmd in ("post", "all"):
        err += cmd_post()
    sys.exit(1 if err else 0)
