"""Widgets pop in from scale ~0: no Pillow error for inverted inner boxes (Pillow >= 11 raises)."""
import numpy as np
from PIL import Image

import inthistown.ui_game as U


def test_tag_pop_in_all_ages():
    canvas = Image.new("RGBA", (1080, 1920), (0, 0, 0, 255))
    tr = [(540, 900, 10.0, True)] * 120
    for extra in (dict(text="WRONG WAY", icon="excl", color=[255, 59, 48], scale=0.85), dict(text="DAY CITY")):
        for age in np.linspace(0, 0.4, 81):
            U.draw_ui(canvas, [dict(type="ui_tag", t0=0.0, t1=2.0, track=tr, f0=0, **extra)], float(age))
