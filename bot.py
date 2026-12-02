import os, time, subprocess, threading, requests
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
YT_COOKIES = os.environ.get("YT_COOKIES", "")

# --- Cookies file banao (YouTube layi) ---
if YT_COOKIES:
    try:
        with open("cookies.txt", "w") as f:
            f.write(YT_COOKIES)
        print("cookies.txt ban gaya")
    except Exception as e:
        print(f"Cookie error: {e}")

# --- Keep Alive (Render layi) ---
app_flask = Flask(__name__)
@app_flask.route('/')
def home():
    return "Bot is running"

def run_flask():
    app_flask.run(host="0.0.0.0", port=int(os.environ.get("PORT", 10000)))

threading.Thread(target=run_flask, daemon=True).start()

# --- Status Bar Helpers ---
def make_bar(percent):
    filled = int(percent / 5)
    return "█" * filled + "░" * (20 - filled)

def format_size(size):
    for unit in ['B', 'KB', 'MB', 'GB']:
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Live hai ✅ Link bhejo - YouTube / Drive / Direct\nYa kise file te reply karke /leech likho")

# --- MAIN LEECH FUNCTION ---
async def leech(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message

    # 1. Agar kise Telegram file te reply karke /leech kitta hai
    if msg.reply_to_message and (msg.reply_to_message.document or msg.reply_to_message.audio or msg.reply_to_message.video or msg.reply_to_message.voice):
        status_msg = await msg.reply_text("⬇️ Downloading Telegram file...\n\n░░░░░░░░░░░░░░░░░░░░ 0%")
        try:
            file_obj = msg.reply_to_message.document or msg.reply_to_message.audio or msg.reply_to_message.video or msg.reply_to_message.voice
            tg_file = await file_obj.get_file()
            await tg_file.download_to_drive("telegram_file")
            await status_msg.edit_text("⬆️ Uploading to Telegram...\n\n████████████████████ 100%")
            await msg.reply_document(document=open("telegram_file", "rb"))
            os.remove("telegram_file")
            await status_msg.edit_text("Ho Gaya ✅")
        except Exception as e:
            await status_msg.edit_text(f"Error: {e}")
        return

    # 2. Link wala case
    url = msg.text.strip()
    # /leech command naal link aaya hove taan
    if url.startswith("/leech"):
        url = url.replace("/leech", "").strip()
    if not url:
        await msg.reply_text("Link bhejo ya file te reply karke /leech likho")
        return

    status_msg = await msg.reply_text("⏳ Download shuru ho reha hai... 0%")
    last_update = [0]

    async def update_progress(text):
        now = time.time()
        if now - last_update[0] > 2:  # Har 2 sec baad hi update - spam nahi
            try:
                await status_msg.edit_text(text)
                last_update[0] = now
            except:
                pass

    try:
        # --- DIRECT FILE (mp4, mp3, pdf, zip, mkv) ---
        if url.endswith((".mp4", ".mp3", ".pdf", ".zip", ".mkv", ".jpg", ".png", ".m4a", ".webm")):
            r = requests.get(url, stream=True, timeout=60, headers={"User-Agent": "Mozilla/5.0"})
            total = int(r.headers.get('content-length', 0))
            downloaded = 0
            start_time = time.time()
            with open("direct_file", "wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total > 0:
                            percent = (downloaded / total) * 100
                            elapsed = time.time() - start_time
                            speed = downloaded / elapsed if elapsed > 0 else 0
                            await update_progress(
                                f"⬇️ Downloading...\n\n{make_bar(percent)} {percent:.1f}%\n\n{format_size(downloaded)} / {format_size(total)}\nSpeed: {format_size(speed)}/s"
                            )
            await status_msg.edit_text("⬆️ Uploading to Telegram...\n\n████████████████████ 100%")
            await msg.reply_document(document=open("direct_file", "rb"))
            os.remove("direct_file")
            await status_msg.edit_text("Ho Gaya ✅")
            return

        # --- YOUTUBE / DRIVE / DDSTREAM / HOR SAB (yt-dlp) ---
        cmd = ["yt-dlp", "-o", "yt_file.%(ext)s", "--no-playlist", "--newline",
               "--progress-template", "PROGRESS:%(progress.downloaded_bytes)s/%(progress.total_bytes)s"]
        if os.path.exists("cookies.txt"):
            cmd += ["--cookies", "cookies.txt"]
        cmd += ["--user-agent", "Mozilla/5.0",
                "--extractor-args", "youtube:player_client=android",
                url]

        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
        for line in proc.stdout:
            if "PROGRESS:" in line:
                try:
                    parts = line.strip().split("PROGRESS:")[1].split("/")
                    down = int(float(parts[0]))
                    tot = int(float(parts[1])) if parts[1] not in ("NA", "None", "") else 0
                    if tot > 0:
                        percent = (down / tot) * 100
                        await update_progress(
                            f"⬇️ Downloading...\n\n{make_bar(percent)} {percent:.1f}%\n\n{format_size(down)} / {format_size(tot)}"
                        )
                    else:
                        await update_progress(f"⬇️ Downloading...\n\n{format_size(down)} download ho gaya...")
                except:
                    pass
        proc.wait()

        if proc.returncode != 0:
            await status_msg.edit_text("YouTube block ❌ Cookies.txt pao. Ya dooja link try karo.")
            return

        found = False
        for file in os.listdir("."):
            if file.startswith("yt_file"):
                await status_msg.edit_text("⬆️ Uploading to Telegram...\n\n████████████████████ 100%")
                await msg.reply_document(document=open(file, "rb"))
                os.remove(file)
                found = True
                break
        if found:
            await status_msg.edit_text("Ho Gaya ✅")
        else:
            await status_msg.edit_text("File nahi milli ❌ Link check karo.")

    except Exception as e:
        await status_msg.edit_text(f"Error: {e}")

if __name__ == "__main__":
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("leech", leech))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, leech))
    print("Bot is running...")
    app.run_polling()
