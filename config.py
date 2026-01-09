# config.py

# Telegram settings
TELEGRAM_BOT_TOKEN = "8588547011:AAHTVBUGRsOW-8OYlU5Vo6CxOPhq3jUc4oV"
TELEGRAM_CHAT_ID = "6095029094"

# Scanning settings
START_ID = 1
END_ID = None  # None для бесконечного сканирования
SCAN_STRATEGY = "smart"  # fast, smart, deep
PROXY_MODE = "rotate"    # rotate, random, none
BATCH_SIZE = 20
CHECK_DELAY = 0.2

# Filter settings
ONLY_OPEN_GROUPS = True
ONLY_UNOWNED = True
MIN_MEMBERS = 0

# Reporting
REPORT_TIME = "10:00"