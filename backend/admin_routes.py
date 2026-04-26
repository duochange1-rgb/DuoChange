"""
Routes sécurisées pour l'administrateur KYC
Gestion des comptes en attente de validation KYC avec permissions strictes
"""

from fastapi import HTTPException, Depends, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

import crud
import models
from database import get_db
from models import UserResponse, MessageResponse
from database import User

# Modèles pour les opérations admin KYC
class KYCPendingUser(BaseModel):
    id: str
    first_name: str
    last_name: str
    email: str
    phone: str
    gender: str
    birth_date: str
    kyc_image_data: str
    created_at: str
    referred_by: Optional[str] = None

class KYCApprovalRequest(BaseModel):
    user_id: str

class KYCRejectionRequest(BaseModel):
    user_id: str
    reason: str

class KYCActionResponse(BaseModel):
    success: bool
    message: str
    user: UserResponse

class KYCStatsResponse(BaseModel):
    total_pending: int
    total_approved: int
    total_rejected: int
    pending_users: List[KYCPendingUser]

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

# Dépendance combinée : authentification + vérification admin email
def get_admin_by_email(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> User:
    """Dépendance qui vérifie l'authentification et le statut admin par email"""
    return verify_admin_by_email(current_user)

# Fonctions utilitaires KYC
def get_pending_kyc_users(db: Session) -> List[User]:
    """Récupère la liste des utilisateurs en attente de KYC"""
    return db.query(User).filter(
        User.role == "user",
        User.approved == False,
        User.rejected == False
    ).order_by(User.created_at.desc()).all()

def approve_user_kyc(db: Session, user_id: str, admin_user: User) -> User:
    """Approuve un utilisateur KYC"""
    user = crud.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    if user.role != "user":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible d'approuver un non-utilisateur"
        )
    
    if user.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Utilisateur déjà approuvé"
        )
    
    if user.rejected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Utilisateur rejeté. Veuillez d'abord annuler le rejet."
        )
    
    # Approuver l'utilisateur
    user.approved = True
    user.rejected = False
    user.rejection_reason = ""
    
    # Générer le code de parrainage
    if not user.referral_code:
        from database import generate_unique_referral_code
        user.referral_code = generate_unique_referral_code(db)
    
    # Créer une transaction d'approbation
    from database import Transaction, nowIso, uid
    transaction = Transaction(
        user_id=user.id,
        transaction_type="KYC_APPROVAL",
        description="Compte approuvé par l'administrateur",
        status="OK",
        amount_cdf=0.0,
        amount_usd=0.0,
        fee_cdf=0.0,
        fee_usd=0.0
    )
    db.add(transaction)
    
    # Traiter les récompenses de parrainage si applicable
    if user.referred_by:
        process_referral_reward(db, user)
    
    db.commit()
    db.refresh(user)
    return user

def reject_user_kyc(db: Session, user_id: str, reason: str, admin_user: User) -> User:
    """Rejette un utilisateur KYC"""
    user = crud.get_user_by_id(db, user_id)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Utilisateur non trouvé"
        )
    
    if user.role != "user":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de rejeter un non-utilisateur"
        )
    
    if user.rejected:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Utilisateur déjà rejeté"
        )
    
    if user.approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Impossible de rejeter un utilisateur déjà approuvé"
        )
    
    # Rejeter l'utilisateur
    user.approved = False
    user.rejected = True
    user.rejection_reason = reason
    user.referral_code = None
    
    # Créer une transaction de rejet
    from database import Transaction, uid
    transaction = Transaction(
        user_id=user.id,
        transaction_type="KYC_REJECTION",
        description=f"Compte rejeté: {reason}",
        status="REJETE",
        amount_cdf=0.0,
        amount_usd=0.0,
        fee_cdf=0.0,
        fee_usd=0.0
    )
    db.add(transaction)
    
    db.commit()
    db.refresh(user)
    return user

def process_referral_reward(db: Session, new_user: User):
    """Traite la récompense de parrainage pour le parrain"""
    if not new_user.referred_by:
        return
    
    # Récupérer le parrain
    parrain = crud.get_user_by_id(db, new_user.referred_by)
    if not parrain or parrain.role != "admin":
        return
    
    # Vérifier si la récompense n'a pas déjà été donnée
    existing_reward = db.query(ReferralReward).filter(
        ReferralReward.parrain_id == parrain.id,
        ReferralReward.filleul_id == new_user.id
    ).first()
    
    if existing_reward:
        return
    
    # Calculer la récompense (5% du premier dépôt du filleul)
    # Pour l'instant, on donne une récompense fixe
    reward_cdf = 1000.0  # 1000 CDF fixe pour l'instant
    reward_usd = 0.5     # 0.5 USD fixe pour l'instant
    
    # Créer la récompense
    from database import ReferralReward, nowIso, uid
    reward = ReferralReward(
        parrain_id=parrain.id,
        filleul_id=new_user.id,
        reward_cdf=reward_cdf,
        reward_usd=reward_usd,
        done=True,
        processed_at=nowIso()
    )
    db.add(reward)
    
    # Ajouter les gains au parrain
    parrain.wallets_cdf += reward_cdf
    parrain.wallets_usd += reward_usd
    
    # Créer une transaction de récompense
    transaction = Transaction(
        user_id=parrain.id,
        transaction_type="REFERRAL_REWARD",
        description=f"Récompense parrainage: {new_user.first_name} {new_user.last_name}",
        status="OK",
        amount_cdf=reward_cdf,
        amount_usd=reward_usd,
        fee_cdf=0.0,
        fee_usd=0.0
    )
    db.add(transaction)

# Création des routes admin KYC
def create_admin_kyc_routes(app):
    """Crée les routes sécurisées pour l'administration KYC"""
    
    @app.get("/api/admin/kyc/pending", response_model=KYCStatsResponse)
    async def get_pending_kyc_users(
        admin_user: User = Depends(get_admin_by_email),
        db: Session = Depends(get_db)
    ):
        """
        Récupère la liste des utilisateurs en attente de validation KYC.
        Accès réservé à l'admin avec l'email duo.change@drc.cd
        """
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
        
        # Convertir en modèles de réponse
        pending_users_models = [
            KYCPendingUser(
                id=user.id,
                first_name=user.first_name,
                last_name=user.last_name,
                email=user.email,
                phone=user.phone,
                gender=user.gender,
                birth_date=user.birth_date,
                kyc_image_data=user.kyc_image_data,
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
    async def approve_kyc_user(
        request: KYCApprovalRequest,
        admin_user: User = Depends(get_admin_by_email),
        db: Session = Depends(get_db)
    ):
        """
        Approuve un utilisateur KYC.
        Accès réservé à l'admin avec l'email duo.change@drc.cd
        """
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
    async def reject_kyc_user(
        request: KYCRejectionRequest,
        admin_user: User = Depends(get_admin_by_email),
        db: Session = Depends(get_db)
    ):
        """
        Rejette un utilisateur KYC.
        Accès réservé à l'admin avec l'email duo.change@drc.cd
        """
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
    
    @app.get("/api/admin/kyc/user/{user_id}", response_model=UserResponse)
    async def get_kyc_user_details(
        user_id: str,
        admin_user: User = Depends(get_admin_by_email),
        db: Session = Depends(get_db)
    ):
        """
        Récupère les détails complets d'un utilisateur en attente KYC.
        Accès réservé à l'admin avec l'email duo.change@drc.cd
        """
        user = crud.get_user_by_id(db, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        return UserResponse.from_orm(user)
    
    @app.get("/api/admin/kyc/stats")
    async def get_kyc_statistics(
        admin_user: User = Depends(get_admin_by_email),
        db: Session = Depends(get_db)
    ):
        """
        Statistiques détaillées sur les validations KYC.
        Accès réservé à l'admin avec l'email duo.change@drc.cd
        """
        total_users = db.query(User).filter(User.role == "user").count()
        pending_users = db.query(User).filter(
            User.role == "user",
            User.approved == False,
            User.rejected == False
        ).count()
        approved_users = db.query(User).filter(
            User.role == "user",
            User.approved == True
        ).count()
        rejected_users = db.query(User).filter(
            User.role == "user",
            User.rejected == True
        ).count()
        
        # Utilisateurs récents (derniers 7 jours)
        from datetime import datetime, timedelta
        week_ago = datetime.utcnow() - timedelta(days=7)
        recent_users = db.query(User).filter(
            User.role == "user",
            User.created_at >= week_ago
        ).count()
        
        return {
            "total_users": total_users,
            "pending_users": pending_users,
            "approved_users": approved_users,
            "rejected_users": rejected_users,
            "recent_users": recent_users,
            "approval_rate": (approved_users / total_users * 100) if total_users > 0 else 0,
            "rejection_rate": (rejected_users / total_users * 100) if total_users > 0 else 0
        }

# Intégration dans le serveur principal
if __name__ == "__main__":
    from fastapi import FastAPI
    from auth_server import get_current_user
    
    app = FastAPI(title="Admin KYC API", version="1.0.0")
    
    # Ajouter les routes
    create_admin_kyc_routes(app)
    
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8002)
