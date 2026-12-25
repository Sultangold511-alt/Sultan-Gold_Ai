
from zoneinfo import ZoneInfo

# Project identity
BOT_NAME = "SULTAN GOLD AI"
SYMBOL = "XAU/USD"

# Damascus trading schedule
TIMEZONE = ZoneInfo("Asia/Damascus")
START_HOUR = 10
END_HOUR = 22

# Analysis timeframes
TIMEFRAMES = ["H4", "H1", "M15", "M5"]

# Signal quality
MAX_SIGNALS_PER_DAY = 4
ALLOWED_GRADES = ["A+", "A"]

# Trading mode
SIGNALS_ONLY = True
AUTO_TRADING = False

# Daily messages
SEND_MORNING_MESSAGE = True
SEND_EVENING_MESSAGE = True

DISCLAIMER = (
    "⚠️ هذا التحليل ليس نصيحة مالية أو توصية استثمارية. "
    "التداول ينطوي على مخاطر."
)
