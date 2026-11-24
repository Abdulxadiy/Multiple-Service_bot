from typing import Optional, List
from pydantic import BaseModel, Field

# --- User & Auth ---
class UserProfileResponse(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    has_pin: bool

class PINVerifyRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)

class PINSetRequest(BaseModel):
    pin: str = Field(..., min_length=4, max_length=20)
    current_pin: Optional[str] = None

class PINRecoverRequest(BaseModel):
    recovery_code: str = Field(..., min_length=4, max_length=50)
    new_pin: str = Field(..., min_length=4, max_length=20)

# --- Finance ---
class WalletResponse(BaseModel):
    id: int
    name: str
    balance: int
    is_default: bool

class WalletCreateRequest(BaseModel):
    name: str = Field(..., min_length=1, max_length=50)
    initial_balance: int = 0

class WalletUpdateRequest(BaseModel):
    name: Optional[str] = None
    balance: Optional[int] = None

class CategoryResponse(BaseModel):
    id: int
    type: str  # 'income' | 'expense'
    name: str

class CategoryCreateRequest(BaseModel):
    type: str  # 'income' | 'expense'
    name: str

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
    type: str = Field(..., pattern="^(income|expense)$")
    amount: int = Field(..., gt=0)
    category: str
    note: Optional[str] = None

class TransactionUpdateRequest(BaseModel):
    wallet_id: Optional[int] = None
    amount: Optional[int] = Field(None, gt=0)
    category: Optional[str] = None
    note: Optional[str] = None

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
    name: str = Field(..., min_length=1, max_length=100)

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
    login: Optional[str] = None
    password: str = Field(..., min_length=1)
    note: Optional[str] = None

class VaultAccountUpdateRequest(BaseModel):
    category_id: Optional[int] = None
    title: Optional[str] = None
    login: Optional[str] = None
    password: Optional[str] = None
    note: Optional[str] = None

class PasswordGenerateRequest(BaseModel):
    length: int = Field(16, ge=8, le=64)

# --- Reminders ---
class ReminderResponse(BaseModel):
    id: int
    text: Optional[str] = None
    media_type: str
    remind_at: str
    remind_at_formatted: str
    repeat_type: str
    status: str

class ReminderCreateRequest(BaseModel):
    text: str = Field(..., min_length=1)
    remind_at: str  # ISO string yoki 'YYYY-MM-DD HH:MM'
    repeat_type: str = "none"  # 'none', 'daily', 'weekly', 'monthly'

class ReminderStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(pending|completed)$")

class ReminderSnoozeRequest(BaseModel):
    minutes: int = Field(..., gt=0)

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

class CurrencyConvertRequest(BaseModel):
    from_ccy: str
    to_ccy: str
    amount: float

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
