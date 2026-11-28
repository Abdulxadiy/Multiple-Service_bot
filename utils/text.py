"""Telegram HTML xabarlari uchun xavfsiz matn yordamchilari."""
import html

# Telegram cheklovlari
MAX_MESSAGE_LEN = 4096
MAX_CAPTION_LEN = 1024


def h(value) -> str:
    """Foydalanuvchi kiritgan matnni Telegram HTML (parse_mode=HTML) uchun xavfsiz qilish.

    `<`, `>` va `&` belgilarini entity ga aylantiradi. Aks holda Telegram
    "can't parse entities" xatosini beradi yoki matn formatlashni buzadi.
    """
    if value is None:
        return ""
    return html.escape(str(value), quote=False)


def cut(value, limit: int) -> str:
    """Matnni `limit` belgigacha qisqartirish (oxiriga … qo'yib)."""
    if value is None:
        return ""
    text = str(value)
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)] + "…"


def hc(value, limit: int) -> str:
    """Avval qisqartirib, keyin escape qilish (entity yarmida kesilib qolmasligi uchun)."""
    return h(cut(value, limit))
