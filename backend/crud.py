"""
CRUD (Create, Read, Update, Delete) operations pour la base de données
Ce fichier contient toutes les opérations de base de données
"""

from sqlalchemy.orm import Session
from sqlalchemy import and_, or_, func
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid

from database import User, Transaction, WithdrawalRequest, ReferralReward, Announcement, SystemConfig, SupportConfig
from models import (
    UserCreate, UserUpdate, TransactionCreate, WithdrawalRequestCreate,
    WithdrawalRequestUpdate, AnnouncementCreate, AnnouncementUpdate,
    UserSearchParams, TransactionSearchParams, WithdrawalSearchParams
)

# CRUD pour les utilisateurs
def create_user(db: Session, user_data: UserCreate) -> User:
    """Crée un nouvel utilisateur"""
    # Vérifier si l'email existe déjà
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise ValueError("Cet email est déjà utilisé")
    
    # Générer un ID unique
    user_id = f"DC-{str(uuid.uuid4())[:8].upper()}"
    
    # Créer l'utilisateur
    db_user = User(
        id=user_id,
        role=user_data.role,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        gender=user_data.gender.value,
        birth_date=user_data.birth_date,
        email=user_data.email,
        phone=user_data.phone,
        password=user_data.password,
        approved=False,  # Nécessite l'approbation de l'admin
        rejected=False,
        referred_by=user_data.referred_by,
        referral_reward_done=False,
        wallets_cdf=0.0,
        wallets_usd=0.0,
        base_cdf=0.0,
        base_usd=0.0,
        levels_cdf="-",
        levels_usd="-"
    )
    
    db.add(db_user)
    db.commit()
    db.refresh(db_user)
    return db_user

def get_user_by_id(db: Session, user_id: str) -> Optional[User]:
    """Récupère un utilisateur par son ID"""
    return db.query(User).filter(User.id == user_id).first()

def get_user_by_email(db: Session, email: str) -> Optional[User]:
    """Récupère un utilisateur par son email"""
    return db.query(User).filter(User.email == email).first()

def get_user_by_referral_code(db: Session, referral_code: str) -> Optional[User]:
    """Récupère un utilisateur par son code de parrainage"""
    return db.query(User).filter(User.referral_code == referral_code).first()

def get_users(db: Session, params: UserSearchParams) -> List[User]:
    """Récupère la liste des utilisateurs avec filtres"""
    query = db.query(User)
    
    # Filtre de recherche
    if params.search:
        search_term = f"%{params.search}%"
        query = query.filter(
            or_(
                User.id.ilike(search_term),
                User.first_name.ilike(search_term),
                User.last_name.ilike(search_term),
                User.email.ilike(search_term),
                User.phone.ilike(search_term)
            )
        )
    
    # Filtres
    if params.role:
        query = query.filter(User.role == params.role.value)
    if params.approved is not None:
        query = query.filter(User.approved == params.approved)
    if params.rejected is not None:
        query = query.filter(User.rejected == params.rejected)
    
    # Pagination
    query = query.offset(params.offset).limit(params.limit)
    
    return query.all()

def update_user(db: Session, user_id: str, user_data: UserUpdate) -> Optional[User]:
    """Met à jour un utilisateur"""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    
    # Mettre à jour les champs
    update_data = user_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(db_user, field, value)
    
    db_user.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(db_user)
    return db_user

def approve_user(db: Session, user_id: str) -> Optional[User]:
    """Approuve un utilisateur et génère son code de parrainage"""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    
    db_user.approved = True
    db_user.rejected = False
    db_user.rejection_reason = ""
    
    # Générer le code de parrainage
    if not db_user.referral_code:
        from database import generate_unique_referral_code
        db_user.referral_code = generate_unique_referral_code(db)
    
    db.commit()
    db.refresh(db_user)
    return db_user

def reject_user(db: Session, user_id: str, reason: str) -> Optional[User]:
    """Rejette un utilisateur"""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return None
    
    db_user.approved = False
    db_user.rejected = True
    db_user.rejection_reason = reason
    db_user.referral_code = None
    
    db.commit()
    db.refresh(db_user)
    return db_user

def delete_user(db: Session, user_id: str) -> bool:
    """Supprime un utilisateur"""
    db_user = get_user_by_id(db, user_id)
    if not db_user:
        return False
    
    db.delete(db_user)
    db.commit()
    return True

# CRUD pour les transactions
def create_transaction(db: Session, transaction_data: TransactionCreate, user_id: str) -> Transaction:
    """Crée une nouvelle transaction"""
    db_transaction = Transaction(
        user_id=user_id,
        target_user_id=transaction_data.target_user_id,
        transaction_type=transaction_data.transaction_type,
        description=transaction_data.description,
        status=transaction_data.status.value,
        amount_cdf=transaction_data.amount_cdf,
        amount_usd=transaction_data.amount_usd,
        fee_cdf=transaction_data.fee_cdf,
        fee_usd=transaction_data.fee_usd,
        currency=transaction_data.currency.value if transaction_data.currency else None,
        method=transaction_data.method,
        phone=transaction_data.phone
    )
    
    db.add(db_transaction)
    db.commit()
    db.refresh(db_transaction)
    return db_transaction

def get_transactions(db: Session, params: TransactionSearchParams) -> List[Transaction]:
    """Récupère la liste des transactions avec filtres"""
    query = db.query(Transaction)
    
    # Filtres
    if params.user_id:
        query = query.filter(Transaction.user_id == params.user_id)
    if params.transaction_type:
        query = query.filter(Transaction.transaction_type == params.transaction_type)
    if params.status:
        query = query.filter(Transaction.status == params.status.value)
    if params.start_date:
        query = query.filter(Transaction.created_at >= params.start_date)
    if params.end_date:
        query = query.filter(Transaction.created_at <= params.end_date)
    
    # Tri par date décroissante
    query = query.order_by(Transaction.created_at.desc())
    
    # Pagination
    query = query.offset(params.offset).limit(params.limit)
    
    return query.all()

def get_transaction_by_id(db: Session, transaction_id: str) -> Optional[Transaction]:
    """Récupère une transaction par son ID"""
    return db.query(Transaction).filter(Transaction.id == transaction_id).first()

# CRUD pour les demandes de retrait
def create_withdrawal_request(db: Session, withdrawal_data: WithdrawalRequestCreate, user_id: str, fee_rate: float) -> WithdrawalRequest:
    """Crée une nouvelle demande de retrait"""
    fee = withdrawal_data.amount * fee_rate
    net = withdrawal_data.amount - fee
    
    db_withdrawal = WithdrawalRequest(
        user_id=user_id,
        currency=withdrawal_data.currency.value,
        amount_gross=withdrawal_data.amount,
        fee=fee,
        net=net,
        method=withdrawal_data.method.value,
        phone=withdrawal_data.phone,
        status="PENDING"
    )
    
    db.add(db_withdrawal)
    db.commit()
    db.refresh(db_withdrawal)
    return db_withdrawal

def get_withdrawal_requests(db: Session, params: WithdrawalSearchParams) -> List[WithdrawalRequest]:
    """Récupère la liste des demandes de retrait avec filtres"""
    query = db.query(WithdrawalRequest)
    
    # Filtres
    if params.user_id:
        query = query.filter(WithdrawalRequest.user_id == params.user_id)
    if params.currency:
        query = query.filter(WithdrawalRequest.currency == params.currency.value)
    if params.status:
        query = query.filter(WithdrawalRequest.status == params.status.value)
    if params.start_date:
        query = query.filter(WithdrawalRequest.created_at >= params.start_date)
    if params.end_date:
        query = query.filter(WithdrawalRequest.created_at <= params.end_date)
    
    # Tri par date décroissante
    query = query.order_by(WithdrawalRequest.created_at.desc())
    
    # Pagination
    query = query.offset(params.offset).limit(params.limit)
    
    return query.all()

def update_withdrawal_request(db: Session, withdrawal_id: str, update_data: WithdrawalRequestUpdate) -> Optional[WithdrawalRequest]:
    """Met à jour une demande de retrait"""
    db_withdrawal = db.query(WithdrawalRequest).filter(WithdrawalRequest.id == withdrawal_id).first()
    if not db_withdrawal:
        return None
    
    # Mettre à jour les champs
    db_withdrawal.status = update_data.status.value
    if update_data.refuse_reason:
        db_withdrawal.refuse_reason = update_data.refuse_reason
    
    if update_data.status.value in ["APPROUVE", "ACCOMPLI"]:
        db_withdrawal.processed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_withdrawal)
    return db_withdrawal

# CRUD pour les récompenses de parrainage
def create_referral_reward(db: Session, parrain_id: str, filleul_id: str, reward_cdf: float = 0.0, reward_usd: float = 0.0) -> ReferralReward:
    """Crée une récompense de parrainage"""
    db_reward = ReferralReward(
        parrain_id=parrain_id,
        filleul_id=filleul_id,
        reward_cdf=reward_cdf,
        reward_usd=reward_usd,
        done=False
    )
    
    db.add(db_reward)
    db.commit()
    db.refresh(db_reward)
    return db_reward

def get_referral_rewards(db: Session, parrain_id: str) -> List[ReferralReward]:
    """Récupère les récompenses de parrainage d'un utilisateur"""
    return db.query(ReferralReward).filter(ReferralReward.parrain_id == parrain_id).all()

def mark_referral_reward_done(db: Session, reward_id: str) -> Optional[ReferralReward]:
    """Marque une récompense de parrainage comme faite"""
    db_reward = db.query(ReferralReward).filter(ReferralReward.id == reward_id).first()
    if not db_reward:
        return None
    
    db_reward.done = True
    db_reward.processed_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_reward)
    return db_reward

# CRUD pour les annonces
def create_announcement(db: Session, announcement_data: AnnouncementCreate, admin_id: str) -> Announcement:
    """Crée une nouvelle annonce"""
    db_announcement = Announcement(
        admin_id=admin_id,
        text=announcement_data.text
    )
    
    db.add(db_announcement)
    db.commit()
    db.refresh(db_announcement)
    return db_announcement

def get_announcements(db: Session, limit: int = 10) -> List[Announcement]:
    """Récupère la liste des annonces"""
    return db.query(Announcement).order_by(Announcement.created_at.desc()).limit(limit).all()

def update_announcement(db: Session, announcement_id: str, update_data: AnnouncementUpdate) -> Optional[Announcement]:
    """Met à jour une annonce"""
    db_announcement = db.query(Announcement).filter(Announcement.id == announcement_id).first()
    if not db_announcement:
        return None
    
    db_announcement.text = update_data.text
    db_announcement.updated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(db_announcement)
    return db_announcement

def delete_announcement(db: Session, announcement_id: str) -> bool:
    """Supprime une annonce"""
    db_announcement = db.query(Announcement).filter(Announcement.id == announcement_id).first()
    if not db_announcement:
        return False
    
    db.delete(db_announcement)
    db.commit()
    return True

# CRUD pour la configuration système
def get_system_config(db: Session, key: str) -> Optional[SystemConfig]:
    """Récupère une configuration système"""
    return db.query(SystemConfig).filter(SystemConfig.key == key).first()

def update_system_config(db: Session, key: str, value: str, description: Optional[str] = None) -> SystemConfig:
    """Met à jour ou crée une configuration système"""
    db_config = get_system_config(db, key)
    
    if db_config:
        db_config.value = value
        if description:
            db_config.description = description
        db_config.updated_at = datetime.utcnow()
    else:
        db_config = SystemConfig(key=key, value=value, description=description)
        db.add(db_config)
    
    db.commit()
    db.refresh(db_config)
    return db_config

def get_all_system_configs(db: Session) -> List[SystemConfig]:
    """Récupère toutes les configurations système"""
    return db.query(SystemConfig).all()

# CRUD pour la configuration support
def get_support_config(db: Session) -> SupportConfig:
    """Récupère la configuration support"""
    config = db.query(SupportConfig).first()
    if not config:
        config = SupportConfig()
        db.add(config)
        db.commit()
        db.refresh(config)
    return config

def update_support_config(db: Session, update_data: Dict[str, str]) -> SupportConfig:
    """Met à jour la configuration support"""
    config = get_support_config(db)
    
    for key, value in update_data.items():
        if hasattr(config, key) and value is not None:
            setattr(config, key, value)
    
    config.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(config)
    return config

# Fonctions utilitaires
def get_user_statistics(db: Session, user_id: str) -> Dict[str, Any]:
    """Récupère les statistiques d'un utilisateur"""
    user = get_user_by_id(db, user_id)
    if not user:
        return {}
    
    # Nombre de transactions
    transaction_count = db.query(Transaction).filter(Transaction.user_id == user_id).count()
    
    # Nombre de filleuls
    referral_count = db.query(User).filter(User.referred_by == user_id).count()
    
    # Récompenses de parrainage
    rewards = get_referral_rewards(db, user_id)
    total_rewards_cdf = sum(r.reward_cdf for r in rewards if r.done)
    total_rewards_usd = sum(r.reward_usd for r in rewards if r.done)
    
    return {
        "transactions_count": transaction_count,
        "referral_count": referral_count,
        "total_referral_rewards_cdf": total_rewards_cdf,
        "total_referral_rewards_usd": total_rewards_usd,
        "wallets": {"cdf": user.wallets_cdf, "usd": user.wallets_usd},
        "levels": {"cdf": user.levels_cdf, "usd": user.levels_usd}
    }

def get_system_statistics(db: Session) -> Dict[str, Any]:
    """Récupère les statistiques du système"""
    total_users = db.query(User).count()
    approved_users = db.query(User).filter(User.approved == True).count()
    pending_users = db.query(User).filter(User.approved == False, User.rejected == False).count()
    rejected_users = db.query(User).filter(User.rejected == True).count()
    
    total_transactions = db.query(Transaction).count()
    total_withdrawals = db.query(WithdrawalRequest).count()
    pending_withdrawals = db.query(WithdrawalRequest).filter(WithdrawalRequest.status == "PENDING").count()
    
    # Total des soldes
    total_cdf = db.query(func.sum(User.wallets_cdf)).scalar() or 0
    total_usd = db.query(func.sum(User.wallets_usd)).scalar() or 0
    
    return {
        "users": {
            "total": total_users,
            "approved": approved_users,
            "pending": pending_users,
            "rejected": rejected_users
        },
        "transactions": {
            "total": total_transactions,
            "withdrawals": total_withdrawals,
            "pending_withdrawals": pending_withdrawals
        },
        "balances": {
            "total_cdf": total_cdf,
            "total_usd": total_usd
        }
    }
