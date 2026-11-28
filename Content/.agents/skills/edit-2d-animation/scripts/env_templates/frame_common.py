"""
Thin wrapper forwarding to the official `Edit-2d-animation` skill typography & watermark engine
(`../typography_engine.py`, bundled Nunito Vietnamese fonts).
"""

import os
import sys

SKILL_SCRIPTS = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if SKILL_SCRIPTS not in sys.path:
    sys.path.insert(0, SKILL_SCRIPTS)

from typography_engine import (
    draw_ft_text,
    draw_kinetic_caption,
    draw_callout_note,
    draw_badge_label,
    draw_kila_watermark,
)
