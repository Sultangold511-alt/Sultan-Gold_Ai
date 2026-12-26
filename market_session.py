
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

NEW_YORK = ZoneInfo("America/New_York")


def get_market_session():
    now = datetime.now(timezone.utc)
    ny_time = now.astimezone(NEW_YORK)

    day = ny_time.weekday()
    minutes = ny_time.hour * 60 + ny_time.minute

    # Weekend closure
    if day == 5:
        return "closed", "السوق مغلق - عطلة نهاية الأسبوع"

    if day == 6 and minutes < 18 * 60:
        return "closed", "السوق مغلق - عطلة نهاية الأسبوع"

    if day == 4 and minutes >= 17 * 60:
        return "closed", "السوق مغلق - عطلة نهاية الأسبوع"

    # Daily rollover
    if day in (0, 1, 2, 3):
        if 17 * 60 <= minutes < 18 * 60:
            return "closed", "توقف السوق اليومي"

    return "scheduled_open", "السوق ضمن ساعات التداول المعتادة"
