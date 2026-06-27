"""Transparent feed ranking: fixed weights, an explainable score, and
human-readable reasons per card. Not ML — easy to tune and reason about.

    score = w_recency*recency + w_proximity*proximity + w_interest*interest
          + w_urgency*spots_left_urgency + w_host*host_reliability
          - penalties(full)
"""

from dataclasses import dataclass
from datetime import datetime, timedelta

# Tunable weights (sum ~= 1.0 before penalties).
W_RECENCY = 0.25
W_PROXIMITY = 0.25
W_INTEREST = 0.30
W_URGENCY = 0.10
W_HOST = 0.10

FULL_PENALTY = 0.5

RECENCY_HORIZON = timedelta(days=7)
PROXIMITY_HORIZON_M = 5000.0
NEAR_YOU_M = 800.0
STARTS_SOON = timedelta(hours=6)


@dataclass
class Ranked:
    score: float
    reasons: list[str]


def score_card(
    *,
    created_at: datetime,
    now: datetime,
    distance_m: float | None,
    interest_match: bool,
    spots_left: int,
    max_participants: int,
    reputation: float,
    window_type: str,
    starts_at: datetime | None,
) -> Ranked:
    age = (now - created_at).total_seconds()
    recency = max(0.0, 1.0 - age / RECENCY_HORIZON.total_seconds())

    if distance_m is None:
        proximity = 0.5  # neutral when an activity has no location
    else:
        proximity = max(0.0, 1.0 - distance_m / PROXIMITY_HORIZON_M)

    interest = 1.0 if interest_match else 0.0

    is_full = spots_left <= 0
    urgency = 0.0 if is_full else (1.0 - spots_left / max(max_participants, 1))

    host = min(max(reputation, 0.0), 1.0)

    score = (
        W_RECENCY * recency
        + W_PROXIMITY * proximity
        + W_INTEREST * interest
        + W_URGENCY * urgency
        + W_HOST * host
    )
    if is_full:
        score -= FULL_PENALTY

    reasons: list[str] = []
    starts_soon = (
        window_type == "today"
        or (starts_at is not None and timedelta(0) <= (starts_at - now) <= STARTS_SOON)
    )
    if starts_soon:
        reasons.append("starts soon")
    if interest_match:
        reasons.append("matches your interests")
    if is_full:
        reasons.append("full")
    elif 0 < spots_left <= 2:
        reasons.append("almost full")
    if distance_m is not None and distance_m < NEAR_YOU_M:
        reasons.append("near you")

    return Ranked(score=round(score, 4), reasons=reasons[:3])
