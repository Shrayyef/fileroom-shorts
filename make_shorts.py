#!/usr/bin/env python3
"""Render vertical YouTube Shorts from a JSON spec.

Usage: python3 make_shorts.py shorts.json out/
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

W, H = 1080, 1920
MARGIN = 110  # also keeps text clear of the Shorts UI on the edges
NAVY, AMBER, CREAM = "#0F1B2E", "#E8B86D", "#F7F1E5"
FONT = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"  # has Turkish glyphs; macOS only
HOOK_SECONDS = CTA_SECONDS = 3


def wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        candidate = f"{line} {word}".strip()
        if line and draw.textlength(candidate, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = candidate
    return lines + [line]


def draw_block(draw, text, size, color, y, x=MARGIN, gap=1.2):
    """Draw wrapped text from y; returns the y below it."""
    font = ImageFont.truetype(FONT, size)
    for line in wrap(draw, text, font, W - x - MARGIN):
        draw.text((x, y), line, font=font, fill=color)
        y += int(size * gap)
    return y


def canvas():
    image = Image.new("RGB", (W, H), NAVY)
    return image, ImageDraw.Draw(image)


def hook_scene(short):
    image, draw = canvas()
    y = draw_block(draw, short["hook"], 112, AMBER, 620)
    draw_block(draw, short["title"], 62, CREAM, y + 50)
    return image


def step_scene(short, visible):
    """Steps reveal cumulatively; the newest is highlighted."""
    image, draw = canvas()
    y = draw_block(draw, short["title"], 54, CREAM, 380) + 90
    for i, step in enumerate(short["steps"][:visible], 1):
        color = AMBER if i == visible else CREAM
        font = ImageFont.truetype(FONT, 76)
        draw.text((MARGIN, y), f"{i}.", font=font, fill=color)
        y = draw_block(draw, step, 76, color, y, x=MARGIN + 90) + 60
    return image


def cta_scene(short):
    image, draw = canvas()
    draw_block(draw, short["cta"], 100, AMBER, 760)
    return image


def render(short, out_dir, tmp):
    per_step = short["seconds_per_step"]
    scenes = [(hook_scene(short), HOOK_SECONDS)]
    scenes += [(step_scene(short, n), per_step) for n in range(1, len(short["steps"]) + 1)]
    scenes += [(cta_scene(short), CTA_SECONDS)]

    listing = []
    for i, (image, seconds) in enumerate(scenes):
        path = tmp / f"{short['id']}-{i}.png"
        image.save(path)
        listing += [f"file '{path}'", f"duration {seconds}"]
    concat = tmp / f"{short['id']}.txt"
    concat.write_text("\n".join(listing) + "\n")

    output = out_dir / f"{short['id']}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(concat),
         "-vf", "fps=30,format=yuv420p", "-c:v", "libx264", "-movflags", "+faststart", str(output)],
        check=True,
    )
    return output


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: make_shorts.py SPEC.json OUTPUT_DIR")
    if not shutil.which("ffmpeg"):
        sys.exit("ffmpeg not found. Install it with: brew install ffmpeg")
    shorts = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out_dir = Path(sys.argv[2])
    out_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        for short in shorts:
            if any("VERIFY" in step for step in short["steps"]):
                print(f"warning: {short['id']} still has VERIFY steps")
            print(render(short, out_dir, Path(tmp)))


if __name__ == "__main__":
    main()
