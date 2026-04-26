from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, EmailStr
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid
import json
import os
from pathlib import Path

# Configuration
app = FastAPI(
    title="DuoChange API",
    description="API backend pour la plateforme d'échange USD/CDF",
    version="1.0.0"
)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:5500", "http://localhost:5500", "file://"],  # Frontend URLs
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Sécurité
security = HTTPBearer()

# Constants
CDF_LEVELS = [
    {"level": "M1", "threshold": 23000},
    {"level": "M2", "threshold": 230000},
    {"level": "M3", "threshold": 575000},
    {"level": "M4", "threshold": 805000},
    {"level": "M5", "threshold": 1150000},
    {"level": "M6", "threshold": 1850000},
    {"level": "M7", "threshold": 2760000},
    {"level": "M8", "threshold": 3450000},
    {"level": "M9", "threshold": 4150000},
    {"level": "M10", "threshold": 5000000},
]

USD_LEVELS = [
    {"level": "M1", "threshold": 10},
    {"level": "M2", "threshold": 100},
    {"level": "M3", "threshold": 250},
    {"level": "M4", "threshold": 350},
    {"level": "M5", "threshold": 500},
    {"level": "M6", "threshold": 804.35},
    {"level": "M7", "threshold": 1200},
    {"level": "M8", "threshold": 1500},
    {"level": "M9", "threshold": 1804.35},
    {"level": "M10", "threshold": 2173.91},
]

METHODS = ["Orange Money", "Airtel Money", "M-Pesa"]
WITHDRAWAL_FEE_RATE = 0.05
EXCHANGE_FEE_RATE = 0.005

# Modèles Pydantic
class Wallet(BaseModel):
    cdf: float = 0.0
    usd: float = 0.0

class Base(BaseModel):
    cdf: float = 0.0
    usd: float = 0.0

class LastClicks(BaseModel):
    noonDate: str = ""
    eveningDate: str = ""

class Transaction(BaseModel):
    id: str
    at: str
    type: str
    description: str
    status: Optional[str] = None

class ReferralReward(BaseModel):
    filleulId: str
    rewardCdf: float = 0.0
    rewardUsd: float = 0.0
    done: bool = False

class User(BaseModel):
    id: str
    role: str
    firstName: str
    lastName: str
    gender: str
    birthDate: str
    email: EmailStr
    phone: str
    password: str
    approved: bool = False
    rejected: bool = False
    rejectionReason: str = ""
    kycImageData: str = ""
    referralCode: Optional[str] = None
    referredBy: str = ""
    referralRewardDone: bool = False
    referralsReceived: List[ReferralReward] = []
    wallets: Wallet = Wallet()
    base: Base = Base()
    levels: Dict[str, str] = {"cdf": "-", "usd": "-"}
    lastClicks: LastClicks = LastClicks()
    transactions: List[Transaction] = []
    firstDepositCdf: Optional[float] = None
    firstDepositUsd: Optional[float] = None
    createdAt: str

class WithdrawalRequest(BaseModel):
    id: str
    userId: str
    currency: str
    amountGross: float
    fee: float
    net: float
    method: str
    phone: str
    status: str
    createdAt: str
    processedAt: Optional[str] = None
    refuseReason: Optional[str] = None

class Support(BaseModel):
    whatsappNumber: str = "+243 900 000 001"
    whatsappGroup: str = "https://chat.whatsapp.com/duochange-demo"
    agentsNumbers: str = "+243 900 000 111, +243 900 000 112"

class Announcement(BaseModel):
    id: str
    text: str
    createdAt: str

class AppState(BaseModel):
    officialRate: float = 2300.0
    users: List[User] = []
    sessionUserId: Optional[str] = None
    withdrawalRequests: List[WithdrawalRequest] = []
    adminViewUserId: Optional[str] = None
    adminSearchTerm: str = ""
    support: Support = Support()
    announcements: List[Announcement] = []

class LoginRequest(BaseModel):
    email: EmailStr
    password: str

class RegisterRequest(BaseModel):
    firstName: str
    lastName: str
    gender: str
    birthDate: str
    email: EmailStr
    phone: str
    password: str
    referredBy: Optional[str] = None

class ExchangeRequest(BaseModel):
    from_currency: str
    to_currency: str
    amount: float

class WithdrawalRequestCreate(BaseModel):
    currency: str
    amount: float
    method: str
    phone: str

# Stockage des données (en production, utilisez une base de données)
DATA_FILE = Path("data.json")

def load_data() -> AppState:
    if DATA_FILE.exists():
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return AppState(**data)
    else:
        # Créer les données initiales
        init_data = AppState()
        # Ajouter l'admin par défaut
        admin_user = User(
            id="DC-84729156",
            role="admin",
            firstName="Super",
            lastName="Admin",
            gender="Masculin",
            birthDate="1990-01-01",
            email="duo.change@drc.cd",
            phone="+243000000000",
            password="743211",
            approved=True,
            rejected=False,
            rejectionReason="",
            kycImageData="",
            referralCode="RF-ADMIN1",
            referredBy="",
            referralRewardDone=True,
            referralsReceived=[],
            wallets=Wallet(cdf=0, usd=0),
            base=Base(cdf=0, usd=0),
            levels={"cdf": "-", "usd": "-"},
            lastClicks=LastClicks(),
            transactions=[],
            firstDepositCdf=None,
            firstDepositUsd=None,
            createdAt=datetime.now().isoformat()
        )
        init_data.users.append(admin_user)
        save_data(init_data)
        return init_data

def save_data(data: AppState):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data.dict(), f, ensure_ascii=False, indent=2)

# Variable globale pour stocker l'état
app_state = load_data()

# Fonctions utilitaires
def generate_unique_id() -> str:
    return str(uuid.uuid4())[:8].upper()

def generate_unique_referral_code() -> str:
    return f"RF-{generate_unique_id()}"

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)) -> Optional[User]:
    if not credentials:
        return None
    # Dans une vraie application, vérifiez le token JWT
    # Ici, on utilise l'ID utilisateur comme token simple
    user_id = credentials.credentials
    for user in app_state.users:
        if user.id == user_id:
            return user
    return None

def get_user_by_email(email: str) -> Optional[User]:
    for user in app_state.users:
        if user.email == email:
            return user
    return None

def get_user_by_id(user_id: str) -> Optional[User]:
    for user in app_state.users:
        if user.id == user_id:
            return user
    return None

# Endpoints API
@app.get("/")
async def root():
    return {"message": "DuoChange API", "version": "1.0.0"}

@app.post("/api/auth/login")
async def login(request: LoginRequest):
    user = get_user_by_email(request.email)
    if not user or user.password != request.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )
    
    # Mettre à jour la session
    app_state.sessionUserId = user.id
    save_data(app_state)
    
    return {
        "message": "Connexion réussie",
        "user": user.dict(),
        "token": user.id  # Token simple (en production, utilisez JWT)
    }

@app.post("/api/auth/register")
async def register(request: RegisterRequest):
    # Vérifier si l'email existe déjà
    existing_user = get_user_by_email(request.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cet email est déjà utilisé"
        )
    
    # Créer le nouvel utilisateur
    new_user = User(
        id=generate_unique_id(),
        role="user",
        firstName=request.firstName,
        lastName=request.lastName,
        gender=request.gender,
        birthDate=request.birthDate,
        email=request.email,
        phone=request.phone,
        password=request.password,
        approved=False,
        rejected=False,
        rejectionReason="",
        kycImageData="",
        referralCode=None,  # Généré à l'approbation
        referredBy=request.referredBy or "",
        referralRewardDone=False,
        referralsReceived=[],
        wallets=Wallet(),
        base=Base(),
        levels={"cdf": "-", "usd": "-"},
        lastClicks=LastClicks(),
        transactions=[],
        firstDepositCdf=None,
        firstDepositUsd=None,
        createdAt=datetime.now().isoformat()
    )
    
    app_state.users.append(new_user)
    save_data(app_state)
    
    return {
        "message": "Inscription réussie. En attente d'approbation.",
        "user": new_user.dict()
    }

@app.get("/api/auth/me")
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié"
        )
    return current_user

@app.get("/api/state")
async def get_app_state():
    return app_state

@app.post("/api/state")
async def update_app_state(state: AppState):
    global app_state
    app_state = state
    save_data(app_state)
    return {"message": "État mis à jour"}

@app.post("/api/exchange")
async def exchange_currency(request: ExchangeRequest, current_user: User = Depends(get_current_user)):
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié"
        )
    
    if request.from_currency == request.to_currency:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Même devise"
        )
    
    amount = request.amount
    fee = amount * EXCHANGE_FEE_RATE
    net_amount = amount - fee
    
    user = get_user_by_id(current_user.id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    if request.from_currency == "USD":
        if user.wallets.usd < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solde USD insuffisant"
            )
        user.wallets.usd -= amount
        received = net_amount * app_state.officialRate
        user.wallets.cdf += received
        
        transaction = Transaction(
            id=generate_unique_id(),
            at=datetime.now().isoformat(),
            type="EXCHANGE",
            description=f"{amount} USD -> {received:.2f} CDF (frais: {fee:.2f} USD = {(EXCHANGE_FEE_RATE * 100):.1f}%)",
            status="OK"
        )
    else:
        if user.wallets.cdf < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solde CDF insuffisant"
            )
        user.wallets.cdf -= amount
        usd = net_amount / app_state.officialRate
        user.wallets.usd += usd
        
        transaction = Transaction(
            id=generate_unique_id(),
            at=datetime.now().isoformat(),
            type="EXCHANGE",
            description=f"{amount} CDF -> {usd:.2f} USD (frais: {fee:.2f} CDF = {(EXCHANGE_FEE_RATE * 100):.1f}%)",
            status="OK"
        )
    
    user.transactions.append(transaction)
    save_data(app_state)
    
    return {
        "message": "Échange effectué avec succès",
        "transaction": transaction.dict(),
        "wallets": user.wallets.dict()
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
