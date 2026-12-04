import os
import re
import time
import json
import asyncio
import shutil
import subprocess
import requests
import aiohttp
from urllib.parse import urlparse, unquote
from dotenv import load_dotenv
from pyrogram import Client, filters, enums
from pyrogram.types import Message
from pyrogram.errors import FloodWait
import yt_dlp

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
API_ID = int(os.getenv("API_ID", "0"))
API_HASH = os.getenv("API_HASH")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
DUMP_CHANNEL = int(os.getenv("DUMP_CHANNEL", "0")) if os.getenv("DUMP_CHANNEL") else None
COOKIES_TXT = os.getenv("COOKIES_TXT", "")
MAX_CONCURRENT = int(os.getenv("MAX_CONCURRENT", "2"))
DOWNLOAD_DIR = "downloads"

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

app = Client("leech_bot", api_id=API_ID, api_hash=API_HASH, bot_token=BOT_TOKEN)

active_downloads = 0
semaphore = asyncio.Semaphore(MAX_CONCURRENT)

# ---------- HELPERS ----------

def is_youtube_link(url: str):
    url = url.lower()
    return "youtube.com" in url or "youtu.be" in url or "music.youtube.com" in url

def is_google_drive_link(url: str):
    url = url.lower()
    return (
        "drive.google.com" in url
        or "docs.google.com" in url
        or "googleusercontent.com" in url
        or "video-downloads.googleusercontent.com" in url
        or "lh3.googleusercontent.com" in url
    )

def is_direct_file_link(url: str):
    # FIX: ?expire=... to baad wala hissa kadd do, nahi ta .mp4 check fail ho janda si
    clean = url.split("?")[0].split("#")[0].lower()
    return clean.endswith((".mp4", ".mkv", ".webm", ".mov", ".avi", ".mp3", ".m4a", ".flac", ".wav", ".pdf", ".zip", ".rar", ".7z", ".jpg", ".jpeg", ".png", ".epub", ".txt"))

def get_filename_from_url(url: str):
    # googleusercontent link ch filename nahi hunda, is layi default naam
    path = urlparse(url).path
    name = os.path.basename(path)
    name = unquote(name)
    if not name or "." not in name:
        if "googleusercontent" in url:
            return "drive_video.mp4"
        return "downloaded_file"
    return name

async def upload_progress(current, total, message, start_time, filename):
    try:
        percent = current * 100 / total if total else 0
        speed = current / (time.time() - start_time + 0.01)
        eta = (total - current) / (speed + 0.01) if total else 0
        text = (
            f"📤 **Uploading:** `{filename}`\n"
            f"▓▓▓ `{percent:.1f}%`\n"
            f"⚡ Speed: {speed/1024/1024:.2f} MB/s | ETA: {int(eta)}s"
        )
        await message.edit_text(text)
    except Exception:
        pass

async def download_progress(current, total, message, start_time, filename):
    try:
        percent = current * 100 / total if total else 0
        speed = current / (time.time() - start_time + 0.01)
        text = (
            f"📥 **Downloading:** `{filename}`\n"
            f"▓▓▓ `{percent:.1f}%`\n"
            f"⚡ Speed: {speed/1024/1024:.2f} MB/s"
        )
        await message.edit_text(text)
    except Exception:
        pass

# ---------- DIRECT DOWNLOAD ----------

async def download_direct(url, dest_path, status_msg, filename):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    }
    start = time.time()
    async with aiohttp.ClientSession(headers=headers) as session:
        async with session.get(url, allow_redirects=True) as resp:
            if resp.status != 200:
                raise Exception(f"Download failed, status: {resp.status}")
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            with open(dest_path, "wb") as f:
                async for chunk in resp.content.iter_chunked(1024*1024):
                    f.write(chunk)
                    downloaded += len(chunk)
                    if downloaded % (5*1024*1024) < 1024*1024:
                        await download_progress(downloaded, total, status_msg, start, filename)
    return dest_path

# ---------- YT-DLP ----------

async def download_ytdlp(url, status_msg):
    os.makedirs(DOWNLOAD_DIR, exist_ok=True)
    ydl_opts = {
        "outtmpl": os.path.join(DOWNLOAD_DIR, "%(title)s.%(ext)s"),
        "format": "best[height<=720]/best",
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
    }
    if COOKIES_TXT and os.path.exists("cookies.txt"):
        ydl_opts["cookiefile"] = "cookies.txt"

    def run():
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            return ydl.prepare_filename(info)

    try:
        filepath = await asyncio.to_thread(run)
        return filepath
    except Exception as e:
        err = str(e).lower()
        if "sign in" in err or "bot" in err or "cookies" in err or "confirm" in err:
            raise Exception("⚠️ YouTube block: Cookies.txt pao!\n\nCookies.txt mangwao admin se.")
        raise e

# ---------- MAIN LEECH ----------

@app.on_message(filters.command(["leech", "leechx", "ytdl"]) & filters.private)
async def leech_handler(client, message: Message):
    global active_downloads

    if len(message.command) < 2:
        await message.reply_text("❌ Link bhejo:\n`/leech <link>`")
        return

    url = message.command[1].strip()
    # agar link <> ch hai ta saaf karo
    url = url.strip("<>")

    status_msg = await message.reply_text("🔍 Link check kar reha...")

    async with semaphore:
        try:
            # ===== FIX YAHAN HAI - PEHLA DIRECT / DRIVE CHECK =====
            if is_google_drive_link(url) or is_direct_file_link(url):
                filename = get_filename_from_url(url)
                # googleusercontent ch .mp4 nahi hunda, ta extension fix karo
                if "googleusercontent" in url and "." not in filename:
                    filename = "drive_video.mp4"

                dest = os.path.join(DOWNLOAD_DIR, filename)
                await status_msg.edit_text(f"📥 **Direct / Drive Download:** `{filename}`\n\nYouTube nahi, sidha download ho reha...")
                await download_direct(url, dest, status_msg, filename)
                filepath = dest

            elif is_youtube_link(url):
                await status_msg.edit_text("▶️ YouTube link hai, yt-dlp naal download kar reha...")
                filepath = await download_ytdlp(url, status_msg)

            else:
                # Aakhri try - direct samajh ke download karo, YouTube na samjho
                filename = get_filename_from_url(url)
                dest = os.path.join(DOWNLOAD_DIR, filename)
                await status_msg.edit_text(f"📥 **Direct Download try:** `{filename}`")
                try:
                    await download_direct(url, dest, status_msg, filename)
                    filepath = dest
                except Exception:
                    await status_msg.edit_text("▶️ Direct fail, yt-dlp try kar reha...")
                    filepath = await download_ytdlp(url, status_msg)

            # ---------- UPLOAD TO TELEGRAM ----------
            if not os.path.exists(filepath):
                await status_msg.edit_text("❌ File nahi mili download to baad.")
                return

            filename = os.path.basename(filepath)
            await status_msg.edit_text(f"📤 **Uploading:** `{filename}`")

            start = time.time()
            sent = await message.reply_video(
                video=filepath,
                caption=f"✅ `{filename}`",
                progress=upload_progress,
                progress_args=(status_msg, start, filename)
            ) if filepath.lower().endswith((".mp4", ".mkv", ".webm", ".mov")) else await message.reply_document(
                document=filepath,
                caption=f"✅ `{filename}`",
                progress=upload_progress,
                progress_args=(status_msg, start, filename)
            )

            if DUMP_CHANNEL:
                try:
                    await sent.copy(DUMP_CHANNEL)
                except Exception:
                    pass

            await status_msg.edit_text("✅ **Ho gya!**")
            # cleanup
            try:
                os.remove(filepath)
            except Exception:
                pass

        except FloodWait as e:
            await asyncio.sleep(e.value)
            await status_msg.edit_text("⏳ FloodWait, dobara try karo.")
        except Exception as e:
            await status_msg.edit_text(f"❌ **Error:** `{str(e)[:500]}`")

@app.on_message(filters.command(["start"]) & filters.private)
async def start_handler(client, message: Message):
    await message.reply_text(
        "👋 **Leech Bot Ready!**\n\n"
        "Commands:\n"
        "`/leech <link>` - Direct / Drive / YouTube download\n\n"
        "Drive da `googleusercontent.com` wala link vi sidha chalega."
    )

if __name__ == "__main__":
    print("Bot started...")
    app.run()
