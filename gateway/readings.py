"""What a complete, believable reading looks like. Used by the bridge and the dashboard."""

TEMP_RANGE = (-10, 60)


def number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def problem(r):
    """Returns why a reading must not be stored, or None if it is fine."""
    if not isinstance(r, dict):
        return "not a reading"
    if not number(r.get("temp")):
        return "no temperature"
    if not TEMP_RANGE[0] <= r["temp"] <= TEMP_RANGE[1]:
        return "impossible temperature"
    if not number(r.get("humidity")):
        return "no humidity"
    if not 0 <= r["humidity"] <= 100:
        return "impossible humidity"
    if not number(r.get("ts")) or r["ts"] < 1_700_000_000:
        return "no time"
    return None
