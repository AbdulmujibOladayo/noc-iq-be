"""Edge-case tests for SLA analytics (#1252, app/services/analytics/trend_aggregator.py)
and cache_utils (#1255, app/utils/cache.py)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.utils import cache as cache_module
from app.services.analytics.trend_aggregator import TrendAggregator


def test_aggregate_hourly_buckets_and_stats():
    metrics = [
        {"timestamp": datetime(2024, 1, 1, 10, 5), "value": 2},
        {"timestamp": datetime(2024, 1, 1, 10, 50), "value": 4},
        {"timestamp": datetime(2024, 1, 1, 11, 1), "value": 1},
    ]
    result = TrendAggregator.aggregate(metrics, "hourly")
    assert [b["count"] for b in result] == [2, 1]
    assert result[0]["bucket_start"] == "2024-01-01T10:00:00Z" and result[0]["avg"] == 3.0


def test_aggregate_skips_bad_rows_and_normalises_timezones():
    tz = timezone(timedelta(hours=2))
    metrics = [
        {"timestamp": "not-a-datetime", "value": 1},
        {"timestamp": datetime(2024, 1, 1, 12, 30, tzinfo=tz), "value": "bad"},
        {"timestamp": datetime(2024, 1, 1, 12, 30, tzinfo=tz), "value": 5},
    ]
    result = TrendAggregator.aggregate(metrics, "hourly")
    assert len(result) == 1 and result[0]["bucket_start"] == "2024-01-01T10:00:00Z"


def test_aggregate_rejects_unknown_window():
    with pytest.raises(ValueError):
        TrendAggregator.aggregate([], "monthly")


def test_cache_expiry_keeps_stale_entry_for_meta(monkeypatch):
    clock = [100.0]
    monkeypatch.setattr(cache_module.time, "monotonic", lambda: clock[0])
    cache = cache_module.TTLCache(ttl_seconds=10)
    cache.set("k", "v")
    clock[0] = 111.0
    meta = cache.get_with_meta("k")
    assert meta.value == "v" and meta.is_expired and meta.age_seconds == 11.0
    assert cache.get("k") is None and cache.get_with_meta("k") is None


def test_cache_invalidate_prefix_and_missing_keys():
    cache = cache_module.TTLCache(ttl_seconds=60)
    cache.set("dash:a", 1)
    cache.set("dash:b", 2)
    cache.set("other", 3)
    cache.invalidate_prefix("dash:")
    cache.invalidate("never-set")
    assert cache.get("dash:a") is None and cache.get("other") == 3
