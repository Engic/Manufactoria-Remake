"""下载 image_edit 生成图（链接 HEAD 404、GET 200，且偶发 EOF，故用 urllib 重试）。

    python tools/fetch_gen.py
"""
import os
import ssl
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "hd", "gen", "raw")

URLS = {
    "lava": "https://aka.doubaocdn.com/s/LiylKew8Eo",
    "fishbot": "https://aka.doubaocdn.com/s/q8xy9PQ9hr",
    "flybot": "https://aka.doubaocdn.com/s/weaCUdbzlW",
    "bearbot": "https://aka.doubaocdn.com/s/RMNa2LtBe0",
    "realcarbot": "https://aka.doubaocdn.com/s/EXGzVsBL9g",
    "stiltsbot": "https://aka.doubaocdn.com/s/nrVZiAxlZ1",
    "dogbot": "https://aka.doubaocdn.com/s/5dga95qo39",
    "soldier": "https://aka.doubaocdn.com/s/yVvnrLoQB9",
    "officer": "https://aka.doubaocdn.com/s/Vg7Xub9bxI",
    "general": "https://aka.doubaocdn.com/s/VFrDrUdqVg",
    "spybot": "https://aka.doubaocdn.com/s/Or8T7qgmse",
    "and": "https://aka.doubaocdn.com/s/BkXBYfQGc6",
    "childbot": "https://aka.doubaocdn.com/s/ctclXTtUZZ",
    "police": "https://aka.doubaocdn.com/s/cU6XXGupbY",
    "teacher": "https://aka.doubaocdn.com/s/PTwGh6atA1",
    "academician": "https://aka.doubaocdn.com/s/SLguWypoae",
    "engineer": "https://aka.doubaocdn.com/s/A6zXfSqTpi",
    "rocket": "https://aka.doubaocdn.com/s/o2EyOmWeMb",
    "plane": "https://aka.doubaocdn.com/s/Jj2v5YjWWX",
    "rplane": "https://aka.doubaocdn.com/s/VzOkEufx5S",
    "mech": "https://aka.doubaocdn.com/s/DWzMEIY1sE",
    "seraphim": "https://aka.doubaocdn.com/s/UPVc289LYk",
    "ophanim": "https://aka.doubaocdn.com/s/Uzd8ZT75gS",
    "rcbot": "https://aka.doubaocdn.com/s/hkyHqJquO6",
    "realcarbot": "https://aka.doubaocdn.com/s/i63DNoj1kx",
    "seraphim": "https://aka.doubaocdn.com/s/TW64yhgPMK",
    "ophanim": "https://aka.doubaocdn.com/s/QhZme2VWHC",
    "and": "https://aka.doubaocdn.com/s/sL1jbxdVBp",
    "flybot": "https://aka.doubaocdn.com/s/sIUaeLmoZf",
    "bearbot": "https://aka.doubaocdn.com/s/Y9gdZLjTkM",
    "toaster": "https://aka.doubaocdn.com/s/rOV5bvgBhC",
    "coffee": "https://aka.doubaocdn.com/s/xElYfQC4UN",
}


def fetch(url, dst):
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    last = None
    for i in range(6):
        try:
            with urllib.request.urlopen(req, timeout=60, context=ctx) as r:
                data = r.read()
            if len(data) < 1000:
                raise IOError("too small: %d" % len(data))
            with open(dst, "wb") as fh:
                fh.write(data)
            return len(data)
        except Exception as e:      # noqa: BLE001
            last = e
            time.sleep(1.5)
    raise IOError("下载失败 %s: %s" % (url, last))


def main():
    os.makedirs(OUT, exist_ok=True)
    want = sys.argv[1:]
    items = [(n, u) for n, u in sorted(URLS.items()) if not want or n in want]
    for name, url in items:
        dst = os.path.join(OUT, name + ".png")
        n = fetch(url, dst)
        print("%-12s %8d bytes" % (name, n))


if __name__ == "__main__":
    main()
