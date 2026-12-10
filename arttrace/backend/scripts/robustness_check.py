"""
Robustness check: does the verdict survive everyday edits?

Re-runs the analysis engine on each image after JPEG recompression, resizing,
cropping, light noise, a simulated screenshot and a simulated print-and-rescan,
and reports how far the human score moves and how often the verdict flips.
None of these edits change who made the artwork, so a sound detector should
barely move.

Usage (from arttrace/backend):
    python -m scripts.robustness_check path/to/images --medium digital_art --out results.csv
"""

import argparse
import csv
import io
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

from analysis_engine.analyzer import AnalysisError, analyze_artwork

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp"}


def _jpeg(img: Image.Image, quality: int) -> Image.Image:
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=quality)
    return Image.open(io.BytesIO(buf.getvalue())).convert("RGB")


def _scale(img: Image.Image, factor: float) -> Image.Image:
    w, h = img.size
    return img.resize((max(1, round(w * factor)), max(1, round(h * factor))), Image.Resampling.BILINEAR)


def _noise(img: Image.Image, sigma: float, seed: int = 0) -> Image.Image:
    arr = np.asarray(img, dtype=np.float32)
    arr += np.random.default_rng(seed).normal(0.0, sigma, arr.shape)
    return Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))


def _crop(img: Image.Image, keep: float) -> Image.Image:
    w, h = img.size
    dx, dy = round(w * (1 - keep) / 2), round(h * (1 - keep) / 2)
    return img.crop((dx, dy, w - dx, h - dy))


def _print_rescan(img: Image.Image) -> Image.Image:
    # shortcut: a rough simulation (blur, tilt, ink gamma, sensor noise, JPEG); replace with real print-scans once the dataset has them
    out = img.filter(ImageFilter.GaussianBlur(0.8)).rotate(0.7, resample=Image.Resampling.BICUBIC, fillcolor=(255, 255, 255))
    arr = 255.0 * (np.asarray(out, dtype=np.float32) / 255.0) ** 1.1
    return _jpeg(_noise(Image.fromarray(arr.astype(np.uint8)), 3.0), 85)


TRANSFORMS = {
    "jpeg_q90": lambda im: _jpeg(im, 90),
    "jpeg_q70": lambda im: _jpeg(im, 70),
    "jpeg_q50": lambda im: _jpeg(im, 50),
    "resize_half": lambda im: _scale(im, 0.5),
    "resize_double": lambda im: _scale(im, 2.0),
    "crop_80pct": lambda im: _crop(im, 0.8),
    "noise_sigma4": lambda im: _noise(im, 4.0),
    "screenshot": lambda im: _scale(im, 0.8),  # saved as PNG, like a screen grab
    "print_rescan": _print_rescan,
}


def _score(img: Image.Image, workdir: Path, medium: str) -> dict:
    path = workdir / "probe.png"
    img.save(path, "PNG")
    return analyze_artwork(str(path), medium=medium, declared_origin="unknown")["scores"]


def check_image(path: Path, medium: str) -> list[dict]:
    """Return one row per transform comparing it to the untouched image."""
    original = Image.open(path).convert("RGB")
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        workdir = Path(tmp)
        base = _score(original, workdir, medium)
        for name, transform in TRANSFORMS.items():
            try:
                s = _score(transform(original), workdir, medium)
            except AnalysisError as e:
                rows.append({"image": path.name, "transform": name, "error": str(e)})
                continue
            rows.append({
                "image": path.name,
                "transform": name,
                "baseHuman": base["humanConsistency"],
                "human": s["humanConsistency"],
                "delta": round(s["humanConsistency"] - base["humanConsistency"], 1),
                "baseVerdict": base["overallAssessment"],
                "verdict": s["overallAssessment"],
                "flipped": s["overallAssessment"] != base["overallAssessment"],
                "error": "",
            })
    return rows


def summarize(rows: list[dict]) -> dict[str, dict]:
    """Per transform: mean absolute score change and share of verdicts that flipped."""
    out = {}
    for name in TRANSFORMS:
        ok = [r for r in rows if r["transform"] == name and not r["error"]]
        if ok:
            out[name] = {
                "n": len(ok),
                "meanAbsDelta": round(float(np.mean([abs(r["delta"]) for r in ok])), 1),
                "flipRate": round(sum(r["flipped"] for r in ok) / len(ok), 3),
            }
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("folder", type=Path)
    ap.add_argument("--medium", default="unknown")
    ap.add_argument("--out", type=Path, help="optional CSV of every row")
    args = ap.parse_args()

    images = sorted(p for p in args.folder.rglob("*") if p.suffix.lower() in IMAGE_SUFFIXES)
    if not images:
        print(f"No images found in {args.folder}", file=sys.stderr)
        return 1

    rows = []
    for p in images:
        try:
            rows += check_image(p, args.medium)
        except (AnalysisError, OSError) as e:
            print(f"skip {p.name}: {e}", file=sys.stderr)

    if args.out and rows:
        fields = ["image", "transform", "baseHuman", "human", "delta", "baseVerdict", "verdict", "flipped", "error"]
        with args.out.open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=fields, restval="")
            w.writeheader()
            w.writerows(rows)

    print(f"{'transform':<15}{'images':>8}{'mean |Δ human|':>17}{'verdict flips':>15}")
    for name, s in summarize(rows).items():
        print(f"{name:<15}{s['n']:>8}{s['meanAbsDelta']:>17}{s['flipRate']:>15.0%}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
