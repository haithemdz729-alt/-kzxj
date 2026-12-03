import os
import threading
from flask import Flask
import bot

app = Flask(__name__)

@app.route('/')
@app.route('/health')
def health():
    return "Bot is running", 200

def run_bot():
    print("🔄 محاولة تشغيل البوت...")
    try:
        bot.bot.infinity_polling()
        print("✅ البوت اشتغل!")
    except Exception as e:
        print(f"❌ خطأ: {e}")

if __name__ == "__main__":
    threading.Thread(target=run_bot, daemon=True).start()
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
