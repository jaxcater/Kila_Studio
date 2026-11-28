"""
Automated Technical Pre-Verification Gate for Edit-2d-animation Skill.
Checks downloaded historical/archival images before mandatory visual inspection via read_file.

Usage:
    python verify_images.py <assets_historical_dir> [--min-side 500] [--min-kb 25]
"""
import os
import sys
import json
import argparse
import numpy as np
from PIL import Image


def analyze_image(path, min_side=500, min_kb=25.0):
    res = {
        "file": os.path.basename(path),
        "path": os.path.abspath(path),
        "size_kb": round(os.path.getsize(path) / 1024.0, 1),
        "issues": [],
        "warnings": [],
        "status": "PASS",
    }
    if res["size_kb"] < min_kb:
        res["issues"].append(f"TINY_FILE ({res['size_kb']} KB < {min_kb} KB)")

    try:
        with Image.open(path) as im:
            im.load()
            w, h = im.size
            res["width"] = w
            res["height"] = h
            res["mode"] = im.mode
            res["aspect"] = round(w / max(1, h), 3)
            short_side = min(w, h)
            if short_side < 400:
                res["issues"].append(f"MICRO_RES ({w}x{h}, short side {short_side}px < 400px)")
            elif short_side < min_side:
                res["warnings"].append(f"LOW_RES ({w}x{h}, short side {short_side}px < {min_side}px - inset/medallion only)")

            if im.mode in ("RGBA", "LA") or (im.mode == "P" and "transparency" in im.info):
                rgba = im.convert("RGBA")
                bg = Image.new("RGBA", rgba.size, (240, 236, 224, 255))
                rgb = Image.alpha_composite(bg, rgba).convert("RGB")
            else:
                rgb = im.convert("RGB")
            arr = np.asarray(rgb, dtype=np.float32)
            # Check mean brightness & contrast
            gray = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
            mean_luma = float(np.mean(gray))
            std_luma = float(np.std(gray))
            res["mean_luma"] = round(mean_luma, 1)
            res["std_luma"] = round(std_luma, 1)

            if mean_luma < 32.0:
                res["warnings"].append(f"VERY_DARK (luma={mean_luma:.1f})")
            if std_luma < 18.0:
                res["warnings"].append(f"LOW_CONTRAST (std={std_luma:.1f})")

            # Detect pure-white studio cutout borders (high fraction of near-white pixels at edges)
            border = np.concatenate([
                gray[0, :], gray[-1, :], gray[:, 0], gray[:, -1]
            ])
            white_border_ratio = float(np.mean(border > 245.0))
            res["white_border_pct"] = round(white_border_ratio * 100.0, 1)
            if white_border_ratio > 0.65:
                res["warnings"].append(f"WHITE_CUTOUT_BORDER ({res['white_border_pct']}% pure white edge - avoid raw paste on dark scenes)")

            # Estimate sharpness via simple Laplacian variance on downsampled gray
            g_small = np.asarray(rgb.convert("L").resize((min(w, 640), min(h, 640))), dtype=np.float32)
            if g_small.shape[0] > 4 and g_small.shape[1] > 4:
                lap = (
                    -4.0 * g_small[1:-1, 1:-1]
                    + g_small[:-2, 1:-1]
                    + g_small[2:, 1:-1]
                    + g_small[1:-1, :-2]
                    + g_small[1:-1, 2:]
                )
                sharpness = float(np.var(lap))
                res["sharpness"] = round(sharpness, 1)
                if sharpness < 35.0:
                    res["warnings"].append(f"BLURRY_OR_SOFT (lap_var={sharpness:.1f})")
    except Exception as e:
        res["issues"].append(f"CORRUPT_OR_INVALID ({e})")

    if res["issues"]:
        res["status"] = "FAIL"
    elif res["warnings"]:
        res["status"] = "WARN"
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", help="Folder containing downloaded historical images")
    ap.add_argument("--min-side", type=int, default=500)
    ap.add_argument("--min-kb", type=float, default=25.0)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    exts = {".jpg", ".jpeg", ".png", ".webp"}
    files = sorted(
        f for f in os.listdir(args.folder)
        if os.path.splitext(f.lower())[1] in exts
    )
    results = []
    for f in files:
        r = analyze_image(os.path.join(args.folder, f), args.min_side, args.min_kb)
        results.append(r)
        dims = f"{r.get('width', 0)}x{r.get('height', 0)}"
        notes = "; ".join(r["issues"] + r["warnings"])
        print(f"[{r['status']:4s}] {r['file']:34s} | {dims:10s} | {r['size_kb']:7.1f} KB | {notes}")

    fails = sum(1 for r in results if r["status"] == "FAIL")
    warns = sum(1 for r in results if r["status"] == "WARN")
    print(f"\nSummary: {len(results)} images | PASS={len(results)-fails-warns} | WARN={warns} | FAIL={fails}")
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fp:
            json.dump(results, fp, indent=2, ensure_ascii=False)
    sys.exit(1 if fails > 0 else 0)


if __name__ == "__main__":
    main()
