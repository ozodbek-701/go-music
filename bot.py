import asyncio
import logging
import asyncio
import os
import shutil
import tempfile
import imageio_ffmpeg
from pathlib import Path
from aiogram import Bot, Dispatcher, F
from aiogram.filters import CommandStart, Command, StateFilter
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.fsm.state import State, StatesGroup
from aiogram.fsm.context import FSMContext
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import BufferedInputFile

from config import BOT_TOKEN, ADMIN_ID, AUDD_API_TOKEN
from database import Database
from music import search_tracks, recognize_audio, detect_social_platform, fetch_preview

logging.basicConfig(level=logging.INFO)
db = Database()
dp = Dispatcher()
search_cache = {}  # chat_id -> cached search results and query

class AdminFlow(StatesGroup):
    broadcast = State()
    add_channel = State()

TEXT = {
    "uz": {
        "welcome": "🎵 <b>GU MUSIC BOT</b>ga xush kelibsiz!\n\nQo‘shiq nomi yoki ijrochi nomini yozing. Audio parchasini yuborsangiz, aniqlashga harakat qilaman. Ijtimoiy tarmoq havolasini yuborsangiz, manbasini aniqlab beraman.",
        "choose_lang": "Tilni tanlang / Выберите язык / Choose a language:",
        "search_prompt": "🔎 Qo‘shiq nomi yoki ijrochi nomini yuboring.",
        "searching": "🔎 Qidiryapman...",
        "not_found": "Mos qo‘shiq topilmadi. Boshqa nom yoki ijrochi nomini yozib ko‘ring.",
        "expired": "Qidiruv muddati tugadi. Qo‘shiq nomini qayta yuboring.",
        "closed": "❌ Qidiruv yopildi. Yangi qo‘shiq nomini yuboring.",
        "selected": "Tanlandi",
        "identify": "🎧 Qo‘shiqdan 10–20 soniyalik audio parcha, voice yoki audio fayl yuboring.",
        "help": "Qo‘shiq nomi, audio parcha yoki ijtimoiy tarmoq havolasini yuboring.",
        "fallback": "Qo‘shiq nomini yozing yoki audio parcha/havola yuboring.",
        "audio_off": "Audio orqali aniqlash hozircha yoqilmagan.",
        "audio_fail": "Qo‘shiqni aniqlab bo‘lmadi. Aniqroq yoki uzunroq audio yuboring.",
        "sub": "Botdan foydalanish uchun avval quyidagi kanal(lar)ga obuna bo‘ling:",
        "sub_ok": "✅ Obuna tasdiqlandi! Botdan foydalanishingiz mumkin.",
        "sub_no": "Avval majburiy kanallarga obuna bo‘ling.",
    },
    "ru": {
        "welcome": "🎵 Добро пожаловать в <b>GU MUSIC BOT</b>!\n\nОтправьте название песни или имя исполнителя. Также можно отправить аудиофрагмент для распознавания.",
        "choose_lang": "Выберите язык / Tilni tanlang / Choose a language:",
        "search_prompt": "🔎 Отправьте название песни или имя исполнителя.",
        "searching": "🔎 Ищу...",
        "not_found": "Песня не найдена. Попробуйте другое название или имя исполнителя.",
        "expired": "Срок поиска истёк. Отправьте название песни ещё раз.",
        "closed": "❌ Поиск закрыт. Отправьте название новой песни.",
        "selected": "Выбрано",
        "identify": "🎧 Отправьте фрагмент песни (10–20 секунд), голосовое сообщение или аудиофайл.",
        "help": "Отправьте название песни, аудиофрагмент или ссылку на социальную сеть.",
        "fallback": "Отправьте название песни, аудиофрагмент или ссылку.",
        "audio_off": "Распознавание аудио пока не включено.",
        "audio_fail": "Не удалось распознать песню. Попробуйте отправить более чёткий или длинный фрагмент.",
        "sub": "Чтобы пользоваться ботом, сначала подпишитесь на канал(ы):",
        "sub_ok": "✅ Подписка подтверждена! Можете пользоваться ботом.",
        "sub_no": "Сначала подпишитесь на обязательные каналы.",
    },
    "en": {
        "welcome": "🎵 Welcome to <b>GU MUSIC BOT</b>!\n\nSend a song title or artist name. You can also send an audio clip for recognition.",
        "choose_lang": "Choose a language / Tilni tanlang / Выберите язык:",
        "search_prompt": "🔎 Send a song title or artist name.",
        "searching": "🔎 Searching...",
        "not_found": "No matching song found. Try another title or artist.",
        "expired": "The search has expired. Send the song title again.",
        "closed": "❌ Search closed. Send a new song title.",
        "selected": "Selected",
        "identify": "🎧 Send a 10–20 second audio clip, voice message, or audio file.",
        "help": "Send a song title, an audio clip, or a social media link.",
        "fallback": "Send a song title, audio clip, or link.",
        "audio_off": "Audio recognition is not enabled yet.",
        "audio_fail": "Sorry, I couldn't identify this clip. Try a clearer or longer clip.",
        "sub": "Please join the following channel(s) before using the bot:",
        "sub_ok": "✅ Subscription confirmed! You can use the bot now.",
        "sub_no": "Please join the required channels first.",
    },
}

def tr(user_id, key):
    lang = user_languages.get(user_id, "uz")
    return TEXT.get(lang, TEXT["uz"]).get(key, TEXT["uz"].get(key, key))

def language_keyboard():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🇺🇿 O‘zbekcha", callback_data="lang:uz")],
        [InlineKeyboardButton(text="🇷🇺 Русский", callback_data="lang:ru")],
        [InlineKeyboardButton(text="🇬🇧 English", callback_data="lang:en")],
    ])

user_languages = {}

def main_menu(user_id=None):
    lang = user_languages.get(user_id, "uz") if user_id else "uz"
    labels = {
        "uz": ["🎵 Qo‘shiq qidirish", "🎧 Audio parchasini aniqlash", "🔗 Havola tekshirish", "ℹ️ Yordam"],
        "ru": ["🎵 Поиск музыки", "🎧 Распознать аудио", "🔗 Проверить ссылку", "ℹ️ Помощь"],
        "en": ["🎵 Search music", "🎧 Recognize audio", "🔗 Check a link", "ℹ️ Help"],
    }[lang]
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=labels[0], callback_data="search")],
        [InlineKeyboardButton(text=labels[1], callback_data="identify_help")],
        [InlineKeyboardButton(text=labels[2], callback_data="link_help")],
        [InlineKeyboardButton(text=labels[3], callback_data="help")]
    ])

def admin_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📊 Statistika", callback_data="admin_stats")],
        [InlineKeyboardButton(text="📢 Reklama tarqatish", callback_data="admin_broadcast")],
        [InlineKeyboardButton(text="📡 Kanallar", callback_data="admin_channels")],
        [InlineKeyboardButton(text="⬅️ Asosiy menyu", callback_data="home")]
    ])

async def is_subscribed(bot: Bot, user_id: int) -> bool:
    channels = await db.get_channels()
    for channel in channels:
        try:
            member = await bot.get_chat_member(channel, user_id)
            if member.status in ("left", "kicked"):
                return False
        except (TelegramBadRequest, TelegramForbiddenError):
            # Bot kanalga admin bo‘lmasa, tekshiruv ishlamasligi mumkin.
            return False
    return True

async def subscription_prompt(bot: Bot, user_id: int):
    channels = await db.get_channels()
    rows = []
    for ch in channels:
        try:
            chat = await bot.get_chat(ch)
            username = chat.username
            if username:
                rows.append([InlineKeyboardButton(text=f"➕ {chat.title}", url=f"https://t.me/{username}")])
        except Exception:
            pass
    rows.append([InlineKeyboardButton(text="✅ Obunani tekshirish", callback_data="check_sub")])
    return InlineKeyboardMarkup(inline_keyboard=rows)

async def require_subscription(message: Message, bot: Bot) -> bool:
    if await is_subscribed(bot, message.from_user.id):
        return True
    await message.answer(
        tr(message.from_user.id, "sub"),
        reply_markup=await subscription_prompt(bot, message.from_user.id)
    )
    return False

@dp.message(CommandStart())
async def start(message: Message, bot: Bot):
    await db.add_user(message.from_user.id, message.from_user.full_name, message.from_user.username)
    user_languages[message.from_user.id] = await db.get_language(message.from_user.id)
    if not await require_subscription(message, bot):
        return
    await message.answer(tr(message.from_user.id, "choose_lang"), reply_markup=language_keyboard())

@dp.callback_query(F.data.startswith("lang:"))
async def set_language(call: CallbackQuery):
    lang = call.data.split(":", 1)[1]
    if lang not in ("uz", "ru", "en"):
        await call.answer("Invalid language", show_alert=True)
        return
    user_languages[call.from_user.id] = lang
    await db.set_language(call.from_user.id, lang)
    await call.message.answer(TEXT[lang]["welcome"], reply_markup=main_menu(call.from_user.id))
    await call.answer()

@dp.message(Command("admin"))
async def admin(message: Message):
    if message.from_user.id != ADMIN_ID:
        return
    await message.answer("🛠 <b>GU MUSIC — ADMIN PANEL</b>", reply_markup=admin_menu())

@dp.callback_query(F.data == "home")
async def home(call: CallbackQuery, bot: Bot):
    if not await is_subscribed(bot, call.from_user.id):
        await call.message.answer(tr(call.from_user.id, "sub_no"), reply_markup=await subscription_prompt(bot, call.from_user.id))
    else:
        await call.message.answer("🎵 Asosiy menyu", reply_markup=main_menu(call.from_user.id))
    await call.answer()

@dp.callback_query(F.data == "check_sub")
async def check_sub(call: CallbackQuery, bot: Bot):
    if await is_subscribed(bot, call.from_user.id):
        await call.message.answer(tr(call.from_user.id, "sub_ok"), reply_markup=main_menu(call.from_user.id))
    else:
        await call.answer("Hali barcha kanallarga obuna bo‘lmagansiz.", show_alert=True)

@dp.callback_query(F.data == "search")
async def search_button(call: CallbackQuery):
    await call.message.answer(tr(call.from_user.id, "search_prompt"))
    await call.answer()

@dp.callback_query(F.data == "identify_help")
async def identify_help(call: CallbackQuery):
    await call.message.answer(tr(call.from_user.id, "identify"))
    await call.answer()

@dp.callback_query(F.data == "link_help")
async def link_help(call: CallbackQuery):
    await call.message.answer("🔗 YouTube, TikTok, Instagram yoki Facebook havolasini yuboring. Bot manbani aniqlaydi va asl sahifani ochish havolasini qaytaradi. Ruxsatsiz yuklab olish amalga oshirilmaydi.")
    await call.answer()

@dp.callback_query(F.data == "help")
async def help_button(call: CallbackQuery):
    await call.message.answer(tr(call.from_user.id, "help"))
    await call.answer()

@dp.message(F.audio | F.voice)
async def audio_handler(message: Message, bot: Bot):
    if not await require_subscription(message, bot):
        return
    user_languages.setdefault(message.from_user.id, await db.get_language(message.from_user.id))
    if not AUDD_API_TOKEN:
        await message.answer(tr(message.from_user.id, "audio_off"))
        return
    media = message.audio or message.voice
    file = await bot.get_file(media.file_id)
    stream = await bot.download_file(file.file_path)
    data = stream.read()
    result = await recognize_audio(data, AUDD_API_TOKEN, media.file_name or "audio.ogg")
    if result and result.get("title"):
        artist = result.get("artist", "Noma’lum ijrochi")
        await message.answer(f"🎵 <b>{result['title']}</b>\n👤 {artist}\n🔗 {result.get('song_link', '')}")
    else:
        await message.answer(tr(message.from_user.id, "audio_fail"))

@dp.message(F.text, StateFilter(None))
async def text_handler(message: Message, bot: Bot):
    if message.text.startswith("/"):
        return
    if not await require_subscription(message, bot):
        return
    user_languages.setdefault(message.from_user.id, await db.get_language(message.from_user.id))
    query = message.text.strip()
    platform = detect_social_platform(query)
    if platform:
        await message.answer(
            f"🔗 Havola aniqlandi: <b>{platform}</b>\n"
            "Asl video: " + query + "\n\n"
            "Bu havolaning o‘zidan platforma cheklovlarini chetlab o‘tib audio ko‘chirib olmayman. "
            "Agar video sizniki bo‘lsa yoki undan foydalanishga ruxsatingiz bo‘lsa, videoni fayl sifatida shu chatga yuboring — bot undan MP3 audio ajratib beradi."
        )
        return
    status = await message.answer(tr(message.from_user.id, "searching"))
    await db.increment_search(message.from_user.id)
    tracks = await search_tracks(query)
    if not tracks:
        await status.edit_text(tr(message.from_user.id, "not_found"))
        return
    search_cache[message.chat.id] = {"query": query, "tracks": tracks}
    await show_search_page(status, message.chat.id, 0)


async def show_search_page(message: Message, chat_id: int, page: int):
    data = search_cache.get(chat_id)
    if not data:
        await message.answer("Qidiruv muddati tugadi. Qo‘shiq nomini qayta yuboring.")
        return
    tracks = data["tracks"]
    per_page = 10
    total_pages = max(1, (len(tracks) + per_page - 1) // per_page)
    page = max(0, min(page, total_pages - 1))
    data["page"] = page
    chunk = tracks[page * per_page:(page + 1) * per_page]
    lines = [f"🔍 <b>{data['query']}</b> — natijalar {page + 1}/{total_pages}\n"]
    keyboard = []
    for i, track in enumerate(chunk, start=page * per_page):
        title = track.get("trackName", "Noma’lum qo‘shiq")
        artist = track.get("artistName", "Noma’lum ijrochi")
        duration_ms = track.get("trackTimeMillis") or 0
        duration = f"{duration_ms // 60000}:{(duration_ms // 1000) % 60:02d}" if duration_ms else "--:--"
        lines.append(f"{i + 1}. {title} — {artist} <code>{duration}</code>")
        keyboard.append([InlineKeyboardButton(text=f"🎵 {i + 1}. {title[:45]}", callback_data=f"track:{i}")])
    nav = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="⬅️ Oldingi", callback_data="search_prev"))
    nav.append(InlineKeyboardButton(text="❌ Yopish", callback_data="search_close"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="Keyingi ➡️", callback_data="search_next"))
    keyboard.append(nav)
    markup = InlineKeyboardMarkup(inline_keyboard=keyboard)
    text = "\n".join(lines)
    try:
        await message.edit_text(text, reply_markup=markup, disable_web_page_preview=True)
    except TelegramBadRequest:
        await message.answer(text, reply_markup=markup, disable_web_page_preview=True)


@dp.callback_query(F.data.startswith("track:"))
async def choose_track(call: CallbackQuery):
    data = search_cache.get(call.message.chat.id)
    if not data:
        await call.answer("Qidiruv muddati tugadi.", show_alert=True)
        return
    try:
        index = int(call.data.split(":", 1)[1])
        track = data["tracks"][index]
    except (ValueError, IndexError, KeyError):
        await call.answer("Qo‘shiq topilmadi.", show_alert=True)
        return
    title = track.get("trackName", "Noma’lum qo‘shiq")
    artist = track.get("artistName", "Noma’lum ijrochi")
    preview = track.get("previewUrl")
    page_url = track.get("trackViewUrl", "")
    text = f"🎵 <b>{title}</b>\n👤 {artist}\n\n"
    if preview:
        text += "Quyidagi tugmalar Apple katalogida berilgan qisqa audio parchasi uchun ishlaydi. To‘liq qo‘shiqni rasmiy manbadan tinglang."
    else:
        text += "Bu qo‘shiq uchun audio preview mavjud emas. Rasmiy sahifadan tinglashingiz mumkin."
    buttons = []
    if preview:
        buttons.append(InlineKeyboardButton(text="🎧 Tinglash", callback_data=f"play:{index}"))
        buttons.append(InlineKeyboardButton(text="⬇️ Preview yuklab olish", callback_data=f"download:{index}"))
    rows = [buttons] if buttons else []
    if page_url:
        rows.append([InlineKeyboardButton(text="🔗 To‘liq qo‘shiq / rasmiy sahifa", url=page_url)])
    rows.append([InlineKeyboardButton(text="⬅️ Natijalarga qaytish", callback_data="back_results")])
    await call.message.answer(text, reply_markup=InlineKeyboardMarkup(inline_keyboard=rows), disable_web_page_preview=True)
    await call.answer("Tanlandi")


async def send_track_preview(call: CallbackQuery, bot: Bot, download: bool = False):
    data = search_cache.get(call.message.chat.id)
    if not data:
        await call.answer("Qidiruv muddati tugadi. Qayta qidiring.", show_alert=True)
        return
    try:
        index = int(call.data.split(":", 1)[1])
        track = data["tracks"][index]
    except (ValueError, IndexError, KeyError):
        await call.answer("Audio topilmadi.", show_alert=True)
        return
    preview = track.get("previewUrl")
    if not preview:
        await call.answer("Bu qo‘shiq uchun preview mavjud emas.", show_alert=True)
        return
    title = track.get("trackName", "Audio preview")
    artist = track.get("artistName", "Noma’lum ijrochi")
    await call.answer("Audio tayyorlanmoqda...")
    audio_bytes = await fetch_preview(preview)
    if not audio_bytes:
        await call.message.answer("Preview manbasidan audio olib bo‘lmadi. Rasmiy sahifadan tinglab ko‘ring.")
        return
    safe_title = " ".join(str(title).split())[:60]
    safe_artist = " ".join(str(artist).split())[:60]
    filename = f"{safe_title}.m4a"
    try:
        await bot.send_audio(
            chat_id=call.message.chat.id,
            audio=BufferedInputFile(audio_bytes, filename=filename),
            title=f"{safe_title} (preview)",
            performer=safe_artist,
            caption=("⬇️ Katalog taqdim etgan qisqa preview audio. Uni qurilmangizga saqlashingiz mumkin." if download else "🎧 Katalog taqdim etgan qisqa preview — tinglash uchun.")
        )
    except Exception as exc:
        logging.exception("Preview yuborishda xato: %s", exc)
        await call.message.answer("Telegram audio faylni yubora olmadi. Keyinroq qayta urinib ko‘ring.")


async def extract_audio_from_video(message: Message, bot: Bot, media):
    """Extract MP3 from a video file the user uploads directly to this bot."""
    if not await require_subscription(message, bot):
        return
    ffmpeg_bin = shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe()
    if not ffmpeg_bin:
        await message.answer("Video ichidan audio ajratish uchun FFmpeg topilmadi. Server loglarini tekshiring.")
        return
    if media.file_size and media.file_size > 45 * 1024 * 1024:
        await message.answer("Video juda katta. 45 MB dan kichik fayl yuboring.")
        return
    status = await message.answer("⏳ Videodan audio ajratyapman...")
    file_info = await bot.get_file(media.file_id)
    stream = await bot.download_file(file_info.file_path)
    raw = stream.read()
    with tempfile.TemporaryDirectory(prefix="gu_music_") as temp_dir:
        input_path = Path(temp_dir) / "input_video"
        output_path = Path(temp_dir) / "audio.mp3"
        input_path.write_bytes(raw)
        proc = await asyncio.create_subprocess_exec(
            ffmpeg_bin, "-y", "-i", str(input_path), "-vn", "-codec:a", "libmp3lame",
            "-b:a", "192k", "-t", "600", str(output_path),
            stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.PIPE
        )
        _, stderr = await proc.communicate()
        if proc.returncode != 0 or not output_path.exists() or output_path.stat().st_size == 0:
            logging.error("FFmpeg audio extraction failed: %s", stderr.decode(errors="ignore")[-1500:])
            await status.edit_text("Videodan audio ajratib bo‘lmadi. Boshqa video fayl yuborib ko‘ring.")
            return
        audio_data = output_path.read_bytes()
    try:
        await message.answer_audio(
            BufferedInputFile(audio_data, filename="GU_MUSIC_audio.mp3"),
            title="GU MUSIC audio",
            caption="✅ Video faylingizdan MP3 audio ajratildi."
        )
        await status.delete()
    except Exception:
        await status.edit_text("Audio tayyor, lekin Telegram orqali yuborishda xato yuz berdi.")


@dp.message(F.video)
async def uploaded_video_handler(message: Message, bot: Bot):
    await extract_audio_from_video(message, bot, message.video)


@dp.message(F.document)
async def uploaded_video_document_handler(message: Message, bot: Bot):
    doc = message.document
    if doc.mime_type and doc.mime_type.startswith("video/"):
        await extract_audio_from_video(message, bot, doc)


@dp.callback_query(F.data.startswith("play:"))
async def play_track(call: CallbackQuery, bot: Bot):
    await send_track_preview(call, bot, download=False)


@dp.callback_query(F.data.startswith("download:"))
async def download_track(call: CallbackQuery, bot: Bot):
    await send_track_preview(call, bot, download=True)


@dp.callback_query(F.data == "back_results")
async def back_results(call: CallbackQuery):
    data = search_cache.get(call.message.chat.id)
    if data:
        await show_search_page(call.message, call.message.chat.id, data.get("page", 0))
    await call.answer()


@dp.callback_query(F.data == "search_prev")
async def search_prev(call: CallbackQuery):
    data = search_cache.get(call.message.chat.id)
    if data:
        await show_search_page(call.message, call.message.chat.id, data.get("page", 0) - 1)
    await call.answer()


@dp.callback_query(F.data == "search_next")
async def search_next(call: CallbackQuery):
    data = search_cache.get(call.message.chat.id)
    if data:
        await show_search_page(call.message, call.message.chat.id, data.get("page", 0) + 1)
    await call.answer()


@dp.callback_query(F.data == "search_close")
async def search_close(call: CallbackQuery):
    search_cache.pop(call.message.chat.id, None)
    try:
        await call.message.edit_text(tr(call.from_user.id, "closed"))
    except TelegramBadRequest:
        pass
    await call.answer()

# --- Admin panel ---

@dp.callback_query(F.data.startswith("admin_"))
async def admin_callbacks(call: CallbackQuery, state: FSMContext, bot: Bot):
    if call.from_user.id != ADMIN_ID:
        await call.answer("Ruxsat yo‘q.", show_alert=True)
        return
    action = call.data
    if action == "admin_stats":
        stats = await db.stats()
        await call.message.answer(
            "📊 <b>BOT STATISTIKASI</b>\n"
            f"👥 Jami foydalanuvchilar: <b>{stats['total']}</b>\n"
            f"🆕 Bugun qo‘shilganlar: <b>{stats['today']}</b>\n"
            f"⚡ Oxirgi 7 kunda faol: <b>{stats['active']}</b>\n"
            f"🔎 Qidiruvlar: <b>{stats['searches']}</b>"
        )
    elif action == "admin_broadcast":
        await state.set_state(AdminFlow.broadcast)
        await call.message.answer("📢 Tarqatmoqchi bo‘lgan reklama/xabarni yuboring. Bekor qilish: /cancel")
    elif action == "admin_channels":
        channels = await db.get_channels()
        listing = "\n".join(channels) if channels else "Hozircha kanal qo‘shilmagan."
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="➕ Kanal qo‘shish", callback_data="admin_add_channel")],
            [InlineKeyboardButton(text="➖ Kanalni o‘chirish", callback_data="admin_remove_channel")],
            [InlineKeyboardButton(text="⬅️ Admin menyu", callback_data="admin_back")]
        ])
        await call.message.answer(f"📡 <b>Majburiy obuna kanallari</b>\n{listing}", reply_markup=kb)
    elif action == "admin_add_channel":
        await state.set_state(AdminFlow.add_channel)
        await call.message.answer("Kanal username yoki chat ID sini yuboring (masalan: @kanal_nomi). Bot kanalga administrator qilib qo‘yilgan bo‘lishi shart.")
    elif action == "admin_remove_channel":
        channels = await db.get_channels()
        if not channels:
            await call.message.answer("O‘chirish uchun kanal yo‘q.")
        else:
            kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=f"❌ {ch}", callback_data=f"removech:{ch}")]
                for ch in channels
            ])
            await call.message.answer("O‘chiriladigan kanalni tanlang:", reply_markup=kb)
    await call.answer()

@dp.callback_query(F.data == "admin_back")
async def admin_back(call: CallbackQuery):
    if call.from_user.id == ADMIN_ID:
        await call.message.answer("🛠 Admin panel", reply_markup=admin_menu())
    await call.answer()

@dp.callback_query(F.data.startswith("removech:"))
async def remove_channel(call: CallbackQuery):
    if call.from_user.id != ADMIN_ID:
        await call.answer("Ruxsat yo‘q.", show_alert=True)
        return
    channel = call.data.split(":", 1)[1]
    await db.remove_channel(channel)
    await call.message.answer(f"✅ {channel} o‘chirildi.")
    await call.answer()

@dp.message(AdminFlow.add_channel)
async def add_channel(message: Message, state: FSMContext, bot: Bot):
    if message.from_user.id != ADMIN_ID:
        return
    channel = message.text.strip()
    try:
        await bot.get_chat(channel)
        await db.add_channel(channel)
        await message.answer(f"✅ {channel} majburiy obuna ro‘yxatiga qo‘shildi.")
    except Exception:
        await message.answer("Kanal topilmadi yoki bot kanalni ko‘ra olmayapti. Username/chat ID ni tekshiring va botni kanalga admin qiling.")
    await state.clear()

@dp.message(AdminFlow.broadcast)
async def broadcast(message: Message, state: FSMContext, bot: Bot):
    if message.from_user.id != ADMIN_ID:
        return
    users = await db.get_all_users()
    sent = failed = 0
    status = await message.answer(f"📢 Tarqatish boshlandi: {len(users)} ta foydalanuvchi.")
    for user_id in users:
        try:
            await bot.copy_message(chat_id=user_id, from_chat_id=message.chat.id, message_id=message.message_id)
            sent += 1
        except Exception:
            failed += 1
    await status.edit_text(f"✅ Tarqatish yakunlandi.\nYetkazildi: {sent}\nYetkazilmadi: {failed}")
    await state.clear()

@dp.message(Command("cancel"))
async def cancel(message: Message, state: FSMContext):
    if message.from_user.id == ADMIN_ID:
        await state.clear()
        await message.answer("Bekor qilindi.", reply_markup=admin_menu())

@dp.message()
async def fallback(message: Message):
    await message.answer(tr(message.from_user.id, "fallback"))

async def main():
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN .env faylida kiritilmagan")
    await db.init()
    bot = Bot(BOT_TOKEN, default=DefaultBotProperties(parse_mode=ParseMode.HTML))
    await dp.start_polling(bot)

if __name__ == "__main__":
    asyncio.run(main())
