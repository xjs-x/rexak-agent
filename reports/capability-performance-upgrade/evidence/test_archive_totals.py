from datetime import UTC, datetime, timedelta

import pytest
from archive_totals import union_seconds, usage


def test_overlap():
    def at(ms):
        return datetime(2026, 1, 1, tzinfo=UTC) + timedelta(milliseconds=ms)

    rows = [(at(50), at(150)), (at(0), at(100)), (at(50), at(70))]
    assert union_seconds(rows) == 0.15
    assert union_seconds([rows[0], rows[0]]) == 0.1
    assert union_seconds([*rows, (at(200), at(250))]) == 0.2
    with pytest.raises(ValueError):
        union_seconds([(at(20), at(10))])


def test_incomplete_amounts():
    records = [{"input_tokens": 3, "output_tokens": 0}, {"input_tokens": None, "output_tokens": 1}]
    amounts = usage(records)
    assert amounts["input_tokens"] == {"known_subtotal": 3, "missing": 1, "total": None}
    assert amounts["output_tokens"]["total"] == 1
    assert amounts["cache_read_tokens"]["known_subtotal"] is None
    assert usage([])["input_tokens"]["total"] is None
