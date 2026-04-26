"""
Version principale du serveur FastAPI avec base de données SQLAlchemy
Ce fichier remplace main.py pour utiliser la base de données au lieu du JSON
"""

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime

import crud
import models
from database import get_db, init_database
from models import (
    UserResponse, UserCreate, UserUpdate, LoginRequest, LoginResponse,
    RegisterRequest, RegisterResponse, TransactionResponse, TransactionCreate,
    WithdrawalRequestResponse, WithdrawalRequestCreate, ExchangeRequest, ExchangeResponse,
    AnnouncementResponse, AnnouncementCreate, AnnouncementUpdate,
    SystemConfigResponse, SystemConfigUpdate, SupportConfigResponse, SupportConfigUpdate,
    UserSearchParams, TransactionSearchParams, WithdrawalSearchParams,
    MessageResponse, ErrorResponse
)
from database import User, Transaction, WithdrawalRequest, Announcement, SystemConfig, SupportConfig

# Configuration
app = FastAPI(
    title="DuoChange API",
    description="API backend pour la plateforme d'échange USD/CDF avec base de données",
    version="2.0.0"
)

# Configuration CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:5500", "http://localhost:5500", "file://"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# Sécurité
security = HTTPBearer()

# Constants
WITHDRAWAL_FEE_RATE = 0.05
EXCHANGE_FEE_RATE = 0.005

# Fonctions utilitaires
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> Optional[User]:
    """Récupère l'utilisateur courant à partir du token"""
    if not credentials:
        return None
    
    user_id = credentials.credentials
    user = crud.get_user_by_id(db, user_id)
    return user

def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur est un admin"""
    if not current_user or current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès administrateur requis"
        )
    return current_user

# Endpoints API
@app.get("/")
async def root():
    return {"message": "DuoChange API v2.0", "version": "2.0.0", "database": "SQLAlchemy"}

@app.post("/api/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Connexion d'un utilisateur"""
    user = crud.get_user_by_email(db, request.email)
    if not user or user.password != request.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )
    
    return LoginResponse(
        message="Connexion réussie",
        user=UserResponse.from_orm(user),
        token=user.id,  # Token simple (remplacer par JWT en production)
        expires_in=3600
    )

@app.post("/api/auth/register", response_model=RegisterResponse)
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """Inscription d'un nouvel utilisateur"""
    try:
        user = crud.create_user(db, request)
        return RegisterResponse(
            message="Inscription réussie. En attente d'approbation.",
            user=UserResponse.from_orm(user),
            requires_approval=True
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@app.get("/api/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Informations de l'utilisateur courant"""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié"
        )
    return UserResponse.from_orm(current_user)

@app.put("/api/auth/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Met à jour les informations de l'utilisateur courant"""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié"
        )
    
    updated_user = crud.update_user(db, current_user.id, user_update)
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return UserResponse.from_orm(updated_user)

# Endpoints utilisateurs (admin)
@app.get("/api/users", response_model=List[UserResponse])
async def get_users(
    params: UserSearchParams = Depends(),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Liste des utilisateurs (admin seulement)"""
    users = crud.get_users(db, params)
    return [UserResponse.from_orm(user) for user in users]

@app.get("/api/users/{user_id}", response_model=UserResponse)
async def get_user(
    user_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Détails d'un utilisateur (admin seulement)"""
    user = crud.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    return UserResponse.from_orm(user)

@app.post("/api/users/{user_id}/approve", response_model=UserResponse)
async def approve_user(
    user_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Approuve un utilisateur (admin seulement)"""
    user = crud.approve_user(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    return UserResponse.from_orm(user)

@app.post("/api/users/{user_id}/reject", response_model=UserResponse)
async def reject_user(
    user_id: str,
    reason: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Rejette un utilisateur (admin seulement)"""
    user = crud.reject_user(db, user_id, reason)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    return UserResponse.from_orm(user)

@app.put("/api/users/{user_id}/wallets")
async def update_user_wallets(
    user_id: str,
    wallets: models.WalletBase,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Met à jour les soldes d'un utilisateur (admin seulement)"""
    user = crud.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    user.wallets_cdf = wallets.cdf
    user.wallets_usd = wallets.usd
    db.commit()
    
    return MessageResponse(message="Soldes mis à jour avec succès")

@app.put("/api/users/{user_id}/password")
async def update_user_password(
    user_id: str,
    new_password: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Met à jour le mot de passe d'un utilisateur (admin seulement)"""
    if not new_password.isdigit() or len(new_password) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le mot de passe doit contenir au moins 4 chiffres"
        )
    
    user = crud.update_user(db, user_id, UserUpdate(password=new_password))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return MessageResponse(message="Mot de passe mis à jour avec succès")

# Endpoints transactions
@app.get("/api/transactions", response_model=List[TransactionResponse])
async def get_transactions(
    params: TransactionSearchParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste des transactions de l'utilisateur courant"""
    if current_user.role != "admin":
        # Les utilisateurs ne voient que leurs propres transactions
        params.user_id = current_user.id
    
    transactions = crud.get_transactions(db, params)
    return [TransactionResponse.from_orm(tx) for tx in transactions]

@app.post("/api/exchange", response_model=ExchangeResponse)
async def exchange_currency(
    request: ExchangeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Échange de devises"""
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
    
    # Récupérer le taux officiel
    rate_config = crud.get_system_config(db, "official_rate")
    official_rate = float(rate_config.value) if rate_config else 2300.0
    
    amount = request.amount
    fee = amount * EXCHANGE_FEE_RATE
    net_amount = amount - fee
    
    # Vérifier les soldes
    if request.from_currency == models.Currency.USD:
        if current_user.wallets_usd < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solde USD insuffisant"
            )
        current_user.wallets_usd -= amount
        received = net_amount * official_rate
        current_user.wallets_cdf += received
        
        transaction_data = TransactionCreate(
            transaction_type="EXCHANGE",
            description=f"{amount} USD -> {received:.2f} CDF (frais: {fee:.2f} USD = {(EXCHANGE_FEE_RATE * 100):.1f}%)",
            amount_usd=amount,
            amount_cdf=received,
            fee_usd=fee,
            fee_cdf=0
        )
        to_amount = received
    else:
        if current_user.wallets_cdf < amount:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solde CDF insuffisant"
            )
        current_user.wallets_cdf -= amount
        usd = net_amount / official_rate
        current_user.wallets_usd += usd
        
        transaction_data = TransactionCreate(
            transaction_type="EXCHANGE",
            description=f"{amount} CDF -> {usd:.2f} USD (frais: {fee:.2f} CDF = {(EXCHANGE_FEE_RATE * 100):.1f}%)",
            amount_cdf=amount,
            amount_usd=usd,
            fee_cdf=fee,
            fee_usd=0
        )
        to_amount = usd
    
    # Créer la transaction
    transaction = crud.create_transaction(db, transaction_data, current_user.id)
    db.commit()
    
    return ExchangeResponse(
        message="Échange effectué avec succès",
        transaction=TransactionResponse.from_orm(transaction),
        from_amount=amount,
        fee=fee,
        to_amount=to_amount,
        rate=official_rate,
        wallets=models.WalletBase(cdf=current_user.wallets_cdf, usd=current_user.wallets_usd)
    )

# Endpoints retraits
@app.post("/api/withdrawals", response_model=WithdrawalRequestResponse)
async def create_withdrawal_request(
    request: WithdrawalRequestCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Crée une demande de retrait"""
    if not current_user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Non authentifié"
        )
    
    try:
        withdrawal = crud.create_withdrawal_request(db, request, current_user.id, WITHDRAWAL_FEE_RATE)
        return WithdrawalRequestResponse.from_orm(withdrawal)
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )

@app.get("/api/withdrawals", response_model=List[WithdrawalRequestResponse])
async def get_withdrawal_requests(
    params: WithdrawalSearchParams = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Liste des demandes de retrait"""
    if current_user.role != "admin":
        # Les utilisateurs ne voient que leurs propres demandes
        params.user_id = current_user.id
    
    withdrawals = crud.get_withdrawal_requests(db, params)
    return [WithdrawalRequestResponse.from_orm(w) for w in withdrawals]

@app.put("/api/withdrawals/{withdrawal_id}/approve", response_model=WithdrawalRequestResponse)
async def approve_withdrawal(
    withdrawal_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Approuve une demande de retrait (admin seulement)"""
    withdrawal = crud.update_withdrawal_request(
        db, 
        withdrawal_id, 
        WithdrawalRequestUpdate(status=models.WithdrawalStatus.ACCOMPLI)
    )
    if not withdrawal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demande de retrait non trouvée"
        )
    return WithdrawalRequestResponse.from_orm(withdrawal)

@app.put("/api/withdrawals/{withdrawal_id}/reject", response_model=WithdrawalRequestResponse)
async def reject_withdrawal(
    withdrawal_id: str,
    reason: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Rejette une demande de retrait (admin seulement)"""
    withdrawal = crud.update_withdrawal_request(
        db, 
        withdrawal_id, 
        WithdrawalRequestUpdate(status=models.WithdrawalStatus.REFUS_AUTO, refuse_reason=reason)
    )
    if not withdrawal:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Demande de retrait non trouvée"
        )
    return WithdrawalRequestResponse.from_orm(withdrawal)

# Endpoints système
@app.get("/api/system/config", response_model=SystemConfigResponse)
async def get_system_config(key: str, db: Session = Depends(get_db)):
    """Récupère une configuration système"""
    config = crud.get_system_config(db, key)
    if not config:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Configuration non trouvée"
        )
    return SystemConfigResponse.from_orm(config)

@app.put("/api/system/config/{key}", response_model=SystemConfigResponse)
async def update_system_config(
    key: str,
    config_update: SystemConfigUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Met à jour une configuration système (admin seulement)"""
    config = crud.update_system_config(db, key, config_update.value, config_update.description)
    return SystemConfigResponse.from_orm(config)

@app.get("/api/system/support", response_model=SupportConfigResponse)
async def get_support_config(db: Session = Depends(get_db)):
    """Récupère la configuration support"""
    config = crud.get_support_config(db)
    return SupportConfigResponse.from_orm(config)

@app.put("/api/system/support", response_model=SupportConfigResponse)
async def update_support_config(
    config_update: SupportConfigUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Met à jour la configuration support (admin seulement)"""
    update_data = {k: v for k, v in config_update.dict().items() if v is not None}
    config = crud.update_support_config(db, update_data)
    return SupportConfigResponse.from_orm(config)

@app.get("/api/system/statistics")
async def get_system_statistics(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Statistiques du système (admin seulement)"""
    return crud.get_system_statistics(db)

# Endpoints annonces
@app.get("/api/announcements", response_model=List[AnnouncementResponse])
async def get_announcements(limit: int = 10, db: Session = Depends(get_db)):
    """Liste des annonces"""
    announcements = crud.get_announcements(db, limit)
    return [AnnouncementResponse.from_orm(a) for a in announcements]

@app.post("/api/announcements", response_model=AnnouncementResponse)
async def create_announcement(
    announcement: AnnouncementCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Crée une annonce (admin seulement)"""
    new_announcement = crud.create_announcement(db, announcement, current_user.id)
    return AnnouncementResponse.from_orm(new_announcement)

@app.put("/api/announcements/{announcement_id}", response_model=AnnouncementResponse)
async def update_announcement(
    announcement_id: str,
    announcement_update: AnnouncementUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Met à jour une annonce (admin seulement)"""
    announcement = crud.update_announcement(db, announcement_id, announcement_update)
    if not announcement:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Annonce non trouvée"
        )
    return AnnouncementResponse.from_orm(announcement)

@app.delete("/api/announcements/{announcement_id}", response_model=MessageResponse)
async def delete_announcement(
    announcement_id: str,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Supprime une annonce (admin seulement)"""
    success = crud.delete_announcement(db, announcement_id)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Annonce non trouvée"
        )
    return MessageResponse(message="Annonce supprimée avec succès")

# Endpoint pour l'état de l'application (compatibilité avec frontend)
@app.get("/api/state")
async def get_app_state(db: Session = Depends(get_db)):
    """État complet de l'application (compatibilité frontend)"""
    # Récupérer la configuration système
    rate_config = crud.get_system_config(db, "official_rate")
    withdrawal_fee_config = crud.get_system_config(db, "withdrawal_fee_rate")
    exchange_fee_config = crud.get_system_config(db, "exchange_fee_rate")
    
    support_config = crud.get_support_config(db)
    announcements = crud.get_announcements(db, 20)
    
    # Construire l'état pour compatibilité avec le frontend existant
    state = {
        "officialRate": float(rate_config.value) if rate_config else 2300.0,
        "withdrawalFeeRate": float(withdrawal_fee_config.value) if withdrawal_fee_config else 0.05,
        "exchangeFeeRate": float(exchange_fee_config.value) if exchange_fee_config else 0.005,
        "support": {
            "whatsappNumber": support_config.whatsapp_number,
            "whatsappGroup": support_config.whatsapp_group,
            "agentsNumbers": support_config.agents_numbers
        },
        "announcements": [
            {
                "id": a.id,
                "text": a.text,
                "createdAt": a.created_at.isoformat()
            }
            for a in announcements
        ]
    }
    
    return state

if __name__ == "__main__":
    import uvicorn
    
    # Initialiser la base de données au démarrage
    print("Initialisation de la base de données...")
    init_database()
    
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
