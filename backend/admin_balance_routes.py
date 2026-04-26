"""
Routes d'administration pour ajuster les soldes manuellement
Gestion des paiements Mobile Money et ajustements de soldes
"""

from fastapi import HTTPException, Depends, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel
from datetime import datetime

import crud
import models
from database import get_db
from models import UserResponse, MessageResponse
from database import User, Transaction
from roles_system import require_admin, require_balance_manager, require_mobile_money_processor, UserRole

# Modèles pour les ajustements de soldes
class BalanceAdjustmentRequest(BaseModel):
    user_id: str
    amount_cdf: Optional[float] = None
    amount_usd: Optional[float] = None
    reason: str
    adjustment_type: str  # "add" ou "subtract"

class MobileMoneyPaymentRequest(BaseModel):
    user_id: str
    amount_cdf: Optional[float] = None
    amount_usd: Optional[float] = None
    payment_method: str  # "orange_money", "airtel_money", "m_pesa"
    transaction_id: str  # ID de transaction Mobile Money
    phone_number: str
    payment_proof: Optional[str] = None  # URL ou référence de preuve

class BalanceAdjustmentResponse(BaseModel):
    success: bool
    message: str
    user: UserResponse
    previous_balance: models.WalletBase
    new_balance: models.WalletBase
    transaction_id: str

class MobileMoneyPaymentResponse(BaseModel):
    success: bool
    message: str
    user: UserResponse
    payment_details: dict
    transaction_id: str

class UserBalanceHistory(BaseModel):
    user_id: str
    adjustments: List[dict]
    total_adjustments_cdf: float
    total_adjustments_usd: float

# Fonctions utilitaires pour les ajustements de soldes
def validate_balance_adjustment(user: User, amount_cdf: float, amount_usd: float, adjustment_type: str) -> bool:
    """Valide un ajustement de solde"""
    if adjustment_type == "subtract":
        # Vérifier que l'utilisateur a suffisamment de fonds pour la soustraction
        if amount_cdf and user.wallets_cdf < amount_cdf:
            return False
        if amount_usd and user.wallets_usd < amount_usd:
            return False
    return True

def create_balance_transaction(
    db: Session,
    admin_user: User,
    target_user: User,
    amount_cdf: float,
    amount_usd: float,
    reason: str,
    adjustment_type: str
) -> Transaction:
    """Crée une transaction d'ajustement de solde"""
    from database import uid, nowIso
    
    transaction = Transaction(
        user_id=target_user.id,
        transaction_type="BALANCE_ADJUSTMENT",
        description=f"Ajustement solde ({adjustment_type}): {reason}",
        status="COMPLETED",
        amount_cdf=amount_cdf if adjustment_type == "add" else -amount_cdf,
        amount_usd=amount_usd if adjustment_type == "add" else -amount_usd,
        fee_cdf=0.0,
        fee_usd=0.0,
        admin_id=admin_user.id
    )
    
    db.add(transaction)
    return transaction

def process_mobile_money_payment(
    db: Session,
    admin_user: User,
    target_user: User,
    payment_request: MobileMoneyPaymentRequest
) -> dict:
    """Traite un paiement Mobile Money"""
    from database import uid, nowIso
    
    # Créer une transaction Mobile Money
    transaction = Transaction(
        user_id=target_user.id,
        transaction_type="MOBILE_MONEY_PAYMENT",
        description=f"Paiement Mobile Money via {payment_request.payment_method}: {payment_request.transaction_id}",
        status="COMPLETED",
        amount_cdf=payment_request.amount_cdf or 0.0,
        amount_usd=payment_request.amount_usd or 0.0,
        fee_cdf=0.0,
        fee_usd=0.0,
        admin_id=admin_user.id
    )
    
    # Ajouter les fonds au solde de l'utilisateur
    if payment_request.amount_cdf:
        target_user.wallets_cdf += payment_request.amount_cdf
    if payment_request.amount_usd:
        target_user.wallets_usd += payment_request.amount_usd
    
    db.add(transaction)
    
    return {
        "transaction_id": transaction.id,
        "payment_method": payment_request.payment_method,
        "amount_cdf": payment_request.amount_cdf,
        "amount_usd": payment_request.amount_usd,
        "transaction_ref": payment_request.transaction_id,
        "processed_at": nowIso()
    }

# Routes d'administration des soldes
def create_admin_balance_routes(app):
    """Crée les routes pour l'administration des soldes"""
    
    @app.post("/api/admin/balance/adjust", response_model=BalanceAdjustmentResponse)
    async def adjust_user_balance(
        request: BalanceAdjustmentRequest,
        admin_user: User = Depends(require_balance_manager),
        db: Session = Depends(get_db)
    ):
        """Ajuste manuellement le solde d'un utilisateur"""
        # Récupérer l'utilisateur cible
        target_user = crud.get_user_by_id(db, request.user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        # Valider l'ajustement
        if not validate_balance_adjustment(target_user, request.amount_cdf, request.amount_usd, request.adjustment_type):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Solde insuffisant pour la soustraction"
            )
        
        # Sauvegarder les soldes actuels
        previous_balance = models.WalletBase(cdf=target_user.wallets_cdf, usd=target_user.wallets_usd)
        
        try:
            # Appliquer l'ajustement
            if request.adjustment_type == "add":
                if request.amount_cdf:
                    target_user.wallets_cdf += request.amount_cdf
                if request.amount_usd:
                    target_user.wallets_usd += request.amount_usd
            elif request.adjustment_type == "subtract":
                if request.amount_cdf:
                    target_user.wallets_cdf -= request.amount_cdf
                if request.amount_usd:
                    target_user.wallets_usd -= request.amount_usd
            
            # Créer la transaction
            transaction = create_balance_transaction(
                db, admin_user, target_user, 
                request.amount_cdf or 0.0, 
                request.amount_usd or 0.0,
                request.reason, 
                request.adjustment_type
            )
            
            db.commit()
            db.refresh(target_user)
            
            new_balance = models.WalletBase(cdf=target_user.wallets_cdf, usd=target_user.wallets_usd)
            
            return BalanceAdjustmentResponse(
                success=True,
                message=f"Solde ajusté avec succès ({request.adjustment_type})",
                user=UserResponse.from_orm(target_user),
                previous_balance=previous_balance,
                new_balance=new_balance,
                transaction_id=transaction.id
            )
            
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Erreur lors de l'ajustement du solde: {str(e)}"
            )
    
    @app.post("/api/admin/mobile-money/process", response_model=MobileMoneyPaymentResponse)
    async def process_mobile_money_payment(
        request: MobileMoneyPaymentRequest,
        admin_user: User = Depends(require_mobile_money_processor),
        db: Session = Depends(get_db)
    ):
        """Traite un paiement Mobile Money reçu"""
        # Récupérer l'utilisateur cible
        target_user = crud.get_user_by_id(db, request.user_id)
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        # Valider le montant
        if not request.amount_cdf and not request.amount_usd:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Montant CDF ou USD requis"
            )
        
        try:
            # Traiter le paiement
            payment_details = process_mobile_money_payment(db, admin_user, target_user, request)
            
            db.commit()
            db.refresh(target_user)
            
            return MobileMoneyPaymentResponse(
                success=True,
                message="Paiement Mobile Money traité avec succès",
                user=UserResponse.from_orm(target_user),
                payment_details=payment_details,
                transaction_id=payment_details["transaction_id"]
            )
            
        except Exception as e:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Erreur lors du traitement du paiement: {str(e)}"
            )
    
    @app.get("/api/admin/balance/history/{user_id}", response_model=UserBalanceHistory)
    async def get_user_balance_history(
        user_id: str,
        admin_user: User = Depends(require_balance_manager),
        db: Session = Depends(get_db)
    ):
        """Récupère l'historique des ajustements de solde d'un utilisateur"""
        # Récupérer l'utilisateur
        user = crud.get_user_by_id(db, user_id)
        if not user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Utilisateur non trouvé"
            )
        
        # Récupérer les transactions d'ajustement
        adjustments = db.query(Transaction).filter(
            Transaction.user_id == user_id,
            Transaction.transaction_type.in_(["BALANCE_ADJUSTMENT", "MOBILE_MONEY_PAYMENT"])
        ).order_by(Transaction.created_at.desc()).all()
        
        # Calculer les totaux
        total_adjustments_cdf = sum(tx.amount_cdf for tx in adjustments if tx.amount_cdf > 0)
        total_adjustments_usd = sum(tx.amount_usd for tx in adjustments if tx.amount_usd > 0)
        
        # Formater les ajustements
        adjustment_list = [
            {
                "id": tx.id,
                "type": tx.transaction_type,
                "description": tx.description,
                "amount_cdf": tx.amount_cdf,
                "amount_usd": tx.amount_usd,
                "created_at": tx.created_at.isoformat(),
                "admin_id": tx.admin_id
            }
            for tx in adjustments
        ]
        
        return UserBalanceHistory(
            user_id=user_id,
            adjustments=adjustment_list,
            total_adjustments_cdf=total_adjustments_cdf,
            total_adjustments_usd=total_adjustments_usd
        )
    
    @app.get("/api/admin/balance/all-users")
    async def get_all_users_balances(
        admin_user: User = Depends(require_balance_manager),
        db: Session = Depends(get_db)
    ):
        """Récupère les soldes de tous les utilisateurs (pour admin)"""
        users = db.query(User).all()
        
        return [
            {
                "id": user.id,
                "name": f"{user.first_name} {user.last_name}",
                "email": user.email,
                "phone": user.phone,
                "wallets_cdf": user.wallets_cdf,
                "wallets_usd": user.wallets_usd,
                "role": user.role,
                "approved": user.approved,
                "created_at": user.created_at.isoformat()
            }
            for user in users
        ]
    
    @app.get("/api/admin/mobile-money/methods")
    async def get_mobile_money_methods(
        admin_user: User = Depends(require_mobile_money_processor)
    ):
        """Récupère les méthodes de paiement Mobile Money disponibles"""
        return {
            "methods": [
                {
                    "code": "orange_money",
                    "name": "Orange Money",
                    "country": "RDC",
                    "currency": "CDF"
                },
                {
                    "code": "airtel_money",
                    "name": "Airtel Money",
                    "country": "RDC",
                    "currency": "CDF"
                },
                {
                    "code": "m_pesa",
                    "name": "M-Pesa",
                    "country": "RDC",
                    "currency": "CDF"
                }
            ],
            "fees": {
                "orange_money": 0.0,  # Pas de frais pour les dépôts
                "airtel_money": 0.0,
                "m_pesa": 0.0
            }
        }

# Intégration dans le serveur principal
if __name__ == "__main__":
    from fastapi import FastAPI
    from auth_server import get_current_user
    
    app = FastAPI(title="Admin Balance API", version="1.0.0")
    
    # Ajouter les routes
    create_admin_balance_routes(app)
    
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8003)
