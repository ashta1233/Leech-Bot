import os
import threading
from flask import Flask
import yt_dlp
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, ContextTypes, filters

TOKEN = os.environ.get("BOT_TOKEN")
app = Flask(__name__)

@app.route('/')
def home():
    return "Bot is Alive!"

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Namaste ji! 🙏 YouTube link bhejo, main download karke de dunga.\n\nRestart karna hai ta /restart likho.")

async def restart(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Bot theek hai ji ✅\nJe ruk gaya hai ta Render te ja ke Restart Service dabbo, main apne aap theek ho javanga.")

async def download(update: Update, context: ContextTypes.DEFAULT_TYPE):
    url = update.message.text.strip()
    if "youtube.com" not in url and "youtu.be" not in url:
        await update.message.reply_text("Eh YouTube link ni lag reha ji, sahi link bhejo.")
        return
    await update.message.reply_text("Download ho reha hai ji, thoda wait karo... ⏳")
    try:
        ydl_opts = {
            'format': 'best[ext=mp4][filesize<48M]/best[filesize<48M]',
            'outtmpl': 'video.%(ext)s',
            'quiet': True,
            'concurrent_fragment_downloads': 5,
            'buffer_size': 1048576,
            'http_chunk_size': 10485760,
            'retries': 10,
            'fragment_retries': 10,
        }
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(url, download=True)
            filename = ydl.prepare_filename(info)
        await update.message.reply_document(document=open(filename, 'rb'), caption="Here is your video 🎬")
        os.remove(filename)
    except Exception as e:
        await update.message.reply_text(f"Error: {e}")

def run_flask():
    app.run(host="0.0.0.0", port=10000)

def main():
    threading.Thread(target=run_flask, daemon=True).start()
    app_bot = Application.builder().token(TOKEN).build()
    app_bot.add_handler(CommandHandler("start", start))
    app_bot.add_handler(CommandHandler("restart", restart))
    app_bot.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, download))
    app_bot.run_polling(drop_pending_updates=True)

if __name__ == "__main__":
    main()
