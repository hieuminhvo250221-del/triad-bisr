import random
from itertools import combinations

from triad.ecc import CODE32, CODE_BITS, COLUMNS, DATA_BITS, decode, encode


def test_columns_are_distinct_and_odd():
    assert len(set(COLUMNS)) == DATA_BITS
    assert all(c.bit_count() % 2 == 1 and c.bit_count() >= 3 for c in COLUMNS)


def test_single_errors_are_corrected_and_double_errors_detected():
    rng = random.Random(1)
    for _ in range(300):
        data = rng.getrandbits(DATA_BITS)
        code = encode(data)
        assert decode(code) == (data, False, False)
        for i in range(CODE_BITS):
            assert decode(code ^ 1 << i) == (data, True, False)
        for i, j in combinations(range(CODE_BITS), 2):
            _, ce, ue = decode(code ^ 1 << i ^ 1 << j)
            assert ue and not ce


def test_code39_columns_are_distinct_and_odd():
    r, cols = CODE32
    assert r == 7 and len(cols) == 32 and len(set(cols)) == 32
    assert all(c.bit_count() % 2 == 1 and c.bit_count() >= 3 for c in cols)
    assert all(c < 1 << r for c in cols)


def test_code39_single_and_double_errors():
    cols = CODE32[1]
    rng = random.Random(2)
    samples = [0, (1 << 32) - 1] + [1 << i for i in range(32)] + \
        [rng.getrandbits(32) for _ in range(64)]
    for data in samples:
        code = encode(data, cols)
        assert decode(code, cols) == (data, False, False)
        for i in range(39):
            assert decode(code ^ 1 << i, cols) == (data, True, False)
        for i, j in combinations(range(39), 2):
            _, ce, ue = decode(code ^ 1 << i ^ 1 << j, cols)
            assert ue and not ce
