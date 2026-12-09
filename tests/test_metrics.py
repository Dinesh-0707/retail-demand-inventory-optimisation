import numpy as np

from rdie import metrics as M


def test_wape_mae_bias():
    y = np.array([[10.0, 20.0]]); f = np.array([[12.0, 18.0]])
    assert M.wape(y, f) == (2 + 2) / 30
    assert M.mae(y, f) == 2.0
    assert M.bias(y, f) == 0.0


def test_rmsse_perfect_is_zero_and_naive_is_one():
    train = np.array([[1.0, 3.0, 2.0, 4.0]])
    assert M.rmsse(np.array([[5.0]]), np.array([[5.0]]), train) == 0
    scale = np.mean(np.diff(train, axis=1) ** 2)
    assert np.isclose(M.rmsse(np.array([[3.0]]), np.array([[3.0 + np.sqrt(scale)]]), train), 1.0)


def test_pinball_matches_definition():
    y = np.array([[10.0]]); q = np.array([[[8.0, 12.0]]]); qs = [0.1, 0.9]
    out = M.pinball(y, q, qs)
    assert np.isclose(out[0], 0.1 * 2) and np.isclose(out[1], (0.9 - 1) * (10 - 12))


def test_coverage_and_calibration():
    y = np.array([[1.0, 5.0, 9.0]])
    assert M.coverage(y, np.array([[0, 0, 0]]), np.array([[2, 6, 8]])) == 2 / 3
    q = np.array([[[2.0], [6.0], [8.0]]])
    assert np.isclose(M.quantile_calibration(y, q, [0.5])[0], 2 / 3)
