import os, requests, subprocess, threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.getenv("BOT_TOKEN")
app_flask = Flask(__name__)

@app_flask.route('/')
def home():
    return "Bot is Alive!"

def run_flask():
    port = int(os.environ.get("PORT", 10000))
    app_flask.run(host="0.0.0.0", port=port)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot Live hai ✅\nLink bhejo - YouTube / Drive / Direct")

async def leech(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg = update.message.reply_to_message or update.message
    url = None
    if msg.text and "http" in msg.text:
        url = msg.text.strip().split()[0]
    elif msg.document or msg.audio or msg.video or msg.photo:
        await update.message.reply_text("Telegram file mili ✅ Download ho rahi hai...")
        file = await (msg.document or msg.audio or msg.video or msg.photo[-1]).get_file()
        await file.download_to_drive("downloaded_file")
        await update.message.reply_text("Ho gaya ✅")
        return
    else:
        await update.message.reply_text("Link bhejo ya file te reply karke /leech likho")
        return

    await update.message.reply_text(f"Link mil gaya: {url}\nDownload ho reha hai... ⏳")

    if "drive.google.com" in url:
        try:
            subprocess.run(["gdown", url, "-O", "drive_file"], check=True, timeout=300)
            await update.message.reply_document(document=open("drive_file", "rb"))
            return
        except Exception as e:
            await update.message.reply_text(f"Drive Error: {e}")
            return

    if url.endswith((".mp4",".mp3",".pdf",".zip",".mkv",".jpg",".png")):
        try:
            r = requests.get(url, stream=True, timeout=60)
            with open("direct_file", "wb") as f:
                for chunk in r.iter_content(1024*1024):
                    f.write(chunk)
            await update.message.reply_document(document=open("direct_file","rb"))
            return
        except Exception as e:
            await update.message.reply_text(f"Direct Error: {e}")
            return

    try:
        cmd = ["yt-dlp", "-o", "yt_file.%(ext)s", "--no-playlist"]
        if os.path.exists("cookies.txt"):
            cmd += ["--cookies", "cookies.txt"]
        cmd += ["--user-agent", "Mozilla/5.0", "--extractor-args", "youtube:player_client=android", url]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            await update.message.reply_text(f"YouTube block ❌ Cookies.txt pao.\nError: {result.stderr[-500:]}")
            return
        for file in os.listdir("."):
            if file.startswith("yt_file"):
                await update.message.reply_document(document=open(file,"rb"))
                os.remove(file)
                break
        await update.message.reply_text("Ho Gaya ✅")
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

if __name__ == "__main__":
    threading.Thread(target=run_flask, daemon=True).start()
    app = ApplicationBuilder().token(TOKEN).build()
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("leech", leech))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, leech))
    print("Bot is running...")
    app.run_polling()
