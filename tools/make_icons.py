"""Derive the bundled application icons from the Alpheidae logo master.

Reads ``assets/branding/alpheidae_logo_master.png`` (7200x7200 RGBA artwork
with a transparent background) and writes:

  src/alpheidae/resources/alpheidae.png   512x512 logo (About tab, README,
                                          non-Windows window icon)
  src/alpheidae/resources/alpheidae.ico   multi-resolution Windows icon
                                          (window/taskbar + PyInstaller exe)

The full framed artwork is used at 32 px and above. Below that the frame and
rivets turn to mush, so the 16/20/24 px entries use a tighter crop on the
shrimp's head (pass ``--no-small-crop`` to use the full artwork everywhere).

With ``--msix-assets DIR`` it writes instead the logo files a Microsoft Store
(MSIX) package needs, in the names the package resource index expects:
``StoreLogo``, ``Square44x44Logo`` (scales and target sizes, plated and
unplated), ``Square150x150Logo`` and ``Wide310x150Logo``.

Usage:
    .venv/Scripts/python.exe tools/make_icons.py [--master PATH] [--no-small-crop]
    .venv/Scripts/python.exe tools/make_icons.py --msix-assets build/msix/layout/Assets
"""

from __future__ import annotations

import argparse
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MASTER = REPO_ROOT / "assets" / "branding" / "alpheidae_logo_master.png"
RESOURCES = REPO_ROOT / "src" / "alpheidae" / "resources"

ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
SMALL_CROP_MAX_PX = 24
PNG_SIZE = 512

# Head-and-moustache crop used for the smallest icon sizes, as fractions of
# the master's width/height (left, top, right, bottom).
SMALL_CROP_BOX = (0.3222, 0.1667, 0.8444, 0.6889)
# Transparent margin around the artwork's bounding box in the full logo.
FULL_MARGIN = 0.01


def _square(im: Image.Image, box: tuple[int, int, int, int], margin: float = 0.0) -> Image.Image:
    """Crop ``box`` and centre it on a transparent square canvas."""
    x0, y0, x1, y1 = box
    side = int(round(max(x1 - x0, y1 - y0) * (1.0 + 2.0 * margin)))
    cx, cy = (x0 + x1) // 2, (y0 + y1) // 2
    left, top = cx - side // 2, cy - side // 2
    canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
    region = im.crop((max(left, 0), max(top, 0),
                      min(left + side, im.width), min(top + side, im.height)))
    canvas.paste(region, (max(-left, 0), max(-top, 0)))
    return canvas


def _downscale(im: Image.Image, size: int) -> Image.Image:
    """High-quality downscale. Resampling is done on premultiplied alpha so
    the (white) colour of fully transparent pixels cannot bleed into edges."""
    return (
        im.convert("RGBa")
        .resize((size, size), Image.Resampling.LANCZOS, reducing_gap=3.0)
        .convert("RGBA")
    )


def build(master_path: Path, small_crop: bool = True) -> None:
    Image.MAX_IMAGE_PIXELS = None  # the master is a deliberate 52 MP file
    master = Image.open(master_path).convert("RGBA")
    bbox = master.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if bbox is None:
        raise SystemExit(f"{master_path} is fully transparent")

    full = _square(master, bbox, margin=FULL_MARGIN)
    w, h = master.size
    small = _square(master, (
        int(SMALL_CROP_BOX[0] * w), int(SMALL_CROP_BOX[1] * h),
        int(SMALL_CROP_BOX[2] * w), int(SMALL_CROP_BOX[3] * h),
    ))

    RESOURCES.mkdir(parents=True, exist_ok=True)
    png_path = RESOURCES / "alpheidae.png"
    _downscale(full, PNG_SIZE).save(png_path, optimize=True)

    frames = [
        _downscale(small if (small_crop and s <= SMALL_CROP_MAX_PX) else full, s)
        for s in ICO_SIZES
    ]
    ico_path = RESOURCES / "alpheidae.ico"
    # Pillow matches append_images to the requested sizes by dimensions, so
    # every entry is our own render rather than a rescale of the largest.
    frames[-1].save(
        ico_path, format="ICO",
        sizes=[(s, s) for s in ICO_SIZES],
        append_images=frames[:-1],
    )
    print(f"wrote {png_path.relative_to(REPO_ROOT)} ({png_path.stat().st_size:,} bytes)")
    print(f"wrote {ico_path.relative_to(REPO_ROOT)} ({ico_path.stat().st_size:,} bytes, "
          f"sizes {', '.join(str(s) for s in ICO_SIZES)})")


# MSIX logo assets: base name -> (width, height) at scale 100, and how much
# of the canvas the artwork fills. Tiles keep a margin; app-list icons do not.
MSIX_SCALES = (100, 200, 400)
MSIX_TARGET_SIZES = (16, 24, 32, 48, 256)
MSIX_SCALED = {
    "StoreLogo": ((50, 50), 0.92),
    "Square44x44Logo": ((44, 44), 0.92),
    "Square150x150Logo": ((150, 150), 0.72),
    "Wide310x150Logo": ((310, 150), 0.80),
}


def _on_canvas(art: Image.Image, width: int, height: int, fill: float) -> Image.Image:
    """`art` (square) centred on a transparent width x height canvas, its side
    `fill` of the canvas's shorter side."""
    side = max(1, round(min(width, height) * fill))
    canvas = Image.new("RGBA", (width, height), (255, 255, 255, 0))
    canvas.alpha_composite(_downscale(art, side), ((width - side) // 2, (height - side) // 2))
    return canvas


def msix_asset_names() -> list[str]:
    """Every file `build_msix_assets` writes (for tests and the build script)."""
    names = [f"{base}.scale-{scale}.png" for base in MSIX_SCALED for scale in MSIX_SCALES]
    for size in MSIX_TARGET_SIZES:
        names += [f"Square44x44Logo.targetsize-{size}.png",
                  f"Square44x44Logo.targetsize-{size}_altform-unplated.png",
                  f"Square44x44Logo.targetsize-{size}_altform-lightunplated.png"]
    return names


def build_msix_assets(master_path: Path, out_dir: Path, small_crop: bool = True) -> list[Path]:
    """Write the package's logo files into `out_dir`; returns them."""
    Image.MAX_IMAGE_PIXELS = None
    master = Image.open(master_path).convert("RGBA")
    bbox = master.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    if bbox is None:
        raise SystemExit(f"{master_path} is fully transparent")
    full = _square(master, bbox, margin=FULL_MARGIN)
    w, h = master.size
    small = _square(master, (
        int(SMALL_CROP_BOX[0] * w), int(SMALL_CROP_BOX[1] * h),
        int(SMALL_CROP_BOX[2] * w), int(SMALL_CROP_BOX[3] * h),
    ))

    def art_for(pixels: int) -> Image.Image:
        return small if (small_crop and pixels <= SMALL_CROP_MAX_PX) else full

    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for base, ((bw, bh), fill) in MSIX_SCALED.items():
        for scale in MSIX_SCALES:
            width, height = bw * scale // 100, bh * scale // 100
            path = out_dir / f"{base}.scale-{scale}.png"
            _on_canvas(art_for(round(min(width, height) * fill)), width, height, fill).save(
                path, optimize=True)
            written.append(path)
    for size in MSIX_TARGET_SIZES:
        icon = _downscale(art_for(size), size)
        for suffix in ("", "_altform-unplated", "_altform-lightunplated"):
            path = out_dir / f"Square44x44Logo.targetsize-{size}{suffix}.png"
            icon.save(path, optimize=True)
            written.append(path)
    assert sorted(p.name for p in written) == sorted(msix_asset_names())
    return written


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--master", type=Path, default=DEFAULT_MASTER)
    ap.add_argument("--no-small-crop", action="store_true",
                    help="use the full framed artwork at every size")
    ap.add_argument("--msix-assets", type=Path, metavar="DIR",
                    help="write the Microsoft Store package's logo files to DIR instead")
    args = ap.parse_args()
    if not args.master.is_file():
        raise SystemExit(f"logo master not found: {args.master}")
    if args.msix_assets is not None:
        written = build_msix_assets(args.master, args.msix_assets,
                                    small_crop=not args.no_small_crop)
        print(f"wrote {len(written)} logo files to {args.msix_assets}")
        return
    build(args.master, small_crop=not args.no_small_crop)


if __name__ == "__main__":
    main()
