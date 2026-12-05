"""Render the Lucky Numbers icon: a glossy red lottery ball with "LN" printed
on a white face, texture-mapped onto a real sphere so the print wraps around
the curve. Writes icons/icon-512.png, icon-192.png, icon-32.png and
apple-touch-icon.png. Needs numpy, Pillow and rsvg-convert."""
import pathlib
import subprocess
import tempfile

import numpy as np
from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "icons"
RED = "#d50f2e"

# 1. The flat print: white circle + LN on red, as if the ball were unrolled.
TEX = 1024
FACE_R = 380            # radius of the white face in the texture, px
FACE = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{TEX}" height="{TEX}">
<rect width="100%" height="100%" fill="{RED}"/>
<circle cx="{TEX/2}" cy="{TEX/2}" r="{FACE_R}" fill="#ecece8"/>
<text x="{TEX/2}" y="{TEX/2 + 150}" text-anchor="middle" font-family="Arial Black, DejaVu Sans, Arial, sans-serif"
 font-weight="900" font-size="400" letter-spacing="-12" fill="#16171b">LN</text></svg>"""


def texture():
    with tempfile.TemporaryDirectory() as d:
        svg, png = pathlib.Path(d, "f.svg"), pathlib.Path(d, "f.png")
        svg.write_text(FACE)
        subprocess.run(["rsvg-convert", "-w", str(TEX), "-h", str(TEX), str(svg), "-o", str(png)], check=True)
        return np.asarray(Image.open(png).convert("RGB"), dtype=np.float32) / 255


def norm(v):
    v = np.asarray(v, dtype=np.float64)
    return v / np.linalg.norm(v)


def render(size=2048):
    tex = texture()
    # Screen space: x right, y down, z toward the viewer.
    face = norm([-0.14, -0.18, 0.97])          # face turned toward the light (upper left)
    xa = norm(np.array([1.0, 0, 0]) - face * face[0])
    roll = np.radians(-6)                       # slight spin of the print
    ya = np.cross(face, xa)
    xa, ya = xa * np.cos(roll) + ya * np.sin(roll), -xa * np.sin(roll) + ya * np.cos(roll)
    face_angle = np.radians(42)                  # angular radius of the white face on the ball

    ys, xs = np.mgrid[0:size, 0:size].astype(np.float64)
    sx = (xs + 0.5) / size * 2 - 1
    sy = (ys + 0.5) / size * 2 - 1
    r2 = sx ** 2 + sy ** 2
    inside = r2 <= 1.0
    sz = np.sqrt(np.clip(1 - r2, 0, 1))
    n = np.stack([sx, sy, sz], -1)

    # Texture lookup: equidistant projection around the face's pole, so the print
    # bends with the surface and foreshortens toward the ball's edge.
    a, b, c = n @ xa, n @ ya, np.clip(n @ face, -1, 1)
    theta = np.arccos(c)
    phi = np.arctan2(b, a)
    rad = theta / face_angle * FACE_R
    u = np.clip(TEX / 2 + rad * np.cos(phi), 0, TEX - 1)
    v = np.clip(TEX / 2 + rad * np.sin(phi), 0, TEX - 1)
    u0, v0 = np.floor(u).astype(int), np.floor(v).astype(int)
    u1, v1 = np.minimum(u0 + 1, TEX - 1), np.minimum(v0 + 1, TEX - 1)
    fu, fv = (u - u0)[..., None], (v - v0)[..., None]
    albedo = (tex[v0, u0] * (1 - fu) * (1 - fv) + tex[v0, u1] * fu * (1 - fv)
              + tex[v1, u0] * (1 - fu) * fv + tex[v1, u1] * fu * fv)
    albedo = np.where((rad > TEX)[..., None], tex[0, 0], albedo)

    # Glossy plastic lighting: key light upper left, soft fill, rim, specular.
    light = norm([-0.6, -0.7, 0.45])
    fill = norm([0.7, 0.5, 0.5])
    view = np.array([0, 0, 1.0])
    diff = np.clip(n @ light, 0, 1)[..., None]
    fdiff = np.clip(n @ fill, 0, 1)[..., None]
    half = norm(light + view)
    spec = np.clip(n @ half, 0, 1) ** 55 * 1.0
    spec2 = np.clip(n @ half, 0, 1) ** 8 * 0.12        # broad sheen
    fres = (1 - sz) ** 3
    col = albedo * (0.34 + 0.8 * diff + 0.2 * fdiff)
    col += (spec + spec2)[..., None]
    col += fres[..., None] * np.array([1.0, 0.55, 0.6]) * 0.25   # warm rim from the red plastic
    col = np.clip(col, 0, 1)

    # Anti-aliased edge.
    edge = np.clip((1 - np.sqrt(r2)) * size / 2, 0, 1)
    alpha = np.where(inside, edge, 0)
    img = np.dstack([col, alpha])
    return Image.fromarray((img * 255).round().astype(np.uint8), "RGBA")


def main():
    OUT.mkdir(exist_ok=True)
    big = render()
    for name, s in (("icon-512.png", 512), ("icon-192.png", 192), ("icon-32.png", 32), ("apple-touch-icon.png", 180)):
        big.resize((s, s), Image.LANCZOS).save(OUT / name)
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
