import html
import json
import logging
import os
import random
from datetime import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import httpx
from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("rayhana-bot")

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
CHANNEL_USERNAME = os.getenv("TELEGRAM_CHANNEL", "@Athar_Dz_Islamicc")
CHANNEL_URL = os.getenv("TELEGRAM_CHANNEL_URL", "https://t.me/Athar_Dz_Islamicc")
CHANNEL_NAME = "قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ"
GROK_API_KEY = os.environ["GROK_API_KEY"]
GROK_MODEL = os.getenv("GROK_MODEL", "grok-3-mini")
DATA_FILE = Path(os.getenv("DATA_DIR", "./data")) / "posts.json"
TIMEZONE = ZoneInfo(os.getenv("BOT_TIMEZONE", "Africa/Algiers"))
POST_TIMES = tuple(
    time(
        hour=int(value.strip().split(":")[0]),
        minute=int(value.strip().split(":")[1]),
        tzinfo=TIMEZONE,
    )
    for value in os.getenv("POST_TIMES", "09:00,13:00,17:00,21:00").split(",")
)

SYSTEM_PROMPT = """أنت كاتب محتوى عربي توعوي مسؤول لقناة تيليجرام اسمها قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ.
اكتب منشورًا أصليًا كل مرة عن الصحة الزوجية، التواصل بين الزوجين، النظافة، أو التوعية الجنسية الطبية داخل الزواج.
المحتوى للبالغين المتزوجين، تثقيفي ومحترم. يمكنك شرح أعضاء الجسم التناسلية بأسمائها الطبية مثل المهبل والذَّكر والفرج عند الحاجة التعليمية، من دون ابتذال أو وصف إباحي أو إثارة.
لا تنسخ أي منشور معروف ولا تدّع تشخيصًا أو علاجًا. قدم نصائح عامة، ونبّه إلى مراجعة طبيب عند الألم المستمر أو الأعراض المقلقة.
اكتب بلهجة عربية مغاربية خفيفة ومفهومة، قريبة من أسلوب المنشورات التوعوية في فيسبوك: جمل مباشرة، نبرة دافئة، وعبارات مثل «يا ساتر» و«احفظي عندك» عند ملاءمتها، من دون مبالغة.
اجعل النص بين 160 و280 كلمة، مقسمًا إلى فقرات قصيرة، مع عنوان جذاب في السطر الأول.
لا تضف رابط القناة أو هاشتاغات أو مقدمة مثل «إليك منشورًا»."""

TOPICS = (
    "التواصل والموافقة والحدود داخل الزواج",
    "الألم أو الجفاف ومتى يلزم الطبيب",
    "القلق وتأثيره على العلاقة الزوجية",
    "النظافة والمنتجات الآمنة وتجنب الوصفات المجهولة",
    "الثقة بالجسد والابتعاد عن المقارنات",
    "التقارب العاطفي والتمهل بين الزوجين",
    "الخصوصية الرقمية وحماية الصور والمعلومات الحساسة",
    "اختلاف الرغبة وكيفية الحوار باحترام",
    "وظيفة المهبل والفرج والعناية الصحية بهما",
    "وظيفة الذَّكر والانتصاب ومتى يحتاج الأمر طبيبًا",
    "الفرق بين الألم الطبيعي والعلامات التي تحتاج فحصًا",
)


def channel_footer() -> str:
    return f'\n\n<a href="{html.escape(CHANNEL_URL, quote=True)}">{html.escape(CHANNEL_NAME)}</a>'


def save_post(body: str, message_id: int) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    posts: list[dict[str, Any]] = []
    if DATA_FILE.exists():
        posts = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    posts.append({"body": body, "message_id": message_id})
    temporary_file = DATA_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary_file.replace(DATA_FILE)


async def generate_post() -> str:
    topic = random.choice(TOPICS)
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            "https://api.x.ai/v1/chat/completions",
            headers={
                "Authorization": f"Bearer {GROK_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": GROK_MODEL,
                "temperature": 0.85,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {
                        "role": "user",
                        "content": f"اكتب منشور اليوم عن هذا المحور: {topic}",
                    },
                ],
            },
        )
        response.raise_for_status()
        payload: dict[str, Any] = response.json()
        body = str(payload["choices"][0]["message"]["content"]).strip()

    if not body:
        raise ValueError("Grok returned an empty post")
    return body


async def publish_post(context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        body = await generate_post()
        message = await context.bot.send_message(
            chat_id=CHANNEL_USERNAME,
            text=html.escape(body) + channel_footer(),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        save_post(body, message.message_id)
        logger.info("Published Telegram message %s", message.message_id)
    except Exception:
        logger.exception("Scheduled publication failed")


async def publish_schedule(application: Application) -> None:
    schedule = "\n".join(
        f"{index}. {post_time.strftime('%H:%M')} بتوقيت الجزائر"
        for index, post_time in enumerate(POST_TIMES, start=1)
    )
    await application.bot.send_message(
        chat_id=CHANNEL_USERNAME,
        text=(
            "جدول منشورات اليوم\n\n"
            f"{schedule}\n\n"
            "سيتم نشر أول منشور تجريبي بعد خمس دقائق للتأكد من أن التوليد يعمل بشكل صحيح."
            + channel_footer()
        ),
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(
            "البوت يخدم وينشر أربعة منشورات يوميًا في القناة."
        )


async def on_startup(application: Application) -> None:
    await publish_schedule(application)
    application.job_queue.run_once(
        publish_post,
        when=300,
        name="startup-test-post",
    )


def main() -> None:
    application = Application.builder().token(BOT_TOKEN).post_init(on_startup).build()
    application.add_handler(CommandHandler("start", start))
    for post_time in POST_TIMES:
        application.job_queue.run_daily(
            publish_post,
            time=post_time,
            name=f"post-{post_time.hour:02d}-{post_time.minute:02d}",
        )
    logger.info(
        "Bot scheduled for %s and startup test in five minutes",
        ", ".join(value.strftime("%H:%M") for value in POST_TIMES),
    )
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
