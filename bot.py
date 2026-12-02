import os
import threading
from flask import Flask
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

TOKEN = os.environ.get("TOKEN")

# Render layi nakli website - PORT wali dikat khatam
web = Flask(__name__)
@web.route('/')
def home():
    return "Bot Chal Reha Hai!"

def run_web():
    port = int(os.environ.get("PORT", 10000))
    web.run(host="0.0.0.0", port=port)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Sat Sri Akal ji! Bot chalu ho gaya hai ✅")

app = ApplicationBuilder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))

if __name__ == "__main__":
    threading.Thread(target=run_web, daemon=True).start()
    app.run_polling()
