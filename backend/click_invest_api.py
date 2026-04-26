"""
API pour le clic-investissement dans le backend FastAPI
Logique complète du clic-investissement déplacée du frontend
"""

from fastapi import FastAPI, HTTPException, Depends, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import datetime, timedelta
from jose import JWTError, jwt
from passlib.context import CryptContext
from pydantic import BaseModel

import crud
import models
from database import get_db
from models import UserResponse, MessageResponse
from database import User, Transaction

# Configuration
SECRET_KEY = "votre-secret-key-tres-securisee-a-changer-en-production"
ALGORITHM = "HS256"
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

# Sécurité
security = HTTPBearer()

# Constants
CDF_MIN_THRESHOLD = 23000
USD_MIN_THRESHOLD = 10

# Modèles pour le clic-investissement
class ClickInvestRequest(BaseModel):
    pass  # Pas de données nécessaires, juste l'authentification

class ClickInvestResponse(BaseModel):
    success: bool
    message: str
    percent: int
    gain_cdf: float
    gain_usd: float
    new_wallets: models.WalletBase
    window_info: str

class ClickAvailabilityResponse(BaseModel):
    active: bool
    message: str
    percent: int
    window_key: str
    current_time: str
    countdown: Optional[str] = None

# Fonctions de sécurité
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

def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security), db: Session = Depends(get_db)) -> User:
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

# Fonctions de logique du clic-investissement
def get_click_availability(user: User) -> dict:
    """Vérifie si l'utilisateur peut cliquer et retourne les informations de disponibilité"""
    now = datetime.utcnow()
    hour = now.hour
    minute = now.minute
    today = now.date().isoformat()

    # Fenêtre de 12h00-12h59 (2%)
    if hour == 12:
        if user.last_clicks_noon_date == today:
            return {
                "active": False,
                "message": "Clic de 12h déjà effectué aujourd'hui.",
                "percent": 2,
                "window_key": "noonDate",
                "current_time": f"{hour:02d}:{minute:02d}",
                "countdown": None
            }
        
        can_click_status = can_click(user)
        return {
            "active": can_click_status,
            "message": can_click_status if can_click_status else "Minimum non atteint (23 000 CDF ou 10 USD).",
            "percent": 2,
            "window_key": "noonDate",
            "current_time": f"{hour:02d}:{minute:02d}",
            "countdown": None
        }

    # Fenêtre de 18h00-18h59 (5%)
    if hour == 18:
        if user.last_clicks_evening_date == today:
            return {
                "active": False,
                "message": "Clic de 18h déjà effectué aujourd'hui.",
                "percent": 5,
                "window_key": "eveningDate",
                "current_time": f"{hour:02d}:{minute:02d}",
                "countdown": None
            }
        
        can_click_status = can_click(user)
        return {
            "active": can_click_status,
            "message": can_click_status if can_click_status else "Minimum non atteint (23 000 CDF ou 10 USD).",
            "percent": 5,
            "window_key": "eveningDate",
            "current_time": f"{hour:02d}:{minute:02d}",
            "countdown": None
        }

    # En attente de la prochaine fenêtre
    if hour > 12 and hour < 18:
        time_until_18 = timedelta(hours=18 - hour, minutes=60 - minute)
        return {
            "active": False,
            "message": f"Pas d'accès. Attendre 18h00 (actuel {hour:02d}:{minute:02d}).",
            "percent": 0,
            "window_key": "",
            "current_time": f"{hour:02d}:{minute:02d}",
            "countdown": format_countdown(time_until_18)
        }

    # Matin avant 12h
    if hour < 12:
        time_until_12 = timedelta(hours=12 - hour, minutes=60 - minute)
        return {
            "active": False,
            "message": "Pas d'accès. Attendre la fenêtre de 12h00.",
            "percent": 0,
            "window_key": "",
            "current_time": f"{hour:02d}:{minute:02d}",
            "countdown": format_countdown(time_until_12)
        }

    # Soir après 18h
    time_until_tomorrow_12 = timedelta(hours=24 - hour + 12, minutes=60 - minute)
    return {
        "active": False,
        "message": "Pas d'accès. Attendre la fenêtre de demain 12h00.",
        "percent": 0,
        "window_key": "",
        "current_time": f"{hour:02d}:{minute:02d}",
        "countdown": format_countdown(time_until_tomorrow_12)
    }

def can_click(user: User) -> bool:
    """Vérifie si l'utilisateur a le solde minimum pour cliquer"""
    return user.wallets_cdf >= CDF_MIN_THRESHOLD or user.wallets_usd >= USD_MIN_THRESHOLD

def calc_gain(user: User, currency: str, percent: int) -> float:
    """Calcule le gain potentiel pour une devise"""
    if not percent:
        return 0.0
    
    base = user.base_cdf if currency == "CDF" else user.base_usd
    return (base or 0.0) * (percent / 100.0)

def apply_click_gain(user: User, key: str, percent: int, db: Session) -> dict:
    """Applique le gain de clic à l'utilisateur"""
    today = datetime.utcnow().date().isoformat()
    
    # Calculer les gains
    c_gain = calc_gain(user, "CDF", percent)
    u_gain = calc_gain(user, "USD", percent)
    
    # Mettre à jour les soldes
    if c_gain > 0:
        user.wallets_cdf += c_gain
    if u_gain > 0:
        user.wallets_usd += u_gain
    
    # Mettre à jour la date du dernier clic
    if key == "noonDate":
        user.last_clicks_noon_date = today
    else:
        user.last_clicks_evening_date = today
    
    # Créer la transaction
    transaction = Transaction(
        user_id=user.id,
        transaction_type="CLIC_GAIN",
        description=f"Gain de clic {percent}%: +{c_gain:.2f} CDF / +{u_gain:.2f} USD",
        status="OK",
        amount_cdf=c_gain,
        amount_usd=u_gain,
        fee_cdf=0.0,
        fee_usd=0.0
    )
    
    db.add(transaction)
    db.commit()
    db.refresh(user)
    
    return {
        "gain_cdf": c_gain,
        "gain_usd": u_gain,
        "new_wallets": {"cdf": user.wallets_cdf, "usd": user.wallets_usd}
    }

def format_countdown(timedelta_obj: timedelta) -> str:
    """Formate un timedelta en format HH:MM:SS"""
    total_seconds = int(timedelta_obj.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

# Endpoints API pour le clic-investissement
def create_click_invest_routes(app: FastAPI):
    """Crée les routes pour le clic-investissement"""
    
    @app.get("/api/click-invest/availability", response_model=ClickAvailabilityResponse)
    async def get_click_invest_availability(current_user: User = Depends(get_current_user)):
        """Vérifie la disponibilité du clic-investissement pour l'utilisateur"""
        availability = get_click_availability(current_user)
        return ClickAvailabilityResponse(**availability)
    
    @app.post("/api/click-invest", response_model=ClickInvestResponse)
    async def perform_click_invest(
        request: ClickInvestRequest,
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
            
            return ClickInvestResponse(
                success=True,
                message=f"Gain de {availability['percent']}% appliqué avec succès!",
                percent=availability["percent"],
                gain_cdf=result["gain_cdf"],
                gain_usd=result["gain_usd"],
                new_wallets=models.WalletBase(**result["new_wallets"]),
                window_info=f"Fenêtre {availability['window_key']} ({availability['percent']}%)"
            )
            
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

# Exemple d'intégration dans le serveur principal
if __name__ == "__main__":
    app = FastAPI(title="Click Invest API", version="1.0.0")
    
    # Configuration CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    
    # Ajouter les routes
    create_click_invest_routes(app)
    
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)
