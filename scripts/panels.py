"""Draws the README's panels into assets/panels/: the section prompts and the project cards, each in a
light and a dark version, plus a copy of the game's scarf GIF with rounded corners (assets/scarf.gif).

    pip install pillow
    python scripts/panels.py

Only the terminal GIF is a dark window; everything below it is drawn on a transparent background in the
colours of GitHub's own theme. The README shows each panel twice, with "#gh-light-mode-only" and
"#gh-dark-mode-only" on its link, and GitHub hides the one that doesn't match the reader's theme.
Each card is its own image, so each can link to its repo.
Edit the text in the data block below, then run it again. Nothing here changes on its own, so these
images are committed and the nightly workflow leaves them alone.
"""

from __future__ import annotations

import io
import textwrap
import urllib.request

from PIL import Image, ImageDraw, ImageFont

from wanderer import AMBER, CLOAK, EMBER, FG, FONT_SIZE, LINE, PAD_X, PAD_Y, PROMPT_HOST, PROMPT_USER, ROOT, WIDTH

OUT = ROOT / "assets" / "panels"
SCARF_SOURCE = "https://raw.githubusercontent.com/meshvelianitemo/lantern-wanderer/main/media/gifs/00_the_scarf.gif"

# ---------------------------------------------------------------- data

SECTIONS = [  # (file, folder, command)
    ("work", "~/work", "ls"),
    ("open-source", "~/open-source", "git log --author=temo"),
    ("side-quest", "~/side-quest", "./lantern-wanderer"),
]

WORK = [  # (file, name, what it is, built with)
    ("ecommercenew", "ECommerceNew",
     "e-commerce platform: Clean Architecture + CQRS API, JWT and Google sign-in, PayPal, S3 images, "
     "Next.js storefront",
     "ASP.NET Core · SQL Server · Next.js · Docker"),
    ("innoshop", "InnoShop",
     "Web API split into User and Product services, JWT in HTTP-only cookies, email verification",
     "ASP.NET Core · microservices"),
    ("warehousemanager", "WarehouseManager",
     "warehouse management: a layered Web API and a WinForms desktop client",
     "ASP.NET Core · WinForms · SQL Server"),
    ("finsight", "FinSight",
     "personal finance tracker: budgets, spending analytics, monthly reports",
     "ASP.NET Core · SQL Server"),
]

SQL = ("sql-databases", "SQL databases", [
    ("ECommerce-SQL-DB", "an e-commerce schema with triggers for stock consistency and safe orders"),
    ("Normalized_DB", "a relational model normalized up to 3NF, with seed scripts"),
], "T-SQL")

OPEN_SOURCE = ("sarke", "Sarke", "Hacktoberfest 2026 · 40 commits",
               "One desk, many Windows PCs: one mouse and keyboard across machines, windows moved between "
               "screens, a shared clipboard and file drag. I built the window capture, the JPEG frame pipeline, "
               "desk mode, cross-PC file transfer and the installer.",
               "C++ · CMake · Windows")

SIDE_QUEST = ("lantern-wanderer", "Lantern Wanderer",
              "The hooded figure up there is the hero of my game: a 2D pixel-art adventure made in Godot. "
              "You carry the last ember down through crystal caves and drowned halls. Light is the mechanic, "
              "and every ember you give away makes yours smaller.",
              "Godot · GDScript · Python")

# ---------------------------------------------------------------- look

THEMES = {  # GitHub's own text, muted and border colours, with the terminal's ember, amber and cloak
    "light": dict(text=(31, 35, 40), muted=(89, 99, 110), rule=(209, 217, 224),
                  title=(176, 84, 0), stack=(130, 80, 223), accent=EMBER),
    "dark": dict(text=FG, muted=(145, 152, 161), rule=(61, 68, 77),
                 title=AMBER, stack=CLOAK, accent=EMBER),
}

SCALE = 2  # drawn at twice the size, so the text stays sharp on high-density screens
SMOOTH = 4  # lines and circles are drawn this much larger again, then scaled down, so their edges are smooth
HALF = WIDTH // 2  # a half-width card: two of them, at width="50%" each, line up with the full-width panels
GUTTER = 4  # transparent space on a half card's inner side; the two make the gap between cards
GAP = 6  # between a title and its text, and between the text and its stack line
STROKE = 1.5
RADIUS = 14  # the cards' rounded corners, and the scarf GIF's
DOT = 4.5  # the ember dot before a card's title, and the commits on the git graph
MIDDLE = 11  # from the top of a line of text to the middle of its lowercase letters
FONTS = ROOT / "assets" / "fonts"
CHAR = ImageFont.truetype(str(FONTS / "JetBrainsMono-Regular.ttf"), FONT_SIZE).getlength("M")  # monospace


class Panel:
    """One transparent image in one theme, laid out in the GIF's own units and drawn at SCALE.

    side is "left" or "right" for a half card (it keeps a transparent gutter on its inner side), else None.
    x is counted from the panel's own left edge, after any gutter.
    """

    def __init__(self, width: int, height: int, theme: str, side: str | None = None, gutter: int = GUTTER) -> None:
        self.c = THEMES[theme]
        self.width, self.height = width, height
        self.left = gutter if side == "right" else 0
        self.inner = width - (gutter if side else 0)
        size = (width * SCALE * SMOOTH, height * SCALE * SMOOTH)
        self.shapes = Image.new("RGBA", size, (0, 0, 0, 0))
        self.draw = ImageDraw.Draw(self.shapes)
        self.words: list[tuple[float, float, str, str, bool]] = []

    @property
    def columns(self) -> int:
        return int((self.inner - 2 * PAD_X) // CHAR)

    def _px(self, x: float, y: float) -> tuple[int, int]:
        return round((self.left + x) * SCALE * SMOOTH), round(y * SCALE * SMOOTH)

    def _w(self, width: float) -> int:
        return max(1, round(width * SCALE * SMOOTH))

    def box(self, role: str = "rule") -> None:
        half = STROKE / 2
        self.draw.rounded_rectangle((*self._px(half, half), *self._px(self.inner - half, self.height - half)),
                                    self._w(RADIUS), outline=self.c[role], width=self._w(STROKE))

    def line(self, x0: float, y0: float, x1: float, y1: float, role: str, width: float = STROKE) -> None:
        self.draw.line((*self._px(x0, y0), *self._px(x1, y1)), fill=self.c[role], width=self._w(width))

    def dot(self, x: float, y: float, role: str = "accent", hollow: bool = False) -> None:
        (x0, y0), (x1, y1) = self._px(x - DOT, y - DOT), self._px(x + DOT, y + DOT)
        if hollow:
            self.draw.ellipse((x0, y0, x1, y1), outline=self.c[role], width=self._w(STROKE))
        else:
            self.draw.ellipse((x0, y0, x1, y1), fill=self.c[role])

    def text(self, x: float, y: float, text: str, role: str, bold: bool = False) -> float:
        """Text with its top at y; returns the x where it ends."""
        self.words.append((x, y, text, role, bold))
        return x + len(text) * CHAR

    def save(self, theme: str, name: str) -> None:
        im = self.shapes.resize((self.width * SCALE, self.height * SCALE), Image.LANCZOS)
        fonts = {False: ImageFont.truetype(str(FONTS / "JetBrainsMono-Regular.ttf"), FONT_SIZE * SCALE),
                 True: ImageFont.truetype(str(FONTS / "JetBrainsMono-Bold.ttf"), FONT_SIZE * SCALE)}
        # Each colour is laid on as its own layer through a mask, so the letters' soft edges stay clean
        # on a transparent background.
        for role in {role for *_, role, _ in self.words}:
            mask = Image.new("L", im.size, 0)
            d = ImageDraw.Draw(mask)
            for x, y, text, r, bold in self.words:
                if r == role:
                    d.text(((self.left + x) * SCALE, y * SCALE), text, font=fonts[bold], fill=255)
            layer = Image.new("RGBA", im.size, self.c[role] + (0,))
            layer.putalpha(mask)
            im.alpha_composite(layer)
        folder = OUT / theme
        folder.mkdir(parents=True, exist_ok=True)
        im.save(folder / f"{name}.png", optimize=True)


def items(stack: str, width: int) -> list[str]:
    """A stack line, wrapped between its items (never inside one, like "ASP.NET Core")."""
    lines: list[str] = []
    for item in stack.split(" · "):
        if lines and len(lines[-1]) + 3 + len(item) <= width:
            lines[-1] += " · " + item
        else:
            lines.append(item)
    return lines


def balanced(text: str, width: int) -> list[str]:
    """Wrapped into as few lines as fit, but evened out, so no word is left alone on the last line."""
    lines = textwrap.wrap(text, width)
    for narrower in range(-(-len(text) // len(lines)), width):
        evened = textwrap.wrap(text, narrower)
        if len(evened) == len(lines):
            return evened
    return lines


def block_height(text_lines: int, stack_lines: int) -> int:
    """A title, a gap, the text, a gap, the stack."""
    return PAD_Y * 2 + LINE + GAP + text_lines * LINE + GAP + stack_lines * LINE


# ---------------------------------------------------------------- the panels

def section(theme: str, name: str, folder: str, command: str) -> None:
    """A prompt line with a rule running on to the edge: no box, so the page can breathe."""
    p = Panel(WIDTH, LINE + 2 * 14, theme)
    x, y = 2, 14
    for text, role, bold in ((PROMPT_USER, "stack", True), ("@", "muted", False), (PROMPT_HOST, "title", True),
                             (f" {folder}> ", "text", False), (command, "text", False)):
        x = p.text(x, y, text, role, bold)
    p.line(x + CHAR * 1.5, y + MIDDLE, WIDTH - 2, y + MIDDLE, "rule")
    p.save(theme, name)


def card(theme: str, name: str, title: str, text: list[str], stack: list[str], height: int, side: str) -> None:
    """A rounded outline, like GitHub's pinned repositories, with an ember dot before the name."""
    if block_height(len(text), len(stack)) > height:
        raise ValueError(f"{title}: the text does not fit a card {height} high; shorten it")
    p = Panel(HALF, height, theme, side)
    p.box()
    p.dot(PAD_X + DOT, PAD_Y + MIDDLE)
    p.text(PAD_X + DOT * 2 + CHAR, PAD_Y, title, "title", bold=True)
    y = PAD_Y + LINE + GAP
    for line in text:
        p.text(PAD_X, y, line, "text")
        y += LINE
    y = height - PAD_Y - len(stack) * LINE  # the stack sits at the bottom, so paired cards line up
    for line in stack:
        p.text(PAD_X, y, line, "stack")
        y += LINE
    p.save(theme, name)


def tree(theme: str, name: str, title: str, repos: list[tuple[str, str]], stack: str) -> None:
    """The output of `tree`: the folder, then a branch per repo."""
    names = max(len(repo) for repo, _ in repos) + 2
    probe = Panel(WIDTH, 1, theme)
    rows: list[tuple[str, str, str]] = []  # (branch, name, text)
    for i, (repo, what) in enumerate(repos):
        last = i == len(repos) - 1
        for k, line in enumerate(balanced(what, probe.columns - 4 - names)):
            branch = ("└── " if last else "├── ") if k == 0 else ("    " if last else "│   ")
            rows.append((branch, repo if k == 0 else "", line))
    p = Panel(WIDTH, PAD_Y * 2 + LINE + GAP + len(rows) * LINE, theme)
    x = p.text(2, PAD_Y, f"{title}/", "title", bold=True)
    p.text(x + CHAR * 2, PAD_Y, stack, "stack")
    y = PAD_Y + LINE + GAP
    for branch, repo, line in rows:
        p.text(2, y, branch, "muted")
        p.text(2 + 4 * CHAR, y, repo, "text", bold=True)
        p.text(2 + (4 + names) * CHAR, y, line, "text")
        y += LINE
    p.save(theme, name)


def git_log(theme: str, name: str, title: str, meta: str, what: str, stack: str) -> None:
    """A commit graph: a line of ember running from the project down to what it's built with."""
    probe = Panel(WIDTH, 1, theme)
    indent = 3 * CHAR
    text = textwrap.wrap(what, probe.columns - 3)
    stack_lines = items(stack, probe.columns - 3)
    height = block_height(len(text), len(stack_lines))
    p = Panel(WIDTH, height, theme)
    rail = 2 + DOT
    top, bottom = PAD_Y + MIDDLE, height - PAD_Y - LINE + MIDDLE
    p.line(rail, top, rail, bottom, "accent")
    p.dot(rail, top)
    p.dot(rail, bottom, hollow=True)
    x = p.text(2 + indent, PAD_Y, title, "title", bold=True)
    p.text(x + CHAR * 2, PAD_Y, meta, "muted")
    y = PAD_Y + LINE + GAP
    for line in text:
        p.text(2 + indent, y, line, "text")
        y += LINE
    y = height - PAD_Y - len(stack_lines) * LINE
    for line in stack_lines:
        p.text(2 + indent, y, line, "stack")
        y += LINE
    p.save(theme, name)


def quest(theme: str, name: str, title: str, what: str, stack: str, height: int) -> None:
    """Beside the game's GIF: no box, an ember bar down the side like a lantern's light on a wall."""
    gutter = 2 * GUTTER  # its neighbour is the GIF, which has no gutter of its own
    probe = Panel(HALF, 1, theme, "left", gutter)
    text, stack_lines = textwrap.wrap(what, probe.columns), items(stack, probe.columns)
    if block_height(len(text), len(stack_lines)) > height:
        raise ValueError(f"{title}: the text does not fit beside the GIF; shorten it")
    p = Panel(HALF, height, theme, "left", gutter)
    p.line(2, PAD_Y - 4, 2, height - PAD_Y + 4, "accent", width=3)
    p.text(PAD_X, PAD_Y, title, "title", bold=True)
    y = PAD_Y + LINE + GAP
    for line in text:
        p.text(PAD_X, y, line, "text")
        y += LINE
    y = height - PAD_Y - len(stack_lines) * LINE
    for line in stack_lines:
        p.text(PAD_X, y, line, "stack")
        y += LINE
    p.save(theme, name)


def scarf() -> tuple[int, int]:
    """A copy of the game's scarf GIF with the terminal's rounded corners; returns its size."""
    with urllib.request.urlopen(SCARF_SOURCE, timeout=60) as response:
        src = Image.open(io.BytesIO(response.read()))
    w, h = src.size
    frames, durations = [], []
    for i in range(src.n_frames):
        src.seek(i)
        frames.append(src.convert("RGB"))
        durations.append(src.info.get("duration", 100))
    radius = round(RADIUS * w / HALF)  # the same curve as the cards, at the width it is shown
    outside = Image.new("L", (w, h), 255)
    ImageDraw.Draw(outside).rounded_rectangle((0, 0, w - 1, h - 1), radius, fill=0)
    sample = Image.new("RGB", (w, h * 3))
    for k, f in enumerate((frames[0], frames[len(frames) // 2], frames[-1])):
        sample.paste(f, (0, k * h))
    clear = 255  # a palette slot no frame uses, marked transparent for the corners
    palette = sample.quantize(colors=clear, method=Image.Quantize.MEDIANCUT)
    colours = palette.getpalette()[:clear * 3]
    palette.putpalette(colours + [0, 0, 0] * (clear - len(colours) // 3) + [255, 0, 255])
    indexed = []
    for f in frames:
        f = f.quantize(palette=palette, dither=Image.Dither.NONE)
        f.paste(clear, (0, 0), outside)
        indexed.append(f)
    indexed[0].save(ROOT / "assets" / "scarf.gif", save_all=True, append_images=indexed[1:], duration=durations,
                    loop=0, optimize=False, disposal=1, transparency=clear)
    return w, h


def main() -> None:
    scarf_size = scarf()
    for theme in THEMES:
        for entry in SECTIONS:
            section(theme, *entry)

        # The work cards sit in pairs, left and right, and all share the tallest card's height.
        laid = []
        for (file, title, what, stack), side in zip(WORK, ["left", "right"] * len(WORK)):
            columns = Panel(HALF, 1, theme, side).columns
            laid.append((file, title, textwrap.wrap(what, columns), items(stack, columns), side))
        height = max(block_height(len(text), len(stack)) for _, _, text, stack, _ in laid)
        for file, title, text, stack, side in laid:
            card(theme, file, title, text, stack, height, side)

        tree(theme, *SQL)
        git_log(theme, *OPEN_SOURCE)
        file, title, what, stack = SIDE_QUEST
        quest(theme, file, title, what, stack, round(HALF * scarf_size[1] / scarf_size[0]))

    pngs = list(OUT.rglob("*.png"))
    print(f"drew {len(pngs)} panels ({sum(f.stat().st_size for f in pngs) // 1024} KB) and assets/scarf.gif "
          f"({(ROOT / 'assets' / 'scarf.gif').stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
