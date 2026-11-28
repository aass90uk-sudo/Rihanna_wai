
import html
import json
import logging
import os
import random
from datetime import time
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from groq import AsyncGroq
from telegram import Bot, Update
from telegram.constants import ParseMode
from telegram.ext import Application, CommandHandler, ContextTypes

load_dotenv()

logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    level=logging.INFO,
)
logger = logging.getLogger("rayhana-bot")

BOT_TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
GROQ_API_KEY = os.environ.get("GROQ_API_KEY", "").strip()
CHANNEL_ID = os.environ.get("CHANNEL_ID", "").strip()

if not BOT_TOKEN:
    raise ValueError("المتغير TELEGRAM_BOT_TOKEN غير موجود")
if not GROQ_API_KEY:
    raise ValueError("المتغير GROQ_API_KEY غير موجود")
if not CHANNEL_ID:
    raise ValueError("المتغير CHANNEL_ID غير موجود")

CHANNEL_USERNAME = (
    CHANNEL_ID if CHANNEL_ID.startswith("@") else f"@{CHANNEL_ID}"
)
CHANNEL_NAME = "قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ"
CHANNEL_URL = f"https://t.me/{CHANNEL_ID.lstrip('@')}"

MODELS_TO_USE = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]

client = AsyncGroq(api_key=GROQ_API_KEY)

DATA_FILE = (
    Path("/data/posts.json")
    if Path("/data").is_dir()
    else Path("./data/posts.json")
)

TIMEZONE = ZoneInfo("Africa/Algiers")

POST_TIMES = tuple(
    time(hour=hour, minute=0, tzinfo=TIMEZONE)
    for hour in (9, 13, 17, 21)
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
    return (
        f'\n\n<a href="{html.escape(CHANNEL_URL, quote=True)}">'
        f'{html.escape(CHANNEL_NAME)}</a>'
    )


def save_post(body: str, message_id: int) -> None:
    DATA_FILE.parent.mkdir(parents=True, exist_ok=True)

    posts: list[dict[str, Any]] = []

    if DATA_FILE.exists():
        try:
            loaded_posts = json.loads(
                DATA_FILE.read_text(encoding="utf-8")
            )
            if isinstance(loaded_posts, list):
                posts = loaded_posts
        except Exception as error:
            logger.warning("تعذر قراءة سجل المنشورات: %s", error)

    posts.append(
        {
            "body": body,
            "message_id": message_id,
        }
    )

    temporary_file = DATA_FILE.with_suffix(".tmp")
    temporary_file.write_text(
        json.dumps(posts, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_file.replace(DATA_FILE)


async def generate_post() -> str:
    topic = random.choice(TOPICS)
    last_error = None

    for model_name in MODELS_TO_USE:
        try:
            logger.info("Generating post using model: %s", model_name)

            completion = await client.chat.completions.create(
                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": f"اكتب منشور اليوم عن هذا المحور: {topic}",
                    },
                ],
                model=model_name,
                temperature=0.9,
            )

            if not completion.choices:
                raise ValueError("لم يعُد النموذج أي نص")

            content = completion.choices[0].message.content

            if not content:
                raise ValueError("النص الناتج فارغ")

            body = content.strip()

            if not body:
                raise ValueError("النص الناتج فارغ")

            logger.info(
                "Post generated successfully using %s",
                model_name,
            )
            return body

        except Exception as error:
            last_error = error
            logger.error(
                "تعذر استخدام النموذج %s: %s",
                model_name,
                str(error)[:500],
            )

    raise RuntimeError(
        f"فشلت جميع نماذج Groq: {last_error}"
)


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

        logger.info(
            "Published Telegram message successfully: %s",
            message.message_id,
        )

    except Exception:
        logger.exception("Publication failed")


async def scheduled_publish_post(
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    await publish_post(context.bot)


async def start(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
) -> None:
    if update.message:
        await update.message.reply_text(
            "البوت يخدم وينشر أربعة منشورات يوميًا في القناة."
        )


async def on_startup(application: Application) -> None:
    logger.info("Bot started. Publishing initial post...")
    await publish_post(application.bot)


def main() -> None:
    application = (
        Application.builder()
        .token(BOT_TOKEN)
        .post_init(on_startup)
        .build()
    )

    application.add_handler(CommandHandler("start", start))

    for post_time in POST_TIMES:
        application.job_queue.run_daily(
            scheduled_publish_post,
            time=post_time,
            name=f"post-{post_time.hour:02d}-{post_time.minute:02d}",
        )

    logger.info(
        "Bot scheduled for Algeria timezone: %s",
        ", ".join(
            value.strftime("%H:%M")
            for value in POST_TIMES
        ),
    )

    logger.info(
        "An initial post will be published at startup."
    )

    application.run_polling(
        allowed_updates=Update.ALL_TYPES,
    )


if __name__ == "__main__":
    main()
