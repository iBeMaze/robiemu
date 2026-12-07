"""Fester Zeitschritt (F-33) und Broadcast-Zeitplan (M10): reine Zeitlogik ohne Uhr."""

from __future__ import annotations

import random

import pytest

from robiemu.realtime import BroadcastSchedule, FixedStepAccumulator


def test_f33_fraction_stays_pending_when_steps_are_dropped() -> None:
    """Regression F-33: dt = 0.01 s, max_steps = 5, elapsed = 0.105 s."""
    acc = FixedStepAccumulator(0.01, max_steps=5)
    assert acc.advance(0.105) == 5
    assert acc.dropped == pytest.approx(0.05, abs=1e-12)
    assert acc.pending == pytest.approx(0.005, abs=1e-12)
    # Der Rest wirkt im nächsten Aufruf weiter: 0.005 + 0.005 = ein voller Schritt.
    assert acc.advance(0.005) == 1
    assert acc.pending == pytest.approx(0.0, abs=1e-12)


def test_f33_example_from_review_keeps_remainder() -> None:
    """Das Beispiel aus F-33: advance(0.1234) mit max_steps = 10 verliert die 0.0034 s nicht mehr."""
    acc = FixedStepAccumulator(0.01, max_steps=10)
    assert acc.advance(0.1234) == 10
    assert acc.dropped == pytest.approx(0.02, abs=1e-12)
    assert acc.pending == pytest.approx(0.0034, abs=1e-12)


@pytest.mark.parametrize("seed", range(5))
def test_time_balance_invariant_over_many_calls(seed: int) -> None:
    """Summe elapsed = Schritte · dt + dropped + pending, auch mit Überläufen zwischendurch."""
    rng = random.Random(seed)
    dt = 0.01
    acc = FixedStepAccumulator(dt, max_steps=5)
    total, steps = 0.0, 0
    for _ in range(5000):
        elapsed = rng.choice((rng.uniform(0, 0.02), rng.uniform(0, 0.2)))   # gemischt: normal und Rückstau
        total += elapsed
        done = acc.advance(elapsed)
        assert 0 <= done <= 5
        assert 0.0 <= acc.pending < dt + 1e-9
        steps += done
        assert steps * dt + acc.dropped + acc.pending == pytest.approx(total, abs=1e-6)
    assert acc.dropped > 0                      # der Test hat tatsächlich Überläufe erzeugt


def test_no_drop_without_backlog() -> None:
    acc = FixedStepAccumulator(0.01, max_steps=10)
    for _ in range(1000):
        acc.advance(0.0101)
    assert acc.dropped == 0.0


# --------------------------------------------------------------------------- Broadcast-Zeitplan


def test_schedule_has_no_drift_when_on_time() -> None:
    """Pünktliche Takte bleiben exakt auf dem Raster start + k · period."""
    period = 1 / 30
    schedule = BroadcastSchedule(period, start=100.0)
    for k in range(1, 3001):
        now = schedule.next_at + 0.0004            # jeder Takt leicht verspätet
        schedule.tick(now)
        assert schedule.next_at == pytest.approx(100.0 + (k + 1) * period, abs=1e-9)
    assert schedule.skipped == 0


def test_schedule_skips_instead_of_catching_up() -> None:
    """Nach einer Blockade von 0.5 s folgt genau ein Takt, keine Serie von 15 Takten."""
    period = 1 / 30
    schedule = BroadcastSchedule(period, start=0.0)
    schedule.tick(schedule.next_at)
    blocked_until = schedule.next_at + 0.5
    schedule.tick(blocked_until)
    assert schedule.next_at > blocked_until
    assert schedule.delay(blocked_until) <= period
    assert schedule.skipped == 15


def test_schedule_early_wakeup_is_not_a_double_tick() -> None:
    schedule = BroadcastSchedule(0.1, start=0.0)
    schedule.tick(0.0999999)
    assert schedule.next_at == pytest.approx(0.2)
    assert schedule.delay(0.0999999) > 0.09
