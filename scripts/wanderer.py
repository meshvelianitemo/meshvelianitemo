"""Draws the profile's terminal: an animated GIF of a fetch command, with the hero of Lantern Wanderer
drawn from the game's own sprite and one live fact from public GitHub data: the days on GitHub.

The GitHub Action in .github/workflows/wanderer.yml runs it every night and publishes the result on
the "output" branch:

    pip install pillow
    python scripts/wanderer.py dist

It reads GITHUB_USER (the account) and GITHUB_TOKEN (optional locally; it raises the API rate limit).
"""

from __future__ import annotations

import json
import os
import random
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
API = "https://api.github.com"

# ---------------------------------------------------------------- what the terminal says

PROMPT_USER, PROMPT_HOST = "temo", "old-hollow"  # Old Hollow is the village the wanderer calls home
COMMAND = "./wanderer --fetch"
FAREWELL = "# a small light, a long way down."

# How long things take, in milliseconds. The finished screen is what people read, so it stays the longest.
POSE_MS = 150  # the hero's idle animation: one pose this long
LINE_MS = 110  # each line of the info appears after this
HOLD_MS = 30_000  # the finished screen stays this long between two replays of the typing
OPENING_MS = 10_000  # the GIF opens on the finished screen, and the typing replays after this


def info_lines(stats: dict) -> list[tuple[str, str]]:
    """(key, value) pairs; a key ending in ':' with no value is a section heading, '' is a blank line."""
    return [
        ("temo@github", None),
        ("-", None),
        ("OS", "Windows 7/10/11 · macOS"),
        ("Linux", "Mint · Ubuntu · Ubuntu Server"),
        ("Host", "TeraBank · IT Support"),
        ("Kernel", "C# · ASP.NET Core · EF Core"),
        ("Uptime", f"{stats['days']:,} days on GitHub"),
        ("Languages", "C# · SQL · Java · Python"),
        ("", ""),
        ("quest log", None),
        ("-", None),
        ("Main", "junior .NET backend developer"),
        ("Studying", ".NET at EPAM · Swift at TBC · CS at BTU"),
        ("Side", "Lantern Wanderer, a Godot game"),
        ("", ""),
        ("contact", None),
        ("-", None),
        ("LinkedIn", "linkedin.com/in/temomeshveliani"),
        ("Email", "temomeshveliani777@gmail.com"),
        ("Status", "open to work"),
    ]


# ---------------------------------------------------------------- look

BG = (14, 12, 22)
FG = (232, 220, 196)
MUTED = (112, 102, 124)
CLOAK = (176, 136, 226)  # the hero's cloak, lightened for text
EMBER = (255, 122, 26)
AMBER = (245, 165, 36)
GLOW = (255, 196, 110)
# The window is a chunky pixel frame, like an old RPG dialogue box, with a name plate on top.
FRAME_OUTER = (88, 62, 130)  # the hero's cloak, darkened
FRAME_INNER = (150, 98, 44)  # a dim amber line inside it
NAME_PLATE = "THE WANDERER"
GLOW_RADIUS = 96
GLOW_STRENGTH = 0.7

FONT_SIZE, LINE = 17, 24
FRAME_PIXEL = 4  # one pixel of the frame; the studs are 4 of them across
FRAME_TOP = 18  # extra room above the text, for the name plate
PLATE_HEIGHT, PLATE_FONT_SIZE = 30, 16
PAD_X, PAD_Y = 26, 22
PIXEL = 11  # screen pixels per sprite pixel
HERO_X = 40
INFO_X = 330
WIDTH = 960
KEY_WIDTH = 11  # characters
SPRITE = ROOT / "assets" / "hero_idle.png"
FRAME = 32


def get(path: str):
    request = urllib.request.Request(API + path, headers={"Accept": "application/vnd.github+json", "User-Agent": "wanderer"})
    token = os.environ.get("GITHUB_TOKEN")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)


def gather(user: str) -> dict:
    created = datetime.fromisoformat(get(f"/users/{user}")["created_at"].replace("Z", "+00:00"))
    return {"days": (datetime.now(timezone.utc) - created).days}


# ---------------------------------------------------------------- drawing


class Terminal:
    def __init__(self, stats: dict) -> None:
        fonts = ROOT / "assets" / "fonts"
        self.regular = ImageFont.truetype(str(fonts / "JetBrainsMono-Regular.ttf"), FONT_SIZE)
        self.bold = ImageFont.truetype(str(fonts / "JetBrainsMono-Bold.ttf"), FONT_SIZE)
        self.cw = self.regular.getlength("M")
        self.info = info_lines(stats)
        self.rows = len(self.info) + 4  # command, blank, info..., blank, farewell
        self.height = FRAME_TOP + PAD_Y * 2 + self.rows * LINE
        self.hero = self._load_hero()
        self.hero_y = self._y(2) + (len(self.info) * LINE - self.hero[0].height) // 2
        self.glow = self._glow(GLOW_RADIUS)
        self.border = self._frame(ImageFont.truetype(str(fonts / "JetBrainsMono-Bold.ttf"), PLATE_FONT_SIZE))
        # 255 inside the window. Its corners are cut away in one frame pixel, a step rather than a curve.
        self.window = Image.new("L", (WIDTH, self.height), 255)
        u = FRAME_PIXEL
        for x, y in ((0, 0), (WIDTH - u, 0), (0, self.height - u), (WIDTH - u, self.height - u)):
            self.window.paste(0, (x, y, x + u, y + u))

    def _frame(self, font: ImageFont.FreeTypeFont) -> Image.Image:
        """The pixel frame, drawn once and laid over every frame: a purple border with a dim amber line inside,
        an ember stud in each corner, and a name plate on the top edge."""
        u, w, h = FRAME_PIXEL, WIDTH, self.height
        im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, w - 1, h - 1), outline=FRAME_OUTER, width=2 * u)
        d.rectangle((3 * u, 3 * u, w - 1 - 3 * u, h - 1 - 3 * u), outline=FRAME_INNER, width=u // 2)
        for x, y in ((0, 0), (w - 4 * u, 0), (0, h - 4 * u), (w - 4 * u, h - 4 * u)):
            d.rectangle((x, y, x + 4 * u - 1, y + 4 * u - 1), fill=EMBER)
            d.rectangle((x + u, y + u, x + 3 * u - 1, y + 3 * u - 1), fill=GLOW)
        half = round(d.textlength(NAME_PLATE, font=font) / 2) + 18
        left, right = w // 2 - half, w // 2 + half
        d.rectangle((left, 0, right, PLATE_HEIGHT), fill=BG, outline=FRAME_INNER, width=u // 2)
        d.rectangle((left - u, u, left, PLATE_HEIGHT - u), fill=FRAME_OUTER)
        d.rectangle((right, u, right + u, PLATE_HEIGHT - u), fill=FRAME_OUTER)
        d.text((w / 2, PLATE_HEIGHT / 2), NAME_PLATE, font=font, fill=AMBER, anchor="mm")
        return im

    def _load_hero(self) -> list[Image.Image]:
        sheet = Image.open(SPRITE).convert("RGBA")
        frames = [sheet.crop((i * FRAME, 0, (i + 1) * FRAME, FRAME)) for i in range(sheet.width // FRAME)]
        box = frames[0].getbbox()
        for f in frames[1:]:
            b = f.getbbox()
            box = (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
        self.lanterns = []
        out = []
        for f in frames:
            f = f.crop(box)
            # The lantern is the cluster of near-white pixels; its centre is where the light comes from.
            lit = [(x, y) for y in range(f.height) for x in range(f.width)
                   if (p := f.getpixel((x, y)))[3] and p[0] > 250 and p[1] > 210]
            cx = sum(x for x, _ in lit) / len(lit) if lit else f.width - 2
            cy = sum(y for _, y in lit) / len(lit) if lit else f.height - 4
            self.lanterns.append(((cx + 0.5) * PIXEL, (cy + 0.5) * PIXEL))
            out.append(f.resize((f.width * PIXEL, f.height * PIXEL), Image.NEAREST))
        return out

    @staticmethod
    def _glow(radius: int) -> Image.Image:
        size = radius * 2
        glow = Image.new("RGBA", (size, size), GLOW + (0,))
        px = glow.load()
        for y in range(size):
            for x in range(size):
                d = ((x - radius) ** 2 + (y - radius) ** 2) ** 0.5 / radius
                if d < 1:
                    px[x, y] = GLOW + (int(255 * (1 - d) ** 2.6),)
        return glow

    def frame(self, typed: int, hero_rows: int, info_shown: int, farewell: int | None, cursor: bool,
              pose: int, flicker: float) -> Image.Image:
        im = Image.new("RGB", (WIDTH, self.height), BG)
        d = ImageDraw.Draw(im)

        # Line 1: prompt and the command being typed.
        x = self._prompt(d, 0)
        text = COMMAND[:typed]
        d.text((x, self._y(0)), text, font=self.regular, fill=FG)
        if farewell is None and info_shown == 0 and hero_rows == 0 and cursor:
            self._cursor(d, x + len(text) * self.cw, 0)

        # The hero, revealed from the top like an image printing, then breathing; the lantern glows.
        if hero_rows:
            hero = self.hero[pose]
            if hero_rows >= hero.height // PIXEL and flicker > 0:
                lx, ly = self.lanterns[pose]
                g = self.glow.copy()
                g.putalpha(g.getchannel("A").point(lambda a: int(a * GLOW_STRENGTH * flicker)))
                im.paste(g, (int(HERO_X + lx - g.width / 2), int(self.hero_y + ly - g.height / 2)), g)
            part = hero.crop((0, 0, hero.width, min(hero.height, hero_rows * PIXEL)))
            im.paste(part, (HERO_X, self.hero_y), part)

        # The fetch output, one line at a time.
        for i, (key, value) in enumerate(self.info[:info_shown]):
            row = 2 + i
            y = self._y(row)
            if key == "-":
                d.text((INFO_X, y), "-" * 31, font=self.regular, fill=MUTED)
            elif value is None:
                w = len(key) * self.cw
                d.rectangle((INFO_X - 3, y - 1, INFO_X + w + 3, y + LINE - 5), fill=EMBER)
                d.text((INFO_X, y), key, font=self.bold, fill=BG)
            elif key:
                d.text((INFO_X, y), f"{key}:", font=self.bold, fill=AMBER)
                d.text((INFO_X + KEY_WIDTH * self.cw, y), value, font=self.regular, fill=FG)

        # Last line: a new prompt, and the game's motto typed as a comment.
        if farewell is not None:
            row = self.rows - 1
            x = self._prompt(d, row)
            text = FAREWELL[:farewell]
            d.text((x, self._y(row)), text, font=self.regular, fill=MUTED)
            if cursor:
                self._cursor(d, x + len(text) * self.cw, row)
        im.paste(self.border, (0, 0), self.border)
        return im

    def _y(self, row: int) -> int:
        return FRAME_TOP + PAD_Y + row * LINE

    def _prompt(self, d: ImageDraw.ImageDraw, row: int) -> float:
        x, y = PAD_X, self._y(row)
        for text, colour, font in ((PROMPT_USER, CLOAK, self.bold), ("@", MUTED, self.regular),
                                   (PROMPT_HOST, AMBER, self.bold), (" ~> ", FG, self.regular)):
            d.text((x, y), text, font=font, fill=colour)
            x += len(text) * self.cw
        return x

    def _cursor(self, d: ImageDraw.ImageDraw, x: float, row: int) -> None:
        y = self._y(row)
        d.rectangle((x + 1, y + 1, x + self.cw - 1, y + LINE - 4), fill=FG)


def animate(t: Terminal) -> tuple[list[Image.Image], list[int]]:
    rng = random.Random(7)
    frames, durations = [], []
    state = {"pose": 0, "clock": 0}

    def add(ms: int, **kw) -> None:
        # The hero breathes on its own clock (one pose every POSE_MS), whatever the typing is doing.
        state["pose"] = (state["clock"] // POSE_MS) % len(t.hero)
        state["clock"] += ms
        flicker = 0.78 + 0.22 * rng.random()
        frames.append(t.frame(pose=state["pose"] if kw.get("hero_rows") else 0, flicker=flicker, **kw))
        durations.append(ms)

    full = t.hero[0].height // PIXEL
    done = dict(typed=len(COMMAND), hero_rows=full, info_shown=len(t.info))

    def hold(ms: int) -> None:
        # The finished screen: the hero idles, the lantern flickers, the cursor blinks.
        for k in range(ms // POSE_MS):
            add(POSE_MS, cursor=(k // 4) % 2 == 0, farewell=len(FAREWELL), **done)

    # It opens on the finished screen, so the GIF still says everything when it is paused: GitHub stops
    # animated images for people whose system asks for reduced motion, and they only ever see frame one.
    hold(OPENING_MS)
    base = dict(typed=0, hero_rows=0, info_shown=0, farewell=None)
    for on in (True, False, True, False):
        add(450, cursor=on, **base)
    for i in range(1, len(COMMAND) + 1):
        add(rng.randint(55, 110), cursor=True, **{**base, "typed": i})
    add(320, cursor=False, **{**base, "typed": len(COMMAND)})
    for r in range(2, full + 2, 2):
        add(40, cursor=False, typed=len(COMMAND), hero_rows=min(r, full), info_shown=0, farewell=None)
    for n in range(1, len(t.info) + 1):
        add(LINE_MS, cursor=False, typed=len(COMMAND), hero_rows=full, info_shown=n, farewell=None)
    add(500, cursor=True, farewell=0, **done)
    for i in range(1, len(FAREWELL) + 1):
        add(rng.randint(45, 95), cursor=True, farewell=i, **done)
    hold(HOLD_MS - OPENING_MS)  # the loop wraps into the opening hold, which makes up the rest
    while state["pose"] != len(t.hero) - 1:  # end on the last pose, so the idle runs on without a jump
        hold(POSE_MS)
    return frames, durations


CLEAR = 255  # the palette slot kept for transparency: the corners cut off the window


def save(frames: list[Image.Image], durations: list[int], path: Path, window: Image.Image) -> None:
    # One shared palette for every frame, so colours never shift between frames. It has 255 colours,
    # and slot 255 is a colour no frame uses, marked transparent for the corners.
    sample = Image.new("RGB", (frames[0].width, frames[0].height * 3))
    for i, f in enumerate((frames[-1], frames[-9], frames[len(frames) // 2])):
        sample.paste(f, (0, i * f.height))
    palette = sample.quantize(colors=CLEAR, method=Image.Quantize.MEDIANCUT)
    colours = palette.getpalette()[:CLEAR * 3]
    palette.putpalette(colours + [0, 0, 0] * (CLEAR - len(colours) // 3) + [255, 0, 255])
    outside = window.point(lambda v: 255 - v)
    indexed = []
    for f in frames:
        f = f.quantize(palette=palette, dither=Image.Dither.NONE)
        f.paste(CLEAR, (0, 0), outside)
        indexed.append(f)
    path.parent.mkdir(parents=True, exist_ok=True)
    indexed[0].save(path, save_all=True, append_images=indexed[1:], duration=durations, loop=0, optimize=False,
                    disposal=1, transparency=CLEAR)


def load_stats(user: str, cache: Path) -> dict:
    """Live numbers; when the API refuses (its anonymous limit is 60 calls an hour), the last good copy."""
    try:
        stats = gather(user)
    except urllib.error.HTTPError as error:
        if not cache.exists():
            raise
        print(f"GitHub API said {error.code}; using the numbers saved in {cache}")
        return json.loads(cache.read_text(encoding="utf-8"))
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(stats), encoding="utf-8")
    return stats


def main() -> None:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "dist")
    user = os.environ.get("GITHUB_USER", "meshvelianitemo")
    terminal = Terminal(load_stats(user, out / "stats.json"))
    frames, durations = animate(terminal)
    save(frames, durations, out / "wanderer.gif", terminal.window)
    size = (out / "wanderer.gif").stat().st_size
    print(f"drew {out / 'wanderer.gif'}: {len(frames)} frames, {sum(durations) / 1000:.1f} s, {size // 1024} KB")


if __name__ == "__main__":
    main()
