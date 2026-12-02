
import html
import json
import logging
import os
import random
import re
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from groq import Groq

from telegram import (
    Update,
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    ReplyKeyboardMarkup,
)
from telegram.constants import ParseMode
from telegram.error import BadRequest
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

load_dotenv()

# =========================
# إعدادات البوت
# =========================

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CHANNEL_ID = os.getenv("CHANNEL_ID")

ADMIN_ID = 6856665810

CHANNEL_NAME = "قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ"
CHANNEL_URL = "https://t.me/Athar_Dz_Islamic"

GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]

TIMEZONE = ZoneInfo("Africa/Algiers")

DATA_DIR = Path("/data") if Path("/data").exists() else Path("./data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

POSTS_FILE = DATA_DIR / "posts.json"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

if not GROQ_API_KEY:
    raise ValueError("GROQ_API_KEY غير موجود")

groq_client = Groq(api_key=GROQ_API_KEY)


# =========================
# SYSTEM_PROMPT (كما هو)
# =========================

SYSTEM_PROMPT = """أنت كاتب محتوى عربي توعوي مسؤول لقناة تيليجرام اسمها قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ.
اكتب منشورًا أصليًا كل مرة عن الصحة الزوجية، التواصل بين الزوجين، النظافة، أو التوعية الجنسية الطبية داخل الزواج.
المحتوى للبالغين المتزوجين، تثقيفي ومحترم. يمكنك شرح أعضاء الجسم التناسلية بأسمائها الطبية مثل المهبل والذَّكر والفرج عند الحاجة التعليمية، من دون ابتذال أو وصف إباحي أو إثارة.
لا تنسخ أي منشور معروف ولا تدّع تشخيصًا أو علاجًا. قدم نصائح عامة، ونبّه إلى مراجعة طبيب عند الألم المستمر أو الأعراض المقلقة.
اكتب بلهجة عربية مغاربية خفيفة ومفهومة، قريبة من أسلوب المنشورات التوعوية في فيسبوك: جمل مباشرة، نبرة دافئة، وعبارات مثل «احفظي عندك» عند ملاءمتها، من دون مبالغة.
اجعل النص بين 160 و280 كلمة، مقسمًا إلى فقرات قصيرة، مع عنوان جذاب في السطر الأول.
لا تضف رابط القناة أو هاشتاغات أو مقدمة مثل «إليك منشورًا، ولاتضعي رموز أو نجوم على العناوين»."""


# =========================
# TOPICS (كما هي)
# =========================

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


# =========================
# حفظ المنشورات
# =========================

def load_posts():
    if not POSTS_FILE.exists():
        return []

    try:
        with open(POSTS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        logger.exception("تعذر قراءة ملف المنشورات")
        return []


def save_post(text, message_id=None):
    posts = load_posts()
    posts.append({
        "text": text,
        "message_id": message_id,
    })

    try:
        with open(POSTS_FILE, "w", encoding="utf-8") as f:
            json.dump(posts, f, ensure_ascii=False, indent=2)
    except Exception:
        logger.exception("تعذر حفظ المنشور")


# =========================
# فحص ردود Groq
# =========================

def is_invalid_ai_response(content):
    if not isinstance(content, str) or not content.strip():
        return True

    text = content.strip().lower()

    refusal_phrases = [
        "i'm sorry",
        "i’m sorry",
        "i am sorry",
        "i cannot help",
        "i can't help",
        "i can’t help",
        "i am unable to",
        "i cannot assist",
        "i can't assist",
        "i can’t assist",
        "sorry, but i",
        "عذراً، لا أستطيع",
        "عذرًا، لا أستطيع",
        "لا يمكنني مساعدتك",
        "لا أستطيع المساعدة",
    ]

    if any(phrase in text for phrase in refusal_phrases):
        return True

    if not re.search(r"[\u0600-\u06FF]", content):
        return True

    return False


# =========================
# توليد المنشور اليومي
# =========================

def generate_post():
    topic = random.choice(TOPICS)

    user_prompt = (
        f"اكتب منشورًا توعويًا جديدًا عن الموضوع التالي:\n"
        f"{topic}\n\n"
        "التزم بالتعليمات المحددة في النظام."
    )

    errors = []

    for model in GROQ_MODELS:
        try:
            logger.info("محاولة توليد المنشور باستخدام %s", model)

            response = groq_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt},
                ],
                temperature=0.8,
            )

            content = response.choices[0].message.content

            if is_invalid_ai_response(content):
                logger.warning("رد غير صالح من النموذج %s", model)
                errors.append(f"{model}: رد غير صالح")
                continue

            logger.info("نجح توليد المنشور باستخدام %s", model)
            return content.strip()

        except Exception as e:
            errors.append(f"{model}: {e}")
            logger.exception("فشل النموذج %s", model)

    raise RuntimeError(
        "فشل توليد منشور صالح: " + " | ".join(errors)
    )


# =========================
# النشر التلقائي
# =========================

async def publish_daily_post(context: ContextTypes.DEFAULT_TYPE):
    try:
        logger.info("جاري توليد المنشور التلقائي...")

        post_text = generate_post()

        footer = (
            "\n\n"
            f"🌷 <a href=\"{CHANNEL_URL}\">{CHANNEL_NAME}</a>"
        )

        final_text = html.escape(post_text) + footer

        message = await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=final_text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )

        save_post(post_text, message.message_id)
        logger.info("تم نشر المنشور اليومي بنجاح")

    except Exception:
        logger.exception("تعذر إنشاء أو نشر المنشور التلقائي")


# =========================
# لوحة التحكم
# =========================

def is_admin(update: Update):
    user = update.effective_user
    return user is not None and user.id == ADMIN_ID


def main_keyboard():
    return ReplyKeyboardMarkup(
        [["📨 نشر منشور جديد"]],
        resize_keyboard=True,
        is_persistent=True,
    )


async def start_command(update, context):
    if not is_admin(update):
        await update.message.reply_text(
            "عذراً، هذا البوت مخصص للإدارة فقط."
        )
        return

    await update.message.reply_text(
        "🌷 أهلاً بك في لوحة تحكم ريحانة المغرب الأوسط.\n\n"
        "يمكنك إرسال نص أو صورة أو فيديو.\n"
        "ويمكنك إضافة رابط قابل للضغط أو تنسيق للنص باستخدام HTML.\n\n"
        "سأعرض معاينة قبل النشر.",
        reply_markup=main_keyboard(),
    )


# =========================
# بدء النشر اليدوي
# =========================

async def manual_publish_button(update, context):
    if not is_admin(update):
        return

    context.user_data["awaiting_manual_post"] = True
    context.user_data.pop("pending_post", None)

    await update.message.reply_text(
        "✍️ أرسل المحتوى الذي تريد نشره.\n\n"
        "• نص فقط.\n"
        "• صورة مع تعليق أو بدونه.\n"
        "• فيديو مع تعليق أو بدونه.\n\n"
        "يمكنك استخدام HTML للروابط والتنسيق.\n"
        "مثال الرابط:\n"
        '<a href="https://example.com">اسم الرابط</a>\n\n'
        "سأعرض عليك معاينة قبل النشر.",
        reply_markup=main_keyboard(),
    )


# =========================
# إرسال المحتوى مع الحفاظ على HTML
# =========================

async def send_manual_content(
    bot,
    chat_id,
    pending,
    reply_markup=None,
):
    content_type = pending["type"]

    try:
        if content_type == "photo":
            return await bot.send_photo(
                chat_id=chat_id,
                photo=pending["file_id"],
                caption=pending["caption"] or None,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup,
            )

        if content_type == "video":
            return await bot.send_video(
                chat_id=chat_id,
                video=pending["file_id"],
                caption=pending["caption"] or None,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup,
            )

        return await bot.send_message(
            chat_id=chat_id,
            text=pending["text"],
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
            reply_markup=reply_markup,
        )

    except BadRequest:
        # إذا كان HTML غير صالح، نرسل النص كنص عادي بدل فشل النشر
        logger.warning("تعذر تفسير HTML، سيتم إرسال المحتوى كنص عادي")

        if content_type == "photo":
            return await bot.send_photo(
                chat_id=chat_id,
                photo=pending["file_id"],
                caption=html.escape(pending["caption"]) or None,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup,
            )

        if content_type == "video":
            return await bot.send_video(
                chat_id=chat_id,
                video=pending["file_id"],
                caption=html.escape(pending["caption"]) or None,
                parse_mode=ParseMode.HTML,
                reply_markup=reply_markup,
            )

        return await bot.send_message(
            chat_id=chat_id,
            text=html.escape(pending["text"]),
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
            reply_markup=reply_markup,
        )


# =========================
# استقبال النص والصورة والفيديو
# =========================

async def receive_manual_post(update, context):
    if not is_admin(update):
        return

    if not context.user_data.get("awaiting_manual_post"):
        return

    message = update.effective_message
    pending = None

    if message.photo:
        caption = message.caption or ""

        if len(caption) > 1024:
            await message.reply_text(
                "⚠️ التعليق أطول من الحد المسموح للصورة."
            )
            return

        pending = {
            "type": "photo",
            "file_id": message.photo[-1].file_id,
            "caption": caption,
        }

    elif message.video:
        caption = message.caption or ""

        if len(caption) > 1024:
            await message.reply_text(
                "⚠️ التعليق أطول من الحد المسموح للفيديو."
            )
            return

        pending = {
            "type": "video",
            "file_id": message.video.file_id,
            "caption": caption,
        }

    elif message.text:
        text = message.text.strip()

        if not text:
            await message.reply_text("أرسل نصاً صالحاً.")
            return

        if len(text) > 4096:
            await message.reply_text(
                "⚠️ النص أطول من الحد المسموح لرسالة Telegram."
            )
            return

        pending = {
            "type": "text",
            "text": text,
        }

    else:
        await message.reply_text(
            "أرسل نصاً أو صورة أو فيديو من فضلك."
        )
        return

    context.user_data["pending_post"] = pending
    context.user_data["awaiting_manual_post"] = False

    confirm_keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton(
                "✅ تأكيد النشر",
                callback_data="confirm_manual_post",
            ),
            InlineKeyboardButton(
                "❌ إلغاء",
                callback_data="cancel_manual_post",
            ),
        ]
    ])

    await send_manual_content(
        context.bot,
        ADMIN_ID,
        pending,
        reply_markup=confirm_keyboard,
    )


# =========================
# تأكيد النشر اليدوي
# =========================

async def manual_post_callback(update, context):
    query = update.callback_query

    if not is_admin(update):
        await query.answer(
            "غير مسموح لك باستخدام هذه الخاصية.",
            show_alert=True,
        )
        return

    await query.answer()

    pending = context.user_data.get("pending_post")

    if query.data == "cancel_manual_post":
        context.user_data.pop("pending_post", None)
        context.user_data.pop("awaiting_manual_post", None)

        await query.edit_message_reply_markup(reply_markup=None)

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="❌ تم إلغاء المحتوى ولم يتم نشره.",
            reply_markup=main_keyboard(),
        )
        return

    if query.data != "confirm_manual_post":
        return

    if not pending:
        await query.edit_message_reply_markup(reply_markup=None)
        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text="⚠️ لا يوجد محتوى جاهز للنشر.",
            reply_markup=main_keyboard(),
        )
        return

    if context.user_data.get("publishing_manual_post"):
        return

    context.user_data["publishing_manual_post"] = True

    try:
        published = await send_manual_content(
            context.bot,
            CHANNEL_ID,
            pending,
        )

        if pending["type"] == "text":
            saved_text = pending["text"]
        elif pending["type"] == "photo":
            saved_text = pending["caption"] or "[صورة منشورة]"
        else:
            saved_text = pending["caption"] or "[فيديو منشور]"

        save_post(saved_text, published.message_id)

        context.user_data.pop("pending_post", None)

        await query.edit_message_reply_markup(reply_markup=None)

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "✅ تم نشر محتواك في القناة بنجاح.\n\n"
                "🌷 ريحانة المغرب الأوسط"
            ),
            reply_markup=main_keyboard(),
        )

        logger.info("تم النشر اليدوي بواسطة المدير %s", ADMIN_ID)

    except Exception as error:
        logger.exception("فشل النشر اليدوي")

        await context.bot.send_message(
            chat_id=ADMIN_ID,
            text=(
                "❌ تعذر نشر المحتوى.\n"
                f"تفاصيل الخطأ: {str(error)[:700]}\n\n"
                "تحقق من القناة قبل إعادة المحاولة."
            ),
            reply_markup=main_keyboard(),
        )

    finally:
        context.user_data["publishing_manual_post"] = False


# =========================
# إلغاء العملية
# =========================

async def cancel_command(update, context):
    if not is_admin(update):
        return

    context.user_data.pop("pending_post", None)
    context.user_data.pop("awaiting_manual_post", None)
    context.user_data.pop("publishing_manual_post", None)

    await update.message.reply_text(
        "تم إلغاء العملية.",
        reply_markup=main_keyboard(),
    )


# =========================
# بدء التشغيل
# =========================

async def on_startup(application):
    logger.info("بدأ تشغيل ريحانة المغرب الأوسط 3")

    try:
        bot_info = await application.bot.get_me()
        logger.info("Telegram متصل بنجاح: @%s", bot_info.username)

        channel = await application.bot.get_chat(CHANNEL_ID)
        logger.info("القناة: %s", channel.title or channel.id)

    except Exception:
        logger.exception("تعذر التحقق من القناة أو اتصال Telegram")

    logger.info(
        "النشر التلقائي: 09:00، 13:00، 17:00، 21:00 بتوقيت الجزائر"
    )
    logger.info("المدير المسموح له بالنشر اليدوي: %s", ADMIN_ID)


# =========================
# تشغيل البوت
# =========================

def main():
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN غير موجود")

    if not CHANNEL_ID:
        raise ValueError("CHANNEL_ID غير موجود")

    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(on_startup)
        .build()
    )

    application.add_handler(CommandHandler("start", start_command))
    application.add_handler(CommandHandler("cancel", cancel_command))

    application.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE
            & filters.Regex(r"^📨 نشر منشور جديد$"),
            manual_publish_button,
        )
    )

    application.add_handler(
        MessageHandler(
            filters.ChatType.PRIVATE
            & (filters.TEXT | filters.PHOTO | filters.VIDEO)
            & ~filters.COMMAND,
            receive_manual_post,
        )
    )

    application.add_handler(
        CallbackQueryHandler(
            manual_post_callback,
            pattern=r"^(confirm_manual_post|cancel_manual_post)$",
        )
    )

    scheduled_times = [
        time(hour=9, minute=0, tzinfo=TIMEZONE),
        time(hour=13, minute=0, tzinfo=TIMEZONE),
        time(hour=17, minute=0, tzinfo=TIMEZONE),
        time(hour=21, minute=0, tzinfo=TIMEZONE),
    ]

    for scheduled_time in scheduled_times:
        application.job_queue.run_daily(
            publish_daily_post,
            time=scheduled_time,
            name=f"daily_post_{scheduled_time.hour}",
        )

    logger.info("البوت جاهز للعمل")
    application.run_polling()


if __name__ == "__main__":
    main()
