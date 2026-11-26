import aiohttp
from urllib.parse import urlparse


async def search_tracks(query: str):
    url = "https://itunes.apple.com/search"
    params = {"term": query, "entity": "song", "limit": 50, "country": "US"}
    timeout = aiohttp.ClientTimeout(total=20)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(url, params=params) as resp:
                if resp.status != 200:
                    return []
                data = await resp.json(content_type=None)
                return data.get("results", [])
    except (aiohttp.ClientError, TimeoutError, ValueError):
        return []


async def fetch_preview(preview_url: str, max_bytes: int = 12 * 1024 * 1024):
    """Fetch only the short preview URL supplied by Apple's public catalog."""
    parsed = urlparse(preview_url or "")
    allowed_hosts = {"audio-ssl.itunes.apple.com", "audio.itunes.apple.com"}
    if parsed.scheme != "https" or parsed.hostname not in allowed_hosts:
        return None
    timeout = aiohttp.ClientTimeout(total=35, connect=10)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.get(preview_url, allow_redirects=True) as resp:
                if resp.status != 200:
                    return None
                final_host = urlparse(str(resp.url)).hostname
                if final_host not in allowed_hosts:
                    return None
                length = resp.headers.get("Content-Length")
                if length and int(length) > max_bytes:
                    return None
                chunks = []
                total = 0
                async for chunk in resp.content.iter_chunked(64 * 1024):
                    total += len(chunk)
                    if total > max_bytes:
                        return None
                    chunks.append(chunk)
                return b"".join(chunks) if total else None
    except (aiohttp.ClientError, TimeoutError, ValueError):
        return None


async def recognize_audio(audio_bytes: bytes, api_token: str, filename: str):
    url = "https://api.audd.io/"
    form = aiohttp.FormData()
    form.add_field("api_token", api_token)
    form.add_field("return", "spotify,apple_music")
    form.add_field("file", audio_bytes, filename=filename, content_type="application/octet-stream")
    timeout = aiohttp.ClientTimeout(total=45)
    try:
        async with aiohttp.ClientSession(timeout=timeout) as session:
            async with session.post(url, data=form) as resp:
                payload = await resp.json(content_type=None)
                return payload.get("result") if payload.get("status") == "success" else None
    except (aiohttp.ClientError, TimeoutError, ValueError):
        return None


def detect_social_platform(text: str):
    value = (text or "").strip().lower()
    if not value.startswith(("https://", "http://")):
        return None
    platforms = {
        "youtube.com": "YouTube", "youtu.be": "YouTube",
        "tiktok.com": "TikTok", "instagram.com": "Instagram",
        "facebook.com": "Facebook", "fb.watch": "Facebook",
        "soundcloud.com": "SoundCloud"
    }
    host = urlparse(value).hostname or ""
    host = host.removeprefix("www.")
    for domain, name in platforms.items():
        if host == domain or host.endswith("." + domain):
            return name
    return None
