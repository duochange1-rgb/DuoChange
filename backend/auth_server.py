"""
Serveur FastAPI avec authentification JWT et hachage des mots de passe
Ce fichier remplace main_db.py pour ajouter la sécurité JWT
"""

from fastapi import FastAPI, HTTPException, Depends, status, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from pathlib import Path

# Importer la configuration
from config import config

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
from file_handler import save_kyc_image, get_kyc_image_url

# Configuration
app = FastAPI(
    title="DuoChange API",
    description="API backend pour la plateforme d'échange USD/CDF avec authentification JWT",
    version="3.0.0"
)

# Configuration CORS
if config.ENABLE_CORS:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=config.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )

# Servir les fichiers statiques (uploads)
app.mount("/uploads", StaticFiles(directory=config.UPLOAD_DIR), name="uploads")

# Configuration JWT et sécurité (chargée depuis .env)
SECRET_KEY = config.SECRET_KEY
ALGORITHM = config.JWT_ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = config.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_MINUTES = config.REFRESH_TOKEN_EXPIRE_MINUTES

# Configuration du hachage
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Sécurité
security = HTTPBearer()

# Constants (chargées depuis .env)
WITHDRAWAL_FEE_RATE = config.WITHDRAWAL_FEE_RATE
EXCHANGE_FEE_RATE = config.EXCHANGE_FEE_RATE

# Fonctions de sécurité
def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Vérifie un mot de passe"""
    return pwd_context.verify(plain_password, hashed_password)

def get_password_hash(password: str) -> str:
    """Hache un mot de passe"""
    return pwd_context.hash(password)

def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """Crée un token d'accès JWT"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_refresh_token(data: dict):
    """Crée un token de rafraîchissement JWT"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(minutes=REFRESH_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def verify_token(token: str) -> Optional[str]:
    """Vérifie un token JWT et retourne l'ID utilisateur"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        if user_id is None:
            return None
        return user_id
    except JWTError:
        return None

# Dépendances d'authentification
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> Optional[User]:
    """Récupère l'utilisateur courant à partir du token JWT"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token invalide",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        user_id = verify_token(credentials.credentials)
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = crud.get_user_by_id(db, user_id)
    if user is None:
        raise credentials_exception
    return user

def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur est un admin"""
    if not current_user or current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès administrateur requis"
        )
    return current_user

# Endpoints d'authentification
@app.post("/api/auth/login", response_model=LoginResponse)
async def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Connexion d'un utilisateur avec JWT"""
    user = crud.get_user_by_email(db, request.email)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )
    
    # Vérifier le mot de passe haché
    if not verify_password(request.password, user.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email ou mot de passe incorrect"
        )
    
    if user.rejected:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Compte rejeté: {user.rejection_reason or 'non précisé'}"
        )
    
    if not user.approved:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Compte en attente de validation KYC"
        )
    
    # Créer les tokens
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id}, expires_delta=access_token_expires
    )
    refresh_token = create_refresh_token(data={"sub": user.id})
    
    return LoginResponse(
        message="Connexion réussie",
        user=UserResponse.from_orm(user),
        access_token=access_token,
        refresh_token=refresh_token,
        token_type="bearer",
        expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
    )

@app.post("/api/auth/register", response_model=RegisterResponse)
async def register(
    first_name: str,
    last_name: str,
    gender: str,
    birth_date: str,
    email: str,
    phone: str,
    password: str,
    referred_by: Optional[str] = None,
    kyc_image: UploadFile = File(...),
    db: Session = Depends(get_db)
):
    """Inscription d'un nouvel utilisateur avec upload de fichier KYC"""
    try:
        # Valider le mot de passe
        if not password.isdigit() or len(password) < 4:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Le mot de passe doit contenir au moins 4 chiffres"
            )
        
        # Sauvegarder l'image KYC
        temp_user_id = f"temp_{email}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        kyc_image_path = await save_kyc_image(kyc_image, temp_user_id)
        
        # Hacher le mot de passe avant de créer l'utilisateur
        user_data = UserCreate(
            first_name=first_name,
            last_name=last_name,
            gender=gender,
            birth_date=birth_date,
            email=email,
            phone=phone,
            password=get_password_hash(password),  # Hacher le mot de passe
            referred_by=referred_by
        )
        
        # Créer l'utilisateur
        user = crud.create_user(db, user_data)
        
        # Mettre à jour le chemin de l'image KYC avec le vrai ID utilisateur
        from file_handler import delete_kyc_image
        delete_kyc_image(kyc_image_path)  # Supprimer l'image temporaire
        
        # Resauvegarder avec le bon ID utilisateur
        final_kyc_path = await save_kyc_image(kyc_image, user.id)
        user.kyc_image_data = final_kyc_path
        db.commit()
        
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
    except Exception as e:
        # Nettoyer en cas d'erreur
        if 'kyc_image_path' in locals():
            from file_handler import delete_kyc_image
            delete_kyc_image(kyc_image_path)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'inscription: {str(e)}"
        )

@app.post("/api/auth/refresh", response_model=dict)
async def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    """Rafraîchit le token d'accès"""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Token de rafraîchissement invalide",
        headers={"WWW-Authenticate": "Bearer"},
    )
    
    try:
        payload = jwt.decode(refresh_token, SECRET_KEY, algorithms=[ALGORITHM])
        user_id: str = payload.get("sub")
        token_type: str = payload.get("type")
        
        if user_id is None or token_type != "refresh":
            raise credentials_exception
    except JWTError:
        raise credentials_exception
    
    user = crud.get_user_by_id(db, user_id)
    if user is None:
        raise credentials_exception
    
    # Créer un nouveau token d'accès
    access_token_expires = timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        data={"sub": user.id}, expires_delta=access_token_expires
    )
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "expires_in": ACCESS_TOKEN_EXPIRE_MINUTES * 60
    }

@app.post("/api/auth/logout")
async def logout(current_user: User = Depends(get_current_user)):
    """Déconnexion (ajouter la logique de blacklist de tokens si nécessaire)"""
    return {"message": "Déconnexion réussie"}

@app.get("/api/auth/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = Depends(get_current_user)):
    """Informations de l'utilisateur courant"""
    return UserResponse.from_orm(current_user)

@app.put("/api/auth/me", response_model=UserResponse)
async def update_current_user(
    user_update: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Met à jour les informations de l'utilisateur courant"""
    # Si le mot de passe est fourni, le hacher
    if user_update.password:
        user_update.password = get_password_hash(user_update.password)
    
    updated_user = crud.update_user(db, current_user.id, user_update)
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return UserResponse.from_orm(updated_user)

@app.put("/api/auth/change-password")
async def change_password(
    current_password: str,
    new_password: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Change le mot de passe de l'utilisateur courant"""
    # Vérifier l'ancien mot de passe
    if not verify_password(current_password, current_user.password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ancien mot de passe incorrect"
        )
    
    # Valider le nouveau mot de passe
    if not new_password.isdigit() or len(new_password) < 4:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Le nouveau mot de passe doit contenir au moins 4 chiffres"
        )
    
    # Mettre à jour le mot de passe haché
    updated_user = crud.update_user(
        db, 
        current_user.id, 
        UserUpdate(password=get_password_hash(new_password))
    )
    
    if not updated_user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return MessageResponse(message="Mot de passe changé avec succès")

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
    
    user = crud.update_user(db, user_id, UserUpdate(password=get_password_hash(new_password)))
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    return MessageResponse(message="Mot de passe mis à jour avec succès")

# Importer les fonctions du clic-investissement
from click_invest_api import get_click_availability, can_click, calc_gain, apply_click_gain, format_countdown

# Importer les routes admin KYC
from admin_routes import create_admin_kyc_routes

# Endpoints clic-investissement
@app.get("/api/click-invest/availability", response_model=dict)
async def get_click_invest_availability(current_user: User = Depends(get_current_user)):
    """Vérifie la disponibilité du clic-investissement pour l'utilisateur"""
    availability = get_click_availability(current_user)
    return availability

@app.post("/api/click-invest", response_model=dict)
async def perform_click_invest(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Effectue un clic-investissement"""
    # Vérifier la disponibilité
    availability = get_click_availability(current_user)
    
    if not availability["active"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=availability["message"]
        )
    
    # Appliquer le gain
    try:
        result = apply_click_gain(
            current_user, 
            availability["window_key"], 
            availability["percent"], 
            db
        )
        
        return {
            "success": True,
            "message": f"Gain de {availability['percent']}% appliqué avec succès!",
            "percent": availability["percent"],
            "gain_cdf": result["gain_cdf"],
            "gain_usd": result["gain_usd"],
            "new_wallets": {"cdf": result["new_wallets"]["cdf"], "usd": result["new_wallets"]["usd"]},
            "window_info": f"Fenêtre {availability['window_key']} ({availability['percent']}%)"
        }
        
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'application du gain: {str(e)}"
        )

@app.get("/api/click-invest/stats")
async def get_click_invest_stats(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Statistiques du clic-investissement pour l'utilisateur"""
    # Récupérer les transactions de clic
    click_transactions = db.query(Transaction).filter(
        Transaction.user_id == current_user.id,
        Transaction.transaction_type == "CLIC_GAIN"
    ).order_by(Transaction.created_at.desc()).limit(10).all()
    
    total_gains_cdf = sum(tx.amount_cdf for tx in click_transactions)
    total_gains_usd = sum(tx.amount_usd for tx in click_transactions)
    
    return {
        "total_clicks": len(click_transactions),
        "total_gains_cdf": total_gains_cdf,
        "total_gains_usd": total_gains_usd,
        "recent_transactions": [
            {
                "id": tx.id,
                "description": tx.description,
                "amount_cdf": tx.amount_cdf,
                "amount_usd": tx.amount_usd,
                "created_at": tx.created_at.isoformat()
            }
            for tx in click_transactions
        ],
        "current_wallets": {
            "cdf": current_user.wallets_cdf,
            "usd": current_user.wallets_usd
        },
        "can_click": can_click(current_user),
        "last_clicks": {
            "noon_date": current_user.last_clicks_noon_date,
            "evening_date": current_user.last_clicks_evening_date
        }
    }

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

# Middleware de vérification admin par email
def verify_admin_by_email(user: User) -> User:
    """Vérifie que l'utilisateur est l'admin avec l'email spécifié"""
    ADMIN_EMAIL = "duo.change@drc.cd"
    
    if user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès administrateur requis"
        )
    
    if user.email != ADMIN_EMAIL:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Seul l'administrateur avec l'email {ADMIN_EMAIL} peut accéder à cette ressource"
        )
    
    return user

def get_admin_by_email(current_user: User = Depends(get_current_user)) -> User:
    """Dépendance qui vérifie l'authentification et le statut admin par email"""
    return verify_admin_by_email(current_user)

# Routes admin KYC
from admin_routes import KYCPendingUser, KYCApprovalRequest, KYCRejectionRequest, KYCActionResponse, KYCStatsResponse
from admin_routes import get_pending_kyc_users, approve_user_kyc, reject_user_kyc
from database import ReferralReward, Transaction, nowIso, uid
from roles_system import require_admin, require_kyc_manager, require_balance_manager, UserRole
from admin_balance_routes import create_admin_balance_routes

@app.get("/api/files/{file_path:path}")
async def get_kyc_file(file_path: str):
    """Servir les fichiers KYC"""
    from fastapi.responses import FileResponse
    import os
    
    full_path = Path("uploads") / file_path
    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(status_code=404, detail="Fichier non trouvé")
    
    return FileResponse(full_path)

@app.get("/api/admin/kyc/pending", response_model=KYCStatsResponse)
async def get_pending_kyc_users_endpoint(
    admin_user: User = Depends(require_kyc_manager),
    db: Session = Depends(get_db)
):
    """Récupère la liste des utilisateurs en attente de validation KYC"""
    pending_users = get_pending_kyc_users(db)
    
    # Statistiques
    total_approved = db.query(User).filter(
        User.role == "user",
        User.approved == True
    ).count()
    
    total_rejected = db.query(User).filter(
        User.role == "user",
        User.rejected == True
    ).count()
    
    # Convertir en modèles de réponse avec URLs d'images
    pending_users_models = [
        KYCPendingUser(
            id=user.id,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            phone=user.phone,
            gender=user.gender,
            birth_date=user.birth_date,
            kyc_image_data=get_kyc_image_url(user.kyc_image_data) if user.kyc_image_data else None,
            created_at=user.created_at.isoformat(),
            referred_by=user.referred_by
        )
        for user in pending_users
    ]
    
    return KYCStatsResponse(
        total_pending=len(pending_users),
        total_approved=total_approved,
        total_rejected=total_rejected,
        pending_users=pending_users_models
    )

@app.post("/api/admin/kyc/approve", response_model=KYCActionResponse)
async def approve_kyc_user_endpoint(
    request: KYCApprovalRequest,
    admin_user: User = Depends(require_kyc_manager),
    db: Session = Depends(get_db)
):
    """Approuve un utilisateur KYC"""
    try:
        approved_user = approve_user_kyc(db, request.user_id, admin_user)
        
        return KYCActionResponse(
            success=True,
            message=f"Utilisateur {approved_user.first_name} {approved_user.last_name} approuvé avec succès",
            user=UserResponse.from_orm(approved_user)
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors de l'approbation: {str(e)}"
        )

@app.post("/api/admin/kyc/reject", response_model=KYCActionResponse)
async def reject_kyc_user_endpoint(
    request: KYCRejectionRequest,
    admin_user: User = Depends(require_kyc_manager),
    db: Session = Depends(get_db)
):
    """Rejette un utilisateur KYC"""
    try:
        rejected_user = reject_user_kyc(db, request.user_id, request.reason, admin_user)
        
        return KYCActionResponse(
            success=True,
            message=f"Utilisateur {rejected_user.first_name} {rejected_user.last_name} rejeté: {request.reason}",
            user=UserResponse.from_orm(rejected_user)
        )
    except HTTPException:
        raise
    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Erreur lors du rejet: {str(e)}"
        )

# Ajouter les routes d'administration des soldes
create_admin_balance_routes(app)

@app.get("/")
async def root():
    return {"message": "DuoChange API v3.0", "version": "3.0.0", "features": ["JWT Auth", "Password Hashing", "Database", "Admin KYC", "Role System", "Balance Management"]}

if __name__ == "__main__":
    import uvicorn
    import os
    
    # Initialiser la base de données au démarrage
    print("Initialisation de la base de données...")
    init_database()
    
    # Utiliser les variables d'environnement pour le déploiement
    host = os.getenv("HOST", config.HOST)
    port = int(os.getenv("PORT", config.PORT))
    reload = config.ENVIRONMENT == "development"
    
    print(f"Serveur démarré sur http://{host}:{port}")
    print(f"Documentation: http://{host}:{port}/docs")
    print(f"Environnement: {config.ENVIRONMENT}")
    
    uvicorn.run(app, host=host, port=port, reload=reload)
