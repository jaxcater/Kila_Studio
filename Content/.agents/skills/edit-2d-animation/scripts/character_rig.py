"""
Canonical 2D Flat-Vector Cel-Shaded Human Character Rig for `Edit-2d-animation`.

Matches 100% identically the approved official reference turnaround plates:
  - references/characters/male_turnaround_10_angles.png
  - references/characters/female_turnaround_10_angles.png

Features:
  - 100% faithful Male & Female 360° character geometry (organic white head with
    soft cel-shading, natural 3-tone cel-shaded hair with top tuft in diverse
    realistic shades for BOTH Male & Female — black, dark brown, chestnut, warm
    brown, ash brown, dark blonde, muted auburn, salt-and-pepper/silver — with
    automatic vivid/flashy-color guard unless historically documented, seamless
    elliptical-arc 360° angled female hair & back drape, reference-matched faces
    with zero outer white eye rings, uniform black stick-line limbs with oval
    "spoon" hands & feet).
  - Flexible sleeveless outfits: "suit" (default), "labcoat", "shirt", "uniform",
    "tunic", "casual" + full custom `outfit_colors`, `hair_color` (preset name or
    natural hex), `character_id` (deterministic diverse cast hair), `allow_vivid_hair`
    (explicit historical override ONLY), `skirt`, `glasses` ("round"/"rect"),
    and `hat` ("fedora"/"cap"/"beret").
  - Cast-diversity helpers: `pick_natural_hair(...)` & `assign_cast_hair_colors(...)`
    so characters in a video NEVER get locked into one single hair color.
  - Flexible expressions: "happy", "laugh", "thinking", "surprised", "worried",
    "pain", "cool", "neutral", "determined", "talking" + automatic blinking &
    smooth lip-sync (`talk` 0.0..1.0).
  - Silky-smooth 30fps procedural animation (`anim`: "idle", "walk", "run",
    "talk", "wave", "present", "thinking", "strain", "glance", "worried_back",
    "akimbo", "tie_adjust", "hair_touch", "back_wave", "stride", or static `pose`).
"""

import colorsys
import hashlib
import math
import warnings
import cairo

INK = (16 / 255.0, 18 / 255.0, 22 / 255.0)  # #101216
GOLD_ACC = "#F5C242"

DEFAULT_MALE_HAIR = "#633E24"    # Classic chestnut brown (reference turnaround baseline)
DEFAULT_FEMALE_HAIR = "#82402E"  # Warm muted auburn-chestnut (reference turnaround baseline)

# Curated realistic 3-tone (base, shadow, highlight) natural human hair palettes
# shared across BOTH Male & Female models so characters NEVER get locked to one color.
# Natural black uses rich charcoal-slate tones + cool sheen so it reads unmistakably
# black while keeping the #101216 ink outline, top tuft, and black limbs razor-sharp.
NATURAL_HAIR_PALETTES = {
    "jet_black":    ("#262A34", "#181B22", "#556075"),  # Natural sleek black (cool sheen)
    "soft_black":   ("#2F2A2B", "#1E1A1B", "#5E5558"),  # Natural warm soft black / raven
    "espresso":     ("#3E2A1F", "#281A12", "#6E4E3D"),  # Deep dark brown / espresso
    "dark_brown":   ("#4D3324", "#332015", "#7C5842"),  # Rich dark brown
    "chestnut":     ("#633E24", "#472B17", "#8F5E39"),  # Classic chestnut brown
    "warm_brown":   ("#7B5133", "#563620", "#A87754"),  # Warm medium brown
    "ash_brown":    ("#5E524A", "#413832", "#887A70"),  # Cool muted ash / taupe brown
    "light_brown":  ("#8C6643", "#63462B", "#B58D66"),  # Soft light brown
    "dark_blonde":  ("#9B7E52", "#725A36", "#C4A77A"),  # Natural dark / sandy blonde
    "honey_blonde": ("#B6955E", "#8A6D3F", "#DEC08E"),  # Muted natural honey blonde
    "muted_auburn": ("#7B4330", "#572D1E", "#A6654F"),  # Earthy subtle auburn-brown (non-vivid)
    "salt_pepper":  ("#6C717A", "#4A4F57", "#9BA1AB"),  # Mature salt-and-pepper gray
    "silver_gray":  ("#9FA5AF", "#727882", "#CDD2DA"),  # Mature silver gray
    "warm_white":   ("#C9CDD4", "#989EA8", "#ECEFF3"),  # Elderly white hair
}

HAIR_COLOR_ALIASES = {
    "black": "jet_black",
    "off_black": "soft_black",
    "raven": "soft_black",
    "brown": "chestnut",
    "caramel_brown": "warm_brown",
    "taupe_brown": "ash_brown",
    "hazel_brown": "light_brown",
    "dirty_blonde": "dark_blonde",
    "blonde": "honey_blonde",
    "auburn": "muted_auburn",
    "charcoal_gray": "salt_pepper",
    "gray": "silver_gray",
    "grey": "silver_gray",
    "white": "warm_white",
}

# Default diverse adult rotation pools (applied to BOTH Male & Female — mixes blacks & browns!)
MALE_NATURAL_HAIR_POOL = (
    "soft_black",
    "espresso",
    "chestnut",
    "jet_black",
    "ash_brown",
    "warm_brown",
    "dark_brown",
    "dark_blonde",
    "light_brown",
)

FEMALE_NATURAL_HAIR_POOL = (
    "soft_black",
    "dark_brown",
    "warm_brown",
    "jet_black",
    "ash_brown",
    "chestnut",
    "espresso",
    "light_brown",
    "dark_blonde",
    "muted_auburn",
)

ELDER_NATURAL_HAIR_POOL = (
    "salt_pepper",
    "silver_gray",
    "warm_white",
)


# ------------------------------------------------------------------------------
# Color & Primitive Helpers
# ------------------------------------------------------------------------------

def hex_rgb(h):
    if not isinstance(h, str):
        return h
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def rgb_luma(rgb):
    r, g, b = hex_rgb(rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def adjust_rgb(col, factor):
    r, g, b = hex_rgb(col)
    if factor >= 1.0:
        t = min(1.0, factor - 1.0)
        return (r + (1.0 - r) * t, g + (1.0 - g) * t, b + (1.0 - b) * t)
    return (max(0.0, r * factor), max(0.0, g * factor), max(0.0, b * factor))


def ensure_non_black(col, min_luma=0.16, fallback="#5C3A21"):
    """Enforce the mandatory non-black contrast rule so clothes/hats never blend into black limbs."""
    rgb = hex_rgb(col)
    if rgb_luma(rgb) < min_luma:
        return hex_rgb(fallback)
    return rgb


def is_unnatural_vivid_hair(rgb):
    """
    Return True if `rgb` is a flashy/unnatural hair color (bright red, purple, violet,
    pink, magenta, blue, cyan, green, neon orange/yellow).

    Natural human hair spans:
      - Achromatic / natural black / charcoal-slate / gray / silver / white
      - Earthy browns, dark browns, ash browns, dark & honey blondes
      - Restrained earthy auburn-brown (never bright crimson/scarlet red)
    """
    r, g, b = hex_rgb(rgb)
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h_deg = h * 360.0

    # 1. Pure neutral / black / charcoal / gray / white
    if s <= 0.16:
        return False

    # 2. Natural cool-slate black or dark warm-black (e.g. #262A34, #2F2A2B)
    if v <= 0.24 and s <= 0.32 and (195.0 <= h_deg <= 250.0 or h_deg <= 48.0 or h_deg >= 340.0):
        return False

    # 3. Earthy browns & natural blondes (strictly reject neon orange / highlighter yellow)
    if 18.0 <= h_deg <= 48.0:
        if s <= 0.68 and v <= 0.84 and not (s > 0.58 and v > 0.74):
            return False
        return True

    # 4. Restrained earthy auburn-chestnut (strictly reject vivid/bright red)
    if 12.0 <= h_deg < 18.0:
        if s <= 0.66 and v <= 0.54 and (r - g) <= 0.28:
            return False
        return True

    # Everything else (bright red, purple, violet, pink, blue, cyan, green, neon yellow) is flashy/unnatural
    return True


def _resolve_hair_preset_name(name):
    if not isinstance(name, str):
        return None
    key = name.strip().lower().replace("-", "_").replace(" ", "_")
    key = HAIR_COLOR_ALIASES.get(key, key)
    return key if key in NATURAL_HAIR_PALETTES else None


def pick_natural_hair(character_id=None, gender="male", index=0, age="adult", exclude=None):
    """
    Pick a realistic natural hair preset name (applying to BOTH Male & Female) so
    characters across a video naturally span blacks, dark browns, chestnuts, ash browns,
    warm browns, dark blondes, etc. — never locked to a single default color.
    """
    if age in ("elder", "senior", "old"):
        pool = ELDER_NATURAL_HAIR_POOL
    else:
        pool = FEMALE_NATURAL_HAIR_POOL if gender == "female" else MALE_NATURAL_HAIR_POOL

    excluded = set()
    if exclude:
        for item in exclude:
            pname = _resolve_hair_preset_name(item)
            excluded.add(pname if pname else str(item).lower())

    if character_id is not None:
        digest = hashlib.sha256(f"{gender}:{character_id}".encode("utf-8")).digest()
        start_idx = (int.from_bytes(digest[:4], "big") + int(index)) % len(pool)
    else:
        start_idx = int(index) % len(pool)

    for step in range(len(pool)):
        cand = pool[(start_idx + step) % len(pool)]
        if cand not in excluded:
            return cand
    return pool[start_idx]


def assign_cast_hair_colors(cast_specs):
    """
    Assign guaranteed-diverse natural hair preset names to a video's cast (both Male & Female).

    Parameters
    ----------
    cast_specs : iterable of either:
        - (character_id, gender) tuples, e.g. [("narrator", "male"), ("doctor", "female")]
        - dicts with keys:
            {"id": str, "gender": "male"|"female", "age": "adult"|"elder" (opt),
             "hair": str (optional explicit preset/hex)}

    Returns
    -------
    dict[str, str] mapping each `character_id` to a natural hair preset name (or explicit override).
    """
    assigned = {}
    used = []
    for idx, spec in enumerate(cast_specs):
        if isinstance(spec, dict):
            cid = spec["id"]
            gender = spec.get("gender", "male")
            age = spec.get("age", "adult")
            explicit = spec.get("hair")
        else:
            cid, gender = spec[0], spec[1]
            age = spec[2] if len(spec) > 2 else "adult"
            explicit = None

        if explicit is not None:
            preset = _resolve_hair_preset_name(explicit)
            chosen = preset if preset else explicit
        else:
            pool_len = len(ELDER_NATURAL_HAIR_POOL if age in ("elder", "senior", "old") else (FEMALE_NATURAL_HAIR_POOL if gender == "female" else MALE_NATURAL_HAIR_POOL))
            # Prefer unused colors across the cast first, falling back to avoiding recent repeats once the pool wraps
            chosen = pick_natural_hair(character_id=cid, gender=gender, index=idx, age=age, exclude=used if len(set(used)) < pool_len else used[-4:])
        assigned[cid] = chosen
        used.append(chosen)
    return assigned


def derive_hair_palette(hair_color, gender="male", character_id=None, allow_vivid_hair=False):
    """
    Build a crisp 3-tone (base, shadow, highlight) cel-shaded hair palette for Male or Female.

    - Supports named natural presets ("jet_black", "soft_black", "black", "espresso",
      "dark_brown", "chestnut", "warm_brown", "ash_brown", "light_brown", "dark_blonde",
      "honey_blonde", "muted_auburn", "salt_pepper", "silver_gray", "warm_white").
    - Supports realistic custom hex colors, including natural black (pitch-black inputs like
      "#000000" / "#101216" are elevated to crisp charcoal-black `jet_black` with slate shine
      so the hair reads unmistakably black without merging into the #101216 ink outline).
    - Automatically blocks flashy/unnatural vivid hair colors (red, purple, pink, blue,
      green, neon) UNLESS `allow_vivid_hair=True` (strictly for historically documented figures).
    - If `hair_color is None` and `character_id` is given, deterministically assigns a diverse
      natural hair color from the gender's natural pool.
    """
    if hair_color is None:
        if character_id is not None:
            preset = pick_natural_hair(character_id=character_id, gender=gender)
            b, d, h = NATURAL_HAIR_PALETTES[preset]
            return hex_rgb(b), hex_rgb(d), hex_rgb(h)
        if gender == "female":
            return hex_rgb("#82402E"), hex_rgb("#5D2A1C"), hex_rgb("#B2644D")
        return hex_rgb("#633E24"), hex_rgb("#472B17"), hex_rgb("#8F5E39")

    # 1. Named curated natural preset?
    preset = _resolve_hair_preset_name(hair_color)
    if preset is not None:
        b, d, h = NATURAL_HAIR_PALETTES[preset]
        return hex_rgb(b), hex_rgb(d), hex_rgb(h)

    rgb = hex_rgb(hair_color)

    # 2. Enforce unnatural flashy/vivid hair guard unless explicitly documented in history
    if (not allow_vivid_hair) and is_unnatural_vivid_hair(rgb):
        fallback_name = pick_natural_hair(
            character_id=character_id if character_id is not None else str(hair_color),
            gender=gender,
        )
        warnings.warn(
            f"[character_rig] Blocked vivid/unnatural hair_color={hair_color!r} "
            f"(not allowed unless historically documented with allow_vivid_hair=True). "
            f"Substituted natural palette '{fallback_name}'.",
            UserWarning,
            stacklevel=3,
        )
        b, d, h = NATURAL_HAIR_PALETTES[fallback_name]
        return hex_rgb(b), hex_rgb(d), hex_rgb(h)

    # 3. Pitch-black input -> elevate gracefully to crisp cel-shaded natural jet_black
    _, s_val, _ = colorsys.rgb_to_hsv(*rgb)
    if rgb_luma(rgb) < 0.13 and s_val <= 0.28:
        b, d, h = NATURAL_HAIR_PALETTES["jet_black"]
        return hex_rgb(b), hex_rgb(d), hex_rgb(h)

    base = rgb
    dark = adjust_rgb(base, 0.70)
    hi_boost = 1.22 if rgb_luma(base) < 0.22 else 1.32
    hi = adjust_rgb(base, hi_boost)
    return base, dark, hi


def stroke_and_fill(ctx, fill_col, stroke_col=INK, lw=4.0, alpha=1.0):
    if fill_col is not None:
        rgb = hex_rgb(fill_col)
        ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], alpha)
        if stroke_col is not None and lw > 0:
            ctx.fill_preserve()
        else:
            ctx.fill()
    if stroke_col is not None and lw > 0:
        srgb = hex_rgb(stroke_col)
        ctx.set_source_rgba(srgb[0], srgb[1], srgb[2], alpha)
        ctx.set_line_width(lw)
        ctx.set_line_join(cairo.LINE_JOIN_ROUND)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.stroke()


def draw_oval(ctx, cx, cy, rx, ry, angle=0.0, fill_col=INK, stroke_col=None, lw=0.0, alpha=1.0):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.rotate(angle)
    ctx.scale(max(0.5, rx), max(0.5, ry))
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()
    stroke_and_fill(ctx, fill_col, stroke_col, lw, alpha=alpha)


def draw_sparkle(ctx, cx, cy, r=13.0, col=GOLD_ACC, alpha=1.0):
    if r <= 0.5 or alpha <= 0.02:
        return
    ctx.save()
    ctx.translate(cx, cy)
    ctx.move_to(0, -r)
    ctx.curve_to(r * 0.16, -r * 0.16, r * 0.16, -r * 0.16, r, 0)
    ctx.curve_to(r * 0.16, r * 0.16, r * 0.16, r * 0.16, 0, r)
    ctx.curve_to(-r * 0.16, r * 0.16, -r * 0.16, r * 0.16, -r, 0)
    ctx.curve_to(-r * 0.16, -r * 0.16, -r * 0.16, -r * 0.16, 0, -r)
    ctx.close_path()
    stroke_and_fill(ctx, col, INK, 2.2, alpha=alpha)
    ctx.restore()


def draw_sweat_drop(ctx, sx, sy, scale=1.0, angle_deg=0.0, alpha=1.0):
    ctx.save()
    ctx.translate(sx, sy)
    ctx.rotate(math.radians(angle_deg))
    ctx.scale(max(0.05, scale), max(0.05, scale))
    ctx.move_to(0, -14.0)
    ctx.curve_to(8.5, -1.0, 7.5, 10.0, 0.0, 10.5)
    ctx.curve_to(-7.5, 10.0, -8.5, -1.0, 0.0, -14.0)
    ctx.close_path()
    stroke_and_fill(ctx, "#8ECAE6", INK, 2.6, alpha=alpha)
    draw_oval(ctx, -2.5, 2.5, 1.8, 3.2, -0.25, "#FFFFFF", None, 0.0, alpha=0.85 * alpha)
    ctx.restore()


def draw_motion_arcs(ctx, cx, cy, radius=24.0, start_deg=145, end_deg=225, col="#3B5E80", alpha=0.55):
    ctx.save()
    rgb = hex_rgb(col)
    ctx.set_source_rgba(rgb[0], rgb[1], rgb[2], alpha)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    for dr, lw in ((0.0, 3.0), (11.0, 2.2)):
        ctx.set_line_width(lw)
        ctx.arc(cx, cy, radius + dr, math.radians(start_deg), math.radians(end_deg))
        ctx.stroke()
        ctx.new_path()
    ctx.restore()


# ------------------------------------------------------------------------------
# Articulated Stick-Line Limbs with Oval ("Spoon") Hands & Feet
# ------------------------------------------------------------------------------

def draw_stick_arm(ctx, sx, sy, ex, ey, hx, hy, lw=11.0, hand_scale=1.0, alpha=1.0):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(sx, sy)
    ctx.curve_to(
        sx + (ex - sx) * 0.58,
        sy + (ey - sy) * 0.58,
        ex + (hx - ex) * 0.15,
        ey + (hy - ey) * 0.15,
        hx,
        hy,
    )
    stroke_and_fill(ctx, None, INK, lw, alpha=alpha)
    ang = math.atan2(hy - ey, hx - ex)
    draw_oval(
        ctx,
        hx + math.cos(ang) * 4.5 * hand_scale,
        hy + math.sin(ang) * 4.5 * hand_scale,
        12.0 * hand_scale,
        8.0 * hand_scale,
        ang,
        INK,
        alpha=alpha,
    )


def draw_stick_leg(ctx, hip_x, hip_y, knee_x, knee_y, foot_x, foot_y, foot_dir_x, foot_tilt_deg=0.0, lw=11.5, foot_rx=16.0, foot_ry=8.2, alpha=1.0):
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.move_to(hip_x, hip_y)
    ctx.curve_to(
        hip_x + (knee_x - hip_x) * 0.5,
        hip_y + (knee_y - hip_y) * 0.5,
        knee_x,
        knee_y,
        foot_x,
        foot_y,
    )
    stroke_and_fill(ctx, None, INK, lw, alpha=alpha)
    foot_off_x = foot_dir_x * 9.5
    draw_oval(
        ctx,
        foot_x + foot_off_x,
        foot_y + 1.5,
        foot_rx,
        foot_ry,
        math.radians(foot_tilt_deg),
        INK,
        alpha=alpha,
    )


# ------------------------------------------------------------------------------
# Flexible Sleeveless Torso Clothing System (Male & Female)
# ------------------------------------------------------------------------------

def _trace_torso_silhouette(ctx, top_w, bot_w, torso_h, yaw_rad, gender="male", v_notch=True):
    s = math.sin(yaw_rad)
    c = math.cos(yaw_rad)
    is_fem = (gender == "female")
    shoulder_r = 20.0 if is_fem else 22.0
    waist_w = (top_w + bot_w) * (0.39 if is_fem else 0.46)
    side_bulge = 4.0 if is_fem else 5.0
    hem_x_extra = 2.0 if is_fem else 0.0

    ctx.new_path()
    ctx.move_to(-top_w + shoulder_r, 0.0)
    ctx.line_to(top_w - shoulder_r, 0.0)
    ctx.curve_to(top_w, 0.0, top_w + side_bulge, shoulder_r * 0.55, top_w + (2.0 if is_fem else 3.0), shoulder_r + (5.0 if is_fem else 6.0))
    ctx.curve_to(waist_w + (0.0 if is_fem else 1.5), torso_h * (0.50 if is_fem else 0.52), bot_w + (4.0 if is_fem else 3.0), torso_h * (0.80 if is_fem else 0.84), bot_w + hem_x_extra, torso_h - 4.0)

    if v_notch and c > 0.15:
        notch_x = bot_w * (0.76 if is_fem else 0.78) * s
        notch_depth = (10.0 if is_fem else 8.5) * min(1.0, (c - 0.15) / 0.5)
        ctx.curve_to(bot_w - 5.5, torso_h + 4.0, notch_x + 14.0, torso_h + 3.0, notch_x + 5.0, torso_h + 1.0)
        ctx.line_to(notch_x, torso_h - notch_depth)
        ctx.line_to(notch_x - 5.0, torso_h + 1.0)
        ctx.curve_to(notch_x - 14.0, torso_h + 3.0, -bot_w + 5.5, torso_h + 4.0, -bot_w - hem_x_extra, torso_h - 4.0)
    else:
        ctx.curve_to(bot_w - 7.0, torso_h + 5.0, -bot_w + 7.0, torso_h + 5.0, -bot_w - hem_x_extra, torso_h - 4.0)

    ctx.curve_to(-bot_w - (4.0 if is_fem else 3.0), torso_h * (0.80 if is_fem else 0.84), -waist_w - (0.0 if is_fem else 1.5), torso_h * (0.50 if is_fem else 0.52), -top_w - (2.0 if is_fem else 3.0), shoulder_r + (5.0 if is_fem else 6.0))
    ctx.curve_to(-top_w - side_bulge, shoulder_r * 0.55, -top_w, 0.0, -top_w + shoulder_r, 0.0)
    ctx.close_path()


def _resolve_outfit_palette(gender, outfit, outfit_colors):
    is_fem = (gender == "female")
    defaults = {
        "suit": {
            "main": "#2D6A74" if is_fem else "#2E5278",
            "lapel": "#397D88" if is_fem else "#3B648F",
            "shirt": "#FFFDF9" if is_fem else "#F9FBFD",
            "accent": "#E05A4F" if is_fem else "#D63D2E",
            "skirt": "#22535B",
            "button": GOLD_ACC if is_fem else "#152638",
        },
        "labcoat": {
            "main": "#EEF3F8",
            "lapel": "#FFFFFF",
            "shirt": "#4F7D9E" if not is_fem else "#5A8D96",
            "accent": "#D63D2E" if not is_fem else "#E05A4F",
            "skirt": "#3A5F6B",
            "button": "#8D9EAE",
        },
        "shirt": {
            "main": "#5B88A8" if not is_fem else "#D4848A",
            "lapel": "#6E9CBE" if not is_fem else "#E29BA0",
            "shirt": "#FFFFFF",
            "accent": "#C93B2B" if not is_fem else "#3D5A73",
            "skirt": "#34495E",
            "button": "#2C3E50",
        },
        "uniform": {
            "main": "#5E6E52" if not is_fem else "#52687A",
            "lapel": "#6F8261" if not is_fem else "#657E94",
            "shirt": "#EDE6D6",
            "accent": "#B54132",
            "skirt": "#3A4E5E",
            "button": GOLD_ACC,
        },
        "tunic": {
            "main": "#8A543E" if not is_fem else "#8C4A5E",
            "lapel": "#A3674E" if not is_fem else "#A85E74",
            "shirt": "#F4ECD8",
            "accent": "#D99B38",
            "skirt": "#5E3240",
            "button": GOLD_ACC,
        },
        "casual": {
            "main": "#C7893B" if not is_fem else "#C86858",
            "lapel": "#DCA052" if not is_fem else "#DE8170",
            "shirt": "#FFFFFF",
            "accent": "#325874",
            "skirt": "#354B5E",
            "button": "#2B3B4B",
        },
    }
    base = dict(defaults.get(outfit, defaults["suit"]))
    if outfit_colors:
        base.update(outfit_colors)

    main_rgb = ensure_non_black(base["main"], min_luma=0.16, fallback="#3B5E80")
    shadow_rgb = adjust_rgb(main_rgb, 0.70)
    hi_rgb = adjust_rgb(main_rgb, 1.24)
    lapel_rgb = hex_rgb(base["lapel"]) if ("lapel" in (outfit_colors or {}) or outfit == "suit" or outfit == "labcoat") else adjust_rgb(main_rgb, 1.15)
    return {
        "main": main_rgb,
        "shadow": shadow_rgb,
        "hi": hi_rgb,
        "lapel": lapel_rgb,
        "shirt": hex_rgb(base["shirt"]),
        "shirt_shade": adjust_rgb(hex_rgb(base["shirt"]), 0.88),
        "accent": hex_rgb(base["accent"]),
        "accent_dark": adjust_rgb(hex_rgb(base["accent"]), 0.76),
        "accent_hi": adjust_rgb(hex_rgb(base["accent"]), 1.28),
        "skirt": ensure_non_black(base["skirt"], min_luma=0.13, fallback="#2C525C"),
        "button": hex_rgb(base["button"]),
    }


def draw_torso_outfit(ctx, yaw_rad, gender="male", outfit="suit", outfit_colors=None, skirt=None, tie=True, torso_h=None, alpha=1.0):
    """
    Draw the tailored sleeveless torso outfit rotated accurately by yaw_rad.
    Supports: 'suit' (default — 100% identical to approved reference plates),
              'labcoat', 'shirt', 'uniform', 'tunic', 'casual'.
    """
    is_fem = (gender == "female")
    if torso_h is None:
        torso_h = 142.0 if is_fem else 146.0
    if skirt is None:
        skirt = is_fem and (outfit in ("suit", "shirt", "labcoat", "uniform", "casual"))

    s = math.sin(yaw_rad)
    c = math.cos(yaw_rad)
    abs_c = abs(c)

    if is_fem:
        top_w = 31.0 + 19.0 * abs_c
        bot_w = 36.0 + 22.0 * abs_c
    else:
        top_w = 34.0 + 22.0 * abs_c
        bot_w = 38.0 + 23.0 * abs_c

    pal = _resolve_outfit_palette(gender, outfit, outfit_colors)
    v_notch = outfit in ("suit", "labcoat")

    # Optional female tailored pencil skirt peeking below torso hem
    if skirt:
        sk_w = bot_w * 0.90
        sk_y0 = torso_h - 14.0
        sk_y1 = torso_h + 24.0
        ctx.move_to(-sk_w, sk_y0)
        ctx.line_to(sk_w, sk_y0)
        ctx.curve_to(sk_w * 0.98, sk_y1 - 4.0, sk_w * 0.94, sk_y1, sk_w * 0.88, sk_y1)
        ctx.curve_to(sk_w * 0.35, sk_y1 + 5.0, -sk_w * 0.35, sk_y1 + 5.0, -sk_w * 0.88, sk_y1)
        ctx.curve_to(-sk_w * 0.94, sk_y1, -sk_w * 0.98, sk_y1 - 4.0, -sk_w, sk_y0)
        ctx.close_path()
        stroke_and_fill(ctx, pal["skirt"], INK, 4.4, alpha=alpha)

    # 1. Base torso fill
    _trace_torso_silhouette(ctx, top_w, bot_w, torso_h, yaw_rad, gender=gender, v_notch=v_notch)
    stroke_and_fill(ctx, pal["main"], None, 0, alpha=alpha)

    # 2. Clipped interior details
    ctx.save()
    _trace_torso_silhouette(ctx, top_w, bot_w, torso_h, yaw_rad, gender=gender, v_notch=v_notch)
    ctx.clip()

    # Right-side cel-shadow
    ctx.move_to(bot_w * 0.28, -5.0)
    ctx.curve_to(bot_w * 0.36, torso_h * 0.45, bot_w * 0.24, torso_h * 0.80, bot_w * 0.18, torso_h + 10.0)
    ctx.line_to(bot_w + 20.0, torso_h + 10.0)
    ctx.line_to(bot_w + 20.0, -5.0)
    ctx.close_path()
    stroke_and_fill(ctx, pal["shadow"], None, 0, alpha=0.55 * alpha)

    # Left shoulder rim light
    ctx.move_to(-top_w - 6.0, -4.0)
    ctx.line_to(-top_w * 0.24, -4.0)
    ctx.curve_to(-top_w * 0.55, 22.0, -top_w * 0.72, torso_h * 0.48, -bot_w * 0.72, torso_h + 4.0)
    ctx.line_to(-bot_w - 10.0, torso_h + 4.0)
    ctx.close_path()
    stroke_and_fill(ctx, pal["hi"], None, 0, alpha=0.38 * alpha)

    cx = top_w * 0.88 * s
    v_bot_x = bot_w * (0.78 if is_fem else 0.80) * s
    w_scale = max(0.24, abs_c)

    if c > -0.22:
        if outfit in ("suit", "labcoat"):
            v_depth = torso_h * (0.56 if is_fem else 0.55)
            shirt_hw = (18.0 if is_fem else 18.5) * w_scale

            # Inner shirt / blouse V-opening
            ctx.move_to(cx - shirt_hw, -4.0)
            ctx.line_to(cx + shirt_hw, -4.0)
            ctx.line_to(v_bot_x, v_depth)
            ctx.close_path()
            stroke_and_fill(ctx, pal["shirt"], INK, 2.8 if is_fem else 3.0, alpha=alpha)

            if is_fem:
                ctx.move_to(cx - shirt_hw, -2.0)
                ctx.curve_to(cx - shirt_hw * 0.3, 14.0, cx + shirt_hw * 0.3, 14.0, cx + shirt_hw, -2.0)
                stroke_and_fill(ctx, pal["shirt_shade"], INK, 2.2, alpha=0.85 * alpha)

                if tie:
                    bw = max(5.5, 11.5 * w_scale)
                    by_bow = 15.0
                    ctx.move_to(cx - bw * 0.18, by_bow + 2.0)
                    ctx.line_to(cx - bw * 0.52, by_bow + 24.0)
                    ctx.line_to(cx - bw * 0.10, by_bow + 20.0)
                    ctx.line_to(cx, by_bow + 4.0)
                    ctx.line_to(cx + bw * 0.10, by_bow + 20.0)
                    ctx.line_to(cx + bw * 0.52, by_bow + 24.0)
                    ctx.line_to(cx + bw * 0.18, by_bow + 2.0)
                    ctx.close_path()
                    stroke_and_fill(ctx, pal["accent"], INK, 2.2, alpha=alpha)
                    for bside in (-1, 1):
                        ctx.move_to(cx, by_bow)
                        ctx.curve_to(cx + bside * bw * 0.55, by_bow - 11.0, cx + bside * bw * 1.15, by_bow - 6.0, cx + bside * bw * 1.05, by_bow + 2.0)
                        ctx.curve_to(cx + bside * bw * 0.95, by_bow + 9.0, cx + bside * bw * 0.40, by_bow + 7.0, cx, by_bow + 2.0)
                        ctx.close_path()
                        stroke_and_fill(ctx, pal["accent"], INK, 2.2, alpha=alpha)
                    draw_oval(ctx, cx, by_bow + 1.0, max(2.8, 4.2 * w_scale), 4.0, 0.0, pal["accent_dark"], INK, 2.0, alpha=alpha)
            else:
                # Male dress shirt collar + silk tie
                ctx.move_to(cx - shirt_hw, -2.0)
                ctx.line_to(cx - shirt_hw * 0.25, 19.0)
                ctx.line_to(cx, 8.5)
                ctx.line_to(cx + shirt_hw * 0.25, 19.0)
                ctx.line_to(cx + shirt_hw, -2.0)
                ctx.close_path()
                stroke_and_fill(ctx, pal["shirt_shade"], None, 0, alpha=0.55 * alpha)

                ctx.move_to(cx - shirt_hw, -2.0)
                ctx.line_to(cx - shirt_hw * 0.24, 16.5)
                ctx.line_to(cx, 6.0)
                ctx.line_to(cx + shirt_hw * 0.24, 16.5)
                ctx.line_to(cx + shirt_hw, -2.0)
                stroke_and_fill(ctx, None, INK, 2.5, alpha=alpha)

                if tie:
                    tie_w_top = max(3.5, 6.5 * w_scale)
                    tie_w_mid = max(4.5, 8.8 * w_scale)
                    ctx.move_to(cx - tie_w_top * 0.68, 13.0)
                    ctx.line_to(cx + tie_w_top * 0.68, 13.0)
                    ctx.line_to(v_bot_x + tie_w_mid * 0.88, v_depth - 6.0)
                    ctx.line_to(v_bot_x, v_depth + 4.0)
                    ctx.line_to(v_bot_x - tie_w_mid * 0.88, v_depth - 6.0)
                    ctx.close_path()
                    stroke_and_fill(ctx, pal["accent"], INK, 2.6, alpha=alpha)

                    ctx.set_source_rgba(*pal["accent_hi"], 0.72 * alpha)
                    ctx.set_line_width(max(1.8, 3.0 * w_scale))
                    ctx.move_to(cx - tie_w_top * 0.3, 28.0)
                    ctx.line_to(cx + tie_w_mid * 0.45, 38.0)
                    ctx.move_to(cx - tie_w_mid * 0.45, 48.0)
                    ctx.line_to(cx + tie_w_mid * 0.45, 58.0)
                    ctx.stroke()
                    ctx.new_path()

                    ctx.move_to(cx - tie_w_top, 3.0)
                    ctx.line_to(cx + tie_w_top, 3.0)
                    ctx.line_to(cx + tie_w_top * 0.72, 15.5)
                    ctx.line_to(cx - tie_w_top * 0.72, 15.5)
                    ctx.close_path()
                    stroke_and_fill(ctx, pal["accent_dark"], INK, 2.6, alpha=alpha)

            # Notched Lapels
            base_lw = 15.5 if is_fem else 17.0
            lapel_w_left = base_lw * (0.45 + 0.55 * max(0.0, c + 0.35 * s))
            lapel_w_right = base_lw * (0.45 + 0.55 * max(0.0, c - 0.35 * s))

            if cx - shirt_hw > -top_w - 8:
                ctx.move_to(cx - shirt_hw, -3.0)
                ctx.line_to(cx - shirt_hw - lapel_w_left * 0.87, 6.5)
                ctx.line_to(cx - shirt_hw - lapel_w_left * 0.43, 22.5)
                ctx.line_to(cx - shirt_hw - lapel_w_left * 1.08, 33.5)
                ctx.line_to(v_bot_x, v_depth)
                ctx.close_path()
                stroke_and_fill(ctx, pal["lapel"], INK, 2.8 if is_fem else 3.0, alpha=alpha)

            if cx + shirt_hw < top_w + 8:
                ctx.move_to(cx + shirt_hw, -3.0)
                ctx.line_to(cx + shirt_hw + lapel_w_right * 0.87, 6.5)
                ctx.line_to(cx + shirt_hw + lapel_w_right * 0.43, 22.5)
                ctx.line_to(cx + shirt_hw + lapel_w_right * 1.08, 33.5)
                ctx.line_to(v_bot_x, v_depth)
                ctx.close_path()
                stroke_and_fill(ctx, pal["lapel"], INK, 2.8 if is_fem else 3.0, alpha=alpha)
                if outfit == "suit" and c > 0.25:
                    pin_x = cx + shirt_hw + lapel_w_right * 0.52
                    draw_oval(ctx, pin_x, 30.0, 2.9 * w_scale + 1.0, 3.3, 0.0, GOLD_ACC, INK, 1.4, alpha=alpha)

            # Front closure seam
            ctx.move_to(v_bot_x, v_depth)
            ctx.line_to(bot_w * (0.76 if is_fem else 0.78) * s, torso_h + 2.0)
            stroke_and_fill(ctx, None, INK, 2.8 if is_fem else 3.0, alpha=alpha)

            # Suit / labcoat buttons
            btn_fracs = (0.64,) if (is_fem and outfit == "suit") else (0.63, 0.81)
            for bi, by_frac in enumerate(btn_fracs):
                bx = v_bot_x + (bot_w * (0.76 if is_fem else 0.78) * s - v_bot_x) * ((by_frac - 0.55) / 0.45)
                by = torso_h * by_frac
                if abs(bx) < bot_w - 4:
                    br = 4.8 if is_fem else 4.4
                    draw_oval(ctx, bx, by, max(2.4, br * w_scale), br, 0.0, pal["button"], INK, 1.8, alpha=alpha)
                    if not is_fem and outfit == "suit" and bi == 0 and c > 0.3:
                        ctx.set_source_rgba(*INK, 0.28 * alpha)
                        ctx.set_line_width(2.0)
                        ctx.move_to(bx - 9.0 * w_scale, by - 3.0)
                        ctx.curve_to(bx - 16.0 * w_scale, by - 5.0, bx - 22.0 * w_scale, by - 2.0, bx - 26.0 * w_scale, by + 2.0)
                        ctx.stroke()
                        ctx.new_path()

            # Chest pocket (pocket square on male suit, pens + ID badge on labcoat)
            pkt_angle = yaw_rad + math.radians(34.0)
            if math.cos(pkt_angle) > 0.15:
                px = (top_w * 0.89) * math.sin(pkt_angle)
                py = torso_h * 0.34
                pw = 16.0 * max(0.25, math.cos(pkt_angle))
                if outfit == "suit" and not is_fem:
                    ctx.move_to(px - pw * 0.65, py)
                    ctx.line_to(px - pw * 0.12, py - 10.5)
                    ctx.line_to(px + pw * 0.25, py - 3.5)
                    ctx.line_to(px + pw * 0.58, py - 8.5)
                    ctx.line_to(px + pw * 0.74, py)
                    ctx.close_path()
                    stroke_and_fill(ctx, "#FFFFFF", INK, 2.2, alpha=alpha)
                    ctx.move_to(px - pw * 0.35, py - 3.0)
                    ctx.line_to(px - pw * 0.10, py - 7.0)
                    stroke_and_fill(ctx, None, pal["accent"], 1.6, alpha=alpha)
                    ctx.move_to(px - pw, py)
                    ctx.line_to(px + pw, py)
                    stroke_and_fill(ctx, None, INK, 3.0, alpha=alpha)
                elif outfit == "labcoat":
                    # Lab pocket + 2 colored pens
                    ctx.rectangle(px - pw * 0.85, py, pw * 1.7, 22.0)
                    stroke_and_fill(ctx, pal["lapel"], INK, 2.2, alpha=alpha)
                    ctx.move_to(px - pw * 0.35, py)
                    ctx.line_to(px - pw * 0.42, py - 11.0)
                    stroke_and_fill(ctx, None, "#2E7DD1", 3.2, alpha=alpha)
                    ctx.move_to(px + pw * 0.20, py)
                    ctx.line_to(px + pw * 0.28, py - 10.0)
                    stroke_and_fill(ctx, None, "#D63D2E", 3.2, alpha=alpha)

            # Lower pockets
            for side_deg in (-43.0, 43.0):
                fa = yaw_rad + math.radians(side_deg)
                if math.cos(fa) > 0.23:
                    fx = (bot_w * 0.84) * math.sin(fa)
                    fy = torso_h * 0.75
                    fw = (14.5 if is_fem else 16.5) * max(0.25, math.cos(fa))
                    if is_fem and outfit == "suit":
                        ctx.move_to(fx - fw, fy + 1.5)
                        ctx.line_to(fx + fw, fy - 1.5)
                        stroke_and_fill(ctx, None, INK, 2.8, alpha=alpha)
                    else:
                        ctx.move_to(fx - fw, fy)
                        ctx.line_to(fx + fw, fy)
                        ctx.line_to(fx + fw * 0.9, fy + (16.0 if outfit == "labcoat" else 6.0))
                        ctx.line_to(fx - fw * 0.9, fy + (16.0 if outfit == "labcoat" else 6.0))
                        ctx.close_path()
                        stroke_and_fill(ctx, pal["shadow"] if outfit == "suit" else pal["lapel"], INK, 2.4, alpha=alpha)

        elif outfit == "shirt":
            # Crisp collared button-up shirt
            chw = 19.0 * w_scale
            ctx.move_to(cx - chw, -2.0)
            ctx.line_to(cx - chw * 0.28, 22.0)
            ctx.line_to(cx, 10.0)
            ctx.line_to(cx + chw * 0.28, 22.0)
            ctx.line_to(cx + chw, -2.0)
            ctx.close_path()
            stroke_and_fill(ctx, pal["lapel"], INK, 2.6, alpha=alpha)
            ctx.move_to(cx, 10.0)
            ctx.line_to(v_bot_x, torso_h + 2.0)
            stroke_and_fill(ctx, None, INK, 2.6, alpha=alpha)
            if tie:
                tw = max(3.5, 6.2 * w_scale)
                ctx.move_to(cx - tw, 8.0)
                ctx.line_to(cx + tw, 8.0)
                ctx.line_to(v_bot_x + tw * 1.1, torso_h * 0.65)
                ctx.line_to(v_bot_x, torso_h * 0.74)
                ctx.line_to(v_bot_x - tw * 1.1, torso_h * 0.65)
                ctx.close_path()
                stroke_and_fill(ctx, pal["accent"], INK, 2.4, alpha=alpha)
            else:
                for bf in (0.28, 0.48, 0.68, 0.86):
                    bx = cx + (v_bot_x - cx) * bf
                    draw_oval(ctx, bx, torso_h * bf, max(2.0, 3.2 * w_scale), 3.2, 0.0, pal["button"], INK, 1.5, alpha=alpha)

        elif outfit == "uniform":
            # Structured expedition / military jacket with epaulets, pockets & belt
            chw = 16.0 * w_scale
            ctx.move_to(cx - chw, -2.0)
            ctx.line_to(cx - chw * 0.3, 18.0)
            ctx.line_to(cx, 8.0)
            ctx.line_to(cx + chw * 0.3, 18.0)
            ctx.line_to(cx + chw, -2.0)
            ctx.close_path()
            stroke_and_fill(ctx, pal["shirt"], INK, 2.4, alpha=alpha)
            # Shoulder epaulets
            for eside in (-1, 1):
                ex0 = eside * top_w * 0.42
                ex1 = eside * top_w * 0.96
                ctx.move_to(ex0, 4.0)
                ctx.line_to(ex1, 9.0)
                ctx.line_to(ex1, 17.0)
                ctx.line_to(ex0, 12.0)
                ctx.close_path()
                stroke_and_fill(ctx, pal["lapel"], INK, 2.2, alpha=alpha)
            # Center seam + brass buttons
            ctx.move_to(cx, 8.0)
            ctx.line_to(v_bot_x, torso_h + 2.0)
            stroke_and_fill(ctx, None, INK, 2.8, alpha=alpha)
            for bf in (0.24, 0.44, 0.80):
                bx = cx + (v_bot_x - cx) * bf
                draw_oval(ctx, bx, torso_h * bf, max(2.2, 4.0 * w_scale), 4.0, 0.0, pal["button"], INK, 1.6, alpha=alpha)
            # Waist belt + gold buckle
            by_belt = torso_h * 0.62
            ctx.rectangle(-bot_w - 6, by_belt - 7.0, (bot_w + 6) * 2, 14.0)
            stroke_and_fill(ctx, "#3E2F26", INK, 2.6, alpha=alpha)
            bx_b = cx + (v_bot_x - cx) * 0.62
            ctx.rectangle(bx_b - 9.0 * w_scale, by_belt - 8.5, 18.0 * w_scale, 17.0)
            stroke_and_fill(ctx, GOLD_ACC, INK, 2.2, alpha=alpha)

        elif outfit == "tunic":
            # Period historical coat / tunic with wrap collar & sash
            chw = 20.0 * w_scale
            ctx.move_to(cx - chw, -2.0)
            ctx.line_to(cx + chw, -2.0)
            ctx.line_to(cx + chw * 0.5, 36.0)
            ctx.line_to(cx - chw * 0.5, 36.0)
            ctx.close_path()
            stroke_and_fill(ctx, pal["shirt"], INK, 2.4, alpha=alpha)
            ctx.move_to(cx - chw, -2.0)
            ctx.line_to(v_bot_x + 12.0 * w_scale, torso_h + 2.0)
            stroke_and_fill(ctx, None, INK, 3.0, alpha=alpha)
            # Sash belt
            by_sash = torso_h * 0.64
            ctx.rectangle(-bot_w - 6, by_sash - 8.0, (bot_w + 6) * 2, 16.0)
            stroke_and_fill(ctx, pal["accent"], INK, 2.6, alpha=alpha)

        elif outfit == "casual":
            # Clean knit sweater / crewneck with ribbed collar & hem
            chw = 22.0 * w_scale
            ctx.move_to(cx - chw, -2.0)
            ctx.curve_to(cx - chw * 0.4, 22.0, cx + chw * 0.4, 22.0, cx + chw, -2.0)
            ctx.close_path()
            stroke_and_fill(ctx, pal["shirt"], INK, 2.6, alpha=alpha)
            ctx.move_to(cx - chw * 1.15, -2.0)
            ctx.curve_to(cx - chw * 0.45, 29.0, cx + chw * 0.45, 29.0, cx + chw * 1.15, -2.0)
            stroke_and_fill(ctx, None, INK, 3.0, alpha=alpha)
            # Ribbed hem trim
            ctx.rectangle(-bot_w - 6, torso_h - 16.0, (bot_w + 6) * 2, 22.0)
            stroke_and_fill(ctx, pal["shadow"], INK, 2.4, alpha=alpha)

    # Back details (visible when c < 0.18)
    if c < 0.18:
        back_x = -top_w * 0.87 * s
        back_bx = -bot_w * 0.83 * s
        if not is_fem and outfit in ("suit", "labcoat", "shirt"):
            ctx.move_to(-top_w * 0.44, -2.0)
            ctx.curve_to(-top_w * 0.18, 10.0, top_w * 0.18, 10.0, top_w * 0.44, -2.0)
            ctx.close_path()
            stroke_and_fill(ctx, pal["shirt"], INK, 2.6, alpha=alpha)
            ctx.move_to(-top_w, 11.0)
            ctx.curve_to(-top_w * 0.4, 19.0, top_w * 0.4, 19.0, top_w, 11.0)
            stroke_and_fill(ctx, None, INK, 2.8, alpha=alpha)
        if outfit in ("uniform", "tunic"):
            by_b = torso_h * (0.62 if outfit == "uniform" else 0.64)
            ctx.rectangle(-bot_w - 6, by_b - 7.5, (bot_w + 6) * 2, 15.0)
            stroke_and_fill(ctx, "#3E2F26" if outfit == "uniform" else pal["accent"], INK, 2.6, alpha=alpha)
        if outfit in ("suit", "labcoat") and abs(back_x) < top_w - 5:
            ctx.move_to(back_x, 18.0)
            ctx.line_to(back_bx, torso_h - 28.0)
            stroke_and_fill(ctx, None, pal["shadow"], 2.4, alpha=alpha)
            ctx.move_to(back_bx, torso_h - 28.0)
            ctx.line_to(back_bx, torso_h + 2.0)
            stroke_and_fill(ctx, None, INK, 3.0, alpha=alpha)

    ctx.restore()

    # 3. Crisp outer outline
    _trace_torso_silhouette(ctx, top_w, bot_w, torso_h, yaw_rad, gender=gender, v_notch=v_notch)
    stroke_and_fill(ctx, None, INK, 4.6 if is_fem else 4.8, alpha=alpha)


# ------------------------------------------------------------------------------
# Minimalist Reference-Matched Face + Live Blink & Lip-Sync (ZERO outer eye rings)
# ------------------------------------------------------------------------------

def draw_canonical_face(
    ctx,
    yaw_rad,
    R,
    gender="male",
    expr="happy",
    blush=True,
    t=0.0,
    talk=0.0,
    blink_phase=0.0,
    glasses=None,
    facial_hair=None,
    facial_hair_color=None,
    eyebrow_style=None,
    age_lines=False,
    hair_palette=None,
    alpha=1.0,
):
    s = math.sin(yaw_rad)
    c = math.cos(yaw_rad)
    if c < 0.06:
        return

    is_fem = (gender == "female")
    eye_sep_rad = math.radians(22.0 if is_fem else 22.5)
    eye_y = R * (0.04 if is_fem else 0.03)
    brow_y = -R * (0.20 if is_fem else 0.21)
    mouth_y = R * 0.34

    # Resolve facial hair / bushy brow palette
    if facial_hair_color is not None:
        fh_base, fh_dark, fh_hi = derive_hair_palette(facial_hair_color, gender=gender)
    elif hair_palette is not None:
        fh_base, fh_dark, fh_hi = hair_palette
    else:
        fh_base, fh_dark, fh_hi = derive_hair_palette(None, gender=gender)

    # Natural blink cycle (~every 3.6s, smooth 0.14s squash)
    blink_val = 1.0
    if t > 0.0:
        cyc = (t + blink_phase) % 3.6
        if cyc < 0.14:
            blink_val = 0.14 + 0.86 * abs(cyc - 0.07) / 0.07

    # Cheek blush
    if blush and expr in ("happy", "laugh", "cool", "surprised", "talking"):
        if is_fem or expr in ("happy", "laugh", "cool"):
            for side in (-1, 1):
                ba = yaw_rad + side * math.radians(33.0)
                bc = math.cos(ba)
                if bc > 0.25:
                    bx = R * 0.86 * math.sin(ba)
                    draw_oval(
                        ctx,
                        bx,
                        R * 0.21,
                        R * (0.12 if is_fem else 0.11) * bc,
                        R * (0.065 if is_fem else 0.06),
                        0.0,
                        "#F695AC" if is_fem else "#F598AA",
                        None,
                        0.0,
                        alpha=(0.52 if is_fem else 0.45) * alpha,
                    )

    # Subtle age / wisdom lines (forehead + eye corners) when age_lines=True
    if age_lines and c > 0.20:
        w_sc_f = max(0.35, c)
        fx = R * 0.72 * s
        ctx.save()
        ctx.set_source_rgba(*INK, 0.38 * alpha)
        ctx.set_line_width(max(1.7, R * 0.026))
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        for fy_off, fw_mul in ((-R * 0.34, 0.26), (-R * 0.43, 0.20)):
            fw = R * fw_mul * w_sc_f
            ctx.move_to(fx - fw, fy_off + R * 0.015)
            ctx.curve_to(fx - fw * 0.3, fy_off - R * 0.02, fx + fw * 0.3, fy_off - R * 0.02, fx + fw, fy_off + R * 0.015)
            ctx.stroke()
            ctx.new_path()
        ctx.restore()

    # 1. EYES & EYEBROWS
    eye_centers = []
    for side in (-1, 1):
        ea = yaw_rad + side * eye_sep_rad
        ec = math.cos(ea)
        if ec <= 0.14:
            continue
        ex = R * 0.85 * math.sin(ea)
        w_sc = max(0.35, ec)
        eye_centers.append((side, ex, w_sc))

        is_wink = (is_fem and expr == "cool" and side == 1)
        if expr == "laugh" or is_wink:
            ctx.set_source_rgba(*INK, alpha)
            ctx.set_line_width(max(3.5, R * (0.068 if is_fem else 0.072)))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ew = R * 0.13 * w_sc
            ctx.move_to(ex - ew, eye_y + R * 0.04)
            ctx.curve_to(ex - ew * 0.4, eye_y - R * 0.10, ex + ew * 0.4, eye_y - R * 0.10, ex + ew, eye_y + R * 0.04)
            ctx.stroke()
            ctx.new_path()
            if is_fem:
                lx = ex + side * ew * 0.92
                ctx.set_line_width(max(2.6, R * 0.048))
                ctx.move_to(lx, eye_y + R * 0.02)
                ctx.line_to(lx + side * R * 0.055 * w_sc, eye_y - R * 0.03)
                ctx.stroke()
                ctx.new_path()
        elif expr == "pain":
            ctx.set_source_rgba(*INK, alpha)
            ctx.set_line_width(max(3.5, R * 0.071))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.set_line_join(cairo.LINE_JOIN_ROUND)
            es = R * 0.135
            ctx.move_to(ex - side * es * w_sc, eye_y - es * 0.62)
            ctx.line_to(ex + side * es * 0.65 * w_sc, eye_y)
            ctx.line_to(ex - side * es * w_sc, eye_y + es * 0.62)
            ctx.stroke()
            ctx.new_path()
        else:
            # Solid black vertical-oval dot eye (STRICTLY ZERO outer white circle!)
            ry_mult = 0.144 if expr == "surprised" else (0.115 if (not is_fem and expr == "cool") else (0.132 if is_fem else 0.128))
            rx = R * 0.088 * w_sc
            ry = R * ry_mult * blink_val
            ey_off = -R * 0.025 if expr == "thinking" else 0.0
            draw_oval(ctx, ex, eye_y + ey_off, rx, ry, 0.0, INK, alpha=alpha)

            if is_fem and blink_val > 0.4:
                ctx.set_source_rgba(*INK, alpha)
                ctx.set_line_width(max(2.5, R * 0.046))
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                lx = ex + side * rx * 0.72
                ly = eye_y + ey_off - ry * 0.45
                ctx.move_to(lx, ly)
                ctx.line_to(lx + side * R * 0.068 * w_sc, ly - R * 0.048)
                ctx.stroke()
                ctx.new_path()

            if blink_val > 0.55 and expr in ("happy", "surprised", "cool", "thinking", "talking", "neutral", "determined"):
                draw_oval(
                    ctx,
                    ex - rx * 0.24,
                    eye_y + ey_off - ry * 0.30,
                    max(1.3, rx * 0.27),
                    max(1.6, ry * 0.25),
                    0.0,
                    "#FFFFFF",
                    None,
                    0.0,
                    alpha=0.89 * alpha,
                )

            if expr == "worried":
                ctx.set_source_rgba(*INK, alpha)
                ctx.set_line_width(max(2.5, R * 0.051))
                ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                uw = R * 0.12 * w_sc
                ctx.move_to(ex - uw, eye_y + R * 0.17)
                ctx.curve_to(ex - uw * 0.3, eye_y + R * 0.23, ex + uw * 0.3, eye_y + R * 0.23, ex + uw, eye_y + R * 0.17)
                ctx.stroke()
                ctx.new_path()

        if age_lines and ec > 0.30:
            ctx.save()
            ctx.set_source_rgba(*INK, 0.34 * alpha)
            ctx.set_line_width(max(1.5, R * 0.023))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            cx_e = ex + side * R * 0.145 * w_sc
            ctx.move_to(cx_e, eye_y - R * 0.02)
            ctx.line_to(cx_e + side * R * 0.07 * w_sc, eye_y - R * 0.055)
            ctx.move_to(cx_e, eye_y + R * 0.03)
            ctx.line_to(cx_e + side * R * 0.075 * w_sc, eye_y + R * 0.045)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()

        # Eyebrows
        bw = R * (0.132 if is_fem else 0.135) * w_sc
        if eyebrow_style == "bushy":
            by_b = brow_y - (R * 0.04 if expr in ("surprised", "laugh") else 0.0)
            tilt_b = -R * 0.04 if (expr == "thinking" and side == 1) else (R * 0.04 if expr == "worried" else 0.0)
            draw_oval(ctx, ex, by_b + tilt_b * 0.3, bw * 1.24, R * 0.072, side * (-0.12 if expr == "worried" else 0.04), fh_base, INK, 2.3, alpha=alpha)
        else:
            lw_mul = 1.45 if eyebrow_style == "thick" else (0.72 if eyebrow_style == "thin" else 1.0)
            ctx.set_source_rgba(*INK, alpha)
            ctx.set_line_width(max(2.2, R * (0.052 if is_fem else 0.060) * lw_mul))
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)

            if expr in ("happy", "laugh", "talking"):
                by = brow_y - (R * 0.04 if expr == "laugh" else 0.0)
                ctx.move_to(ex - bw, by + R * 0.025)
                ctx.curve_to(ex - bw * 0.35, by - R * 0.075, ex + bw * 0.35, by - R * 0.075, ex + bw, by + R * 0.025)
            elif expr == "surprised":
                by = brow_y - R * 0.09
                ctx.move_to(ex - bw, by + R * 0.03)
                ctx.curve_to(ex - bw * 0.35, by - R * 0.09, ex + bw * 0.35, by - R * 0.09, ex + bw, by + R * 0.03)
            elif expr == "thinking":
                by = brow_y - (R * 0.06 if side == 1 else -R * 0.015)
                tilt = -R * 0.04 if side == 1 else R * 0.03
                ctx.move_to(ex - bw, by + tilt)
                ctx.curve_to(ex, by - R * 0.05, ex + bw * 0.5, by - R * 0.03, ex + bw, by - tilt)
            elif expr == "cool":
                by = brow_y - (R * 0.05 if side == -1 else 0.0)
                ctx.move_to(ex - bw, by + (R * 0.02 if is_fem else (R * 0.04 if side == -1 else 0.0)))
                ctx.curve_to(ex, by - R * 0.065, ex + bw * 0.4, by - R * 0.05, ex + bw, by + (R * 0.02 if is_fem else (0.0 if side == -1 else R * 0.03)))
            elif expr == "worried":
                ctx.move_to(ex + side * bw, brow_y + R * 0.04)
                ctx.line_to(ex - side * bw, brow_y - R * 0.07)
            elif expr == "pain":
                ctx.move_to(ex + side * bw * 1.1, brow_y - R * 0.05)
                ctx.curve_to(ex, brow_y - R * 0.01, ex - side * bw * 0.3, brow_y + R * 0.08, ex - side * bw * 1.05, brow_y + R * 0.05)
            elif expr == "determined":
                ctx.move_to(ex - side * bw, brow_y + R * 0.04)
                ctx.line_to(ex + side * bw, brow_y - R * 0.05)
            else:  # neutral
                ctx.move_to(ex - bw, brow_y)
                ctx.curve_to(ex - bw * 0.3, brow_y - R * 0.04, ex + bw * 0.3, brow_y - R * 0.04, ex + bw, brow_y)
            ctx.stroke()
            ctx.new_path()

    # Optional 3D-projected glasses ("round", "rect", "half_rim", "thick_round", "sunglasses", "monocle", "goggles")
    if glasses in ("round", "rect", "half_rim", "thick_round", "sunglasses", "monocle", "goggles") and eye_centers:
        if glasses == "monocle":
            target = [ec for ec in eye_centers if ec[0] == 1]
            if not target:
                target = [eye_centers[0]]
            side_m, ex_m, w_m = target[0]
            grx = R * 0.22 * w_m
            gry = R * 0.21
            draw_oval(ctx, ex_m, eye_y, grx, gry, 0.0, (0.92, 0.97, 1.0), None, 0.0, alpha=0.26 * alpha)
            draw_oval(ctx, ex_m, eye_y, grx, gry, 0.0, None, "#D49B2A", 3.2, alpha=alpha)
            draw_oval(ctx, ex_m, eye_y, grx + 1.2, gry + 1.2, 0.0, None, INK, 1.6, alpha=0.75 * alpha)
            # Hanging gold monocle chain
            ctx.save()
            ctx.set_source_rgba(*hex_rgb("#D49B2A"), 0.92 * alpha)
            ctx.set_line_width(2.0)
            ctx.move_to(ex_m + grx * 0.92, eye_y + gry * 0.35)
            ctx.curve_to(ex_m + grx * 1.15, eye_y + R * 0.42, ex_m + grx * 0.55, R * 0.72, ex_m + grx * 0.95, R * 0.96)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()
        else:
            if glasses == "goggles":
                # Strap wrapping head behind lenses
                ctx.move_to(-R * 1.12, eye_y - R * 0.02)
                ctx.line_to(R * 1.12, eye_y - R * 0.02)
                stroke_and_fill(ctx, None, "#3E4A56", 6.5, alpha=alpha)
            for side, ex, w_sc in eye_centers:
                grx = R * (0.24 if glasses == "goggles" else 0.22) * w_sc
                gry = R * (0.22 if glasses == "goggles" else (0.155 if glasses in ("rect", "sunglasses") else 0.20))
                if glasses == "round":
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, (0.92, 0.97, 1.0), INK, 2.6, alpha=0.22 * alpha)
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, None, INK, 2.8, alpha=alpha)
                elif glasses == "thick_round":
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, (0.92, 0.97, 1.0), None, 0.0, alpha=0.22 * alpha)
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, None, "#2B1E17", 4.8, alpha=alpha)
                elif glasses == "half_rim":
                    draw_oval(ctx, ex, eye_y + R * 0.01, grx, gry * 0.88, 0.0, (0.92, 0.97, 1.0), INK, 1.6, alpha=0.22 * alpha)
                    draw_oval(ctx, ex, eye_y + R * 0.01, grx, gry * 0.88, 0.0, None, INK, 1.7, alpha=0.72 * alpha)
                    ctx.save()
                    ctx.set_source_rgba(*INK, alpha)
                    ctx.set_line_width(4.6)
                    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                    ctx.move_to(ex - grx * 1.05, eye_y - gry * 0.22)
                    ctx.curve_to(ex - grx * 0.4, eye_y - gry * 1.12, ex + grx * 0.4, eye_y - gry * 1.12, ex + grx * 1.05, eye_y - gry * 0.22)
                    ctx.stroke()
                    ctx.new_path()
                    ctx.restore()
                elif glasses == "sunglasses":
                    rx_s, ry_s = grx * 1.08, gry * 1.06
                    ctx.move_to(ex - rx_s, eye_y - ry_s * 0.82)
                    ctx.line_to(ex + rx_s, eye_y - ry_s * 0.82)
                    ctx.curve_to(ex + rx_s, eye_y + ry_s * 0.95, ex + rx_s * 0.4, eye_y + ry_s * 1.08, ex, eye_y + ry_s * 1.0)
                    ctx.curve_to(ex - rx_s * 0.4, eye_y + ry_s * 1.08, ex - rx_s, eye_y + ry_s * 0.95, ex - rx_s, eye_y - ry_s * 0.82)
                    ctx.close_path()
                    stroke_and_fill(ctx, "#1E2630", INK, 3.2, alpha=0.94 * alpha)
                    ctx.save()
                    ctx.set_source_rgba(1.0, 1.0, 1.0, 0.42 * alpha)
                    ctx.set_line_width(3.0)
                    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
                    ctx.move_to(ex - rx_s * 0.48, eye_y - ry_s * 0.42)
                    ctx.line_to(ex + rx_s * 0.15, eye_y + ry_s * 0.48)
                    ctx.stroke()
                    ctx.new_path()
                    ctx.restore()
                elif glasses == "goggles":
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, "#8DE4F7", INK, 4.4, alpha=0.58 * alpha)
                    draw_oval(ctx, ex, eye_y, grx, gry, 0.0, None, "#5C6C7C", 3.2, alpha=alpha)
                    draw_oval(ctx, ex - grx * 0.28, eye_y - gry * 0.28, grx * 0.22, gry * 0.16, -0.4, "#FFFFFF", None, 0.0, alpha=0.72 * alpha)
                else:  # "rect"
                    ctx.rectangle(ex - grx, eye_y - gry, grx * 2, gry * 2)
                    stroke_and_fill(ctx, (0.92, 0.97, 1.0), None, 0, alpha=0.22 * alpha)
                    ctx.rectangle(ex - grx, eye_y - gry, grx * 2, gry * 2)
                    stroke_and_fill(ctx, None, INK, 2.8, alpha=alpha)
            if len(eye_centers) == 2:
                (_, ex0, w0), (_, ex1, w1) = eye_centers[0], eye_centers[1]
                g_mul = 0.24 if glasses == "goggles" else (0.238 if glasses == "sunglasses" else 0.22)
                ctx.move_to(ex0 + R * g_mul * w0, eye_y - R * 0.02)
                ctx.line_to(ex1 - R * g_mul * w1, eye_y - R * 0.02)
                stroke_and_fill(ctx, None, INK, 3.0 if glasses in ("thick_round", "sunglasses", "goggles") else 2.6, alpha=alpha)
            # Subtle temple arm toward side of head on angled views
            if glasses != "goggles" and abs(s) > 0.22:
                outer = eye_centers[0] if s > 0 else eye_centers[-1]
                oside, oex, ow = outer
                edge_x = oex + oside * R * 0.22 * ow
                ctx.move_to(edge_x, eye_y - R * 0.02)
                ctx.line_to(edge_x + (-1.0 if s > 0 else 1.0) * R * 0.55, eye_y + R * 0.02)
                stroke_and_fill(ctx, None, INK, 2.6, alpha=alpha)

    # 1b. BEARD / GOATEE / STUBBLE (drawn behind mouth so mouth expressions stay razor-sharp!)
    mx = R * 0.82 * s
    mw = R * (0.23 if is_fem else 0.24) * max(0.30, c)
    mh = R * (0.155 if is_fem else 0.16)
    w_sc_m = max(0.30, c)

    if facial_hair in ("stubble", "short_beard", "full_beard", "goatee"):
        if facial_hair == "stubble":
            ctx.save()
            ctx.set_source_rgba(*fh_dark, 0.34 * alpha)
            for row_y, span_m in ((R * 0.52, 0.65), (R * 0.66, 0.58), (R * 0.78, 0.45)):
                for st_i in range(-4, 5):
                    sx_d = mx + st_i * R * 0.11 * w_sc_m * span_m
                    draw_oval(ctx, sx_d, row_y + (abs(st_i) % 2) * 3.0, 1.8, 1.4, 0.0, fh_dark, None, 0.0, alpha=0.42 * alpha)
            ctx.restore()
        elif facial_hair == "goatee":
            gw = R * 0.24 * w_sc_m
            gy0 = mouth_y + mh * 0.95
            ctx.move_to(mx - gw, gy0)
            ctx.curve_to(mx - gw * 0.95, gy0 + R * 0.42, mx - gw * 0.35, gy0 + R * 0.56, mx, gy0 + R * 0.58)
            ctx.curve_to(mx + gw * 0.35, gy0 + R * 0.56, mx + gw * 0.95, gy0 + R * 0.42, mx + gw, gy0)
            ctx.curve_to(mx + gw * 0.45, gy0 + R * 0.08, mx - gw * 0.45, gy0 + R * 0.08, mx - gw, gy0)
            ctx.close_path()
            stroke_and_fill(ctx, fh_base, INK, 3.0, alpha=alpha)
        elif facial_hair in ("short_beard", "full_beard"):
            is_full = (facial_hair == "full_beard")
            bw_top = R * 0.88 * w_sc_m
            jaw_top_y = R * (0.12 if is_full else 0.24)
            chin_bot_y = R * (1.06 if is_full else 0.99)
            ctx.move_to(mx - bw_top, jaw_top_y)
            ctx.curve_to(mx - bw_top * 0.62, mouth_y - mh * 0.35, mx - mw * 1.05, mouth_y - mh * 0.80, mx, mouth_y - mh * 0.62)
            ctx.curve_to(mx + mw * 1.05, mouth_y - mh * 0.80, mx + bw_top * 0.62, mouth_y - mh * 0.35, mx + bw_top, jaw_top_y)
            ctx.curve_to(mx + bw_top * 1.08, R * 0.68, mx + bw_top * 0.55, chin_bot_y, mx, chin_bot_y)
            ctx.curve_to(mx - bw_top * 0.55, chin_bot_y, mx - bw_top * 1.08, R * 0.68, mx - bw_top, jaw_top_y)
            ctx.close_path()
            ctx.save()
            ctx.clip_preserve()
            stroke_and_fill(ctx, fh_base, None, 0, alpha=alpha)
            draw_oval(ctx, mx + R * 0.22, R * 0.72, R * 0.80, R * 0.55, 0.0, fh_dark, None, 0.0, alpha=0.42 * alpha)
            ctx.restore()
            stroke_and_fill(ctx, None, INK, 3.4, alpha=alpha)

    # 2. MOUTH (with smooth live lip-sync support!)
    effective_talk = talk
    if expr == "talking" and effective_talk <= 0.0:
        effective_talk = 0.25 + 0.75 * abs(math.sin(t * 11.5) * math.cos(t * 4.3 + 0.4))

    if effective_talk > 0.08:
        open_h = mh * (0.35 + 0.95 * min(1.0, effective_talk))
        open_w = mw * (0.72 + 0.28 * min(1.0, effective_talk))

        def _talk_m():
            ctx.move_to(mx - open_w, mouth_y - open_h * 0.35)
            ctx.curve_to(mx - open_w * 0.3, mouth_y - open_h * 0.15, mx + open_w * 0.3, mouth_y - open_h * 0.15, mx + open_w, mouth_y - open_h * 0.35)
            ctx.curve_to(mx + open_w * 0.95, mouth_y + open_h * 0.95, mx - open_w * 0.95, mouth_y + open_h * 0.95, mx - open_w, mouth_y - open_h * 0.35)
            ctx.close_path()

        _talk_m()
        ctx.save()
        ctx.clip()
        ctx.rectangle(mx - open_w * 1.6, mouth_y - open_h * 1.5, open_w * 3.2, open_h * 3.2)
        stroke_and_fill(ctx, "#6E2B2E", None, 0, alpha=alpha)
        draw_oval(ctx, mx, mouth_y + open_h * 0.55, open_w * 0.58, open_h * 0.42, 0.0, "#F497A9", INK, 1.8, alpha=alpha)
        ctx.restore()
        _talk_m()
        stroke_and_fill(ctx, None, INK, max(3.1, R * 0.056), alpha=alpha)

    elif expr == "happy":
        def _happy_m():
            ctx.move_to(mx - mw, mouth_y - mh * 0.44)
            ctx.curve_to(mx - mw * 0.3, mouth_y - mh * 0.17, mx + mw * 0.3, mouth_y - mh * 0.17, mx + mw, mouth_y - mh * 0.44)
            ctx.curve_to(mx + mw * 1.03, mouth_y + mh * 1.16, mx - mw * 1.03, mouth_y + mh * 1.16, mx - mw, mouth_y - mh * 0.44)
            ctx.close_path()

        _happy_m()
        ctx.save()
        ctx.clip()
        ctx.rectangle(mx - mw * 1.6, mouth_y - mh * 1.5, mw * 3.2, mh * 3.2)
        stroke_and_fill(ctx, "#6E2B2E", None, 0, alpha=alpha)
        draw_oval(ctx, mx, mouth_y + mh * 0.67, mw * 0.62, mh * 0.46, 0.0, "#F497A9", INK, 2.0, alpha=alpha)
        ctx.restore()
        _happy_m()
        stroke_and_fill(ctx, None, INK, max(3.1, R * 0.057), alpha=alpha)

    elif expr == "laugh":
        ctx.move_to(mx - mw * 0.94, mouth_y - mh * 0.36)
        ctx.curve_to(mx - mw * 0.25, mouth_y - mh * 0.05, mx + mw * 0.25, mouth_y - mh * 0.05, mx + mw * 0.94, mouth_y - mh * 0.36)
        ctx.curve_to(mx + mw * 0.84, mouth_y + mh * 1.04, mx - mw * 0.84, mouth_y + mh * 1.04, mx - mw * 0.94, mouth_y - mh * 0.36)
        ctx.close_path()
        stroke_and_fill(ctx, "#E6EDF3", INK, max(3.1, R * 0.057), alpha=alpha)

    elif expr == "cool":
        ctx.move_to(mx - mw * 0.72, mouth_y + mh * 0.10)
        ctx.curve_to(mx - mw * 0.05, mouth_y + mh * 0.40, mx + mw * 0.54, mouth_y + mh * 0.14, mx + mw * 0.87, mouth_y - mh * 0.30)
        stroke_and_fill(ctx, None, INK, max(3.2, R * 0.060), alpha=alpha)

    elif expr == "thinking":
        ctx.move_to(mx - mw * 0.52, mouth_y + mh * 0.10)
        ctx.curve_to(mx - mw * 0.10, mouth_y - mh * 0.09, mx + mw * 0.25, mouth_y - mh * 0.08, mx + mw * 0.54, mouth_y + mh * 0.06)
        stroke_and_fill(ctx, None, INK, max(3.1, R * 0.057), alpha=alpha)

    elif expr == "surprised":
        draw_oval(ctx, mx, mouth_y + mh * 0.15, mw * 0.43, mh * 0.66, 0.0, "#6E2B2E", INK, max(3.1, R * 0.057), alpha=alpha)

    elif expr in ("pain", "worried"):
        def _strain_m():
            ctx.move_to(mx - mw * 0.93, mouth_y + mh * 0.44)
            ctx.curve_to(mx - mw * 0.49, mouth_y - mh * 0.84, mx + mw * 0.64, mouth_y - mh * 0.74, mx + mw * 0.93, mouth_y + mh * 0.39)
            ctx.curve_to(mx + mw * 0.43, mouth_y + mh * 0.94, mx - mw * 0.43, mouth_y + mh * 0.94, mx - mw * 0.93, mouth_y + mh * 0.44)
            ctx.close_path()

        _strain_m()
        ctx.save()
        ctx.clip()
        ctx.rectangle(mx - mw * 1.5, mouth_y - mh * 1.5, mw * 3.0, mh * 3.0)
        stroke_and_fill(ctx, "#101216", None, 0, alpha=alpha)
        draw_oval(ctx, mx - mw * 0.22, mouth_y + mh * 0.44, mw * 0.51, mh * 0.41, 0.0, "#F497A9", None, 0, alpha=alpha)
        ctx.restore()
        _strain_m()
        stroke_and_fill(ctx, None, INK, max(3.1, R * 0.057), alpha=alpha)

    elif expr == "determined":
        ctx.move_to(mx - mw * 0.68, mouth_y + mh * 0.06)
        ctx.curve_to(mx - mw * 0.15, mouth_y - mh * 0.08, mx + mw * 0.15, mouth_y - mh * 0.08, mx + mw * 0.68, mouth_y + mh * 0.06)
        stroke_and_fill(ctx, None, INK, max(3.2, R * 0.058), alpha=alpha)

    else:  # neutral / gentle smile
        ctx.move_to(mx - mw * 0.62, mouth_y - mh * 0.02)
        ctx.curve_to(mx - mw * 0.20, mouth_y + mh * 0.24, mx + mw * 0.20, mouth_y + mh * 0.24, mx + mw * 0.62, mouth_y - mh * 0.02)
        stroke_and_fill(ctx, None, INK, max(3.1, R * 0.056), alpha=alpha)

    # 2b. MUSTACHE OVER UPPER LIP (for mustache, bushy_mustache, goatee, full_beard)
    if facial_hair in ("mustache", "bushy_mustache", "goatee", "full_beard"):
        my_m = mouth_y - mh * 0.64
        is_bushy = (facial_hair == "bushy_mustache")
        mw_m = mw * (1.42 if is_bushy else (0.95 if facial_hair == "goatee" else 1.18))
        mh_m = R * (0.145 if is_bushy else 0.085)
        ctx.move_to(mx, my_m - mh_m * 0.45)
        ctx.curve_to(mx + mw_m * 0.35, my_m - mh_m * 0.90, mx + mw_m * 0.95, my_m - mh_m * 0.15, mx + mw_m, my_m + mh_m * 0.55)
        ctx.curve_to(mx + mw_m * 0.65, my_m + mh_m * 0.95, mx + mw_m * 0.20, my_m + mh_m * 0.42, mx, my_m + mh_m * 0.24)
        ctx.curve_to(mx - mw_m * 0.20, my_m + mh_m * 0.42, mx - mw_m * 0.65, my_m + mh_m * 0.95, mx - mw_m, my_m + mh_m * 0.55)
        ctx.curve_to(mx - mw_m * 0.95, my_m - mh_m * 0.15, mx - mw_m * 0.35, my_m - mh_m * 0.90, mx, my_m - mh_m * 0.45)
        ctx.close_path()
        stroke_and_fill(ctx, fh_base, INK, 2.8 if is_bushy else 2.4, alpha=alpha)
        if is_bushy:
            ctx.save()
            ctx.set_source_rgba(*fh_hi, 0.72 * alpha)
            ctx.set_line_width(2.4)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(mx - mw_m * 0.45, my_m - mh_m * 0.22)
            ctx.curve_to(mx - mw_m * 0.15, my_m - mh_m * 0.38, mx + mw_m * 0.15, my_m - mh_m * 0.38, mx + mw_m * 0.45, my_m - mh_m * 0.22)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()


# ------------------------------------------------------------------------------
# Optional 3D-Consistent Hat, Head & Neck Accessory Systems
# ------------------------------------------------------------------------------

def draw_hat(ctx, head_yaw_rad, R=64.0, hat="fedora", hat_color="#4E4239", alpha=1.0):
    if not hat:
        return
    s = math.sin(head_yaw_rad)
    c = math.cos(head_yaw_rad)
    base = ensure_non_black(hat_color, min_luma=0.14, fallback="#5A4B40")
    band = adjust_rgb(base, 0.62)
    hi = adjust_rgb(base, 1.25)
    ctx.save()
    ctx.translate(0.0, -R * 0.78)

    if hat == "fedora":
        draw_oval(ctx, s * 6.0, 6.0, R * 1.18, R * 0.22, 0.0, base, INK, 4.0, alpha=alpha)
        ctx.move_to(-R * 0.72, 4.0)
        ctx.curve_to(-R * 0.66, -R * 0.62, -R * 0.25, -R * 0.72, 0.0, -R * 0.56)
        ctx.curve_to(R * 0.25, -R * 0.72, R * 0.66, -R * 0.62, R * 0.72, 4.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.rectangle(-R * 0.68, -R * 0.14, R * 1.36, R * 0.16)
        stroke_and_fill(ctx, band, INK, 2.2, alpha=alpha)

    elif hat == "cap":
        ctx.arc(0.0, 14.0, R * 0.90, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        draw_oval(ctx, -R * 0.24, -R * 0.42, R * 0.26, R * 0.10, -0.35, hi, None, 0.0, alpha=0.42 * alpha)
        draw_oval(ctx, 0.0, -R * 0.78, R * 0.08, R * 0.06, 0.0, band, INK, 2.2, alpha=alpha)
        if c >= -0.25:
            draw_oval(ctx, s * R * 0.58, 13.0, R * (0.58 + 0.30 * abs(s)), R * 0.16, 0.0, band, INK, 3.6, alpha=alpha)
        else:
            # Back snapback strap
            draw_oval(ctx, -s * R * 0.32, 8.0, R * 0.28, R * 0.10, 0.0, band, INK, 2.6, alpha=alpha)

    elif hat == "beret":
        ctx.save()
        ctx.rotate(math.radians(-10.0 * (1 if s >= 0 else -1)))
        draw_oval(ctx, -s * 8.0, -2.0, R * 1.04, R * 0.36, 0.0, base, INK, 4.0, alpha=alpha)
        draw_oval(ctx, -s * 8.0 - R * 0.22, -12.0, R * 0.42, R * 0.14, -0.15, hi, None, 0.0, alpha=0.38 * alpha)
        ctx.move_to(0.0, -R * 0.36)
        ctx.line_to(2.0, -R * 0.54)
        stroke_and_fill(ctx, None, INK, 4.0, alpha=alpha)
        ctx.restore()

    elif hat == "beanie":
        ctx.arc(0.0, 14.0, R * 0.92, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        draw_oval(ctx, 0.0, -R * 0.80, R * 0.20, R * 0.18, 0.0, hi, INK, 3.4, alpha=alpha)
        # Ribbed cuff across brow
        ctx.move_to(-R * 0.96, 6.0)
        ctx.curve_to(-R * 0.4, 14.0, R * 0.4, 14.0, R * 0.96, 6.0)
        ctx.line_to(R * 0.98, 22.0)
        ctx.curve_to(R * 0.4, 29.0, -R * 0.4, 29.0, -R * 0.98, 22.0)
        ctx.close_path()
        stroke_and_fill(ctx, band, INK, 3.8, alpha=alpha)
        ctx.save()
        ctx.set_source_rgba(*INK, 0.45 * alpha)
        ctx.set_line_width(2.2)
        for rx_k in (-0.65, -0.32, 0.0, 0.32, 0.65):
            kx = R * rx_k + s * 6.0
            if abs(kx) < R * 0.88:
                ctx.move_to(kx, 10.0)
                ctx.line_to(kx, 24.0)
                ctx.stroke()
                ctx.new_path()
        ctx.restore()

    elif hat == "top_hat":
        draw_oval(ctx, s * 4.0, 8.0, R * 1.14, R * 0.21, 0.0, band, INK, 4.0, alpha=alpha)
        ctx.move_to(-R * 0.66, 6.0)
        ctx.line_to(-R * 0.74, -R * 0.98)
        ctx.curve_to(-R * 0.35, -R * 1.06, R * 0.35, -R * 1.06, R * 0.74, -R * 0.98)
        ctx.line_to(R * 0.66, 6.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.rectangle(-R * 0.67, -R * 0.16, R * 1.34, R * 0.20)
        stroke_and_fill(ctx, "#B54132", INK, 2.6, alpha=alpha)
        ctx.save()
        ctx.set_source_rgba(*hi, 0.48 * alpha)
        ctx.set_line_width(7.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.move_to(-R * 0.36, -R * 0.26)
        ctx.line_to(-R * 0.40, -R * 0.86)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()

    elif hat == "bucket":
        ctx.move_to(-R * 0.72, 2.0)
        ctx.line_to(-R * 0.60, -R * 0.56)
        ctx.curve_to(-R * 0.25, -R * 0.64, R * 0.25, -R * 0.64, R * 0.60, -R * 0.56)
        ctx.line_to(R * 0.72, 2.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        # Sloped downward brim
        ctx.move_to(-R * 0.74, -R * 0.02)
        ctx.line_to(-R * 1.14, 18.0)
        ctx.curve_to(-R * 0.55, 32.0, R * 0.55, 32.0, R * 1.14, 18.0)
        ctx.line_to(R * 0.74, -R * 0.02)
        ctx.curve_to(R * 0.35, 10.0, -R * 0.35, 10.0, -R * 0.74, -R * 0.02)
        ctx.close_path()
        stroke_and_fill(ctx, band, INK, 3.8, alpha=alpha)

    elif hat == "cowboy":
        # Crown
        ctx.move_to(-R * 0.70, 6.0)
        ctx.curve_to(-R * 0.65, -R * 0.62, -R * 0.28, -R * 0.78, 0.0, -R * 0.58)
        ctx.curve_to(R * 0.28, -R * 0.78, R * 0.65, -R * 0.62, R * 0.70, 6.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.rectangle(-R * 0.68, -R * 0.12, R * 1.36, R * 0.16)
        stroke_and_fill(ctx, "#3E2A1F", INK, 2.4, alpha=alpha)
        # Wide upturned side brim
        ctx.move_to(-R * 1.38, -R * 0.06)
        ctx.curve_to(-R * 0.92, 22.0, R * 0.92, 22.0, R * 1.38, -R * 0.06)
        ctx.curve_to(R * 1.24, 28.0, R * 0.58, 30.0, 0.0, 22.0)
        ctx.curve_to(-R * 0.58, 30.0, -R * 1.24, 28.0, -R * 1.38, -R * 0.06)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)

    elif hat == "sun_hat":
        # Wide wavy summer brim behind/over crown
        ctx.move_to(-R * 1.56, 16.0)
        ctx.curve_to(-R * 1.15, -4.0, R * 1.15, -4.0, R * 1.56, 16.0)
        ctx.curve_to(R * 1.05, 34.0, R * 0.42, 16.0, 0.0, 22.0)
        ctx.curve_to(-R * 0.42, 16.0, -R * 1.05, 34.0, -R * 1.56, 16.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.arc(0.0, 10.0, R * 0.72, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, hi, INK, 3.8, alpha=alpha)
        ctx.rectangle(-R * 0.70, -R * 0.06, R * 1.40, R * 0.16)
        stroke_and_fill(ctx, "#D95D52", INK, 2.4, alpha=alpha)

    elif hat == "cloche":
        ctx.move_to(-R * 0.96, 18.0)
        ctx.curve_to(-R * 0.98, -R * 0.52, -R * 0.50, -R * 0.78, 0.0, -R * 0.78)
        ctx.curve_to(R * 0.50, -R * 0.78, R * 0.98, -R * 0.52, R * 0.96, 18.0)
        ctx.curve_to(R * 0.48, 8.0, -R * 0.48, 8.0, -R * 0.96, 18.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.move_to(-R * 0.92, 4.0)
        ctx.curve_to(-R * 0.45, -4.0, R * 0.45, -4.0, R * 0.92, 4.0)
        ctx.line_to(R * 0.94, 14.0)
        ctx.curve_to(R * 0.45, 6.0, -R * 0.45, 6.0, -R * 0.94, 14.0)
        ctx.close_path()
        stroke_and_fill(ctx, band, INK, 2.4, alpha=alpha)
        draw_oval(ctx, R * 0.62, 6.0, 9.0, 9.0, 0.0, GOLD_ACC, INK, 2.0, alpha=alpha)

    elif hat == "bowler":
        ctx.arc(0.0, 8.0, R * 0.76, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        ctx.rectangle(-R * 0.74, -R * 0.06, R * 1.48, R * 0.15)
        stroke_and_fill(ctx, band, INK, 2.2, alpha=alpha)
        draw_oval(ctx, s * 4.0, 8.0, R * 1.04, R * 0.18, 0.0, base, INK, 3.8, alpha=alpha)

    elif hat == "graduation":
        # Skullcap
        ctx.arc(0.0, 12.0, R * 0.84, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 3.8, alpha=alpha)
        # Flat square mortarboard diamond
        ctx.move_to(0.0, -R * 0.62)
        ctx.line_to(R * 1.24, -R * 0.34)
        ctx.line_to(0.0, -R * 0.08)
        ctx.line_to(-R * 1.24, -R * 0.34)
        ctx.close_path()
        stroke_and_fill(ctx, band, INK, 4.0, alpha=alpha)
        # Gold tassel
        t_side = -1.0 if s >= 0 else 1.0
        ctx.move_to(0.0, -R * 0.36)
        ctx.line_to(t_side * R * 1.05, -R * 0.24)
        ctx.line_to(t_side * R * 1.08, R * 0.16)
        stroke_and_fill(ctx, None, GOLD_ACC, 4.2, alpha=alpha)
        draw_oval(ctx, t_side * R * 1.08, R * 0.22, 6.0, 10.0, 0.0, GOLD_ACC, INK, 2.0, alpha=alpha)
        draw_oval(ctx, 0.0, -R * 0.36, 6.5, 4.5, 0.0, GOLD_ACC, INK, 2.0, alpha=alpha)

    elif hat in ("hardhat", "helmet"):
        ctx.arc(0.0, 14.0, R * 0.94, math.pi, 2.0 * math.pi)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        # Raised crest ridge
        ctx.move_to(-R * 0.14, 4.0)
        ctx.curve_to(-R * 0.16, -R * 0.82, R * 0.16, -R * 0.82, R * 0.14, 4.0)
        ctx.close_path()
        stroke_and_fill(ctx, hi, INK, 2.6, alpha=alpha)
        draw_oval(ctx, s * R * 0.45, 14.0, R * (0.76 + 0.18 * abs(s)), R * 0.16, 0.0, band, INK, 3.6, alpha=alpha)

    elif hat in ("flat_cap", "newsboy"):
        # Sloped sleek cap crown
        fdir = 1.0 if s >= 0 else -1.0
        ctx.move_to(-R * 0.94, 14.0)
        ctx.curve_to(-R * 0.88, -R * 0.56, R * 0.88, -R * 0.56, R * 0.94, 14.0)
        ctx.close_path()
        stroke_and_fill(ctx, base, INK, 4.0, alpha=alpha)
        draw_oval(ctx, s * R * 0.52, 13.0, R * (0.48 + 0.28 * abs(s)), R * 0.14, 0.0, band, INK, 3.4, alpha=alpha)
        draw_oval(ctx, -fdir * R * 0.18, -R * 0.28, R * 0.32, R * 0.10, -0.15 * fdir, hi, None, 0.0, alpha=0.38 * alpha)

    elif hat in ("headband", "ribbon"):
        ctx.save()
        ctx.set_source_rgba(*base, alpha)
        ctx.set_line_width(11.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(0.0, R * 0.78, R * 1.01, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()
        ctx.new_path()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(3.4)
        ctx.arc(0.0, R * 0.78, R * 1.09, math.pi * 1.15, math.pi * 1.85)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()
        # Side ribbon knot
        bx_r = (1.0 if s <= 0 else -1.0) * R * 0.55
        draw_oval(ctx, bx_r - 9.0, -R * 0.10, 10.0, 6.5, -0.35, band, INK, 2.4, alpha=alpha)
        draw_oval(ctx, bx_r + 9.0, -R * 0.10, 10.0, 6.5, 0.35, band, INK, 2.4, alpha=alpha)
        draw_oval(ctx, bx_r, -R * 0.09, 5.5, 5.5, 0.0, hi, INK, 2.2, alpha=alpha)

    ctx.restore()


def draw_head_accessory(ctx, head_yaw_rad, R=64.0, head_accessory=None, accessory_color="#3E4B5B", alpha=1.0):
    """Draw non-hat head accessories (headphones, forehead goggles, bow, earrings) 3D-projected on head."""
    if not head_accessory:
        return
    s = math.sin(head_yaw_rad)
    c = math.cos(head_yaw_rad)
    base = ensure_non_black(accessory_color, min_luma=0.14, fallback="#4A5A6E")
    hi = adjust_rgb(base, 1.28)

    if head_accessory == "headphones":
        # Arched headband over crown
        ctx.save()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(14.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(0.0, 0.0, R * 1.08, math.pi * 1.06, math.pi * 1.94)
        ctx.stroke()
        ctx.new_path()
        ctx.set_source_rgba(*base, alpha)
        ctx.set_line_width(8.5)
        ctx.arc(0.0, 0.0, R * 1.08, math.pi * 1.07, math.pi * 1.93)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()
        for side in (-1, 1):
            ea = head_yaw_rad + side * (math.pi * 0.5)
            ec = math.cos(ea)
            if ec > -0.25:
                ex = R * 1.04 * math.sin(ea)
                rx_c = max(9.0, 20.0 * abs(ec) + 8.0)
                draw_oval(ctx, ex, R * 0.04, rx_c, R * 0.34, 0.0, base, INK, 3.8, alpha=alpha)
                draw_oval(ctx, ex + math.sin(ea) * 3.0, R * 0.04, rx_c * 0.56, R * 0.21, 0.0, hi, INK, 2.2, alpha=alpha)

    elif head_accessory == "goggles_forehead":
        ctx.save()
        ctx.translate(0.0, -R * 0.58)
        # Strap
        ctx.move_to(-R * 1.05, 0.0)
        ctx.line_to(R * 1.05, 0.0)
        stroke_and_fill(ctx, None, "#4E3A2A", 7.0, alpha=alpha)
        for side in (-1, 1):
            ea = head_yaw_rad + side * math.radians(22.0)
            ec = math.cos(ea)
            if ec > 0.14:
                gx = R * 0.85 * math.sin(ea)
                grx = R * 0.24 * max(0.35, ec)
                draw_oval(ctx, gx, 0.0, grx, R * 0.21, 0.0, "#7CE0F5", "#B88435", 4.2, alpha=alpha)
                draw_oval(ctx, gx, 0.0, grx, R * 0.21, 0.0, None, INK, 2.4, alpha=alpha)
                draw_oval(ctx, gx - grx * 0.26, -R * 0.05, grx * 0.24, R * 0.06, -0.35, "#FFFFFF", None, 0.0, alpha=0.80 * alpha)
        ctx.restore()

    elif head_accessory == "bow":
        bx = (1.0 if s <= 0 else -1.0) * R * 0.62
        by = -R * 0.86
        draw_oval(ctx, bx - 11.0, by, 12.0, 8.0, -0.35, base, INK, 2.8, alpha=alpha)
        draw_oval(ctx, bx + 11.0, by, 12.0, 8.0, 0.35, base, INK, 2.8, alpha=alpha)
        draw_oval(ctx, bx, by + 1.0, 6.0, 6.0, 0.0, hi, INK, 2.4, alpha=alpha)

    elif head_accessory == "earrings":
        for side in (-1, 1):
            ea = head_yaw_rad + side * (math.pi * 0.5)
            if math.cos(ea) > -0.15:
                ex = R * 1.04 * math.sin(ea)
                draw_oval(ctx, ex, R * 0.30, 5.5, 7.5, 0.0, GOLD_ACC, INK, 2.2, alpha=alpha)


def draw_neck_accessory(ctx, yaw_rad, top_w, torso_h, gender="male", neck_accessory=None, neck_color="#C93B2B", alpha=1.0):
    """Draw 3D-projected neck accessories (bowtie, scarf, stethoscope, lanyard, necklace, bandana)."""
    if not neck_accessory:
        return
    s = math.sin(yaw_rad)
    c = math.cos(yaw_rad)
    abs_c = abs(c)
    w_scale = max(0.24, abs_c)
    cx = top_w * 0.88 * s
    col = ensure_non_black(neck_color, min_luma=0.14, fallback="#C93B2B")
    col_d = adjust_rgb(col, 0.72)

    if neck_accessory == "bowtie" and c > -0.15:
        bw = max(8.0, 18.0 * w_scale)
        by = 13.0
        for side in (-1, 1):
            ctx.move_to(cx, by)
            ctx.line_to(cx + side * bw, by - 9.5)
            ctx.curve_to(cx + side * bw * 1.15, by, cx + side * bw * 1.15, by + 3.0, cx + side * bw, by + 9.5)
            ctx.close_path()
            stroke_and_fill(ctx, col, INK, 2.6, alpha=alpha)
        draw_oval(ctx, cx, by, max(3.5, 5.2 * w_scale), 5.2, 0.0, col_d, INK, 2.4, alpha=alpha)

    elif neck_accessory == "scarf":
        # Trailing scarf end
        if c > -0.35:
            tx = cx + 10.0 * w_scale
            ctx.move_to(tx - 12.0 * w_scale, 10.0)
            ctx.line_to(tx + 13.0 * w_scale, 10.0)
            ctx.line_to(tx + 17.0 * w_scale, torso_h * 0.56)
            ctx.line_to(tx + 2.0 * w_scale, torso_h * 0.49)
            ctx.line_to(tx - 10.0 * w_scale, torso_h * 0.56)
            ctx.close_path()
            stroke_and_fill(ctx, col_d, INK, 3.2, alpha=alpha)
        # Wrapped collar loop
        ctx.move_to(-top_w * 0.92, -3.0)
        ctx.curve_to(-top_w * 0.4, 8.0, top_w * 0.4, 8.0, top_w * 0.92, -3.0)
        ctx.curve_to(top_w * 1.05, 16.0, top_w * 0.98, 28.0, top_w * 0.80, 29.0)
        ctx.curve_to(top_w * 0.3, 35.0, -top_w * 0.3, 35.0, -top_w * 0.80, 29.0)
        ctx.curve_to(-top_w * 0.98, 28.0, -top_w * 1.05, 16.0, -top_w * 0.92, -3.0)
        ctx.close_path()
        stroke_and_fill(ctx, col, INK, 3.4, alpha=alpha)

    elif neck_accessory == "stethoscope":
        # Tubing draped over shoulders
        ctx.save()
        ctx.set_source_rgba(*INK, alpha)
        ctx.set_line_width(7.2)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        if c > -0.25:
            ctx.move_to(cx - 24.0 * w_scale, -2.0)
            ctx.curve_to(cx - 26.0 * w_scale, torso_h * 0.36, cx - 12.0 * w_scale, torso_h * 0.52, cx, torso_h * 0.54)
            ctx.curve_to(cx + 12.0 * w_scale, torso_h * 0.52, cx + 26.0 * w_scale, torso_h * 0.36, cx + 24.0 * w_scale, -2.0)
            ctx.stroke()
            ctx.new_path()
            # Hanging chestpiece tube
            ctx.move_to(cx, torso_h * 0.54)
            ctx.curve_to(cx + 10.0 * w_scale, torso_h * 0.68, cx + 16.0 * w_scale, torso_h * 0.72, cx + 18.0 * w_scale, torso_h * 0.76)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()
            draw_oval(ctx, cx + 18.0 * w_scale, torso_h * 0.78, 9.5, 9.5, 0.0, "#C9D3DE", INK, 2.8, alpha=alpha)
            draw_oval(ctx, cx + 18.0 * w_scale, torso_h * 0.78, 4.5, 4.5, 0.0, "#758596", None, 0.0, alpha=alpha)
        else:
            ctx.move_to(-top_w * 0.52, 2.0)
            ctx.curve_to(-top_w * 0.2, 16.0, top_w * 0.2, 16.0, top_w * 0.52, 2.0)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()

    elif neck_accessory == "lanyard" and c > -0.20:
        ctx.move_to(cx - 18.0 * w_scale, -2.0)
        ctx.line_to(cx, torso_h * 0.40)
        ctx.line_to(cx + 18.0 * w_scale, -2.0)
        stroke_and_fill(ctx, None, col, 3.6, alpha=alpha)
        bw_l = max(10.0, 17.0 * w_scale)
        bh_l = 23.0
        ctx.rectangle(cx - bw_l, torso_h * 0.40, bw_l * 2.0, bh_l)
        stroke_and_fill(ctx, "#FFFFFF", INK, 2.4, alpha=alpha)
        ctx.rectangle(cx - bw_l * 0.72, torso_h * 0.40 + 4.5, bw_l * 1.44, 5.0)
        stroke_and_fill(ctx, col, None, 0.0, alpha=alpha)

    elif neck_accessory in ("necklace", "pearl_necklace") and c > -0.15:
        n_pearls = 7
        for i in range(n_pearls):
            u = (i / (n_pearls - 1)) * 2.0 - 1.0
            px = cx + u * 22.0 * w_scale
            py = 8.0 + (1.0 - u * u) * 12.0
            draw_oval(ctx, px, py, 3.8, 3.8, 0.0, "#FFF9EE" if neck_accessory == "pearl_necklace" else GOLD_ACC, INK, 1.5, alpha=alpha)

    elif neck_accessory == "bandana" and c > -0.25:
        bw_b = max(14.0, 29.0 * w_scale)
        ctx.move_to(cx - bw_b, 0.0)
        ctx.line_to(cx + bw_b, 0.0)
        ctx.line_to(cx, 38.0)
        ctx.close_path()
        stroke_and_fill(ctx, col, INK, 3.0, alpha=alpha)
        draw_oval(ctx, cx, 7.0, max(4.0, 6.0 * w_scale), 5.0, 0.0, col_d, INK, 2.0, alpha=alpha)


# ------------------------------------------------------------------------------
# MALE Head & 3-Tone Integrated Hair (100% Identical Baseline + Diverse Hairstyles)
# ------------------------------------------------------------------------------

def draw_male_long_hair_behind_torso(ctx, head_yaw_rad, R=64.0, hair_color=None, sway=0.0, alpha=1.0, character_id=None, allow_vivid_hair=False):
    """Shoulder-length back drape for male `hair_style='long_male'`."""
    s = math.sin(head_yaw_rad)
    hair_base, hair_dark, _ = derive_hair_palette(hair_color, "male", character_id=character_id, allow_vivid_hair=allow_vivid_hair)
    rx, ry = R * 1.035, R * 0.985
    bot_y = R * 1.46
    w_bot = rx * 1.06
    ctx.new_path()
    ctx.move_to(0.0, -ry * 0.94)
    ctx.curve_to(rx * 0.78, -ry * 0.94, rx * 1.05, -ry * 0.30, rx * 1.02, ry * 0.40)
    ctx.curve_to(rx * 1.04, ry * 0.96, w_bot + sway * 0.6, bot_y - 12.0, w_bot * 0.94 + sway, bot_y)
    ctx.curve_to(w_bot * 0.45 + sway * 0.8, bot_y + 12.0, 0.0 + sway * 0.7, bot_y + 6.0, -w_bot * 0.45 + sway * 0.8, bot_y + 12.0)
    ctx.curve_to(-w_bot * 0.94 + sway, bot_y, -w_bot - sway * 0.6, bot_y - 12.0, -rx * 1.02, ry * 0.40)
    ctx.curve_to(-rx * 1.05, -ry * 0.30, -rx * 0.78, -ry * 0.94, 0.0, -ry * 0.94)
    ctx.close_path()
    ctx.save()
    ctx.clip_preserve()
    stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
    draw_oval(ctx, -s * R * 0.14, ry * 0.85, rx * 0.85, ry * 0.65, 0.0, hair_dark, None, 0.0, alpha=0.45 * alpha)
    ctx.restore()
    stroke_and_fill(ctx, None, INK, 4.4, alpha=alpha)


def draw_male_head_and_hair(
    ctx,
    head_yaw_rad,
    R=64.0,
    hair_color=None,
    hair_style=None,
    expr="happy",
    sweat=False,
    blush=True,
    t=0.0,
    talk=0.0,
    blink_phase=0.0,
    glasses=None,
    facial_hair=None,
    facial_hair_color=None,
    eyebrow_style=None,
    age_lines=False,
    hat=None,
    hat_color="#4E4239",
    head_accessory=None,
    accessory_color="#3E4B5B",
    sway=0.0,
    alpha=1.0,
    character_id=None,
    allow_vivid_hair=False,
):
    s = math.sin(head_yaw_rad)
    c = math.cos(head_yaw_rad)
    abs_s = abs(s)
    hs = (hair_style or "classic").strip().lower()
    hair_base, hair_dark, hair_hi = derive_hair_palette(hair_color, "male", character_id=character_id, allow_vivid_hair=allow_vivid_hair)
    rx_h, ry_h = R * 1.035, R * 0.985

    def trace_head_oval():
        ctx.save()
        ctx.scale(rx_h, ry_h)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()

    # For angled long_male hair, draw the back shoulder drape behind the head oval
    if hs == "long_male" and c > -0.45 and abs_s > 0.25:
        f = 1.0 if s >= 0 else -1.0
        bot_y = R * 1.44
        ctx.new_path()
        ctx.move_to(0.0, -ry_h * 0.95)
        ctx.curve_to(-f * rx_h * 0.85, -ry_h * 0.92, -f * rx_h * 1.12, -ry_h * 0.10, -f * rx_h * 1.04 + sway * 0.4, ry_h * 0.85)
        ctx.curve_to(-f * rx_h * 1.08 + sway * 0.7, bot_y - 16.0, -f * rx_h * 0.92 + sway, bot_y, -f * rx_h * 0.65 + sway, bot_y + 4.0)
        ctx.curve_to(-f * rx_h * 0.25 + sway * 0.6, bot_y + 10.0, f * rx_h * 0.05, ry_h * 1.05, f * rx_h * 0.05, ry_h * 0.50)
        ctx.close_path()
        stroke_and_fill(ctx, hair_base, INK, 4.4, alpha=alpha)

    trace_head_oval()
    stroke_and_fill(ctx, "#FFFFFF", None, 0, alpha=alpha)

    ctx.save()
    trace_head_oval()
    ctx.clip()

    # Soft cool-gray cel-shading crescent
    ctx.save()
    ctx.arc(R * 0.16, R * 0.14, R * 1.04, 0, 2 * math.pi)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.arc(-R * 0.14, -R * 0.14, R * 0.98, 0, 2 * math.pi)
    ctx.set_source_rgba(*hex_rgb("#D9E2EC"), 0.55 * alpha)
    ctx.fill()
    ctx.restore()

    # Subtle glossy scalp highlight for bald / bald_fringe / receding / buzz
    if hs in ("bald", "bald_fringe"):
        ctx.save()
        ctx.set_source_rgba(1.0, 1.0, 1.0, 0.90 * alpha)
        ctx.set_line_width(8.5)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(-R * 0.10, -R * 0.12, R * 0.66, -math.pi * 0.78, -math.pi * 0.52)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()

    # Integrated 360° male hair inside head oval
    draw_inner_hair = (hs != "bald")
    if draw_inner_hair:
        ctx.new_path()
        if hs == "bald_fringe":
            if c >= 0.35:
                # Only side-temple fringes on front views; smooth bald crown!
                for side_t in (-1.0, 1.0):
                    vis = max(0.25, 1.0 - side_t * s * 0.35)
                    tx = side_t * rx_h * (0.76 + 0.08 * (1.0 - vis))
                    ctx.move_to(side_t * (R + 14), -R * 0.24)
                    ctx.curve_to(tx, -R * 0.20, tx - side_t * R * 0.04, R * 0.08, side_t * (R + 14), R * 0.20)
                    ctx.close_path()
            elif c <= -0.35:
                # Natural U-shaped horseshoe hair fringe wrapping lower back of head up toward temples
                top_mid = R * 0.06
                top_side = -R * 0.14
                nape_y = R * 0.52
                ctx.move_to(-R - 12, top_side)
                ctx.curve_to(-R * 0.45, top_mid, R * 0.45, top_mid, R + 12, top_side)
                ctx.line_to(R + 12, nape_y)
                ctx.curve_to(R * 0.50, nape_y + R * 0.14, -R * 0.50, nape_y + R * 0.14, -R - 12, nape_y)
                ctx.close_path()
            else:
                # Side/profile horseshoe wrapping from temple behind ear to nape
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.06 + R * 0.48 * (-c))
                nape_y = R * 0.48
                ctx.move_to(-facing * (R + 12), -R * 0.14)
                ctx.curve_to(-facing * R * 0.35, -R * 0.08, split_x + facing * R * 0.12, -R * 0.20, split_x + facing * R * 0.04, -R * 0.02)
                ctx.curve_to(split_x - facing * R * 0.06, R * 0.18, split_x - facing * R * 0.10, nape_y, -facing * R * 0.35, nape_y + R * 0.04)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.04)
                ctx.close_path()
        elif hs == "einstein":
            hair_front_y = -R * 0.56
            if c >= 0.35:
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, -R * 0.18)
                ctx.curve_to(R * 0.65, hair_front_y + R * 0.08, R * 0.25, hair_front_y - R * 0.06, 0.0, hair_front_y + R * 0.04)
                ctx.curve_to(-R * 0.25, hair_front_y - R * 0.06, -R * 0.65, hair_front_y + R * 0.08, -R - 12, -R * 0.18)
                ctx.close_path()
            elif c <= -0.35:
                nape_y = R * 0.48
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, nape_y - R * 0.08)
                ctx.curve_to(R * 0.50, nape_y + R * 0.08, -R * 0.50, nape_y + R * 0.08, -R - 12, nape_y - R * 0.08)
                ctx.close_path()
            else:
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.14 + R * 0.52 * (-c))
                nape_y = R * 0.48
                ctx.move_to(-facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R * 0.50)
                ctx.curve_to(facing * R * 0.45, -R * 0.42, split_x + facing * R * 0.12, -R * 0.32, split_x, -R * 0.04)
                ctx.curve_to(split_x - facing * R * 0.08, R * 0.20, split_x - facing * R * 0.14, nape_y, -facing * R * 0.36, nape_y + R * 0.04)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.06)
                ctx.close_path()
        elif hs == "receding":
            hair_front_y = -R * 0.58
            if c >= 0.35:
                peak_x = R * 0.65 * s
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, -R * 0.22)
                ctx.curve_to(R * 0.62, hair_front_y - R * 0.08, peak_x + R * 0.25, hair_front_y + R * 0.12, peak_x, hair_front_y + R * 0.19)
                ctx.curve_to(peak_x - R * 0.25, hair_front_y + R * 0.12, -R * 0.62, hair_front_y - R * 0.08, -R - 12, -R * 0.22)
                ctx.close_path()
            elif c <= -0.35:
                nape_y = R * 0.43
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, nape_y - R * 0.10)
                ctx.curve_to(R * 0.55, nape_y + R * 0.06, -R * 0.55, nape_y + R * 0.06, -R - 12, nape_y - R * 0.10)
                ctx.close_path()
            else:
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.18 + R * 0.52 * (-c))
                nape_y = R * 0.43
                ctx.move_to(-facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R * 0.48)
                ctx.curve_to(facing * R * 0.48, -R * 0.52, split_x + facing * R * 0.10, -R * 0.34, split_x, -R * 0.06)
                ctx.curve_to(split_x - facing * R * 0.06, R * 0.18, split_x - facing * R * 0.10, nape_y, -facing * R * 0.34, nape_y + R * 0.02)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.06)
                ctx.close_path()
        elif hs == "buzz":
            hair_front_y = -R * 0.46
            if c >= 0.35:
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, -R * 0.24)
                ctx.curve_to(R * 0.60, hair_front_y + R * 0.02, -R * 0.60, hair_front_y + R * 0.02, -R - 12, -R * 0.24)
                ctx.close_path()
            elif c <= -0.35:
                nape_y = R * 0.38
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, nape_y - R * 0.12)
                ctx.curve_to(R * 0.55, nape_y + R * 0.04, -R * 0.55, nape_y + R * 0.04, -R - 12, nape_y - R * 0.12)
                ctx.close_path()
            else:
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.08 + R * 0.54 * (-c))
                nape_y = R * 0.38
                ctx.move_to(-facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R * 0.40)
                ctx.curve_to(facing * R * 0.50, -R * 0.36, split_x + facing * R * 0.16, -R * 0.26, split_x + facing * R * 0.05, -R * 0.04)
                ctx.curve_to(split_x - facing * R * 0.05, R * 0.16, split_x - facing * R * 0.10, nape_y, -facing * R * 0.34, nape_y + R * 0.02)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.06)
                ctx.close_path()
        elif hs == "curly":
            hair_front_y = -R * 0.36
            if c >= 0.35:
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, -R * 0.12)
                ctx.curve_to(R * 0.72, hair_front_y + R * 0.18, R * 0.38, hair_front_y + R * 0.18, R * 0.26, hair_front_y + R * 0.04)
                ctx.curve_to(R * 0.10, hair_front_y + R * 0.22, -R * 0.16, hair_front_y + R * 0.22, -R * 0.28, hair_front_y + R * 0.04)
                ctx.curve_to(-R * 0.44, hair_front_y + R * 0.20, -R * 0.76, hair_front_y + R * 0.16, -R - 12, -R * 0.12)
                ctx.close_path()
            elif c <= -0.35:
                nape_y = R * 0.48
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, nape_y - R * 0.08)
                ctx.curve_to(R * 0.55, nape_y + R * 0.10, -R * 0.55, nape_y + R * 0.10, -R - 12, nape_y - R * 0.08)
                ctx.close_path()
            else:
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.08 + R * 0.54 * (-c))
                nape_y = R * 0.48
                ctx.move_to(-facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R * 0.32)
                ctx.curve_to(facing * R * 0.55, -R * 0.20, split_x + facing * R * 0.18, -R * 0.16, split_x + facing * R * 0.04, -R * 0.02)
                ctx.curve_to(split_x - facing * R * 0.06, R * 0.22, split_x - facing * R * 0.12, nape_y, -facing * R * 0.35, nape_y + R * 0.04)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.06)
                ctx.close_path()
        else:
            # Classic, slick_back, side_part, spiky, pompadour, long_male
            hair_front_y = -R * (0.48 if hs in ("slick_back", "pompadour") else (0.34 if hs == "spiky" else 0.40))
            if c >= 0.35:
                part_x = -R * (0.42 if hs == "side_part" else 0.24) * c + R * 0.72 * s
                right_drop = -R * 0.15 + max(0.0, -s) * R * 0.52
                left_drop = -R * 0.15 + max(0.0, s) * R * 0.52
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                ctx.line_to(R + 12, right_drop)
                if hs in ("slick_back", "pompadour"):
                    ctx.curve_to(R * 0.62, hair_front_y + R * 0.06, -R * 0.62, hair_front_y + R * 0.06, -R - 12, left_drop)
                elif hs == "spiky":
                    ctx.line_to(R * 0.55, hair_front_y + R * 0.08)
                    ctx.line_to(R * 0.32, hair_front_y - R * 0.12)
                    ctx.line_to(R * 0.10, hair_front_y + R * 0.14)
                    ctx.line_to(-R * 0.12, hair_front_y - R * 0.10)
                    ctx.line_to(-R * 0.34, hair_front_y + R * 0.14)
                    ctx.line_to(-R * 0.58, hair_front_y + R * 0.04)
                    ctx.line_to(-R - 12, left_drop)
                else:
                    ctx.curve_to(R * 0.60, right_drop - R * 0.11, part_x + R * 0.30, hair_front_y + R * 0.14, part_x, hair_front_y - R * 0.04)
                    ctx.line_to(part_x - R * 0.08 * c, hair_front_y + R * 0.10)
                    ctx.curve_to(part_x - R * 0.36, hair_front_y + R * 0.18, -R * 0.60, left_drop - R * 0.11, -R - 12, left_drop)
                ctx.close_path()
            elif c <= -0.35:
                nape_y = R * (0.95 if hs == "long_male" else 0.45)
                ctx.move_to(-R - 12, -R - 12)
                ctx.line_to(R + 12, -R - 12)
                if abs(s) < 0.12 or hs == "long_male":
                    ctx.line_to(R + 12, nape_y - R * 0.10)
                    ctx.curve_to(R * 0.55, nape_y + R * 0.06, -R * 0.55, nape_y + R * 0.06, -R - 12, nape_y - R * 0.10)
                elif s > 0:
                    cheek_x = R * 0.80 * s
                    ctx.line_to(R + 12, -R * 0.05)
                    ctx.curve_to(cheek_x + R * 0.16, R * 0.16, cheek_x - R * 0.04, nape_y, R * 0.12, nape_y + R * 0.02)
                    ctx.curve_to(-R * 0.45, nape_y + R * 0.06, -R * 0.85, nape_y - R * 0.04, -R - 12, nape_y - R * 0.10)
                else:
                    cheek_x = R * 0.80 * s
                    ctx.line_to(R + 12, nape_y - R * 0.10)
                    ctx.curve_to(R * 0.85, nape_y - R * 0.04, R * 0.45, nape_y + R * 0.06, -R * 0.12, nape_y + R * 0.02)
                    ctx.curve_to(cheek_x + R * 0.04, nape_y, cheek_x - R * 0.16, R * 0.16, -R - 12, -R * 0.05)
                ctx.close_path()
            else:
                facing = 1.0 if s >= 0 else -1.0
                split_x = facing * (-R * 0.08 + R * 0.56 * (-c))
                bang_y = -R * (0.42 if hs in ("slick_back", "pompadour") else 0.35)
                nape_y = R * 0.45
                ctx.move_to(-facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), -R - 12)
                ctx.line_to(facing * (R + 12), bang_y)
                ctx.curve_to(facing * R * 0.55, bang_y + R * 0.13, split_x + facing * R * 0.20, bang_y + R * 0.19, split_x + facing * R * 0.06, -R * 0.05)
                ctx.curve_to(split_x - facing * R * 0.05, R * 0.18, split_x - facing * R * 0.12, nape_y, -facing * R * 0.35, nape_y + R * 0.03)
                ctx.line_to(-facing * (R + 12), nape_y - R * 0.05)
                ctx.close_path()

        ctx.save()
        ctx.clip_preserve()
        stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
        ctx.arc(R * 0.45, R * 0.10, R * 0.95, 0, 2 * math.pi)
        stroke_and_fill(ctx, hair_dark, None, 0, alpha=0.45 * alpha)
        if hs not in ("bald_fringe", "buzz"):
            ctx.set_source_rgba(*hair_hi, 0.78 * alpha)
            ctx.set_line_width(9.5)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.arc(-R * 0.06, -R * 0.04, R * 0.70, -math.pi * 0.76, -math.pi * 0.40)
            ctx.stroke()
            ctx.new_path()
            if hs == "slick_back":
                ctx.set_line_width(4.0)
                ctx.arc(-R * 0.02, -R * 0.04, R * 0.84, -math.pi * 0.72, -math.pi * 0.32)
                ctx.stroke()
                ctx.new_path()
        ctx.restore()
        stroke_and_fill(ctx, None, INK, 4.0, alpha=alpha)

    draw_canonical_face(
        ctx,
        head_yaw_rad,
        R,
        gender="male",
        expr=expr,
        blush=blush,
        t=t,
        talk=talk,
        blink_phase=blink_phase,
        glasses=glasses,
        facial_hair=facial_hair,
        facial_hair_color=facial_hair_color,
        eyebrow_style=eyebrow_style,
        age_lines=age_lines,
        hair_palette=(hair_base, hair_dark, hair_hi),
        alpha=alpha,
    )
    ctx.restore()

    trace_head_oval()
    stroke_and_fill(ctx, None, INK, 5.2, alpha=alpha)

    # Pure back long_male shoulder drape drawn over back head/neck
    if hs == "long_male" and c <= -0.45:
        draw_male_long_hair_behind_torso(
            ctx, head_yaw_rad, R=R, hair_color=hair_color, sway=sway, alpha=alpha,
            character_id=character_id, allow_vivid_hair=allow_vivid_hair,
        )

    # Outer stylized hair silhouettes (tufts, Einstein halo, curls, spikes, pompadour, bald_fringe)
    keep_crown_hair = (not hat) or (hat in ("headband", "ribbon"))
    if keep_crown_hair:
        if hs == "einstein":
            # Iconic Einstein unified wild fluffy hair wings & tousled crown (no detached seam outlines!)
            wing_specs = [
                (-rx_h * 0.96, -R * 0.22, R * 0.35, R * 0.28, -0.35),
                (-rx_h * 1.05, R * 0.02, R * 0.33, R * 0.24, 0.20),
                (rx_h * 0.96, -R * 0.22, R * 0.35, R * 0.28, 0.35),
                (rx_h * 1.05, R * 0.02, R * 0.33, R * 0.24, -0.20),
                (-rx_h * 0.62, -ry_h * 0.76, R * 0.32, R * 0.23, -0.45),
                (rx_h * 0.62, -ry_h * 0.76, R * 0.32, R * 0.23, 0.45),
                (0.0, -ry_h * 0.92, R * 0.36, R * 0.23, 0.0),
            ]
            if c <= -0.20:
                wing_specs.extend([
                    (-rx_h * 0.85, R * 0.28, R * 0.30, R * 0.22, 0.3),
                    (rx_h * 0.85, R * 0.28, R * 0.30, R * 0.22, -0.3),
                ])
            # Pass 1: thick outer ink silhouettes
            for wx, wy, wrx, wry, wang in wing_specs:
                draw_oval(ctx, wx, wy, wrx + 4.0, wry + 4.0, wang, INK, None, 0.0, alpha=alpha)
            # Pass 2: unified cel-shaded hair base + sheen without internal cutting circles!
            for wx, wy, wrx, wry, wang in wing_specs:
                draw_oval(ctx, wx, wy, wrx, wry, wang, hair_base, None, 0.0, alpha=alpha)
                draw_oval(ctx, wx - wrx * 0.18, wy - wry * 0.22, wrx * 0.42, wry * 0.32, wang, hair_hi, None, 0.0, alpha=0.52 * alpha)
        elif hs == "bald_fringe":
            # Fluffy side temple tufts hugging the sides while keeping the crown 100% bald!
            for side_t in (-1.0, 1.0):
                if c > -0.35 and (side_t * s < 0.78):
                    tx = side_t * rx_h * 0.96
                    draw_oval(ctx, tx, -R * 0.06, R * 0.16, R * 0.15, side_t * 0.2, hair_base, INK, 3.4, alpha=alpha)
                    draw_oval(ctx, tx - side_t * R * 0.02, R * 0.10, R * 0.13, R * 0.12, -side_t * 0.1, hair_base, INK, 3.2, alpha=alpha)
        elif hs == "curly":
            # Organic cel-shaded curl puffs crowning the silhouette
            curls = [
                (-rx_h * 0.86, -ry_h * 0.45, R * 0.22),
                (-rx_h * 0.54, -ry_h * 0.86, R * 0.25),
                (-rx_h * 0.12, -ry_h * 1.00, R * 0.26),
                (rx_h * 0.34, -ry_h * 0.94, R * 0.25),
                (rx_h * 0.74, -ry_h * 0.62, R * 0.23),
            ]
            if c <= 0.15:
                curls.extend([
                    (-rx_h * 0.96, -ry_h * 0.05, R * 0.20),
                    (rx_h * 0.96, -ry_h * 0.05, R * 0.20),
                ])
            for cx_c, cy_c, cr_c in curls:
                draw_oval(ctx, cx_c, cy_c, cr_c + 3.6, cr_c * 0.88 + 3.6, 0.0, INK, None, 0.0, alpha=alpha)
            for cx_c, cy_c, cr_c in curls:
                draw_oval(ctx, cx_c, cy_c, cr_c, cr_c * 0.88, 0.0, hair_base, None, 0.0, alpha=alpha)
                draw_oval(ctx, cx_c - cr_c * 0.22, cy_c - cr_c * 0.24, cr_c * 0.40, cr_c * 0.28, -0.3, hair_hi, None, 0.0, alpha=0.52 * alpha)
        elif hs == "spiky":
            fdir = 1.0 if (c >= 0 and s >= -0.2) or s > 0.2 else -1.0
            for sx_o, sy_o, ang_s, h_s in ((-0.52, -0.84, -0.45, 22.0), (-0.18, -0.98, -0.15, 28.0), (0.18, -0.98, 0.18, 26.0), (0.52, -0.82, 0.50, 21.0)):
                ctx.save()
                ctx.translate(rx_h * sx_o, ry_h * sy_o)
                ctx.rotate(ang_s + fdir * 0.12)
                ctx.move_to(-11.0, 5.0)
                ctx.line_to(2.0 * fdir, -h_s)
                ctx.line_to(11.0, 5.0)
                ctx.close_path()
                stroke_and_fill(ctx, hair_base, INK, 3.8, alpha=alpha)
                ctx.restore()
        elif hs == "pompadour":
            fdir = 1.0 if (c >= 0 and s >= -0.2) or s > 0.2 else -1.0
            px = R * 0.24 * s
            ctx.save()
            ctx.translate(px, -ry_h * 0.76)
            ctx.move_to(-R * 0.58, 14.0)
            ctx.curve_to(-R * 0.58, -R * 0.44, -R * 0.12, -R * 0.56, R * 0.34 * fdir, -R * 0.44)
            ctx.curve_to(R * 0.68 * fdir, -R * 0.32, R * 0.62 * fdir, 4.0, R * 0.46 * fdir, 14.0)
            ctx.curve_to(R * 0.10, 4.0, -R * 0.24, 6.0, -R * 0.58, 14.0)
            ctx.close_path()
            stroke_and_fill(ctx, hair_base, INK, 4.0, alpha=alpha)
            ctx.set_source_rgba(*hair_hi, 0.78 * alpha)
            ctx.set_line_width(6.5)
            ctx.set_line_cap(cairo.LINE_CAP_ROUND)
            ctx.move_to(-R * 0.30, -R * 0.18)
            ctx.curve_to(-R * 0.05, -R * 0.34, R * 0.20, -R * 0.32, R * 0.38 * fdir, -R * 0.20)
            ctx.stroke()
            ctx.new_path()
            ctx.restore()
        elif hs == "side_part":
            tuft_x = -R * 0.26 * c + R * 0.28 * s
            tuft_dir = 1.0 if (c >= 0 and s >= -0.2) or s > 0.2 else -1.0
            ctx.save()
            ctx.translate(tuft_x, -ry_h + 2.0)
            ctx.move_to(-14.0 * tuft_dir, 6.0)
            ctx.curve_to(-4.0 * tuft_dir, -16.0, 22.0 * tuft_dir, -15.0, 28.0 * tuft_dir, -2.0)
            ctx.curve_to(16.0 * tuft_dir, -4.0, 8.0 * tuft_dir, 2.0, 4.0 * tuft_dir, 6.0)
            ctx.close_path()
            stroke_and_fill(ctx, hair_base, INK, 4.0, alpha=alpha)
            ctx.restore()
        elif hs in ("classic", "long_male"):
            tuft_x = -R * 0.16 * c + R * 0.28 * s
            tuft_dir = 1.0 if (c >= 0 and s >= -0.2) or s > 0.2 else -1.0
            ctx.save()
            ctx.translate(tuft_x, -ry_h + 3.0)
            ctx.move_to(-10.0 * tuft_dir, 4.0)
            ctx.curve_to(-4.0 * tuft_dir, -13.0, 14.0 * tuft_dir, -16.0, 22.0 * tuft_dir, -7.0)
            ctx.curve_to(13.0 * tuft_dir, -7.0, 7.0 * tuft_dir, -2.0, 5.0 * tuft_dir, 5.0)
            ctx.close_path()
            stroke_and_fill(ctx, hair_base, INK, 4.2, alpha=alpha)
            ctx.restore()
        elif hs == "receding":
            tuft_x = -R * 0.10 * c + R * 0.20 * s
            tuft_dir = 1.0 if s >= 0 else -1.0
            ctx.save()
            ctx.translate(tuft_x, -ry_h + 4.0)
            ctx.move_to(-6.0 * tuft_dir, 3.0)
            ctx.curve_to(-2.0 * tuft_dir, -7.0, 9.0 * tuft_dir, -9.0, 14.0 * tuft_dir, -3.0)
            ctx.curve_to(8.0 * tuft_dir, -3.0, 4.0 * tuft_dir, 0.0, 3.0 * tuft_dir, 4.0)
            ctx.close_path()
            stroke_and_fill(ctx, hair_base, INK, 3.6, alpha=alpha)
            ctx.restore()

    if hat:
        draw_hat(ctx, head_yaw_rad, R=R, hat=hat, hat_color=hat_color, alpha=alpha)
    if head_accessory:
        draw_head_accessory(ctx, head_yaw_rad, R=R, head_accessory=head_accessory, accessory_color=accessory_color, alpha=alpha)

    if sweat:
        # MANDATORY IN-HEAD / ON-HAIR SWEAT PLACEMENT (NEVER floating outside head/hair silhouette!)
        bob = 2.2 * math.sin(t * 9.0) if t > 0 else 0.0
        sw_side = -1.0 if s >= 0 else 1.0
        x1 = sw_side * R * (0.64 - 0.24 * abs_s)
        y1 = -R * (0.24 + 0.05 * abs_s) + bob
        x2 = sw_side * R * (0.72 - 0.22 * abs_s)
        y2 = R * (0.06 - 0.03 * abs_s) - bob * 0.65
        draw_sweat_drop(ctx, x1, y1, scale=0.84, angle_deg=-sw_side * 10.0, alpha=alpha)
        draw_sweat_drop(ctx, x2, y2, scale=0.62, angle_deg=-sw_side * 6.0, alpha=alpha)


# ------------------------------------------------------------------------------
# FEMALE Seamless 360° Hair & Head (100% Identical Baseline + Diverse Hairstyles)
# ------------------------------------------------------------------------------

def _draw_female_bun_shape(ctx, bx, by, R, hair_base, hair_dark, hair_hi, hair_clip=True, alpha=1.0):
    br = R * 0.35
    draw_oval(ctx, bx, by, br, br * 0.90, 0.0, hair_base, INK, 4.2, alpha=alpha)
    draw_oval(ctx, bx + br * 0.20, by + br * 0.16, br * 0.56, br * 0.46, 0.0, hair_dark, None, 0.0, alpha=0.38 * alpha)
    draw_oval(ctx, bx - br * 0.22, by - br * 0.26, br * 0.36, br * 0.20, -0.35, hair_hi, None, 0.0, alpha=0.72 * alpha)
    if hair_clip:
        draw_oval(ctx, bx, by + br * 0.56, br * 0.55, 4.2, 0.0, GOLD_ACC, INK, 1.8, alpha=alpha)


def _draw_female_ponytail_tail(ctx, tx, ty, side_dir, R, hair_base, hair_dark, hair_hi, sway=0.0, alpha=1.0):
    # Hair tie band
    draw_oval(ctx, tx, ty, 8.5, 11.0, side_dir * 0.25, "#D95D52", INK, 2.4, alpha=alpha)
    # Flowing ponytail tail
    ctx.new_path()
    ctx.move_to(tx, ty - 7.0)
    ctx.curve_to(tx + side_dir * R * 0.48, ty - R * 0.14, tx + side_dir * R * 0.72 + sway * 0.5, ty + R * 0.55, tx + side_dir * R * 0.52 + sway, ty + R * 1.24)
    ctx.curve_to(tx + side_dir * R * 0.32 + sway, ty + R * 1.38, tx + side_dir * R * 0.18 + sway * 0.8, ty + R * 1.24, tx + side_dir * R * 0.20 + sway * 0.5, ty + R * 0.94)
    ctx.curve_to(tx + side_dir * R * 0.26 + sway * 0.3, ty + R * 0.48, tx + side_dir * R * 0.18, ty + R * 0.14, tx, ty + 8.0)
    ctx.close_path()
    ctx.save()
    ctx.clip_preserve()
    stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
    draw_oval(ctx, tx + side_dir * R * 0.35 + sway * 0.4, ty + R * 0.70, R * 0.24, R * 0.50, 0.0, hair_dark, None, 0.0, alpha=0.42 * alpha)
    ctx.set_source_rgba(*hair_hi, 0.75 * alpha)
    ctx.set_line_width(5.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.move_to(tx + side_dir * R * 0.26, ty + R * 0.06)
    ctx.curve_to(tx + side_dir * R * 0.48 + sway * 0.3, ty + R * 0.42, tx + side_dir * R * 0.46 + sway * 0.7, ty + R * 0.86, tx + side_dir * R * 0.38 + sway, ty + R * 1.10)
    ctx.stroke()
    ctx.new_path()
    ctx.restore()
    stroke_and_fill(ctx, None, INK, 4.2, alpha=alpha)


def _draw_female_braid_tail(ctx, bx, by, side_dir, R, hair_base, hair_dark, hair_hi, sway=0.0, alpha=1.0):
    segs = 4
    for i in range(segs):
        t_i = i / max(1, segs - 1)
        sx = bx + side_dir * (i * 4.0) + sway * (0.25 * i)
        sy = by + i * R * 0.27
        sr = R * (0.21 - 0.022 * i)
        draw_oval(ctx, sx, sy, sr * 0.92, sr * 0.78, side_dir * 0.22, hair_base, INK, 3.4, alpha=alpha)
        draw_oval(ctx, sx - sr * 0.2, sy - sr * 0.18, sr * 0.35, sr * 0.22, 0.0, hair_hi, None, 0.0, alpha=0.55 * alpha)
    # Ribbon bow + tapered tip
    tx = bx + side_dir * (segs * 4.0) + sway * (0.25 * segs)
    ty = by + segs * R * 0.26
    ctx.move_to(tx - 10.0, ty - 4.0)
    ctx.line_to(tx + 10.0, ty - 4.0)
    ctx.line_to(tx + sway * 0.15, ty + R * 0.24)
    ctx.close_path()
    stroke_and_fill(ctx, hair_base, INK, 3.4, alpha=alpha)
    draw_oval(ctx, tx - 7.0, ty - 4.0, 7.5, 4.5, -0.35, "#D95D52", INK, 2.0, alpha=alpha)
    draw_oval(ctx, tx + 7.0, ty - 4.0, 7.5, 4.5, 0.35, "#D95D52", INK, 2.0, alpha=alpha)


def draw_female_hair_behind_torso(ctx, head_yaw_rad, R=63.0, hair_color=None, hair_style=None, hair_clip=True, sway=0.0, alpha=1.0, character_id=None, allow_vivid_hair=False):
    s = math.sin(head_yaw_rad)
    hs = (hair_style or "long_wave").strip().lower()
    hair_base, hair_dark, hair_hi = derive_hair_palette(hair_color, "female", character_id=character_id, allow_vivid_hair=allow_vivid_hair)
    rx, ry = R * 1.035, R * 0.985

    if hs == "short_pixie":
        return
    if hs == "bun":
        _draw_female_bun_shape(ctx, -s * R * 0.15, -ry * 1.04, R, hair_base, hair_dark, hair_hi, hair_clip=hair_clip, alpha=alpha)
        return
    if hs == "ponytail":
        side_dir = -1.0 if s >= 0 else 1.0
        _draw_female_ponytail_tail(ctx, side_dir * rx * 0.78, R * 0.20, side_dir, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)
        return
    if hs == "braid":
        side_dir = -1.0 if s >= 0 else 1.0
        _draw_female_braid_tail(ctx, side_dir * rx * 0.78, R * 0.62, side_dir, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)
        return

    bot_y = R * (1.22 if hs == "bob" else 1.84)

    left_back_amt = max(0.0, s)
    right_back_amt = max(0.0, -s)
    r_left = rx * (1.01 + 0.02 * left_back_amt - 0.16 * right_back_amt)
    r_right = rx * (1.01 + 0.02 * right_back_amt - 0.16 * left_back_amt)
    neck_l = -rx * (0.94 + 0.02 * left_back_amt - 0.24 * right_back_amt) + sway * 0.35
    neck_r = rx * (0.94 + 0.02 * right_back_amt - 0.24 * left_back_amt) + sway * 0.35
    flare_mult = 0.96 if hs == "bob" else 1.12
    flare_l = -rx * (flare_mult + 0.10 * left_back_amt - 0.32 * right_back_amt) + sway * 0.85
    flare_r = rx * (flare_mult + 0.10 * right_back_amt - 0.32 * left_back_amt) + sway * 0.85
    mid_x = (flare_l + flare_r) * 0.5

    def trace_under():
        ctx.new_path()
        ctx.move_to(0.0, -ry * 0.96)
        ctx.curve_to(r_right * 0.72, -ry * 0.96, r_right * 1.02, -ry * 0.38, r_right * 1.01, ry * 0.28)
        if hs == "bob":
            ctx.curve_to(r_right * 1.02, ry * 0.78, flare_r + 6.0, bot_y - 12.0, flare_r * 0.92, bot_y)
            ctx.curve_to(mid_x + 20.0, bot_y + 10.0, mid_x - 20.0, bot_y + 10.0, flare_l * 0.92, bot_y)
            ctx.curve_to(flare_l - 6.0, bot_y - 12.0, -r_left * 1.02, ry * 0.78, -r_left * 1.01, ry * 0.28)
        else:
            ctx.curve_to(r_right * 1.00, ry * 0.74, neck_r + 5.0, ry * 1.06, neck_r + 2.0, ry * 1.24)
            ctx.curve_to(neck_r + 12.0, ry * 1.52, flare_r + 8.0, bot_y - 18.0, flare_r, bot_y - 8.0)
            span = max(24.0, flare_r - flare_l)
            ctx.curve_to(flare_r - span * 0.12, bot_y + 10.0, flare_r - span * 0.26, bot_y + 8.0, flare_r - span * 0.34, bot_y - 2.0)
            ctx.curve_to(mid_x + span * 0.08, bot_y + 14.0, mid_x - span * 0.08, bot_y + 14.0, flare_l + span * 0.34, bot_y - 2.0)
            ctx.curve_to(flare_l + span * 0.26, bot_y + 8.0, flare_l + span * 0.12, bot_y + 10.0, flare_l, bot_y - 8.0)
            ctx.curve_to(flare_l - 8.0, bot_y - 18.0, neck_l - 12.0, ry * 1.52, neck_l - 2.0, ry * 1.24)
            ctx.curve_to(neck_l - 5.0, ry * 1.06, -r_left * 1.00, ry * 0.74, -r_left * 1.01, ry * 0.28)
        ctx.curve_to(-r_left * 1.02, -ry * 0.38, -r_left * 0.72, -ry * 0.96, 0.0, -ry * 0.96)
        ctx.close_path()

    trace_under()
    ctx.save()
    ctx.clip_preserve()
    stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
    draw_oval(ctx, -s * R * 0.15, ry * 0.95, rx * 0.85, ry * 0.75, 0.0, hair_dark, None, 0.0, alpha=0.52 * alpha)
    ctx.restore()
    trace_under()
    stroke_and_fill(ctx, None, INK, 4.6, alpha=alpha)


def draw_female_head_and_seamless_hair(
    ctx,
    head_yaw_rad,
    R=63.0,
    hair_color=None,
    hair_style=None,
    hair_clip=True,
    expr="happy",
    sweat=False,
    blush=True,
    sway=0.0,
    t=0.0,
    talk=0.0,
    blink_phase=0.0,
    glasses=None,
    facial_hair=None,
    facial_hair_color=None,
    eyebrow_style=None,
    age_lines=False,
    hat=None,
    hat_color="#4E4239",
    head_accessory=None,
    accessory_color="#3E4B5B",
    alpha=1.0,
    character_id=None,
    allow_vivid_hair=False,
):
    s = math.sin(head_yaw_rad)
    c = math.cos(head_yaw_rad)
    abs_s = abs(s)
    hs = (hair_style or "long_wave").strip().lower()
    hair_base, hair_dark, hair_hi = derive_hair_palette(hair_color, "female", character_id=character_id, allow_vivid_hair=allow_vivid_hair)
    rx_h, ry_h = R * 1.03, R * 0.985

    def trace_head_oval():
        ctx.save()
        ctx.scale(rx_h, ry_h)
        ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
        ctx.restore()

    # For angled bun / ponytail / braid, draw the accessory hair behind/on back of head before head oval
    if abs_s > 0.25 and hs in ("bun", "ponytail", "braid"):
        f = 1.0 if s > 0 else -1.0
        if hs == "bun":
            _draw_female_bun_shape(ctx, -f * rx_h * 0.78, -ry_h * 0.74, R, hair_base, hair_dark, hair_hi, hair_clip=hair_clip, alpha=alpha)
        elif hs == "ponytail":
            _draw_female_ponytail_tail(ctx, -f * rx_h * 0.90, -ry_h * 0.14, -f, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)
        elif hs == "braid":
            _draw_female_braid_tail(ctx, -f * rx_h * 0.82, ry_h * 0.42, -f, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)

    trace_head_oval()
    stroke_and_fill(ctx, "#FFFFFF", None, 0, alpha=alpha)

    ctx.save()
    trace_head_oval()
    ctx.clip()

    ctx.save()
    ctx.arc(R * 0.16, R * 0.14, R * 1.04, 0, 2 * math.pi)
    ctx.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
    ctx.arc(-R * 0.14, -R * 0.14, R * 0.98, 0, 2 * math.pi)
    ctx.set_source_rgba(*hex_rgb("#D9E2EC"), 0.50 * alpha)
    ctx.fill()
    ctx.restore()

    draw_canonical_face(
        ctx,
        head_yaw_rad,
        R,
        gender="female",
        expr=expr,
        blush=blush,
        t=t,
        talk=talk,
        blink_phase=blink_phase,
        glasses=glasses,
        facial_hair=facial_hair,
        facial_hair_color=facial_hair_color,
        eyebrow_style=eyebrow_style,
        age_lines=age_lines,
        hair_palette=(hair_base, hair_dark, hair_hi),
        alpha=alpha,
    )

    # Pure front view (|s| <= 0.25): flush symmetrical curtain bangs (or sleek pulled-back crown for bun/ponytail/braid)
    if abs_s <= 0.25 and c > 0.55:
        hair_front_y = -R * (0.44 if hs in ("bun", "ponytail", "braid") else 0.37)
        part_x = -R * 0.26 * c + R * 0.72 * s
        ctx.new_path()
        ctx.move_to(-R - 14, -R - 14)
        ctx.line_to(R + 14, -R - 14)
        ctx.line_to(R + 14, R * (0.04 if hs not in ("bun", "ponytail") else -0.10))
        ctx.curve_to(R * 0.66, -R * 0.10, part_x + R * 0.32, hair_front_y + R * 0.22, part_x, hair_front_y - R * 0.08)
        ctx.curve_to(part_x - R * 0.22, hair_front_y + R * 0.20, -R * 0.66, -R * 0.10, -R - 14, R * (0.02 if hs not in ("bun", "ponytail") else -0.10))
        ctx.close_path()

        ctx.save()
        ctx.clip_preserve()
        stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
        ctx.arc(R * 0.46, R * 0.10, R * 0.95, 0, 2 * math.pi)
        stroke_and_fill(ctx, hair_dark, None, 0, alpha=0.40 * alpha)
        ctx.set_source_rgba(*hair_hi, 0.78 * alpha)
        ctx.set_line_width(9.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.arc(-R * 0.05, -R * 0.04, R * 0.70, -math.pi * 0.76, -math.pi * 0.36)
        ctx.stroke()
        ctx.new_path()
        ctx.restore()
        stroke_and_fill(ctx, None, INK, 4.0, alpha=alpha)

        if hair_clip:
            clip_ang = head_yaw_rad + math.radians(38.0)
            if math.cos(clip_ang) > 0.25:
                draw_oval(ctx, R * 0.80 * math.sin(clip_ang), -R * 0.30, 8.0 * max(0.35, math.cos(clip_ang)), 3.2, -0.35, GOLD_ACC, INK, 1.8, alpha=alpha)

    ctx.restore()

    trace_head_oval()
    stroke_and_fill(ctx, None, INK, 5.0, alpha=alpha)

    # Unified seamless angled hair system for ALL angled views (|s| > 0.25)
    if abs_s > 0.25:
        f = 1.0 if s > 0 else -1.0
        prof = max(0.0, min(1.0, (abs_s - 0.35) / 0.58))
        crx = rx_h * 1.022
        cry = ry_h * 1.022
        a_front = math.radians(-14.0 - 8.0 * prof)
        a_back = math.radians(-168.0 - 6.0 * prof)
        is_short_cap = hs in ("bun", "ponytail", "short_pixie", "braid")
        bot_y = R * (0.62 if is_short_cap else (1.22 if hs == "bob" else 1.84))
        split_x = f * (-R * (0.64 - 0.58 * prof) + R * 0.28 * max(0.0, -c))
        inner_bot_x = -f * rx_h * (0.62 - 0.48 * prof) + sway * (0.15 if is_short_cap else 0.45)
        outer_bot_x = -f * rx_h * ((0.96 if is_short_cap else 1.16) + 0.04 * prof) + sway * (0.2 if is_short_cap else 1.0)

        def _trace_angled():
            ctx.new_path()
            if f > 0:
                ctx.save()
                ctx.scale(crx, cry)
                ctx.arc_negative(0.0, 0.0, 1.0, a_front, a_back)
                ctx.restore()
            else:
                ctx.save()
                ctx.scale(crx, cry)
                ctx.arc(0.0, 0.0, 1.0, math.pi - a_front, math.pi - a_back)
                ctx.restore()

            if is_short_cap:
                ctx.curve_to(-f * rx_h * 1.06, ry_h * 0.28, -f * rx_h * 1.02, ry_h * 0.48, outer_bot_x, bot_y - 4.0)
                ctx.curve_to((outer_bot_x + inner_bot_x) * 0.5, bot_y + 4.0, inner_bot_x, bot_y - 2.0, split_x - f * R * 0.08, ry_h * 0.36)
                ctx.curve_to(split_x + f * R * 0.04, ry_h * 0.14, split_x + f * R * 0.10, -ry_h * 0.22, split_x + f * R * 0.24, -ry_h * 0.28)
            else:
                ctx.curve_to(-f * rx_h * 1.16, ry_h * 0.34, -f * rx_h * 1.12 + sway * 0.35, ry_h * 0.72, -f * rx_h * 1.04 + sway * 0.55, min(bot_y - 16.0, ry_h * 1.26))
                if hs == "bob":
                    ctx.curve_to(-f * rx_h * 1.06 + sway * 0.7, bot_y - 10.0, outer_bot_x * 0.90, bot_y + 4.0, (outer_bot_x + inner_bot_x) * 0.5, bot_y + 6.0)
                    ctx.curve_to(inner_bot_x + f * 6.0, bot_y + 4.0, split_x - f * R * 0.14, ry_h * 0.86, split_x - f * R * 0.08, ry_h * 0.42)
                else:
                    ctx.curve_to(-f * rx_h * 1.18 + sway * 0.78, ry_h * 1.56, outer_bot_x - f * 10.0, bot_y - 16.0, outer_bot_x, bot_y - 4.0)
                    w_span = outer_bot_x - inner_bot_x
                    ctx.curve_to(outer_bot_x - w_span * 0.20, bot_y + 12.0, outer_bot_x - w_span * 0.40, bot_y + 8.0, outer_bot_x - w_span * 0.50, bot_y - 4.0)
                    ctx.curve_to(outer_bot_x - w_span * 0.66, bot_y + 10.0, outer_bot_x - w_span * 0.86, bot_y + 6.0, inner_bot_x, bot_y - 14.0)
                    ctx.curve_to(inner_bot_x + f * R * 0.06, ry_h * 1.32, split_x - f * R * 0.16, ry_h * 0.92, split_x - f * R * 0.08, ry_h * 0.42)
                ctx.curve_to(split_x + f * R * 0.06, ry_h * 0.56, split_x + f * R * 0.14, ry_h * 0.48, split_x + f * R * 0.06, ry_h * 0.14)
                ctx.curve_to(split_x + f * R * 0.02, -ry_h * 0.06, split_x + f * R * 0.10, -ry_h * 0.22, split_x + f * R * 0.24, -ry_h * 0.28)

            front_x = f * crx * math.cos(a_front)
            front_y = cry * math.sin(a_front)
            if prof < 0.45:
                part_x = f * R * 0.24
                ctx.curve_to((split_x + part_x) * 0.5 + f * R * 0.08, -ry_h * 0.24, part_x - f * R * 0.10, -ry_h * 0.34, part_x, -ry_h * 0.44)
                ctx.curve_to(part_x + f * R * 0.20, -ry_h * 0.28, front_x - f * R * 0.14, front_y - ry_h * 0.08, front_x, front_y)
            else:
                ctx.curve_to(f * rx_h * 0.48, -ry_h * 0.22, front_x - f * R * 0.14, front_y - ry_h * 0.04, front_x, front_y)
            ctx.close_path()

        _trace_angled()
        ctx.save()
        ctx.clip_preserve()
        stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
        ctx.move_to(-f * rx_h * 0.56, -ry_h * 1.15)
        ctx.curve_to(-f * rx_h * 0.68, ry_h * 0.30, -f * rx_h * 0.66, ry_h * 1.20, outer_bot_x + f * rx_h * 0.48, bot_y + 20)
        ctx.line_to(outer_bot_x - f * rx_h * 0.8, bot_y + 20)
        ctx.line_to(-f * rx_h * 1.6, -ry_h * 1.15)
        ctx.close_path()
        stroke_and_fill(ctx, hair_dark, None, 0, alpha=0.40 * alpha)

        ctx.set_source_rgba(*hair_hi, 0.80 * alpha)
        ctx.set_line_width(9.0)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        if f > 0:
            ctx.arc(-R * 0.05, -R * 0.04, R * 0.72, -math.pi * 0.80, -math.pi * 0.36)
        else:
            ctx.arc(R * 0.05, -R * 0.04, R * 0.72, -math.pi * 0.64, -math.pi * 0.20)
        ctx.stroke()
        ctx.new_path()

        if not is_short_cap:
            wave_x = (outer_bot_x + inner_bot_x) * 0.52
            ctx.set_source_rgba(*hair_hi, 0.56 * alpha)
            ctx.set_line_width(6.2)
            ctx.move_to(-f * rx_h * 0.74, ry_h * 0.62)
            ctx.curve_to(-f * rx_h * 0.82 + sway * 0.3, min(bot_y - 12.0, ry_h * 1.06), wave_x - f * 4.0, min(bot_y - 6.0, ry_h * 1.44), wave_x, bot_y - 16.0)
            ctx.stroke()
            ctx.new_path()
        ctx.restore()

        _trace_angled()
        stroke_and_fill(ctx, None, INK, 4.6, alpha=alpha)

        if hair_clip:
            if f < 0:
                draw_oval(ctx, split_x + R * 0.06, -R * 0.34, 7.6, 3.0, 0.25, GOLD_ACC, INK, 1.8, alpha=alpha)
            elif prof < 0.45:
                draw_oval(ctx, f * R * 0.58, -R * 0.34, 6.2, 2.8, -0.35, GOLD_ACC, INK, 1.7, alpha=alpha)
    elif hs in ("long_wave", "bob"):
        for side_f in (-1.0, 1.0):
            sx_top = side_f * rx_h * 0.94
            ctx.move_to(sx_top, -ry_h * 0.14)
            ctx.curve_to(sx_top + side_f * 4.0, ry_h * 0.34, sx_top - side_f * 2.0, ry_h * 0.66, sx_top - side_f * 10.0, ry_h * 0.86)
            ctx.curve_to(sx_top - side_f * 11.0, ry_h * 0.50, sx_top - side_f * 8.0, ry_h * 0.18, sx_top - side_f * 4.0, -ry_h * 0.08)
            ctx.close_path()
            stroke_and_fill(ctx, hair_base, INK, 3.2, alpha=alpha)

    keep_crown_hair = (not hat) or (hat in ("headband", "ribbon"))
    if keep_crown_hair:
        tuft_x = -R * 0.18 * c + R * 0.22 * s
        tuft_dir = 1.0 if (c >= 0 and s >= -0.2) or s > 0.2 else -1.0
        ctx.save()
        ctx.translate(tuft_x, -ry_h + 2.0)
        ctx.move_to(-8.0 * tuft_dir, 4.0)
        ctx.curve_to(-2.0 * tuft_dir, -11.0, 12.0 * tuft_dir, -13.0, 19.0 * tuft_dir, -5.0)
        ctx.curve_to(11.0 * tuft_dir, -5.0, 6.0 * tuft_dir, -1.0, 4.0 * tuft_dir, 4.0)
        ctx.close_path()
        stroke_and_fill(ctx, hair_base, INK, 3.8, alpha=alpha)
        ctx.restore()
    if hat:
        draw_hat(ctx, head_yaw_rad, R=R, hat=hat, hat_color=hat_color, alpha=alpha)
    if head_accessory:
        draw_head_accessory(ctx, head_yaw_rad, R=R, head_accessory=head_accessory, accessory_color=accessory_color, alpha=alpha)

    if sweat:
        bob = 2.2 * math.sin(t * 9.0) if t > 0 else 0.0
        sw_side = -1.0 if s >= 0 else 1.0
        x1 = sw_side * R * (0.64 - 0.30 * abs_s)
        y1 = -R * (0.24 + 0.06 * abs_s) + bob
        x2 = sw_side * R * (0.70 - 0.26 * abs_s)
        y2 = R * (0.06 - 0.03 * abs_s) - bob * 0.65
        draw_sweat_drop(ctx, x1, y1, scale=0.82, angle_deg=-sw_side * 10.0, alpha=alpha)
        draw_sweat_drop(ctx, x2, y2, scale=0.60, angle_deg=-sw_side * 6.0, alpha=alpha)


def draw_female_back_hair_full(
    ctx,
    head_yaw_rad,
    R=63.0,
    hair_color=None,
    hair_style=None,
    hair_clip=True,
    sway=0.0,
    sweat=False,
    t=0.0,
    hat=None,
    hat_color="#4E4239",
    head_accessory=None,
    accessory_color="#3E4B5B",
    alpha=1.0,
    character_id=None,
    allow_vivid_hair=False,
):
    s = math.sin(head_yaw_rad)
    c = math.cos(head_yaw_rad)
    hs = (hair_style or "long_wave").strip().lower()
    hair_base, hair_dark, hair_hi = derive_hair_palette(hair_color, "female", character_id=character_id, allow_vivid_hair=allow_vivid_hair)
    ry_h = R * 0.985
    is_short_cap = hs in ("bun", "ponytail", "short_pixie", "braid")
    bot_y = R * (0.58 if is_short_cap else (1.22 if hs == "bob" else 1.90))
    w_bot = R * ((0.96 if is_short_cap else 1.08) + 0.14 * abs(c))
    hx_s = -R * 0.12 * s

    def _trace():
        ctx.new_path()
        ctx.arc(0.0, 0.0, R * 1.01, math.pi, 2.0 * math.pi)
        if is_short_cap:
            ctx.curve_to(R * 1.02, R * 0.34, hx_s + w_bot * 0.90, bot_y - 8.0, hx_s + w_bot * 0.74, bot_y)
            ctx.curve_to(hx_s + w_bot * 0.30, bot_y + 10.0, hx_s - w_bot * 0.30, bot_y + 10.0, hx_s - w_bot * 0.74, bot_y)
            ctx.curve_to(hx_s - w_bot * 0.90, bot_y - 8.0, -R * 1.02, R * 0.34, -R * 1.01, 0.0)
        elif hs == "bob":
            ctx.curve_to(R * 1.04, R * 0.56, hx_s + w_bot * 0.96 + sway * 0.4, bot_y - 16.0, hx_s + w_bot * 0.84 + sway * 0.8, bot_y)
            ctx.curve_to(hx_s + w_bot * 0.35 + sway * 0.7, bot_y + 10.0, hx_s - w_bot * 0.35 + sway * 0.7, bot_y + 10.0, hx_s - w_bot * 0.84 + sway * 0.8, bot_y)
            ctx.curve_to(hx_s - w_bot * 0.96 + sway * 0.4, bot_y - 16.0, -R * 1.04, R * 0.56, -R * 1.01, 0.0)
        else:
            ctx.curve_to(R * 1.04, R * 0.58, hx_s + w_bot * 0.94 + sway * 0.40, R * 1.12, hx_s + w_bot * 0.98 + sway * 0.70, R * 1.44)
            ctx.curve_to(hx_s + w_bot * 1.04 + sway * 0.85, bot_y - 22.0, hx_s + w_bot * 0.96 + sway, bot_y - 10.0, hx_s + w_bot * 0.86 + sway, bot_y - 6.0)
            ctx.curve_to(hx_s + w_bot * 0.52 + sway * 0.95, bot_y + 12.0, hx_s + w_bot * 0.24 + sway * 0.85, bot_y + 6.0, hx_s + w_bot * 0.12 + sway * 0.80, bot_y - 4.0)
            ctx.curve_to(hx_s - w_bot * 0.02 + sway * 0.75, bot_y + 14.0, hx_s - w_bot * 0.24 + sway * 0.80, bot_y + 12.0, hx_s - w_bot * 0.36 + sway * 0.82, bot_y - 3.0)
            ctx.curve_to(hx_s - w_bot * 0.56 + sway * 0.90, bot_y + 10.0, hx_s - w_bot * 0.76 + sway * 0.96, bot_y + 6.0, hx_s - w_bot * 0.86 + sway, bot_y - 6.0)
            ctx.curve_to(hx_s - w_bot * 0.96 + sway, bot_y - 10.0, hx_s - w_bot * 1.04 + sway * 0.85, bot_y - 22.0, hx_s - w_bot * 0.98 + sway * 0.70, R * 1.44)
            ctx.curve_to(hx_s - w_bot * 0.94 + sway * 0.40, R * 1.12, -R * 1.04, R * 0.58, -R * 1.01, 0.0)
        ctx.close_path()

    _trace()
    ctx.save()
    ctx.clip_preserve()
    stroke_and_fill(ctx, hair_base, None, 0, alpha=alpha)
    ctx.rectangle(R * 0.28, -R - 10, R * 1.6, bot_y + R + 40)
    stroke_and_fill(ctx, hair_dark, None, 0, alpha=0.40 * alpha)

    ctx.set_source_rgba(*hair_hi, 0.78 * alpha)
    ctx.set_line_width(9.5)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.arc(-R * 0.04, -R * 0.04, R * 0.70, -math.pi * 0.78, -math.pi * 0.34)
    ctx.stroke()
    ctx.new_path()

    if not is_short_cap:
        ctx.set_line_width(8.0)
        ctx.move_to(hx_s - w_bot * 0.48, R * 0.82)
        ctx.curve_to(hx_s - w_bot * 0.14, R * 0.72, hx_s + w_bot * 0.14, R * 0.90, hx_s + w_bot * 0.44, R * 0.78)
        ctx.stroke()
        ctx.new_path()
    ctx.restore()

    _trace()
    stroke_and_fill(ctx, None, INK, 4.8, alpha=alpha)

    if hs == "bun":
        _draw_female_bun_shape(ctx, -R * 0.24 * s, -ry_h * 0.84, R, hair_base, hair_dark, hair_hi, hair_clip=hair_clip, alpha=alpha)
    elif hs == "ponytail":
        side_dir = -1.0 if s >= 0 else 1.0
        _draw_female_ponytail_tail(ctx, -R * 0.28 * s, -R * 0.04, side_dir * 0.45, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)
    elif hs == "braid":
        _draw_female_braid_tail(ctx, -R * 0.24 * s, R * 0.45, 0.0, R, hair_base, hair_dark, hair_hi, sway=sway, alpha=alpha)

    keep_crown_hair = (not hat) or (hat in ("headband", "ribbon"))
    if keep_crown_hair and hs != "bun":
        tuft_dir = 1.0 if s >= 0 else -1.0
        ctx.save()
        ctx.translate(R * 0.16 * s, -ry_h + 2.0)
        ctx.move_to(-8.0 * tuft_dir, 4.0)
        ctx.curve_to(-2.0 * tuft_dir, -11.0, 12.0 * tuft_dir, -13.0, 19.0 * tuft_dir, -5.0)
        ctx.curve_to(11.0 * tuft_dir, -5.0, 6.0 * tuft_dir, -1.0, 4.0 * tuft_dir, 4.0)
        ctx.close_path()
        stroke_and_fill(ctx, hair_base, INK, 3.8, alpha=alpha)
        ctx.restore()
    if hat:
        draw_hat(ctx, head_yaw_rad, R=R, hat=hat, hat_color=hat_color, alpha=alpha)
    if head_accessory:
        draw_head_accessory(ctx, head_yaw_rad, R=R, head_accessory=head_accessory, accessory_color=accessory_color, alpha=alpha)

    if sweat:
        bob = 2.0 * math.sin(t * 9.0) if t > 0 else 0.0
        sw_side = -1.0 if s >= 0 else 1.0
        draw_sweat_drop(ctx, sw_side * R * 0.46, -R * 0.24 + bob, scale=0.80, angle_deg=-sw_side * 8.0, alpha=alpha)
        draw_sweat_drop(ctx, sw_side * R * 0.56, R * 0.06 - bob * 0.6, scale=0.58, angle_deg=-sw_side * 5.0, alpha=alpha)


# ------------------------------------------------------------------------------
# Curated Historical / Archetype Presets for Instant Subject-Accurate Casting
# ------------------------------------------------------------------------------

CHARACTER_PRESETS = {
    "einstein": {
        "gender": "male",
        "hair_style": "einstein",
        "hair_color": "warm_white",
        "facial_hair": "bushy_mustache",
        "eyebrow_style": "bushy",
        "age_lines": True,
        "glasses": "round",
        "outfit": "suit",
        "outfit_colors": {"main": "#5A5D66", "lapel": "#6D717C", "shirt": "#F4F6F9", "accent": "#3B5E80"},
        "neck_accessory": "bowtie",
        "neck_accessory_color": "#2E4A68",
    },
    "bald_scholar": {
        "gender": "male",
        "hair_style": "bald_fringe",
        "hair_color": "silver_gray",
        "facial_hair": "mustache",
        "age_lines": True,
        "glasses": "round",
        "outfit": "labcoat",
        "neck_accessory": "bowtie",
        "neck_accessory_color": "#B54132",
    },
    "darwin": {
        "gender": "male",
        "hair_style": "bald_fringe",
        "hair_color": "warm_white",
        "facial_hair": "full_beard",
        "eyebrow_style": "bushy",
        "age_lines": True,
        "outfit": "suit",
        "outfit_colors": {"main": "#4A3F35", "lapel": "#5E5044", "shirt": "#F4EDE0", "accent": "#7B3A2C"},
    },
    "marie_curie": {
        "gender": "female",
        "hair_style": "bun",
        "hair_color": "ash_brown",
        "outfit": "labcoat",
        "neck_accessory": "lanyard",
        "neck_accessory_color": "#2D6A74",
        "glasses": "round",
    },
    "doctor": {
        "gender": "male",
        "hair_style": "side_part",
        "hair_color": "espresso",
        "outfit": "labcoat",
        "glasses": "rect",
        "neck_accessory": "stethoscope",
    },
    "detective": {
        "gender": "male",
        "hair_style": "classic",
        "hair_color": "dark_brown",
        "outfit": "uniform",
        "hat": "fedora",
        "hat_color": "#4E4239",
    },
}


# ------------------------------------------------------------------------------
# Main Canonical Character Animator Entry Point
# ------------------------------------------------------------------------------

def draw_canonical_character(
    ctx,
    cx,
    foot_y,
    gender="male",
    yaw_deg=0.0,
    head_yaw_off=0.0,
    scale=1.0,
    outfit="suit",
    outfit_colors=None,
    hair_color=None,
    hair_style=None,
    character_id=None,
    allow_vivid_hair=False,
    hair_clip=True,
    skirt=None,
    tie=True,
    glasses=None,
    facial_hair=None,
    facial_hair_color=None,
    eyebrow_style=None,
    age_lines=False,
    hat=None,
    hat_color="#4E4239",
    head_accessory=None,
    accessory_color="#3E4B5B",
    neck_accessory=None,
    neck_accessory_color="#C93B2B",
    expr="happy",
    pose="idle",
    anim=None,
    t=0.0,
    speed=1.0,
    lean=0.0,
    head_tilt=0.0,
    talk=0.0,
    sweat=False,
    blush=True,
    sparkle=None,
    motion_arcs=None,
    shadow=True,
    shadow_col="#E4EAF0",
    shadow_alpha=1.0,
    blink_phase=0.0,
    alpha=1.0,
):
    """
    Draw and smoothly animate the 100% canonical Male or Female 2D character model.

    Parameters
    ----------
    gender           : "male" or "female"
    yaw_deg          : 0=Front, 90=Right, 180=Back, 270=Left (smooth continuous 360°)
    head_yaw_off     : Independent head turn offset relative to body (e.g. -42° over-the-shoulder glance)
    outfit           : "suit" (default), "labcoat", "shirt", "uniform", "tunic", "casual"
    outfit_colors    : Optional dict overriding {"main", "lapel", "shirt", "accent", "skirt", "button"}
    hair_color       : Natural hair preset name ("jet_black", "soft_black", "black", "espresso",
                       "dark_brown", "chestnut", "warm_brown", "ash_brown", "light_brown",
                       "dark_blonde", "honey_blonde", "muted_auburn", "salt_pepper",
                       "silver_gray", "warm_white") OR natural hex color. Always vary across cast!
    hair_style       : Male: None/"classic", "bald", "bald_fringe", "einstein"/"wild_tufts",
                       "receding", "slick_back", "side_part", "curly", "spiky", "buzz",
                       "pompadour", "long_male".
                       Female: None/"long_wave", "bob", "ponytail", "bun", "short_pixie", "braid".
    glasses          : None, "round", "rect", "half_rim", "thick_round", "sunglasses",
                       "monocle", "goggles".
    facial_hair      : None, "mustache", "bushy_mustache", "goatee", "short_beard",
                       "full_beard", "stubble".
    eyebrow_style    : None, "bushy", "thick", "thin".
    age_lines        : False or True (adds subtle forehead wisdom & eye-corner age lines).
    hat              : None, "fedora", "cap", "beret", "beanie", "top_hat", "bucket",
                       "cowboy", "sun_hat", "cloche", "bowler", "graduation", "hardhat",
                       "flat_cap", "headband".
    head_accessory   : None, "headphones", "goggles_forehead", "bow", "earrings".
    neck_accessory   : None, "bowtie", "scarf", "stethoscope", "lanyard", "necklace",
                       "pearl_necklace", "bandana".
    character_id     : Optional stable character identifier (e.g. "shackleton", "subject_01");
                       when `hair_color` is None, deterministically selects a varied natural hair color!
    allow_vivid_hair : Default False (STRICTLY blocks vivid red/purple/pink/blue/green/neon hair).
                       Set True ONLY when a real historical figure is explicitly documented with vivid hair.
    expr             : "happy", "laugh", "thinking", "surprised", "worried", "pain", "cool",
                       "neutral", "determined", "talking"
    pose / anim      : Static pose or live animation mode:
                       "idle", "walk", "run", "talk", "wave" / "wave_greet", "present",
                       "thinking", "glance", "stride", "akimbo", "back_wave", "worried_back",
                       "strain", "tie_adjust", "hair_touch", "stand"
    t                : Current video time in seconds (drives smooth walk/run/talk/wave/breathe/blink/hair!)
    talk             : Optional explicit lip-sync mouth openness (0.0..1.0)
    """
    is_fem = (gender == "female")
    mode = anim if anim is not None else pose
    live = (anim is not None) or (t > 0.0 and mode in ("idle", "walk", "run", "talk", "wave"))

    yaw = math.radians(yaw_deg)
    hyaw = math.radians(yaw_deg + head_yaw_off)
    s, c = math.sin(yaw), math.cos(yaw)
    abs_c = abs(c)
    abs_hs = abs(math.sin(hyaw))

    # --- Live Smooth Procedural Motion Channels (30fps secondary motion!) ---
    phase = t * speed * (6.8 if mode == "walk" else (10.5 if mode == "run" else 3.2))
    bob_y = 0.0
    dyn_lean = lean
    dyn_head_tilt = head_tilt
    dyn_hair_sway = -lean * 2.0

    if mode == "walk":
        bob_y = -abs(math.sin(phase)) * 7.5
        dyn_lean += 4.5 * (1.0 if s >= 0 else -1.0) * min(1.0, abs(s) + 0.35)
        dyn_head_tilt += math.sin(phase) * 2.2
        dyn_hair_sway += -math.sin(phase - 0.8) * 9.0 - (7.0 if s >= 0 else -7.0) * abs(s)
    elif mode == "run":
        bob_y = -abs(math.sin(phase)) * 13.0
        dyn_lean += 10.5 * (1.0 if s >= 0 else -1.0) * min(1.0, abs(s) + 0.4)
        dyn_head_tilt += math.sin(phase) * 3.5
        dyn_hair_sway += -math.sin(phase - 0.9) * 14.0 - (14.0 if s >= 0 else -14.0) * abs(s)
    elif mode == "talk":
        bob_y = math.sin(t * 3.0 * speed) * 2.2
        dyn_lean += math.sin(t * 1.9 * speed) * 2.2
        dyn_head_tilt += math.sin(t * 3.4 * speed + 0.6) * 3.6
        dyn_hair_sway += math.sin(t * 2.2 * speed - 0.5) * 3.5
        if talk <= 0.0 and expr != "talking":
            talk = 0.22 + 0.72 * abs(math.sin(t * 11.2) * math.cos(t * 4.7 + 0.3))
    elif mode == "strain" and live:
        bob_y = math.sin(t * 22.0) * 1.8
        dyn_lean += math.sin(t * 18.0) * 1.6
        dyn_head_tilt += math.cos(t * 16.0) * 2.0
    elif live:
        # Subtle alive idle breathing so character is never a stiff cutout!
        bob_y = math.sin(t * 2.4 * speed) * 1.8
        dyn_head_tilt += math.sin(t * 1.5 * speed + 0.4) * 1.4
        dyn_hair_sway += math.sin(t * 2.0 * speed - 0.6) * 3.0

    if mode == "stride":
        dyn_hair_sway -= 9.0

    ctx.save()
    ctx.translate(cx, foot_y)
    ctx.scale(max(0.05, scale), max(0.05, scale))

    # Ground contact shadow
    if shadow:
        sh_w = (64.0 if is_fem else 66.0) + (15.0 if is_fem else 16.0) * abs_c + (10.0 if mode in ("stride", "strain", "walk", "run") else 0.0)
        sh_scale = max(0.75, 1.0 + bob_y * 0.012)
        draw_oval(ctx, dyn_lean * 0.8, 5.0, sh_w * sh_scale, 11.5 * sh_scale, 0.0, shadow_col, alpha=shadow_alpha * alpha)

    leg_h = 130.0 if is_fem else 128.0
    torso_h = 142.0 if is_fem else 146.0
    hip_y = -leg_h + 6.0 + bob_y
    torso_top_y = hip_y - torso_h
    head_R = 63.0 if is_fem else 64.0
    head_cy = torso_top_y - head_R + 7.0
    has_skirt = (is_fem and outfit in ("suit", "shirt", "labcoat", "uniform", "casual")) if skirt is None else skirt

    # --- 3D-PROJECTED LEGS ---
    hip_span = 20.0 if is_fem else 22.0
    leg_lw = 10.6 if is_fem else 11.5
    foot_rx, foot_ry = (15.0, 7.6) if is_fem else (16.0, 8.2)
    leg_start_y = hip_y + (16.0 if has_skirt else -2.0)

    def leg_geom(side):
        lat_h = side * hip_span
        lat_k = side * (hip_span + (4.0 if is_fem else 5.0))
        lat_f = side * (hip_span + (8.0 if is_fem else 9.0))
        fwd_h = 0.0
        fwd_k = side * 6.0
        fwd_f = side * 12.0
        fy = -4.0
        ftilt = 0.0
        ky = hip_y + leg_h * 0.50

        if mode in ("walk", "run"):
            # Smooth sinusoidal walking/running stride with ground contact & foot lift!
            cyc = phase + (0.0 if side == -1 else math.pi)
            sw = math.sin(cyc)
            lift = max(0.0, math.cos(cyc))
            stride_amp = 42.0 if mode == "walk" else 62.0
            lift_amp = 20.0 if mode == "walk" else 38.0
            dir_sign = 1.0 if abs(s) > 0.15 else (1.0 if c >= 0 else -1.0)
            fwd_f = sw * stride_amp * dir_sign
            fwd_k = (sw * 0.55 + lift * 0.35) * stride_amp * dir_sign
            fy = -4.0 - lift * lift_amp
            ky = hip_y + leg_h * 0.50 - lift * (lift_amp * 0.55)
            ftilt = -lift * (18.0 if mode == "walk" else 28.0) * (1.0 if s >= 0 else -1.0)
        elif mode == "stride":
            dir_s = -1.0 if c < 0 else 1.0
            fwd_k = side * dir_s * 24.0
            fwd_f = side * dir_s * 44.0
            if side == -1:
                fy = -12.0
                ftilt = -18.0 * (1 if s >= 0 else -1)
        elif mode == "strain":
            lat_f = side * (hip_span + (17.0 if is_fem else 18.0))
            fwd_k = 14.0 + side * 8.0
            fwd_f = 24.0 + side * 14.0
        elif mode == "akimbo":
            lat_k = side * (hip_span + (7.0 if is_fem else 8.0))
            lat_f = side * (hip_span + (14.0 if is_fem else 16.0))
        elif mode in ("wave_greet", "wave"):
            if side == 1:
                lat_f = side * (hip_span + (14.0 if is_fem else 15.0))
                fy = -5.0

        hx = lat_h * c + fwd_h * s
        kx = lat_k * c + fwd_k * s
        fx = lat_f * c + fwd_f * s
        z = -lat_h * s
        foot_dir = s if abs(s) > 0.35 else (side * c * 0.78)
        return z, (hx, leg_start_y, kx, ky, fx, fy, foot_dir, ftilt)

    legs = [leg_geom(-1), leg_geom(1)]
    for z, lg in sorted(legs, key=lambda item: item[0]):
        draw_stick_leg(ctx, *lg, lw=leg_lw, foot_rx=foot_rx, foot_ry=foot_ry, alpha=alpha)

    # --- UPPER BODY (with dynamic spine lean) ---
    ctx.save()
    ctx.translate(0.0, hip_y)
    ctx.rotate(math.radians(dyn_lean))
    ctx.translate(0.0, -hip_y)

    is_pure_back = (c <= -0.45)

    # Female / long_male pure-front under hair (behind torso)
    if is_fem and (not is_pure_back) and abs_hs <= 0.25:
        ctx.save()
        ctx.translate(0.0, head_cy)
        ctx.rotate(math.radians(dyn_head_tilt * 0.45))
        draw_female_hair_behind_torso(
            ctx, hyaw, R=head_R, hair_color=hair_color, hair_style=hair_style, hair_clip=hair_clip,
            sway=dyn_hair_sway, alpha=alpha,
            character_id=character_id, allow_vivid_hair=allow_vivid_hair,
        )
        ctx.restore()
    elif (not is_fem) and (hair_style == "long_male") and (not is_pure_back) and abs_hs <= 0.25:
        ctx.save()
        ctx.translate(0.0, head_cy)
        ctx.rotate(math.radians(dyn_head_tilt * 0.45))
        draw_male_long_hair_behind_torso(
            ctx, hyaw, R=head_R, hair_color=hair_color, sway=dyn_hair_sway, alpha=alpha,
            character_id=character_id, allow_vivid_hair=allow_vivid_hair,
        )
        ctx.restore()

    shoulder_span = 44.0 if is_fem else 47.0
    arm_lw = 10.2 if is_fem else 11.0
    hand_sc = 0.95 if is_fem else 1.0

    def arm_geom(side):
        sy = torso_top_y + 20.0
        lat_s, fwd_s = side * shoulder_span, 0.0
        lat_e, dy_e, fwd_e = side * (shoulder_span + (24.0 if is_fem else 26.0)), (60.0 if is_fem else 62.0), -8.0
        lat_h, dy_h, fwd_h = side * (shoulder_span + (14.0 if is_fem else 15.0)), (116.0 if is_fem else 120.0), 14.0

        if mode in ("walk", "run"):
            cyc = phase + (math.pi if side == -1 else 0.0)
            sw = math.sin(cyc)
            amp = 46.0 if mode == "walk" else 68.0
            bend = 12.0 if mode == "walk" else 34.0
            lat_e = side * (shoulder_span + 16.0)
            dy_e = 56.0 - max(0.0, sw) * (bend * 0.5)
            fwd_e = sw * (amp * 0.55)
            lat_h = side * (shoulder_span + 12.0)
            dy_h = 106.0 - bend - max(0.0, sw) * 18.0
            fwd_h = sw * amp + (18.0 if mode == "run" else 8.0)

        elif mode == "talk":
            g1 = math.sin(t * 3.8 * speed)
            g2 = math.cos(t * 2.9 * speed + 0.8)
            if side == 1:
                lat_e, dy_e, fwd_e = shoulder_span + 22.0, 48.0 - g1 * 8.0, 22.0 + g1 * 10.0
                lat_h, dy_h, fwd_h = shoulder_span + 28.0 + g1 * 12.0, 12.0 - g1 * 18.0, 48.0 + g1 * 12.0
            else:
                lat_e, dy_e, fwd_e = -shoulder_span - 24.0, 52.0 + g2 * 6.0, 14.0 + g2 * 8.0
                lat_h, dy_h, fwd_h = -shoulder_span - 22.0 - g2 * 10.0, 34.0 - g2 * 14.0, 34.0 + g2 * 10.0

        elif mode in ("wave_greet", "wave"):
            w_osc = math.sin(t * 9.5 * speed) * 16.0 if live else 0.0
            if side == -1:
                lat_e, dy_e, fwd_e = -shoulder_span - 36.0, 18.0, 10.0
                lat_h, dy_h, fwd_h = -shoulder_span - 48.0 + w_osc, -46.0 + abs(w_osc) * 0.25, 18.0
            else:
                lat_e, dy_e, fwd_e = shoulder_span + (32.0 if is_fem else 34.0), 54.0, -6.0
                lat_h, dy_h, fwd_h = shoulder_span + (2.0 if is_fem else 4.0), 102.0, 8.0

        elif mode == "present":
            # Automatically extend the forward/open-side arm so facing-left (324°/288°) presents cleanly!
            active_side = -1 if s < -0.15 else 1
            pulse = math.sin(t * 4.0 * speed) * 8.0 if live else 0.0
            if side == active_side:
                lat_e, dy_e, fwd_e = side * (shoulder_span + 22.0), 44.0 - pulse * 0.4, 26.0
                lat_h, dy_h, fwd_h = side * (shoulder_span + 34.0), -14.0 - pulse, 57.0
            else:
                lat_e, dy_e, fwd_e = side * (shoulder_span + 23.0), 59.0, -15.0
                lat_h, dy_h, fwd_h = side * (shoulder_span + 13.0), 112.0, 4.0

        elif mode == "thinking":
            if side == 1:
                lat_e, dy_e, fwd_e = shoulder_span + 12.0, 49.0, 37.0
                lat_h, dy_h, fwd_h = 8.0, -13.0, 53.0
            else:
                lat_e, dy_e, fwd_e = -shoulder_span - 18.0, 57.0, -23.0
                lat_h, dy_h, fwd_h = -18.0, 102.0, -33.0

        elif mode == "glance":
            if side == -1:
                lat_e, dy_e, fwd_e = -shoulder_span - 24.0, 44.0, 22.0
                lat_h, dy_h, fwd_h = -shoulder_span - 20.0, -4.0, 48.0
            else:
                lat_e, dy_e, fwd_e = shoulder_span + 21.0, 61.0, -10.0
                lat_h, dy_h, fwd_h = shoulder_span + 11.0, 114.0, 12.0

        elif mode == "stride":
            if side == -1:
                lat_e, dy_e, fwd_e = -shoulder_span - 18.0, 55.0, 26.0
                lat_h, dy_h, fwd_h = -shoulder_span - 12.0, 104.0, 55.0
            else:
                lat_e, dy_e, fwd_e = shoulder_span + 18.0, 57.0, -25.0
                lat_h, dy_h, fwd_h = shoulder_span + 12.0, 104.0, -47.0

        elif mode == "akimbo":
            lat_e, dy_e, fwd_e = side * (shoulder_span + (36.0 if is_fem else 38.0)), 53.0, -4.0
            lat_h, dy_h, fwd_h = side * (shoulder_span + (2.0 if is_fem else 4.0)), 102.0, 8.0

        elif mode == "back_wave":
            w_osc = math.sin(t * 9.5 * speed) * 14.0 if live else 0.0
            if side == 1:
                lat_e, dy_e, fwd_e = shoulder_span + 34.0, 16.0, 6.0
                lat_h, dy_h, fwd_h = shoulder_span + 47.0 + w_osc, -51.0, 10.0
            else:
                lat_e, dy_e, fwd_e = -shoulder_span - 21.0, 59.0, 10.0
                lat_h, dy_h, fwd_h = -shoulder_span - 13.0, 112.0, 23.0

        elif mode == "worried_back":
            if side == 1:
                lat_e, dy_e, fwd_e = shoulder_span + 24.0, 44.0, 22.0
                lat_h, dy_h, fwd_h = shoulder_span + 14.0, -2.0, 46.0
            else:
                lat_e, dy_e, fwd_e = -shoulder_span - 20.0, 61.0, -8.0
                lat_h, dy_h, fwd_h = -shoulder_span - 10.0, 114.0, 10.0

        elif mode == "strain":
            shk = math.sin(t * 24.0) * 3.0 if live else 0.0
            lat_e, dy_e, fwd_e = side * (shoulder_span + 23.0), 40.0 + shk, 29.0
            lat_h, dy_h, fwd_h = side * (shoulder_span + 15.0), 16.0 - shk, 62.0

        elif mode in ("tie_adjust", "hair_touch"):
            if side == 1:
                lat_e, dy_e, fwd_e = shoulder_span + (28.0 if is_fem else 24.0), 44.0, 22.0
                lat_h, dy_h, fwd_h = (16.0 if is_fem else 8.0), (8.0 if is_fem else 16.0), 50.0
            else:
                lat_e, dy_e, fwd_e = -shoulder_span - 30.0, 56.0, -4.0
                lat_h, dy_h, fwd_h = -shoulder_span - (2.0 if is_fem else 4.0), 103.0, 9.0

        sx = lat_s * c + fwd_s * s
        ex = lat_e * c + fwd_e * s
        ey = sy + dy_e
        hx = lat_h * c + fwd_h * s
        hy = sy + dy_h
        z = (-lat_s * s) * 0.6 + ((fwd_h * c - lat_h * s) * 0.4)
        return z, (sx, sy, ex, ey, hx, hy)

    arms = [arm_geom(-1), arm_geom(1)]

    # Layer 2: Far arm(s) behind torso
    for z, am in arms:
        if z < -2.0:
            draw_stick_arm(ctx, *am, lw=arm_lw, hand_scale=hand_sc, alpha=alpha)

    # Layer 3: Flexible tailored sleeveless torso outfit + neck accessory
    ctx.save()
    ctx.translate(0.0, torso_top_y)
    draw_torso_outfit(ctx, yaw, gender=gender, outfit=outfit, outfit_colors=outfit_colors, skirt=has_skirt, tie=tie, torso_h=torso_h, alpha=alpha)
    if neck_accessory:
        top_w_na = (31.0 + 19.0 * abs_c) if is_fem else (34.0 + 22.0 * abs_c)
        draw_neck_accessory(ctx, yaw, top_w_na, torso_h, gender=gender, neck_accessory=neck_accessory, neck_color=neck_accessory_color, alpha=alpha)
    ctx.restore()

    # Layer 4 & 5: Head + Hair & Near Arm(s) properly depth-sorted
    if is_fem:
        if is_pure_back:
            for z, am in arms:
                if z >= -2.0:
                    draw_stick_arm(ctx, *am, lw=arm_lw, hand_scale=hand_sc, alpha=alpha)
            ctx.save()
            ctx.translate(0.0, head_cy)
            ctx.rotate(math.radians(dyn_head_tilt * 0.6))
            draw_female_back_hair_full(
                ctx, hyaw, R=head_R, hair_color=hair_color, hair_style=hair_style, hair_clip=hair_clip,
                sway=dyn_hair_sway, sweat=sweat, t=t, hat=hat, hat_color=hat_color,
                head_accessory=head_accessory, accessory_color=accessory_color, alpha=alpha,
                character_id=character_id, allow_vivid_hair=allow_vivid_hair,
            )
            ctx.restore()
        else:
            ctx.save()
            ctx.translate(0.0, head_cy)
            ctx.rotate(math.radians(dyn_head_tilt))
            draw_female_head_and_seamless_hair(
                ctx, hyaw, R=head_R, hair_color=hair_color, hair_style=hair_style, hair_clip=hair_clip,
                expr=expr, sweat=sweat, blush=blush, sway=dyn_hair_sway,
                t=t, talk=talk, blink_phase=blink_phase, glasses=glasses,
                facial_hair=facial_hair, facial_hair_color=facial_hair_color,
                eyebrow_style=eyebrow_style, age_lines=age_lines,
                hat=hat, hat_color=hat_color, head_accessory=head_accessory, accessory_color=accessory_color,
                alpha=alpha, character_id=character_id, allow_vivid_hair=allow_vivid_hair,
            )
            ctx.restore()
            for z, am in arms:
                if z >= -2.0:
                    draw_stick_arm(ctx, *am, lw=arm_lw, hand_scale=hand_sc, alpha=alpha)
    else:
        for z, am in arms:
            if z >= -2.0:
                draw_stick_arm(ctx, *am, lw=arm_lw, hand_scale=hand_sc, alpha=alpha)
        ctx.save()
        ctx.translate(0.0, head_cy)
        ctx.rotate(math.radians(dyn_head_tilt))
        draw_male_head_and_hair(
            ctx, hyaw, R=head_R, hair_color=hair_color, hair_style=hair_style,
            expr=expr, sweat=sweat, blush=blush,
            t=t, talk=talk, blink_phase=blink_phase, glasses=glasses,
            facial_hair=facial_hair, facial_hair_color=facial_hair_color,
            eyebrow_style=eyebrow_style, age_lines=age_lines,
            hat=hat, hat_color=hat_color, head_accessory=head_accessory, accessory_color=accessory_color,
            sway=dyn_hair_sway, alpha=alpha,
            character_id=character_id, allow_vivid_hair=allow_vivid_hair,
        )
        ctx.restore()

    # Optional crisp animation flourishes
    show_arcs = motion_arcs if motion_arcs is not None else (mode in ("wave_greet", "wave", "back_wave"))
    show_spark = sparkle if sparkle is not None else (mode in ("present", "tie_adjust", "hair_touch"))
    if show_arcs:
        arc_col = "#2D6A74" if is_fem else "#3B5E80"
        if mode == "back_wave":
            _, (_, _, _, _, hx, hy) = arms[1]
            draw_motion_arcs(ctx, hx - 6.0, hy - 4.0, radius=24.0, start_deg=145, end_deg=225, col=arc_col, alpha=0.52 * alpha)
        else:
            _, (_, _, _, _, hx, hy) = arms[0]
            draw_motion_arcs(ctx, hx - 8.0, hy - 4.0, radius=24.0, start_deg=145, end_deg=225, col=arc_col, alpha=0.52 * alpha)
    if show_spark:
        sp_r = 12.5 * (0.85 + 0.25 * math.sin(t * 7.0)) if live else 12.5
        if mode == "present":
            p_idx = 0 if s < -0.15 else 1
            sp_dir = -1.0 if s < -0.15 else 1.0
            _, (_, _, _, _, hx, hy) = arms[p_idx]
            draw_sparkle(ctx, hx + sp_dir * 18.0, hy - 22.0, r=sp_r, col=GOLD_ACC, alpha=alpha)
        else:
            draw_sparkle(ctx, -74.0, torso_top_y - 12.0, r=sp_r, col=GOLD_ACC, alpha=alpha)

    ctx.restore()
    ctx.restore()


def compute_locomotion_motion(
    t_elapsed: float,
    anim: str = "walk",
    yaw_deg: float = 72.0,
    scale: float = 1.0,
    speed: float = 1.0,
    camera_mode: str = "world",
    start_x: float = 0.0,
    end_x: float | None = None,
    arrive_anim: str = "idle",
    fit_duration: float | None = None,
    min_walk_speed: float = 0.45,
):
    """
    Compute slip-free world translation OR opposite-direction tracking-camera parallax
    scroll offsets so moving characters (`walk`, `run`, `stride`) NEVER walk in place.

    Rules:
      - `camera_mode="world"`: Fixed camera — NEVER use `clamp(start_x + dx)` with hardcoded
        `anim="walk"`! Instead pass `start_x` & `end_x` (and optionally `fit_duration`) and forward
        `cx=m["cx"]`, `anim=m["anim"]`, `speed=m["speed"]` directly to `draw_canonical_character(...)`.
        Upon reaching `end_x`, `m["anim"]` automatically transitions to `arrive_anim` (default `"idle"`)
        so characters stop walking cleanly instead of frozen-treadmilling at a clamp boundary!
      - `camera_mode="track"`: Focus/tracking camera — character stays anchored (`cx = start_x`,
        `char_dx = 0`), while ground, props & background scroll horizontally in the EXACT OPPOSITE
        direction (`ground_scroll_x = -disp`, `mid_scroll_x = -0.55*disp`, `bg_scroll_x = -0.22*disp`).
        Reserve `"track"` for open outdoor/corridor/street plates (never boxed perspective rooms).
    """
    mode = (anim or "idle").strip().lower()
    s = math.sin(math.radians(yaw_deg))
    dir_x = 1.0 if s > 0.08 else (-1.0 if s < -0.08 else 0.0)
    sx0 = float(start_x)
    te = max(0.0, float(t_elapsed))

    if mode == "walk":
        stride_amp, omega = 42.0, 6.8
    elif mode == "run":
        stride_amp, omega = 62.0, 10.5
    elif mode == "stride":
        stride_amp, omega = 44.0, 6.0
    else:
        return {
            "cx": sx0,
            "char_dx": 0.0,
            "anim": mode,
            "speed": float(speed),
            "arrived": False,
            "ground_scroll_x": 0.0,
            "mid_scroll_x": 0.0,
            "bg_scroll_x": 0.0,
            "dir_x": dir_x,
            "vx": 0.0,
            "camera_mode": camera_mode,
        }

    # Exact slip-free stride velocity matching `draw_canonical_character` leg kinematics
    base_vx_unit = (2.0 * stride_amp * (omega / math.pi)) * max(0.05, float(scale))

    if str(camera_mode).strip().lower() == "track":
        vx = base_vx_unit * float(speed) * s
        disp = vx * te
        return {
            "cx": sx0,
            "char_dx": 0.0,
            "anim": mode,
            "speed": float(speed),
            "arrived": False,
            "ground_scroll_x": -disp,
            "mid_scroll_x": -disp * 0.55,
            "bg_scroll_x": -disp * 0.22,
            "dir_x": dir_x,
            "vx": vx,
            "camera_mode": "track",
        }

    if end_x is not None:
        ex0 = float(end_x)
        dist = ex0 - sx0
        if abs(dist) < 1e-3:
            return {
                "cx": ex0,
                "char_dx": dist,
                "anim": arrive_anim,
                "speed": float(speed),
                "arrived": True,
                "ground_scroll_x": 0.0,
                "mid_scroll_x": 0.0,
                "bg_scroll_x": 0.0,
                "dir_x": dir_x,
                "vx": 0.0,
                "camera_mode": "world",
            }
        travel_sign = 1.0 if dist > 0.0 else -1.0
        s_eff = abs(s) if abs(s) > 0.12 else 0.85
        if fit_duration is not None and float(fit_duration) > 0.05:
            eff_speed = max(float(min_walk_speed), abs(dist) / (base_vx_unit * s_eff * float(fit_duration)))
        else:
            eff_speed = max(0.10, float(speed))
        vx_mag = base_vx_unit * eff_speed * s_eff
        t_arrive = abs(dist) / max(1e-3, vx_mag)
        if te >= t_arrive:
            return {
                "cx": ex0,
                "char_dx": dist,
                "anim": arrive_anim,
                "speed": eff_speed,
                "arrived": True,
                "ground_scroll_x": 0.0,
                "mid_scroll_x": 0.0,
                "bg_scroll_x": 0.0,
                "dir_x": travel_sign,
                "vx": 0.0,
                "camera_mode": "world",
            }
        cx_now = sx0 + travel_sign * vx_mag * te
        return {
            "cx": cx_now,
            "char_dx": cx_now - sx0,
            "anim": mode,
            "speed": eff_speed,
            "arrived": False,
            "ground_scroll_x": 0.0,
            "mid_scroll_x": 0.0,
            "bg_scroll_x": 0.0,
            "dir_x": travel_sign,
            "vx": travel_sign * vx_mag,
            "camera_mode": "world",
        }

    vx = base_vx_unit * float(speed) * s
    disp = vx * te
    return {
        "cx": sx0 + disp,
        "char_dx": disp,
        "anim": mode,
        "speed": float(speed),
        "arrived": False,
        "ground_scroll_x": 0.0,
        "mid_scroll_x": 0.0,
        "bg_scroll_x": 0.0,
        "dir_x": dir_x,
        "vx": vx,
        "camera_mode": "world",
    }
