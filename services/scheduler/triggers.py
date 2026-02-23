"""
Schedule trigger utilities
"""
from datetime import time
from typing import Any

from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger
from apscheduler.triggers.interval import IntervalTrigger

from models.schedules import ScheduleFrequency


def parse_cron_expression(expression: str) -> dict[str, str]:
    """
    Parse cron expression into APScheduler kwargs.

    Args:
        expression: Standard cron expression (minute hour day month weekday)

    Returns:
        Dictionary of APScheduler CronTrigger kwargs
    """
    parts = expression.strip().split()
    if len(parts) != 5:
        raise ValueError(f"Invalid cron expression: {expression}")

    return {
        "minute": parts[0],
        "hour": parts[1],
        "day": parts[2],
        "month": parts[3],
        "day_of_week": parts[4],
    }


def create_trigger(
    frequency: ScheduleFrequency,
    cron_expression: str | None = None,
    run_at: time | None = None,
    day_of_week: int | None = None,
    day_of_month: int | None = None,
    timezone: str = "UTC",
    **kwargs: Any,
) -> CronTrigger | IntervalTrigger | DateTrigger:
    """
    Create an APScheduler trigger based on frequency configuration.

    Args:
        frequency: Schedule frequency enum
        cron_expression: Cron expression for CRON frequency
        run_at: Time of day for daily/weekly/monthly
        day_of_week: Day of week for weekly (0=Monday)
        day_of_month: Day of month for monthly
        timezone: Timezone for schedule

    Returns:
        APScheduler trigger instance
    """
    if frequency == ScheduleFrequency.CRON:
        if not cron_expression:
            raise ValueError("cron_expression required for CRON frequency")
        cron_kwargs = parse_cron_expression(cron_expression)
        return CronTrigger(timezone=timezone, **cron_kwargs)

    elif frequency == ScheduleFrequency.HOURLY:
        return IntervalTrigger(hours=1, timezone=timezone)

    elif frequency == ScheduleFrequency.DAILY:
        hour = run_at.hour if run_at else 9
        minute = run_at.minute if run_at else 0
        return CronTrigger(hour=hour, minute=minute, timezone=timezone)

    elif frequency == ScheduleFrequency.WEEKLY:
        hour = run_at.hour if run_at else 9
        minute = run_at.minute if run_at else 0
        dow = day_of_week if day_of_week is not None else 0
        return CronTrigger(
            day_of_week=dow,
            hour=hour,
            minute=minute,
            timezone=timezone,
        )

    elif frequency == ScheduleFrequency.MONTHLY:
        hour = run_at.hour if run_at else 9
        minute = run_at.minute if run_at else 0
        dom = day_of_month if day_of_month is not None else 1
        return CronTrigger(
            day=dom,
            hour=hour,
            minute=minute,
            timezone=timezone,
        )

    elif frequency == ScheduleFrequency.ONCE:
        from datetime import datetime
        # Run once in 1 minute if no specific time given
        run_date = kwargs.get("run_date", datetime.utcnow())
        return DateTrigger(run_date=run_date, timezone=timezone)

    else:
        raise ValueError(f"Unknown frequency: {frequency}")
