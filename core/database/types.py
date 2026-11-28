from datetime import datetime, timezone
from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


class UTCDateTime(TypeDecorator):
    """Har doim UTC da saqlanadigan va timezone-aware qaytariladigan datetime.

    SQLite vaqt mintaqasini saqlamaydi va naive datetime qaytaradi, PostgreSQL esa
    aware qaytaradi. Bu farq `aware - naive` TypeError lariga va noto'g'ri
    solishtirishlarga olib kelardi. Ushbu tip ikkala bazada ham bir xil ishlaydi.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        value = value.astimezone(timezone.utc)
        if dialect.name == "sqlite":
            # SQLite uchun naive UTC saqlaymiz (eski yozuvlar bilan mos)
            return value.replace(tzinfo=None)
        return value

    def process_result_value(self, value, dialect):
        if value is None:
            return None
        if isinstance(value, str):
            value = datetime.fromisoformat(value)
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
