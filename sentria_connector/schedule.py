"""When to run. Pure functions, so the clock is easy to test."""


def due(schedule, now, last_run_day):
    """True when today is a chosen weekday (1 Monday to 7), the time has come, and it has not run today."""
    days = schedule.get("days") or [1, 2, 3, 4, 5, 6, 7]
    stamp = str(schedule.get("time") or "06:00")
    hour, _, minute = stamp.partition(":")

    try:
        at = int(hour) * 60 + int(minute)
    except ValueError:
        at = 6 * 60

    today = now.strftime("%Y-%m-%d")
    return now.isoweekday() in days and now.hour * 60 + now.minute >= at and last_run_day != today
