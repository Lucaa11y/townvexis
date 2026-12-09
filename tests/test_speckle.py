"""Black-pixel artifact detector (qa.speckle_density) and the clean-shadow switch of the renderer."""
import numpy as np

from inthistown.qa import SPECKLE_FAIL, speckle_density


def test_speckle_detects_stochastic_noise():
    rng = np.random.default_rng(1)
    a = np.full((400, 300), 170.0)
    a[rng.random(a.shape) < 0.01] = 60.0          # 1 % isolated dark pixels = noisy soft shadow at 1 sample
    assert speckle_density(a.astype(np.uint8)) > SPECKLE_FAIL


def test_speckle_ignores_clean_shading_and_edges():
    a = np.full((400, 300), 170.0)
    a[:, 150:] = 60.0                             # hard shadow edge
    a[200:203, :] = 30.0                          # thin dark line (window frame)
    a += np.linspace(0, 20, 300)[None, :]         # smooth gradient
    assert speckle_density(a.astype(np.uint8)) < 5


def test_clean_shadow_mode_switch():
    from inthistown.render.blender_scene import clean_shadow_mode
    assert clean_shadow_mode({"eevee_samples": 1})
    assert clean_shadow_mode({"eevee_samples": 16, "shadow_mode": "clean"})
    assert not clean_shadow_mode({"eevee_samples": 16})
    assert not clean_shadow_mode({"eevee_samples": 1, "shadow_mode": "soft"})
