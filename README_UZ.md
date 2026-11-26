# GU MUSIC BOT

## Imkoniyatlar
- Qo‘shiq nomi yoki ijrochi nomi bo‘yicha iTunes katalogidan qidirish.
- Katalogda mavjud bo‘lgan qisqa audio preview'ni Telegram'ga yuborish: **Tinglash** va **Preview yuklab olish**.
- Foydalanuvchi Telegram chatiga bevosita yuborgan video fayldan MP3 audio ajratish (FFmpeg / imageio-ffmpeg orqali).
- Instagram, YouTube, TikTok, Facebook va SoundCloud havolalarini aniqlab, asl havolani ko‘rsatish.
- Admin panel, statistika, reklama tarqatish va majburiy obuna funksiyalari.

## Muhim cheklov
Ijtimoiy tarmoq havolasining o‘zidan platforma cheklovlarini chetlab o‘tib audio/video yuklab olinmaydi. Agar video sizga tegishli bo‘lsa yoki undan foydalanishga ruxsatingiz bo‘lsa, videoni Telegram botga **fayl sifatida yuboring**. Bot undan MP3 ajratadi. Qo‘shiq qidiruvidagi yuklab olish tugmasi katalog taqdim etgan qisqa preview uchundir; u to‘liq qo‘shiq emas.

## O‘rnatish
1. ZIP arxivni ochib, ichidagi `GU_MUSIC_BOT` papka fayllarini GitHub repository'ga yuklang.
2. Hosting xizmatida quyidagi environment variables'ni kiriting:
   - `BOT_TOKEN` — BotFather bergan bot tokeni.
   - `ADMIN_ID` — admin Telegram user ID (ixtiyoriy, standart qiymat kodda bor).
   - `AUDD_API_TOKEN` — audio tanish API tokeni (ixtiyoriy).
3. Start command: `python bot.py`
4. `requirements.txt` hosting tomonidan o‘rnatilishi kerak.

## Serverga yangilash
GitHub'dagi eski `bot.py`, `music.py`, `requirements.txt`, `README_UZ.md` fayllarini yangilari bilan almashtiring. So‘ng FadeHost'da Redeploy qiling. `gu_music.db` ma'lumotlar bazasini o‘chirmang — unda foydalanuvchilar va kanallar saqlanadi.

## Xavfsizlik
Bot tokenini GitHub'ga yuklamang. Uni faqat hosting Environment Variables bo‘limida saqlang.
