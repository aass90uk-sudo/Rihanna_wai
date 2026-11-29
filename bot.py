import html
import json
import logging
import os
import random
from datetime import time
from pathlib import Path
from zoneinfo import ZoneInfo

from dotenv import load_dotenv
from groq import Groq

from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import (
    Application,
    CommandHandler,
    ContextTypes,
)

load_dotenv()

# =========================
# إعدادات البوت
# =========================

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
CHANNEL_ID = os.getenv("CHANNEL_ID")

CHANNEL_NAME = "قناة رَيْحَانَةُ المَغْرِبِ الأَوْسَطِ"
CHANNEL_URL = "https://t.me/Athar_Dz_Islamic"

GROQ_MODELS = [
    "openai/gpt-oss-120b",
    "openai/gpt-oss-20b",
]

TIMEZONE = ZoneInfo("Africa/Algiers")

# مجلد البيانات الدائم في Railway
DATA_DIR = Path("/data") if Path("/data").exists() else Path("./data")
DATA_DIR.mkdir(parents=True, exist_ok=True)

POSTS_FILE = DATA_DIR / "posts.json"
SPECIAL_POST_MARKER = DATA_DIR / "om_durra_once.json"

logging.basicConfig(
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    level=logging.INFO,
)

logger = logging.getLogger(__name__)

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
# منشور أم دُرّة شريشي
# =========================

SPECIAL_POST = """🌷 ناس يخلّيو أثر طيّب، حتى من غير ما نعرفوهم…

كاين ناس ما جمعتنا بيهم لا معرفة شخصية، لا لقاء، بصح من خلال كلامهم وأعمالهم نحسّو بلي مازال الخير حاضر، ومازال كاين اللي يخدم بنيّة النفع، ويحاول يخفّف على الناس ويفتح لهم باب فهم ووعي.

ومن بين هاذ الناس، المستشارة الأسرية والتربوية الجزائرية أم دُرّة شريشي، اللي تقدّم أعمالًا في مجال الإرشاد الأسري، والإصلاح بين الزوجين، وتربية الأطفال والمراهقين، والتوجيه التربوي.

والحقيقة، كي نشوفو إنسان يسخّر علمه ووقته باش يعاون العائلات، ويقرّب وجهات النظر، ويهتم بتربية الصغار وفهم احتياجاتهم، ما يسعنا غير نقدّرو هاذ الجهد وندعيو له بالخير.

لأن الأسرة ماشي مجرد بيت وجدران… الأسرة أرواح، ومشاعر، وأطفال يحتاجو الاحتواء، وقلوب تحتاج كلمة تفهمها قبل ما تحكم عليها. وأحيانًا نصيحة صادقة، ولا كلمة في وقتها، تقدر تبدّل نظرة إنسان لحياته كاملة.

ربي يبارك في كل عمل فيه نفع للناس، ويجعل ما تقدّمه سببًا في إصلاح ذات البين، وراحة القلوب، واستقرار الأسر، وتربية جيل واعي وطيب. ويكتب لها أجر كل كلمة نافعة، وكل قلب استفاد، وكل بيت رجع فيه الهدوء والمودة. 🤍

ومن باب التعريف بأعمالها، نخلّيو لكم بعض الروابط لمن حاب يتعرّف على محتواها ويستفيد منه:

🎥 <a href="https://www.youtube.com/channel/UC3IMsMJ4GdU2uBZyDeDmkgw">قناتها التعليمية على يوتيوب</a>

🌿 <a href="https://www.irtiqaa-kids.com/ar">صفحتها التعريفية بأكاديمية ارتقاء</a>

كل التقدير لكل إنسان جعل علمه منفعة، ومن عمله رسالة، ومن أثره خيرًا يبقى.

🌷 ريحانة المغرب الأوسط | وعيٌ ونبضٌ وأثرٌ طيب."""


# =========================
# حفظ المنشورات
# =========================

def load_posts():
    if not POSTS_FILE.exists():
        return []

    try:
        with open(POSTS_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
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
# توليد المنشور اليومي
# =========================

def generate_post():
    topic = random.choice(TOPICS)

    user_prompt = (
        f"اكتب منشورًا توعويًا جديدًا عن الموضوع التالي:\n"
        f"{topic}\n\n"
        "التزم بالتعليمات المحددة في النظام."
    )

    last_error = None

    for model in GROQ_MODELS:
        try:
            logger.info("محاولة توليد المنشور باستخدام %s", model)

            response = groq_client.chat.completions.create(
                model=model,
                messages=[
                    {
                        "role": "system",
                        "content": SYSTEM_PROMPT,
                    },
                    {
                        "role": "user",
                        "content": user_prompt,
                    },
                ],
                temperature=0.8,
            )

            content = response.choices[0].message.content

            if content and content.strip():
                logger.info("نجح توليد المنشور باستخدام %s", model)
                return content.strip()

        except Exception as e:
            last_error = e
            logger.exception("فشل النموذج %s", model)

    raise RuntimeError(f"فشل توليد المنشور: {last_error}")


# =========================
# نشر المنشورات
# =========================

async def publish_daily_post(context: ContextTypes.DEFAULT_TYPE):
    try:
        post_text = generate_post()

        footer = (
            f"\n\n"
            f"🌷 <a href=\"{CHANNEL_URL}\">{CHANNEL_NAME}</a>"
        )

        formatted_post = html.escape(post_text)

        # المنشور من النموذج نص عادي؛ نحافظ على تنسيق الفقرات
        formatted_post = formatted_post.replace("\n", "\n")

        final_text = formatted_post + footer

        message = await context.bot.send_message(
            chat_id=CHANNEL_ID,
            text=final_text,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )

        save_post(post_text, message.message_id)

        logger.info("تم نشر المنشور اليومي بنجاح")

    except Exception:
        logger.exception("حدث خطأ أثناء نشر المنشور اليومي")


# =========================
# المنشور الخاص لمرة واحدة
# =========================

async def publish_special_post_once(application: Application):
    """
    منشور أم دُرّة شريشي:
    - نص فقط
    - مرة واحدة
    - لا يتكرر عند إعادة التشغيل
    """

    if SPECIAL_POST_MARKER.exists():
        logger.info("منشور التكريم سبق نشره، لن يتم تكراره")
        return

    # تسجيل العلامة قبل الإرسال لمنع التكرار
    # حتى لو أعيد تشغيل البوت أثناء عملية الإرسال
    try:
        with open(SPECIAL_POST_MARKER, "w", encoding="utf-8") as f:
            json.dump(
                {
                    "published_once": True,
                    "post": "أم دُرّة شريشي",
                },
                f,
                ensure_ascii=False,
                indent=2,
            )
    except Exception:
        logger.exception("تعذر حفظ علامة المنشور الخاص")
        return

    try:
        message = await application.bot.send_message(
            chat_id=CHANNEL_ID,
            text=SPECIAL_POST,
            parse_mode=ParseMode.HTML,
            disable_web_page_preview=True,
        )

        save_post(SPECIAL_POST, message.message_id)

        logger.info("تم نشر منشور أم دُرّة شريشي مرة واحدة")

    except Exception:
        logger.exception(
            "تعذر إرسال المنشور الخاص؛ لن تتم إعادة المحاولة تلقائيًا "
            "لضمان عدم تكراره"
        )


# =========================
# أمر /start
# =========================

async def start_command(
    update: Update,
    context: ContextTypes.DEFAULT_TYPE,
):
    await update.message.reply_text(
        "🌷 بوت ريحانة المغرب الأوسط يعمل بنجاح."
    )


# =========================
# عند تشغيل البوت
# =========================

async def on_startup(application: Application):
    logger.info("بدأ تشغيل البوت")

    # نشر منشور التكريم فقط عند التشغيل
    # ولن ينشر منشور ذكاء اصطناعي فوري
    await publish_special_post_once(application)

    logger.info(
        "تم إعداد النشر اليومي بتوقيت الجزائر: "
        "09:00، 13:00، 17:00، 21:00"
    )


# =========================
# إعداد مواعيد النشر
# =========================

def main():
    if not TELEGRAM_BOT_TOKEN:
        raise ValueError("TELEGRAM_BOT_TOKEN غير موجود")

    if not GROQ_API_KEY:
        raise ValueError("GROQ_API_KEY غير موجود")

    if not CHANNEL_ID:
        raise ValueError("CHANNEL_ID غير موجود")

    application = (
        Application.builder()
        .token(TELEGRAM_BOT_TOKEN)
        .post_init(on_startup)
        .build()
    )

    application.add_handler(CommandHandler("start", start_command))

    # النشر اليومي بتوقيت الجزائر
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

    logger.info("البوت جاهز")

    application.run_polling()


if __name__ == "__main__":
    main()
