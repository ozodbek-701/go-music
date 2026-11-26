import aiosqlite
from datetime import datetime, timedelta

class Database:
    def __init__(self, path="gu_music.db"):
        self.path = path

    async def init(self):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY, full_name TEXT, username TEXT,
                joined_at TEXT, last_seen TEXT, searches INTEGER DEFAULT 0, language TEXT DEFAULT 'uz'
            )""")
            # Old databases are upgraded without losing existing users.
            cur = await db.execute("PRAGMA table_info(users)")
            columns = [row[1] for row in await cur.fetchall()]
            if "language" not in columns:
                await db.execute("ALTER TABLE users ADD COLUMN language TEXT DEFAULT 'uz'")
            await db.execute("CREATE TABLE IF NOT EXISTS channels (channel TEXT PRIMARY KEY)")
            await db.commit()

    async def add_user(self, user_id, full_name, username):
        now = datetime.utcnow().isoformat()
        async with aiosqlite.connect(self.path) as db:
            await db.execute("""INSERT INTO users(user_id, full_name, username, joined_at, last_seen)
                VALUES(?,?,?,?,?) ON CONFLICT(user_id) DO UPDATE SET
                full_name=excluded.full_name, username=excluded.username, last_seen=excluded.last_seen""",
                (user_id, full_name, username or "", now, now))
            await db.commit()

    async def get_language(self, user_id):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT language FROM users WHERE user_id=?", (user_id,))
            row = await cur.fetchone()
            return row[0] if row and row[0] in ("uz", "ru", "en") else "uz"

    async def set_language(self, user_id, language):
        if language not in ("uz", "ru", "en"):
            language = "uz"
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET language=? WHERE user_id=?", (language, user_id))
            await db.commit()

    async def increment_search(self, user_id):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("UPDATE users SET searches=searches+1, last_seen=? WHERE user_id=?",
                             (datetime.utcnow().isoformat(), user_id))
            await db.commit()

    async def get_all_users(self):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT user_id FROM users")
            return [r[0] for r in await cur.fetchall()]

    async def get_channels(self):
        async with aiosqlite.connect(self.path) as db:
            cur = await db.execute("SELECT channel FROM channels ORDER BY channel")
            return [r[0] for r in await cur.fetchall()]

    async def add_channel(self, channel):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("INSERT OR IGNORE INTO channels(channel) VALUES(?)", (channel,))
            await db.commit()

    async def remove_channel(self, channel):
        async with aiosqlite.connect(self.path) as db:
            await db.execute("DELETE FROM channels WHERE channel=?", (channel,))
            await db.commit()

    async def stats(self):
        today = datetime.utcnow().date().isoformat()
        week = (datetime.utcnow() - timedelta(days=7)).isoformat()
        async with aiosqlite.connect(self.path) as db:
            total = (await (await db.execute("SELECT COUNT(*) FROM users")).fetchone())[0]
            today_count = (await (await db.execute("SELECT COUNT(*) FROM users WHERE substr(joined_at,1,10)=?", (today,))).fetchone())[0]
            active = (await (await db.execute("SELECT COUNT(*) FROM users WHERE last_seen>=?", (week,))).fetchone())[0]
            searches = (await (await db.execute("SELECT COALESCE(SUM(searches),0) FROM users")).fetchone())[0]
            return {"total": total, "today": today_count, "active": active, "searches": searches}
