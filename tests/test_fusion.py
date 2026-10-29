import numpy as np

from atlas.fusion import fused_best


def test_fused_best_is_the_per_name_mix_then_the_best_name():
    cos = np.array([[0.9, 0.2], [0.1, 0.4]])
    ts = np.array([[0.0, 1.0], [1.0, 0.0]])
    out = fused_best(cos, ts, [0.0, 0.5, 1.0])
    assert out[0.0].tolist() == [0.9, 0.4]  # w = 0 is the encoder alone
    assert out[1.0].tolist() == [1.0, 1.0]  # w = 1 is token-set alone
    assert np.allclose(out[0.5], [0.6, 0.55])  # best of (0.45, 0.6) and (0.55, 0.2)
