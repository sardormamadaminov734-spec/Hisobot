import re
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    filters,
)

TOKEN = "9192068840:AAEmkQMKIga5kikvRsCpEOm2yU4O1A_BGuw"

TOIFALAR = ["Ovqat", "Yo‘l", "O‘qish", "Ko‘ngilochar", "Boshqa"]

KALIT_SOZLAR = {
    "Ovqat": ["tushlik", "nonushta", "kechki", "ovqat", "osh", "somsa", "kofe", "choy", "burger", "lavash"],
    "Yo‘l": ["taksi", "avtobus", "metro", "yol", "yo‘l", "benzin", "marshrutka"],
    "O‘qish": ["kitob", "daftar", "ruchka", "kurs", "o‘qish", "oqish", "test", "dars"],
    "Ko‘ngilochar": ["kino", "oyin", "o‘yin", "sayr", "kafe", "sovga", "sovg‘a"],
}

# foydalanuvchi xarajatlari: user_id -> [{"id": 1, "summa": 15000, "izoh": "tushlik", "toifa": "Ovqat"}]
XARAJATLAR = {}
LIMIT = 600_000

def toifa_aniqla(izoh: str) -> str:
    past = izoh.lower()
    for toifa, sozlar in KALIT_SOZLAR.items():
        if any(k in past for k in sozlar):
            return toifa
    return "Boshqa"

def xabar_ajrat(matn: str):
    # masalan: "15000 tushlik" yoki "15 000 tushlik"
    tozalangan = matn.strip().replace(" ", "")
    m = re.match(r"^(\d+(?:[.,]\d+)?)\s*(.*)$", tozalangan)
    if not m:
        return None, None
    summa = int(float(m.group(1).replace(",", ".")))
    izoh = matn.strip().split(maxsplit=1)[1] if len(matn.strip().split(maxsplit=1)) > 1 else "xarajat"
    return summa, izoh

def summa_format(s: int) -> str:
    return f"{s:,}".replace(",", " ")

def xarajat_klaviaturasi(x_id: int) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [
            InlineKeyboardButton("Toifani o‘zgartirish", callback_data=f"catmenu_{x_id}"),
            InlineKeyboardButton("Bekor qilish", callback_data=f"del_{x_id}"),
        ]
    ])

def toifa_tanlash_klaviaturasi(x_id: int) -> InlineKeyboardMarkup:
    qatorlar = []
    for i in range(0, len(TOIFALAR), 2):
        qator = [InlineKeyboardButton(TOIFALAR[i], callback_data=f"setcat_{x_id}_{TOIFALAR[i]}")]
        if i + 1 < len(TOIFALAR):
            qator.append(InlineKeyboardButton(TOIFALAR[i + 1], callback_data=f"setcat_{x_id}_{TOIFALAR[i + 1]}"))
        qatorlar.append(qator)
    return InlineKeyboardMarkup(qatorlar)

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "Cho‘ntak hisobchisi botiga xush kelibsiz!\n"
        "Xarajat yozish uchun shunchaki yozing: 15000 tushlik\n"
        "Buyruqlar: /hisobot, /limit, /ochir"
    )

async def matn_qabul(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    matn = update.message.text or ""
    summa, izoh = xabar_ajrat(matn)
    if summa is None or summa <= 0:
        await update.message.reply_text("Masalan: «15000 tushlik» deb yozing.")
        return

    toifa = toifa_aniqla(izoh)
    royxat = XARAJATLAR.setdefault(uid, [])
    yangi_id = (royxat[-1]["id"] + 1) if royxat else 1
    royxat.append({"id": yangi_id, "summa": summa, "izoh": izoh, "toifa": toifa})

    await update.message.reply_text(
        f"Yozildi: {summa_format(summa)} so‘m — {toifa}",
        reply_markup=xarajat_klaviaturasi(yangi_id),
    )

async def tugma_boshqar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    uid = query.from_user.id
    royxat = XARAJATLAR.get(uid, [])
    data = query.data

    if data.startswith("catmenu_"):
        x_id = int(data.split("_", 1)[1])
        topilgan = next((x for x in royxat if x["id"] == x_id), None)
        if not topilgan:
            await query.edit_message_text("Bu yozuv topilmadi.")
            return
        await query.edit_message_text(
            f"{summa_format(topilgan['summa'])} so‘m ({topilgan['izoh']}) — yangi toifani tanlang:",
            reply_markup=toifa_tanlash_klaviaturasi(x_id),
        )

    elif data.startswith("setcat_"):
        _, x_id_str, yangi_toifa = data.split("_", 2)
        x_id = int(x_id_str)
        topilgan = next((x for x in royxat if x["id"] == x_id), None)
        if not topilgan:
            await query.edit_message_text("Bu yozuv topilmadi.")
            return
        topilgan["toifa"] = yangi_toifa
        await query.edit_message_text(
            f"Yozildi: {summa_format(topilgan['summa'])} so‘m — {yangi_toifa}",
            reply_markup=xarajat_klaviaturasi(x_id),
        )

    elif data.startswith("del_"):
        x_id = int(data.split("_", 1)[1])
        XARAJATLAR[uid] = [x for x in royxat if x["id"] != x_id]
        await query.edit_message_text("Yozuv bekor qilindi.")

async def hisobot(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid = update.effective_user.id
    royxat = XARAJATLAR.get(uid, [])
    if not royxat:
        await update.message.reply_text("Hali xarajatlar yozilmagan. Masalan: «15000 tushlik» deb yozing.")
        return

    jami_toifa = {}
    jami = 0
    for x in royxat:
        jami_toifa[x["toifa"]] = jami_toifa.get(x["toifa"], 0) + x["summa"]
        jami += x["summa"]

    qatorlar = [f"{t} — {summa_format(s)}" for t, s in jami_toifa.items()]
    matn = (
        "Hisobot:\n"
        + "\n".join(qatorlar)
        + f"\nJami: {summa_format(jami)} / limit {summa_format(LIMIT)}"
    )
    if jami > LIMIT:
        matn += "\n⚠️ Diqqat: oylik limitdan oshib ketdi!"

    await update.message.reply_text(matn)

app = Application.builder().token(TOKEN).build()
app.add_handler(CommandHandler("start", start))
app.add_handler(CommandHandler("hisobot", hisobot))
app.add_handler(CallbackQueryHandler(tugma_boshqar, pattern="^(catmenu|setcat|del)_"))
app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, matn_qabul))

print("Cho‘ntak hisobchisi boti ishga tushdi...")
app.run_polling()