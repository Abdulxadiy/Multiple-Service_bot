from typing import Optional, List, Literal
from pydantic import BaseModel, Field

# Pul miqdorlari uchun yuqori chegara (BigInteger va xato kiritishlardan himoya)
MAX_MONEY = 10**15

# --- User & Auth ---
class UserProfileResponse(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    has_pin: bool

class PINVerifyRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)

class PINSetRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)
    current_pin: Optional[str] = Field(None, max_length=20)

class PINOnlyRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)

class PINRecoverRequest(BaseModel):
    recovery_code: str = Field(..., min_length=4, max_length=20)
    new_pin: str = Field(..., min_length=4, max_length=20)

# --- Finance ---
class WalletResponse(BaseModel):
    id: int
    name: str
    balance: int
    is_default: bool

class WalletCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    initial_balance: int = Field(0, ge=-MAX_MONEY, le=MAX_MONEY)

class WalletUpdateRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=1, max_length=50)
    balance: Optional[int] = Field(None, ge=-MAX_MONEY, le=MAX_MONEY)

class CategoryResponse(BaseModel):
    id: int
    type: str  # 'income' | 'expense'
    name: str

class CategoryCreateRequest(BaseModel):
    type: Literal["income", "expense"]
    name: str = Field(..., min_length=1, max_length=50)

class CategoryUpdateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)

class TransactionResponse(BaseModel):
    id: int
    wallet_id: Optional[int]
    wallet_name: Optional[str]
    type: str  # 'income' | 'expense'
    amount: int
    category: str
    note: Optional[str]
    created_at: str
    created_at_formatted: str

class TransactionCreateRequest(BaseModel):
    wallet_id: Optional[int] = None
    type: Literal["income", "expense"]
    amount: int = Field(..., gt=0, le=MAX_MONEY)
    category: str = Field(..., min_length=1, max_length=50)
    note: Optional[str] = Field(None, max_length=255)

class TransactionUpdateRequest(BaseModel):
    wallet_id: Optional[int] = None
    type: Optional[Literal["income", "expense"]] = None
    amount: Optional[int] = Field(None, gt=0, le=MAX_MONEY)
    category: Optional[str] = Field(None, min_length=1, max_length=50)
    note: Optional[str] = Field(None, max_length=255)

class CategoryBreakdownItem(BaseModel):
    category: str
    total: int
    percentage: float

class FinanceOverviewResponse(BaseModel):
    total_balance: int
    month_income: int
    month_expense: int
    wallets: List[WalletResponse]
    category_breakdown: List[CategoryBreakdownItem]

# --- Password Vault ---
class VaultCategoryResponse(BaseModel):
    id: int
    name: str
    account_count: int

class VaultCategoryCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=60)

class VaultAccountSummaryResponse(BaseModel):
    id: int
    category_id: int
    title: str
    login: Optional[str] = None
    note: Optional[str] = None
    updated_at: str

class VaultAccountDetailResponse(BaseModel):
    id: int
    category_id: int
    title: str
    login: Optional[str] = None
    password: str
    note: Optional[str] = None
    updated_at: str

class VaultAccountCreateRequest(BaseModel):
    category_id: int
    title: str = Field(..., min_length=1, max_length=150)
    login: Optional[str] = Field(None, max_length=255)
    password: str = Field(..., min_length=1, max_length=500)
    note: Optional[str] = Field(None, max_length=1000)

class VaultAccountUpdateRequest(BaseModel):
    category_id: Optional[int] = None
    title: Optional[str] = Field(None, max_length=150)
    login: Optional[str] = Field(None, max_length=255)
    password: Optional[str] = Field(None, max_length=500)
    note: Optional[str] = Field(None, max_length=1000)

class PasswordGenerateRequest(BaseModel):
    length: int = Field(16, ge=8, le=64)

# --- Reminders ---
class ReminderResponse(BaseModel):
    id: int
    text: Optional[str] = None
    media_type: str
    has_photo: bool = False
    remind_at: str
    remind_at_formatted: str
    repeat_type: str
    status: str
    completed_at: Optional[str] = None

class ReminderCreateRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    remind_at: str = Field(..., min_length=1, max_length=64)  # ISO string (offset bilan) yoki 'ertaga 09:00'
    repeat_type: Literal["none", "daily", "weekly", "monthly"] = "none"

class ReminderUpdateRequest(BaseModel):
    text: Optional[str] = Field(None, min_length=1, max_length=2000)
    remind_at: Optional[str] = Field(None, min_length=1, max_length=64)
    repeat_type: Optional[Literal["none", "daily", "weekly", "monthly"]] = None

class ReminderStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(pending|completed)$")

class ReminderSnoozeRequest(BaseModel):
    minutes: int = Field(..., gt=0, le=60 * 24 * 365)

# --- Currency ---
class CurrencyRateItem(BaseModel):
    code: str
    ccy: str
    name_uz: str
    rate: float
    diff: float
    date: str
    flag: str

class CurrencyRatesResponse(BaseModel):
    rates: List[CurrencyRateItem]
    last_updated: str
    is_fallback: bool = False  # True bo'lsa CBU dan yangi kurs olinmadi (taxminiy qiymatlar)

class CurrencyConvertRequest(BaseModel):
    from_ccy: str = Field(..., min_length=3, max_length=3)
    to_ccy: str = Field(..., min_length=3, max_length=3)
    amount: float = Field(..., ge=0, le=1e15)

class CurrencyConvertResponse(BaseModel):
    from_ccy: str
    to_ccy: str
    amount: float
    result: float
    rate: float

# --- Dashboard ---
class DashboardResponse(BaseModel):
    user: UserProfileResponse
    finance: FinanceOverviewResponse
    recent_transactions: List[TransactionResponse]
    active_reminders_count: int
    today_reminders: List[ReminderResponse]
    vault_accounts_count: int
    top_currency_rates: List[CurrencyRateItem]
