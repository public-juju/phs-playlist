"""유튜브 뮤직 플레이리스트를 읽어 songs.json 과 covers/ 를 갱신한다."""
import hashlib, io, json, re, sys, unicodedata, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
YT_ID = "PLCdV7pwhOhgo"
SPOTIFY_ID = "2Icc0s9Qgp5S85ZLpVnqMq"  # PHS오노추 (새 곡 커버 우선 검색)
ARTIST_NAMES = {"Spotify": "Olivia Dean", "mayaa": "Daniel Caesar"}  # 표기 바꾸기


def norm(s):
    s = unicodedata.normalize("NFKC", s).lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", "", s)
    return re.sub(r"[\W_]+", "", s)


def secs(d):
    n = 0
    for p in (d or "0").split(":"):
        n = n * 60 + int(p)
    return n


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read()


def match(old, tracks):
    """기존 곡과 재생목록 곡을 짝짓는다. {재생목록 순번: 기존 곡}"""
    found, left = {}, list(range(len(old)))
    rules = [
        lambda o, t, i, j: o["v"] and o["v"] == t["videoId"],
        lambda o, t, i, j: not o["v"] and norm(o["t"]) == norm(t["title"]) and abs(secs(o["d"]) - secs(t.get("duration"))) <= 3,
        lambda o, t, i, j: not o["v"] and norm(o["t"]) == norm(t["title"]),
        # 표기를 바꾼 곡(한글 제목 등)은 길이와 위치로 짝짓는다
        lambda o, t, i, j: not o["v"] and abs(secs(o["d"]) - secs(t.get("duration"))) <= 1 and abs(i - j) <= 5,
    ]
    for rule in rules:
        for j, t in enumerate(tracks):
            if j in found:
                continue
            for i in left:
                if rule(old[i], t, i, j):
                    found[j] = old[i]
                    left.remove(i)
                    break
    return found


def spotify_tracks():
    try:
        html = get(f"https://open.spotify.com/embed/playlist/{SPOTIFY_ID}").decode()
        data = json.loads(re.search(r'id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S).group(1))
        return data["props"]["pageProps"]["state"]["data"]["entity"]["trackList"]
    except Exception as e:
        print("Spotify 목록을 읽지 못함:", e)
        return []


def cover(t, artist, sp):
    from PIL import Image

    urls = []
    for s in sp:
        if norm(s["title"]) == norm(t["title"]) and norm(artist.split(",")[0].split("&")[0]) in norm(s["subtitle"]):
            link = "https://open.spotify.com/track/" + s["uri"].split(":")[-1]
            try:
                j = json.loads(get("https://open.spotify.com/oembed?url=" + urllib.parse.quote(link)))
                urls.append(j["thumbnail_url"])
            except Exception as e:
                print("Spotify 커버 실패:", e)
            break
    if t.get("thumbnails"):
        urls.append(t["thumbnails"][-1]["url"])
    for u in urls:
        try:
            im = Image.open(io.BytesIO(get(u))).convert("RGB")
            w, h = im.size
            m = min(w, h)
            im = im.crop(((w - m) // 2, (h - m) // 2, (w + m) // 2, (h + m) // 2)).resize((112, 112), Image.LANCZOS)
            b = io.BytesIO()
            im.save(b, "JPEG", quality=82)
            name = "covers/%s.jpg" % hashlib.sha1(b.getvalue()).hexdigest()[:12]
            (ROOT / name).write_bytes(b.getvalue())
            return name
        except Exception as e:
            print("커버 실패:", e)
    return ""


def main():
    from ytmusicapi import YTMusic

    old = json.loads((ROOT / "songs.json").read_text("utf-8"))
    tracks = [t for t in YTMusic().get_playlist(YT_ID, limit=None)["tracks"] if t.get("videoId")]
    # 일부만 읽힌 경우 목록이 지워지지 않도록 중단
    if len(tracks) < len(old) * 0.8:
        sys.exit(f"가져온 곡이 너무 적음: {len(tracks)} / 기존 {len(old)}")
    found = match(old, tracks)
    sp = spotify_tracks() if len(found) < len(tracks) else []
    songs = []
    for j, t in enumerate(tracks):
        if j in found:
            songs.append({**found[j], "v": t["videoId"]})
            continue
        artist = ", ".join(ARTIST_NAMES.get(a["name"], a["name"]) for a in t.get("artists") or [])
        title = re.sub(r"\s*[\(\[]Official[^\)\]]*[\)\]]", "", t["title"]).strip()
        print("새 곡:", artist, "-", title)
        songs.append({"v": t["videoId"], "t": title, "a": artist, "al": (t.get("album") or {}).get("name", ""),
                      "d": t.get("duration", ""), "c": cover(t, artist, sp)})
    kept = {s["v"] for s in songs}
    for i, o in enumerate(old):
        if o not in found.values() and o["v"] not in kept:
            print("목록에서 빠짐:", o["a"], "-", o["t"])
    (ROOT / "songs.json").write_text(json.dumps(songs, ensure_ascii=False, indent=0), "utf-8")
    print(f"{len(songs)}곡 (기존과 일치 {len(found)})")


if __name__ == "__main__":
    main()
