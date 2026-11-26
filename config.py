import os
from dotenv import load_dotenv

load_dotenv()
BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_ID = int(os.getenv("ADMIN_ID", "8425556930"))
AUDD_API_TOKEN = os.getenv("AUDD_API_TOKEN", "").strip()
