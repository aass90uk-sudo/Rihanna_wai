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
from telegram import Bot, Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("rayhana-bot")


def required_setting(*names: str) -> str:
    for name in names:
        value = os.getenv(name, "").strip()
        if value:
            return value
    raise RuntimeError(f"Missing required Railway variable: {' or '.join(names)}")


BOT_TOKEN = required_setting("TELEGRAM_BOT_TOKEN")
CHANNEL_ID = required_setting("CHANNEL_ID")
AI_PROVIDER = os.getenv("AI_PROVIDER", "xai").strip().lower()
AI_API_KEY = required_setting("AI_API_KEY", "GROQ_API_KEY", "GROK_API_KEY")

provider_defaults = {
    "xai": {
        "base_url": "https://api.x.ai/v1/chat/completions",
        "model": "grok-3-mini",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1/chat/completions",
        "model": "llama-3.3-70b-versatile",
    },
}
if AI_PROVIDER not in provider_defaults:
    raise RuntimeError("AI_PROVIDER must be either 'xai' or 'groq'")

AI_BASE_URL = os.getenv("AI_BASE_URL", provider_defaults[AI_PROVIDER]["base_url"]).strip()
AI_MODEL = os.getenv("AI_MODEL", provider_defaults[AI_PROVIDER]["model"]).strip()
CHANNEL_USERNAME = CHANNEL_ID if CHANNEL_ID.startswith("@") else f"@{CHANNEL_ID}"
CHANNEL_NAME = "قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ"
CHANNEL_URL = f"https://t.me/{CHANNEL_ID.lstrip('@')}"
DATA_FILE = Path("/data/posts.json") if Path("/data").is_dir() else Path("./data/posts.json")
TIMEZONE = ZoneInfo("Africa/Algiers")
POST_TIMES = tuple(time(hour=hour, minute=0, tzinfo=TIMEZONE) for hour in (9, 13, 17, 21))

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
    safe_name = html.escape(CHANNEL_NAME)
    safe_url = html.escape(CHANNEL_URL, quote=True)
    return f'\n\n<a href="{safe_url}">{safe_name}</a>'


def save_post(body: str, message_id: int) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)
    posts: list[dict[str, Any]] = []
    if DATA_FILE.exists():
        try:
            stored_posts = json.loads(DATA_FILE.read_text(encoding="utf-8"))
            if isinstance(stored_posts, list):
                posts = stored_posts
        except json.JSONDecodeError:
            logger.warning("Ignoring invalid posts data file")
    posts.append({"body": body, "message_id": message_id})
    temporary_file = DATA_FILE.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(posts, ensure_ascii=False, indent=2), encoding="utf-8")
    temporary_file.replace(DATA_FILE)


async def generate_post() -> str:
    topic = random.choice(TOPICS)
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.post(
            AI_BASE_URL,
            headers={
                "Authorization": f"Bearer {AI_API_KEY}",
                "Content-Type": "application/json",
            },
            json={
                "model": AI_MODEL,
                "messages": [
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": f"اكتب منشور اليوم عن هذا المحور: {topic}"},
                ],
            },
        )

    if not response.is_success:
        logger.error(
            "%s API returned HTTP %s: %s",
            AI_PROVIDER,
            response.status_code,
            response.text[:1000],
        )
        response.raise_for_status()

    payload: dict[str, Any] = response.json()
    choices = payload.get("choices")
    if not isinstance(choices, list) or not choices:
        raise ValueError(f"{AI_PROVIDER} response did not contain choices")
    message = choices[0].get("message")
    if not isinstance(message, dict):
        raise ValueError(f"{AI_PROVIDER} response did not contain a message")
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise ValueError(f"{AI_PROVIDER} response did not contain text content")
    return content.strip()


async def publish_post(bot: Bot) -> None:
    try:
        body = await generate_post()
        message = await bot.send_message(
            chat_id=CHANNEL_USERNAME,
            text=html.escape(body) + channel_footer(),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )
        save_post(body, message.message_id)
        logger.info("Published Telegram message %s", message.message_id)
    except Exception:
        logger.exception("Publication failed")


async def scheduled_publish_post(context: ContextTypes.DEFAULT_TYPE) -> None:
    await publish_post(context.bot)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text("البوت يخدم وينشر أربعة منشورات يوميًا في القناة.")


async def on_startup(application: Application) -> None:
    logger.info("Using %s with model %s", AI_PROVIDER, AI_MODEL)
    await publish_post(application.bot)


def main() -> None:
    application = Application.builder().token(BOT_TOKEN).post_init(on_startup).build()
    application.add_handler(CommandHandler("start", start))
    for post_time in POST_TIMES:
        application.job_queue.run_daily(
            scheduled_publish_post,
            time=post_time,
            name=f"post-{post_time.hour:02d}-{post_time.minute:02d}",
        )
    logger.info(
        "Bot scheduled for %s; startup post is published immediately",
        ", ".join(value.strftime("%H:%M") for value in POST_TIMES),
    )
    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
    
