"""Builds the web-ready files in assets/ from the source art in "Among Us/".

Run from the repo root:   python tools/build_assets.py [path-to-ffmpeg]
Needs Pillow (pip install pillow). Videos also need ffmpeg; without it they're skipped.
"Among Us/" is never changed. Re-run this after editing or adding source art.
"""
import os
import shutil
import subprocess
import sys
from collections import deque

from PIL import Image

SRC = "Among Us"
OUT = "assets"

COLORS = ["red", "blue", "green", "pink", "orange", "yellow",
          "black", "white", "purple", "brown", "lime", "grey"]
BUTTONS = {"kill": "KILL", "report": "REPORT", "emergency": "EMERGE", "o2": "O2", "lights": "LIGHTS"}


def out(*parts):
    path = os.path.join(OUT, *parts)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    return path


def frames_of(path):
    """Yields (RGB frame, duration ms) for every frame of a GIF."""
    im = Image.open(path)
    for i in range(im.n_frames):
        im.seek(i)
        yield im.convert("RGB"), im.info.get("duration", 40)


def save_gif(frames, path):
    images = [f.quantize(colors=96, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE) for f, _ in frames]
    for im in images:
        im.info.pop("transparency", None)  # frames are solid; a stray value breaks Pillow's GIF writer
    images[0].save(path, save_all=True, append_images=images[1:],
                   duration=[d for _, d in frames], loop=0, optimize=True, disposal=1)


def cutout(img):
    """Makes the black space around a character transparent and drops the stars."""
    img = img.convert("RGBA")
    w, h = img.size
    px = img.load()
    dark = lambda p: max(p[:3]) < 40
    # Flood-fill the black background from the edges.
    seen = [[False] * w for _ in range(h)]
    q = deque((x, y) for x in range(w) for y in (0, h - 1))
    q.extend((x, y) for y in range(h) for x in (0, w - 1))
    while q:
        x, y = q.popleft()
        if not (0 <= x < w and 0 <= y < h) or seen[y][x] or not dark(px[x, y]):
            continue
        seen[y][x] = True
        px[x, y] = (0, 0, 0, 0)
        q.extend(((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)))
    # Keep only the biggest solid blob (the character), which removes the stars.
    label = [[0] * w for _ in range(h)]
    blobs = []
    for sy in range(h):
        for sx in range(w):
            if px[sx, sy][3] and not label[sy][sx]:
                n = len(blobs) + 1
                pts, q = [], deque([(sx, sy)])
                label[sy][sx] = n
                while q:
                    x, y = q.popleft()
                    pts.append((x, y))
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                        if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] and not label[ny][nx]:
                            label[ny][nx] = n
                            q.append((nx, ny))
                blobs.append(pts)
    biggest = max(blobs, key=len) if blobs else []
    keep = set(biggest)
    for y in range(h):
        for x in range(w):
            if px[x, y][3] and (x, y) not in keep:
                px[x, y] = (0, 0, 0, 0)
    return img.crop(img.getbbox() or (0, 0, w, h))


def build_colors():
    for name in COLORS:
        src = os.path.join(SRC, "Colors", f"{name.upper()}.gif")
        frames = []
        for f, d in frames_of(src):
            # 1920x1080 with the character in the middle: crop a square around it.
            frames.append((f.crop((480, 60, 1440, 1020)).resize((360, 360), Image.LANCZOS), d))
        save_gif(frames, out("colors", f"{name}.gif"))
        # Small still with a transparent background, for lists and the color picker.
        first = frames[0][0].resize((180, 180), Image.LANCZOS)
        thumb = cutout(first)
        thumb.thumbnail((96, 96), Image.LANCZOS)
        thumb.save(out("colors", f"{name}.png"), optimize=True)
        print("color", name)


def build_buttons():
    for name, src_name in BUTTONS.items():
        box = (210, 210, 870, 870)  # the round button plus a little space
        frames = [(f.crop(box).resize((300, 300), Image.LANCZOS), d)
                  for f, d in frames_of(os.path.join(SRC, "buttons", f"{src_name}.gif"))]
        save_gif(frames, out("buttons", f"{name}.gif"))
        still = Image.open(os.path.join(SRC, "buttons", f"{src_name}pic.gif")).convert("RGB")
        still.crop(box).resize((300, 300), Image.LANCZOS).save(out("buttons", f"{name}.png"), optimize=True)
        print("button", name, f"{sum(d for _, d in frames)} ms")


def build_images():
    Image.open(os.path.join(SRC, "background.png")).convert("RGB").save(out("background.jpg"), quality=82)
    shutil.copyfile(os.path.join(SRC, "maps.png"), out("map.png"))
    # Renamed so the answer isn't in the file name.
    Image.open(os.path.join(SRC, "tasks", "count the ducks_ answer 15, and 1 goose.png")).convert("RGB") \
        .save(out("tasks", "ducks.jpg"), quality=85)
    for i in range(1, 10):
        shutil.copyfile(os.path.join(SRC, "tasks", "puzzle pieces", f"piece {i}.jpg"), out("tasks", "puzzle", f"{i}.jpg"))


def build_videos(ffmpeg):
    videos = {
        "download.mp4": "file download -- duck travel longer.mp4",
        "dance.mp4": "~15sec duck dance video.mp4",
    }
    for name, src in videos.items():
        subprocess.run([
            ffmpeg, "-y", "-loglevel", "error", "-i", os.path.join(SRC, "tasks", src),
            "-vf", "scale=-2:720", "-c:v", "libx264", "-preset", "slow", "-crf", "28",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            "-c:a", "aac", "-b:a", "96k", out("tasks", name),
        ], check=True)
        print("video", name)


if __name__ == "__main__":
    build_images()
    build_buttons()
    build_colors()
    ffmpeg = sys.argv[1] if len(sys.argv) > 1 else shutil.which("ffmpeg")
    if ffmpeg:
        build_videos(ffmpeg)
    else:
        print("ffmpeg not found: skipped videos")
