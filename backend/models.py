"""
Modèles Pydantic pour l'API FastAPI
Ce fichier définit les schémas de validation et de sérialisation
"""

from pydantic import BaseModel, EmailStr, validator
from typing import List, Optional, Dict, Any
from datetime import datetime
from enum import Enum

# Enums
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"

class Gender(str, Enum):
    MASCULIN = "Masculin"
    FEMININ = "Féminin"

class Currency(str, Enum):
    CDF = "CDF"
    USD = "USD"

class PaymentMethod(str, Enum):
    ORANGE_MONEY = "Orange Money"
    AIRTEL_MONEY = "Airtel Money"
    M_PESA = "M-Pesa"

class TransactionStatus(str, Enum):
    OK = "OK"
    PENDING = "PENDING"
    APPROUVE = "APPROUVE"
    REFUS_AUTO = "REFUS_AUTO"
    ACCOMPLI = "ACCOMPLI"
    REJETE = "REJETE"

class WithdrawalStatus(str, Enum):
    PENDING = "PENDING"
    APPROUVE = "APPROUVE"
    REFUS_AUTO = "REFUS_AUTO"
    ACCOMPLI = "ACCOMPLI"

# Schémas de base
class WalletBase(BaseModel):
    cdf: float = 0.0
    usd: float = 0.0

class BaseAmounts(BaseModel):
    cdf: float = 0.0
    usd: float = 0.0

class LastClicks(BaseModel):
    noon_date: str = ""
    evening_date: str = ""

# Schémas utilisateur
class UserBase(BaseModel):
    first_name: str
    last_name: str
    gender: Gender
    birth_date: str
    email: EmailStr
    phone: str
    role: UserRole = UserRole.USER

class UserCreate(UserBase):
    password: str
    referred_by: Optional[str] = None

    @validator('password')
    def validate_password(cls, v):
        if not v.isdigit() or len(v) < 4:
            raise ValueError('Le mot de passe doit contenir au moins 4 chiffres')
        return v

class UserUpdate(BaseModel):
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    phone: Optional[str] = None
    password: Optional[str] = None

    @validator('password')
    def validate_password(cls, v):
        if v and (not v.isdigit() or len(v) < 4):
            raise ValueError('Le mot de passe doit contenir au moins 4 chiffres')
        return v

class UserResponse(UserBase):
    id: str
    approved: bool
    rejected: bool
    rejection_reason: str
    kyc_image_data: Optional[str] = None
    referral_code: Optional[str] = None
    referred_by: Optional[str] = None
    referral_reward_done: bool
    wallets: WalletBase
    base: BaseAmounts
    levels: Dict[str, str]
    last_clicks: LastClicks
    first_deposit_cdf: Optional[float] = None
    first_deposit_usd: Optional[float] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class UserAdminResponse(UserResponse):
    # Informations supplémentaires pour l'admin
    transactions_count: int = 0
    referral_count: int = 0
    total_referral_rewards_cdf: float = 0.0
    total_referral_rewards_usd: float = 0.0

# Schémas d'authentification
class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class LoginResponse(BaseModel):
    message: str
    user: UserResponse
    token: str
    expires_in: int = 3600  # 1 heure

class RegisterRequest(UserCreate):
    pass

class RegisterResponse(BaseModel):
    message: str
    user: UserResponse
    requires_approval: bool = True

# Schémas de transaction
class TransactionBase(BaseModel):
    transaction_type: str
    description: str
    status: TransactionStatus = TransactionStatus.OK

class TransactionCreate(TransactionBase):
    target_user_id: Optional[str] = None
    amount_cdf: float = 0.0
    amount_usd: float = 0.0
    fee_cdf: float = 0.0
    fee_usd: float = 0.0
    currency: Optional[Currency] = None
    method: Optional[str] = None
    phone: Optional[str] = None

class TransactionResponse(TransactionBase):
    id: str
    user_id: str
    target_user_id: Optional[str] = None
    amount_cdf: float
    amount_usd: float
    fee_cdf: float
    fee_usd: float
    currency: Optional[str] = None
    method: Optional[str] = None
    phone: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True

# Schémas de retrait
class WithdrawalRequestBase(BaseModel):
    currency: Currency
    amount: float
    method: PaymentMethod
    phone: str

class WithdrawalRequestCreate(WithdrawalRequestBase):
    pass

class WithdrawalRequestResponse(WithdrawalRequestBase):
    id: str
    user_id: str
    amount_gross: float
    fee: float
    net: float
    status: WithdrawalStatus
    refuse_reason: Optional[str] = None
    created_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class WithdrawalRequestUpdate(BaseModel):
    status: WithdrawalStatus
    refuse_reason: Optional[str] = None

# Schémas d'échange
class ExchangeRequest(BaseModel):
    from_currency: Currency
    to_currency: Currency
    amount: float

    @validator('amount')
    def validate_amount(cls, v):
        if v <= 0:
            raise ValueError('Le montant doit être positif')
        return v

class ExchangeResponse(BaseModel):
    message: str
    transaction: TransactionResponse
    from_amount: float
    fee: float
    to_amount: float
    rate: float
    wallets: WalletBase

# Schémas de parrainage
class ReferralRewardBase(BaseModel):
    reward_cdf: float = 0.0
    reward_usd: float = 0.0

class ReferralRewardResponse(ReferralRewardBase):
    id: str
    parrain_id: str
    filleul_id: str
    done: bool
    created_at: datetime
    processed_at: Optional[datetime] = None

    class Config:
        from_attributes = True

class ReferralStats(BaseModel):
    total_referrals: int
    pending_referrals: int
    approved_referrals: int
    total_rewards_cdf: float
    total_rewards_usd: float

# Schémas de système
class SystemConfigBase(BaseModel):
    key: str
    value: str
    description: Optional[str] = None

class SystemConfigResponse(SystemConfigBase):
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class SystemConfigUpdate(BaseModel):
    value: str
    description: Optional[str] = None

class SupportConfigBase(BaseModel):
    whatsapp_number: str
    whatsapp_group: str
    agents_numbers: str

class SupportConfigResponse(SupportConfigBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class SupportConfigUpdate(BaseModel):
    whatsapp_number: Optional[str] = None
    whatsapp_group: Optional[str] = None
    agents_numbers: Optional[str] = None

# Schémas d'annonces
class AnnouncementBase(BaseModel):
    text: str

class AnnouncementCreate(AnnouncementBase):
    pass

class AnnouncementResponse(AnnouncementBase):
    id: str
    admin_id: str
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True

class AnnouncementUpdate(BaseModel):
    text: str

# Schéma de l'état de l'application
class AppStateResponse(BaseModel):
    official_rate: float
    withdrawal_fee_rate: float
    exchange_fee_rate: float
    support: SupportConfigResponse
    announcements: List[AnnouncementResponse]
    
    class Config:
        from_attributes = True

# Schémas de recherche et filtrage
class UserSearchParams(BaseModel):
    search: Optional[str] = None
    role: Optional[UserRole] = None
    approved: Optional[bool] = None
    rejected: Optional[bool] = None
    limit: int = 50
    offset: int = 0

class TransactionSearchParams(BaseModel):
    user_id: Optional[str] = None
    transaction_type: Optional[str] = None
    status: Optional[TransactionStatus] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = 50
    offset: int = 0

class WithdrawalSearchParams(BaseModel):
    user_id: Optional[str] = None
    currency: Optional[Currency] = None
    status: Optional[WithdrawalStatus] = None
    start_date: Optional[datetime] = None
    end_date: Optional[datetime] = None
    limit: int = 50
    offset: int = 0

# Réponses paginées
class PaginatedResponse(BaseModel):
    items: List[Any]
    total: int
    page: int
    per_page: int
    total_pages: int

class UserListResponse(PaginatedResponse):
    items: List[UserResponse]

class TransactionListResponse(PaginatedResponse):
    items: List[TransactionResponse]

class WithdrawalListResponse(PaginatedResponse):
    items: List[WithdrawalRequestResponse]

# Messages génériques
class MessageResponse(BaseModel):
    message: str
    success: bool = True

class ErrorResponse(BaseModel):
    message: str
    error_code: Optional[str] = None
    details: Optional[Dict[str, Any]] = None
