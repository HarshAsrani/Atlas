from atlas.power import minimum_detectable_effect, simulate_power

POS = [0.1 * (i % 10) for i in range(50)]  # 60% are above the threshold the negatives set
NEG = [0.02 * (i % 20) for i in range(100)]
KW = dict(fpr=0.05, n_sims=30, n_boot=60)


def power(delta, discordant, n_pos=100):
    return simulate_power(POS, NEG, delta, discordant, n_pos, 400, **KW)


def test_power_rises_with_the_gain_and_is_reproducible():
    assert power(0.01, 0.1) < power(0.05, 0.1) < power(0.10, 0.1)
    assert power(0.05, 0.1) == power(0.05, 0.1)


def test_more_disagreement_makes_a_gain_harder_to_detect():
    assert power(0.05, 0.30) < power(0.05, 0.05)


def test_the_net_gain_is_the_gain_asked_for_even_when_hits_are_scarce():
    # No pilot score is a hit, so B cannot lose anything; it must still gain only delta.
    pos, neg = [0.1] * 50, [0.5] * 100
    assert simulate_power(pos, neg, 0.01, 0.6, 100, 400, fpr=0.05, n_sims=20, n_boot=40) < 0.5


def test_minimum_detectable_effect_is_the_first_gain_that_reaches_the_target():
    mde, tried = minimum_detectable_effect(POS, NEG, 0.1, 100, 400, max_points=20, **KW)
    assert mde is not None and tried[mde] >= 0.8
    assert mde - 1 not in tried or tried[mde - 1] < 0.8
    assert minimum_detectable_effect(POS, NEG, 0.1, 20, 40, max_points=1, **KW)[0] is None
