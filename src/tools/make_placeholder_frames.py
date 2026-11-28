"""Generate placeholder cat-clap animation frames: two PNGs with soft alpha transparency.

Frame A: paws apart. Frame B: paws together, mid-clap, with little motion lines.
overlay.py alternates between the two while the window floats up and fades out.

Run from the project root:  python3 tools/make_placeholder_frames.py

Replace anki_buddy/assets/anki_buddy_a.png and anki_buddy_b.png with real artwork, or
add another named pair (e.g. a photo of a person) to animation_pairs in the
add-on's config instead of overwriting these - see config.md.
"""
from pathlib import Path

from PIL import Image, ImageDraw

S = 4  # supersampling factor
W = 200  # output size in px
ASSETS = Path(__file__).resolve().parent.parent / "anki_buddy" / "assets"

FUR = (236, 154, 72, 255)
FUR_DARK = (200, 120, 48, 255)
BELLY = (255, 236, 206, 255)
INK = (84, 52, 30, 255)
PINK = (244, 168, 170, 255)
OL = 2 * S  # outline width


def px(box):
    return [v * S for v in box]


def ellipse(d, box, fill):
    d.ellipse(px(box), fill=fill, outline=INK, width=OL)


def polygon(d, pts, fill, outline=True):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill, outline=INK if outline else None, width=OL)


def arm(d, shoulder, paw):
    (sx, sy), (pxx, pyy) = shoulder, paw
    d.line([(sx * S, sy * S), (pxx * S, pyy * S)], fill=INK, width=15 * S)
    d.line([(sx * S, sy * S), (pxx * S, pyy * S)], fill=FUR, width=11 * S)
    d.ellipse(px((pxx - 11, pyy - 11, pxx + 11, pyy + 11)), fill=FUR, outline=INK, width=OL)


def frame(closeness, clap):
    img = Image.new("RGBA", (W * S, W * S), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)

    # body
    ellipse(d, (58, 108, 142, 192), FUR)
    d.ellipse(px((76, 132, 124, 188)), fill=BELLY)

    # ears (behind the head)
    polygon(d, [(54, 62), (58, 16), (94, 44)], FUR)
    polygon(d, [(61, 52), (64, 30), (81, 44)], PINK, outline=False)
    polygon(d, [(146, 62), (142, 16), (106, 44)], FUR)
    polygon(d, [(139, 52), (136, 30), (119, 44)], PINK, outline=False)

    # head
    ellipse(d, (46, 36, 154, 128), FUR)
    for x in (92, 100, 108):
        d.line(px((x, 42, x, 52)), fill=FUR_DARK, width=2 * S)

    # happy closed eyes
    d.arc(px((70, 72, 92, 94)), 180, 360, fill=INK, width=3 * S)
    d.arc(px((108, 72, 130, 94)), 180, 360, fill=INK, width=3 * S)

    # nose, mouth, whiskers
    polygon(d, [(95, 92), (105, 92), (100, 99)], PINK)
    d.arc(px((91, 98, 100, 108)), 0, 180, fill=INK, width=2 * S)
    d.arc(px((100, 98, 109, 108)), 0, 180, fill=INK, width=2 * S)
    for (x1, y1, x2, y2) in [(60, 96, 36, 90), (60, 102, 34, 104), (140, 96, 164, 90), (140, 102, 166, 104)]:
        d.line(px((x1, y1, x2, y2)), fill=INK, width=S)

    # arms and paws, open (closeness 0) to touching (closeness 1)
    y = 128 - 6 * closeness
    arm(d, (72, 140), (40 + 55 * closeness, y))
    arm(d, (128, 140), (160 - 55 * closeness, y))

    if clap:
        for (x1, y1, x2, y2) in [(86, 112, 76, 102), (114, 112, 124, 102), (100, 108, 100, 98)]:
            d.line(px((x1, y1, x2, y2)), fill=INK, width=2 * S)

    return img.resize((W, W), Image.LANCZOS)


def main():
    ASSETS.mkdir(parents=True, exist_ok=True)
    frame_a_path = ASSETS / "anki_buddy_a.png"
    frame_b_path = ASSETS / "anki_buddy_b.png"
    frame(0.0, False).save(frame_a_path)
    frame(1.0, True).save(frame_b_path)
    print(f"wrote {frame_a_path} and {frame_b_path}")


if __name__ == "__main__":
    main()
