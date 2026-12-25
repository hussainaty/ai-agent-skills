#!/usr/bin/env python3
"""disk_triage.py - read-only table of what fills a disk: size, name, what it is, where it came from, keep or not.

  python disk_triage.py PATH [PATH ...] [--depth 3] [--min-mb 200] [--seconds 60] [--json out.json]

It never deletes, moves or opens a file for writing. Exit codes: 0 finished, 1 finished but incomplete
(time ran out or folders could not be read), 2 bad arguments.
"""
from __future__ import annotations
import argparse, collections, json, os, re, stat, struct, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

IMG = {".jpg", ".jpeg", ".png", ".heic", ".webp", ".gif", ".bmp", ".tif", ".tiff", ".raw", ".cr2", ".nef", ".arw", ".dng"}
VID = {".mp4", ".mov", ".mkv", ".avi", ".wmv", ".webm", ".m4v", ".3gp", ".ts", ".flv"}
AUD = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".wma"}
DOC = {".pdf", ".docx", ".doc", ".pptx", ".ppt", ".xlsx", ".xls", ".txt", ".md", ".epub", ".csv", ".odt"}
DESIGN = {".psd", ".ai", ".eps", ".indd", ".aep", ".prproj", ".blend", ".c4d", ".fig", ".xd", ".svg", ".dwg", ".ipt", ".step"}
ARC = {".zip", ".rar", ".7z", ".tar", ".gz", ".iso", ".bak"}
SETUP = {".msi", ".msix", ".appx"}
VDISK = {".vhdx", ".vhd", ".vmdk", ".vdi", ".qcow2"}
MODEL = {".safetensors", ".gguf", ".pt", ".pth", ".onnx", ".ckpt"}
CODE = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".cs", ".rs", ".go", ".php", ".c", ".cpp", ".h", ".dart", ".sql", ".html", ".css"}
GROUPS = [("photos", IMG), ("videos", VID), ("audio", AUD), ("documents", DOC), ("design files", DESIGN),
          ("archives", ARC), ("installers", SETUP), ("virtual disks", VDISK), ("AI models", MODEL), ("source code", CODE)]
KIND_OF = {e: k for k, s in reversed(GROUPS) for e in s}

# folder name -> (what it is, the sign that proves it or None, how it comes back)
REBUILD = {
    "node_modules": ("JavaScript packages", "package.json", "npm install"),
    ".next": ("Next.js build output", "package.json", "next build"),
    ".turbo": ("Turborepo cache", "package.json", "next build"),
    "target": ("Rust or Maven build output", ("Cargo.toml", "pom.xml"), "cargo build / mvn package"),
    ".venv": ("Python environment", None, "pip install -r requirements"),
    "venv": ("Python environment", None, "pip install -r requirements"),
    "__pycache__": ("Python bytecode", None, "made again on run"),
    ".gradle": ("Gradle cache", None, "downloaded again"),
}
CACHES = {"_cacache", "npm-cache", "pip", "cache", "caches", ".cache", "code cache", "gpucache", "temp", "tmp", "inetcache",
          "crashdumps", "shadercache", "puppeteer", "ms-playwright", "devcache", "cacheddata", "service worker"}
LAUNCH = {"steamapps": "Steam games", "riot games": "Riot games", "epic games": "Epic games", ".minecraft": "Minecraft"}
# Kept whole, with everything inside them, whatever the size: keys, sign-ins, agent data, Git history, Windows itself.
PRIVATE = re.compile(r"(^|[\\/])(\.ssh|\.gnupg|\.aws|\.azure|\.kube|\.claude[^\\/]*|\.codex|codex-home|\.git|windows|"
                     r"system volume information|\$recycle\.bin|user data)([\\/]|$)", re.I)
# Never delete these whole, but their parts are listed one by one.
CONTAINER = re.compile(r"(^|[\\/])(program files[^\\/]*|programdata|users|users[\\/][^\\/]+|appdata|"
                       r"appdata[\\/](local|locallow|roaming)([\\/](packages|programs))?)$", re.I)
PROJECT = {".git", "package.json", "pyproject.toml", "cargo.toml", "go.mod", "pom.xml", "composer.json"}


def is_link(e) -> bool:
    try:
        a = getattr(e.stat(follow_symlinks=False), "st_file_attributes", 0)
    except OSError:
        return True
    return e.is_symlink() or (e.is_dir(follow_symlinks=False) and bool(a & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400)))


class Node:
    __slots__ = ("path", "size", "files", "newest", "ext", "sample", "names", "kids", "is_file", "unread", "code")

    def __init__(self, path, is_file=False):
        self.path, self.is_file = path, is_file
        self.size = self.files = self.unread = self.code = 0
        self.newest = 0.0
        self.ext, self.sample, self.names, self.kids = collections.Counter(), [], set(), []

    def add(self, o):
        self.size += o.size; self.files += o.files; self.unread += o.unread; self.code += o.code
        self.newest = max(self.newest, o.newest); self.ext.update(o.ext)
        self.sample = sorted(self.sample + o.sample, reverse=True)[:12]


def scan(path: str, depth: int, end: float, big: int) -> Node:
    n = Node(path)
    try:
        entries = list(os.scandir(path))
    except OSError:
        n.unread = 1
        return n
    for e in entries:
        if time.time() > end:
            n.unread += 1
            break
        if is_link(e):
            continue                                   # a link's target is counted where it really is
        try:
            if e.is_dir(follow_symlinks=False):
                n.names.add(e.name.lower())
                k = scan(e.path, depth - 1, end, big)
                if e.name.lower() in REBUILD or e.name.lower() in ("site-packages", "extensions"):
                    k.code = 0                         # packages inside a project are not projects
                n.add(k)
                if depth > 0:
                    n.kids.append(k)
            else:
                s = e.stat(follow_symlinks=False)
                n.names.add(e.name.lower())
                f = Node(e.path, True)
                f.size, f.files, f.newest = s.st_size, 1, s.st_mtime
                x = os.path.splitext(e.name)[1].lower()
                f.ext[x] = s.st_size
                f.sample = [(s.st_size, e.path)] if x in IMG | VID else []
                n.add(f)
                if depth > 0 and s.st_size >= big:
                    n.kids.append(f)
        except OSError:
            n.unread += 1
    n.code += bool(n.names & PROJECT)
    return n


# ---- where photos and videos come from ----
NAME_SOURCE = [
    (re.compile(r"(IMG|VID|PTT|AUD|STK)-\d{8}-WA\d+|whatsapp", re.I), "WhatsApp"),
    (re.compile(r"photo_\d+@|telegram|video_\d{4}-\d\d-\d\d_\d\d", re.I), "Telegram"),
    (re.compile(r"screen ?shot|screenrecord|screen recording|لقطة", re.I), "screenshots or screen recordings"),
    (re.compile(r"^(FB_IMG|received_)", re.I), "Facebook or Messenger"),
    (re.compile(r"^(snapchat|snap-)", re.I), "Snapchat"),
    (re.compile(r"^(PXL_|IMG_\d|DSC|DCIM|MVI_|VID_\d|GOPR|DJI_|\d{8}_\d{6})", re.I), "phone or camera"),
]


def exif_camera(path: str) -> str:
    """Camera make and model from a JPEG's EXIF block; empty when there is none."""
    try:
        with open(path, "rb") as f:
            b = f.read(65536)
    except OSError:
        return ""
    i = b.find(b"Exif\0\0")
    if b[:2] != b"\xff\xd8" or i < 0:
        return ""
    t = b[i + 6:]
    en = "<" if t[:2] == b"II" else ">"
    try:
        off = struct.unpack(en + "I", t[4:8])[0]
        got = {}
        for k in range(min(struct.unpack(en + "H", t[off:off + 2])[0], 64)):
            tag, typ, cnt, val = struct.unpack(en + "HHII", t[off + 2 + 12 * k:off + 14 + 12 * k])
            if tag in (0x010F, 0x0110) and typ == 2:
                raw = t[off + 10 + 12 * k:off + 14 + 12 * k] if cnt <= 4 else t[val:val + cnt]
                got[tag] = raw.split(b"\0")[0].decode("ascii", "ignore").strip()
    except struct.error:
        return ""
    make, model = got.get(0x010F, ""), got.get(0x0110, "")
    return model if model.lower().startswith(make.lower()) else f"{make} {model}".strip()


def download_site(path: str) -> str:
    """The site Windows recorded for a downloaded file (host only, never the full address)."""
    if os.name != "nt":
        return ""
    try:
        with open(path + ":Zone.Identifier", encoding="utf-8", errors="ignore") as f:
            m = re.search(r"(?:HostUrl|ReferrerUrl)=https?://([^/\s:]+)", f.read(4096))
        return m.group(1) if m else ""
    except OSError:
        return ""


def media_source(sample) -> str:
    c = collections.Counter()
    for _, p in sample:
        name = os.path.basename(p)
        s = next((w for r, w in NAME_SOURCE if r.search(name) or w in ("WhatsApp", "Telegram") and w.lower() in p.lower()), "")
        cam = exif_camera(p) if p.lower().endswith((".jpg", ".jpeg")) else ""
        site = "" if cam else download_site(p)
        c[f"camera: {cam}" if cam else f"downloaded from {site}" if site else s or "unknown source"] += 1
    if len(c) > 1:
        c.pop("unknown source", None)
    return ", ".join(k for k, _ in c.most_common(2))


# ---- installed programs ----
def installed_apps() -> dict:
    if os.name != "nt":
        return {}
    import winreg
    out = {}
    for hive, key in ((winreg.HKEY_LOCAL_MACHINE, r"Software\Microsoft\Windows\CurrentVersion\Uninstall"),
                      (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
                      (winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall")):
        try:
            root = winreg.OpenKey(hive, key)
        except OSError:
            continue
        for i in range(winreg.QueryInfoKey(root)[0]):
            try:
                with winreg.OpenKey(root, winreg.EnumKey(root, i)) as k:
                    name, loc = winreg.QueryValueEx(k, "DisplayName")[0], winreg.QueryValueEx(k, "InstallLocation")[0]
            except OSError:
                continue
            if name and loc and len(str(loc).strip('"\\ ')) > 3:
                out[os.path.normcase(os.path.normpath(str(loc).strip('"')))] = str(name)
    return out


def classify(n: Node, apps: dict) -> tuple[str, str, str]:
    """(kind, what it is and where it comes from, verdict). Verdicts: rebuildable, review, keep."""
    base = os.path.basename(n.path.rstrip("\\/")) or n.path
    low = base.lower()
    age = (time.time() - n.newest) / 86400 if n.newest else 0
    old = f", not changed for {age / 365:.1f} years" if age > 365 else ""
    if PRIVATE.search(n.path):
        return "private", "keys, sign-ins, history or Windows files", "keep"
    if CONTAINER.search(n.path.rstrip("\\/")):
        return "container", "holds programs or accounts; judge its parts, never delete it whole", "keep"
    app = apps.get(os.path.normcase(os.path.normpath(n.path)))
    words = lambda s: set(re.findall(r"[^\W\d_]{3,}", s.lower()))
    if app and (words(app) & words(low) or not n.kids):    # a shared folder such as "D:\\apps" is not one app
        return "app", f"installed program: {app}", "review: uninstall it from Windows Settings, do not delete the folder"
    if not n.is_file and low in REBUILD:
        what, proof, how = REBUILD[low]
        near = {x.name for x in Path(n.path).parent.iterdir()} if Path(n.path).parent.exists() else set()
        need = (proof,) if isinstance(proof, str) else proof
        ok = "pyvenv.cfg" in n.names if low in ("venv", ".venv") else not need or any(p in near for p in need)
        if ok:
            return "build output", what, f"rebuildable: {how}"
    if not n.is_file and low in LAUNCH:
        return "games", LAUNCH[low], "review: uninstall from its launcher if you no longer play"
    if not n.is_file and low in CACHES:
        return "cache", "files a program saved to go faster", "review: usually safe with that program closed"
    top = collections.Counter()
    for x, s in n.ext.items():
        top[KIND_OF.get(x, "other files")] += s
    kind, amount = top.most_common(1)[0] if top else ("empty", 0)
    share = amount / n.size if n.size else 0
    if n.is_file:
        site = download_site(n.path)
        src = f", downloaded from {site}" if site else ""
        x = os.path.splitext(low)[1]
        if x in SETUP or x == ".exe" and re.search(r"setup|install", low):
            return "installer", f"program installer{src}", "review: not needed once installed"
        if x == ".exe":
            return "app", f"program file{src}", "review"
        if x in IMG | VID:
            return kind, media_source([(n.size, n.path)]), "keep: personal media, check before removing"
        if x in VDISK:
            return kind, "disk of a virtual machine, WSL or Docker", "keep: clean it from inside that program"
        if x in ARC:
            twin = os.path.isdir(os.path.splitext(n.path)[0])
            return "archive", f"compressed file{src}" + ("; a folder with the same name is beside it" if twin else "") + old, \
                "review: compare with the extracted folder" if twin else "review"
        return kind, f"{x or 'no extension'} file{src}{old}", "review"
    if kind == "virtual disks" and share > .8:
        return kind, "disk of a virtual machine, WSL or Docker", "keep: clean it from inside that program"
    if n.names & PROJECT:
        return "project", f"code project{', has Git history' if '.git' in n.names else ', no Git history'}{old}", "keep"
    m = re.search(r"[\\/]appdata[\\/](?:locallow|local|roaming)[\\/](?!temp[\\/])(?:programs[\\/]|packages[\\/])?([^\\/]+)", n.path, re.I)
    if m and not n.is_file:
        return "app data", f"data or program files of {m.group(1)}{old}", "review: clear or uninstall it from inside that program"
    if n.code > 1:
        return "projects", f"{n.code} code projects or copies{old}", "review: look inside, old copies may go"
    if kind in ("photos", "videos") and share > .4:
        return kind, media_source(n.sample) + old, "keep: move to an external drive to free space"
    if kind in ("design files", "documents", "source code", "audio") and share > .4:
        return kind, f"mostly {kind}{old}", "keep: move to an external drive to free space" if age > 365 else "keep"
    if any(x.endswith(".exe") for x in n.names):
        return "app", f"folder with a program in it{old}", "review: check you do not use it"
    mix = ", ".join(f"{k} {100 * s / n.size:.0f}%" for k, s in top.most_common(3)) if n.size else "empty"
    return "mixed", mix + old, "review: look inside"


def human(b: float) -> str:
    return f"{b / 2**30:.2f} GB" if b >= 2**30 else f"{b / 2**20:.0f} MB"


def triage(paths, depth=3, min_mb=200.0, seconds=60.0, apps=None):
    end, big = time.time() + seconds, int(min_mb * 2**20)
    apps = installed_apps() if apps is None else apps
    jobs, rows, unread = [], [], 0
    with ThreadPoolExecutor(8) as pool:
        for root in paths:
            for e in os.scandir(root):
                if is_link(e):
                    continue
                if e.is_dir(follow_symlinks=False):
                    jobs.append(pool.submit(scan, e.path, depth - 1, end, big))
                else:
                    f = Node(e.path, True); s = e.stat(follow_symlinks=False)
                    f.size, f.files, f.newest, f.ext = s.st_size, 1, s.st_mtime, collections.Counter({os.path.splitext(e.name)[1].lower(): s.st_size})
                    f.sample = [(s.st_size, e.path)]
                    jobs.append(f)
        nodes = [j if isinstance(j, Node) else j.result() for j in jobs]

    def walk(n):
        if n.size < big:
            return
        kind, what, verdict = classify(n, apps)
        kids = [k for k in n.kids if k.size >= big]
        # Split a folder only when its parts explain it better than one line would.
        if kids and kind in ("mixed", "project", "projects", "container", "app", "app data") and not what.startswith("installed"):
            for k in kids:
                walk(k)
            rest = n.size - sum(k.size for k in kids)
            if rest >= big:
                rows.append(dict(size=rest, path=n.path + os.sep + "(other)", kind=kind, what=what, verdict=verdict))
            return
        rows.append(dict(size=n.size, path=n.path, kind=kind, what=what, verdict=verdict))
    for n in nodes:
        unread += n.unread
        walk(n)
    rows.sort(key=lambda r: -r["size"])
    return rows, unread, time.time() > end


def table(rows) -> str:
    cut = lambda s, w: s if len(s) <= w else "..." + s[-(w - 3):]
    head = ("Size", "Name", "Type", "What it is / where from", "Verdict")
    data = [(human(r["size"]), cut(r["path"], 58), r["kind"], r["what"][:62], r["verdict"][:58]) for r in rows]
    w = [max(len(x[i]) for x in [head] + data) for i in range(5)]
    line = lambda c: "  ".join([c[0].rjust(w[0])] + [c[i].ljust(w[i]) for i in range(1, 5)]).rstrip()
    return "\n".join([line(head), "  ".join("-" * x for x in w)] + [line(c) for c in data])


def main(argv=None) -> int:
    for s in (sys.stdout, sys.stderr):
        if hasattr(s, "reconfigure"):
            s.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="+"); ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--min-mb", type=float, default=200); ap.add_argument("--seconds", type=float, default=60)
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    bad = [p for p in a.paths if not os.path.isdir(p)]
    if bad or a.depth < 1:
        print("error: not a folder: " + ", ".join(bad) if bad else "error: --depth must be 1 or more", file=sys.stderr)
        return 2
    rows, unread, late = triage([os.path.abspath(p) for p in a.paths], a.depth, a.min_mb, a.seconds)
    print(table(rows) if rows else f"nothing of {a.min_mb:g} MB or more")
    tot = collections.Counter()
    for r in rows:
        tot[r["verdict"].split(":")[0]] += r["size"]
    print("\nTotals: " + ", ".join(f"{k} {human(v)}" for k, v in tot.most_common()) + ". Nothing was changed.")
    if late or unread:
        print(f"INCOMPLETE: {'time ran out; ' if late else ''}{unread} place(s) not fully read, so sizes are minimums")
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1, ensure_ascii=False), encoding="utf-8")
    return 1 if late or unread else 0


if __name__ == "__main__":
    raise SystemExit(main())
