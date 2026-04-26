from sqlalchemy import create_engine, Column, String, Integer, Float, Boolean, DateTime, Text, ForeignKey, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker, relationship
from sqlalchemy.sql import func
from datetime import datetime
import uuid

Base = declarative_base()

# Configuration de la base de données
# Pour SQLite (développement)
DATABASE_URL = "sqlite:///./duochange.db"

# Pour PostgreSQL (production)
# DATABASE_URL = "postgresql://username:password@localhost/duochange"

engine = create_engine(DATABASE_URL, echo=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

class User(Base):
    __tablename__ = "users"
    
    id = Column(String(20), primary_key=True, default=lambda: f"DC-{str(uuid.uuid4())[:8].upper()}")
    role = Column(String(20), default="user", nullable=False)
    first_name = Column(String(100), nullable=False)
    last_name = Column(String(100), nullable=False)
    gender = Column(String(20), nullable=False)
    birth_date = Column(String(20), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(30), nullable=False)
    password = Column(String(255), nullable=False)
    
    # Statut KYC
    approved = Column(Boolean, default=False, nullable=False)
    rejected = Column(Boolean, default=False, nullable=False)
    rejection_reason = Column(Text, default="")
    kyc_image_data = Column(Text, default="")
    
    # Parrainage
    referral_code = Column(String(20), unique=True, nullable=True)
    referred_by = Column(String(20), ForeignKey("users.id"), nullable=True)
    referral_reward_done = Column(Boolean, default=False, nullable=False)
    
    # Soldes
    wallets_cdf = Column(Float, default=0.0, nullable=False)
    wallets_usd = Column(Float, default=0.0, nullable=False)
    base_cdf = Column(Float, default=0.0, nullable=False)
    base_usd = Column(Float, default=0.0, nullable=False)
    
    # Niveaux
    levels_cdf = Column(String(10), default="-", nullable=False)
    levels_usd = Column(String(10), default="-", nullable=False)
    
    # Clics d'investissement
    last_clicks_noon_date = Column(String(20), default="", nullable=False)
    last_clicks_evening_date = Column(String(20), default="", nullable=False)
    
    # Premier dépôt
    first_deposit_cdf = Column(Float, nullable=True)
    first_deposit_usd = Column(Float, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relations
    transactions_sent = relationship("Transaction", foreign_keys="Transaction.user_id", back_populates="user")
    transactions_received = relationship("Transaction", foreign_keys="Transaction.target_user_id", back_populates="target_user")
    withdrawal_requests = relationship("WithdrawalRequest", back_populates="user")
    referrals_made = relationship("User", foreign_keys="User.referred_by", back_populates="referrer")
    referrer = relationship("User", foreign_keys="User.referred_by", remote_side="User.id", back_populates="referrals_made")
    referral_rewards = relationship("ReferralReward", back_populates="filleul")
    announcements = relationship("Announcement", back_populates="admin")

class Transaction(Base):
    __tablename__ = "transactions"
    
    id = Column(String(30), primary_key=True, default=lambda: str(uuid.uuid4())[:30])
    user_id = Column(String(20), ForeignKey("users.id"), nullable=False, index=True)
    target_user_id = Column(String(20), ForeignKey("users.id"), nullable=True)
    
    transaction_type = Column(String(50), nullable=False)  # EXCHANGE, RETRAIT, DEPOSIT, CLICK_GAIN, etc.
    description = Column(Text, nullable=False)
    status = Column(String(20), default="OK", nullable=False)
    
    # Montants
    amount_cdf = Column(Float, default=0.0, nullable=False)
    amount_usd = Column(Float, default=0.0, nullable=False)
    fee_cdf = Column(Float, default=0.0, nullable=False)
    fee_usd = Column(Float, default=0.0, nullable=False)
    
    # Métadonnées
    currency = Column(String(10), nullable=True)  # Pour les retraits
    method = Column(String(50), nullable=True)  # Pour les retraits
    phone = Column(String(30), nullable=True)   # Pour les retraits
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    
    # Relations
    user = relationship("User", foreign_keys=[user_id], back_populates="transactions_sent")
    target_user = relationship("User", foreign_keys=[target_user_id], back_populates="transactions_received")

class WithdrawalRequest(Base):
    __tablename__ = "withdrawal_requests"
    
    id = Column(String(30), primary_key=True, default=lambda: str(uuid.uuid4())[:30])
    user_id = Column(String(20), ForeignKey("users.id"), nullable=False, index=True)
    
    currency = Column(String(10), nullable=False)  # CDF ou USD
    amount_gross = Column(Float, nullable=False)
    fee = Column(Float, nullable=False)
    net = Column(Float, nullable=False)
    
    method = Column(String(50), nullable=False)  # Orange Money, Airtel Money, M-Pesa
    phone = Column(String(30), nullable=False)
    
    status = Column(String(20), default="PENDING", nullable=False)  # PENDING, APPROUVE, REFUS_AUTO, ACCOMPLI
    refuse_reason = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    processed_at = Column(DateTime, nullable=True)
    
    # Relations
    user = relationship("User", back_populates="withdrawal_requests")

class ReferralReward(Base):
    __tablename__ = "referral_rewards"
    
    id = Column(String(30), primary_key=True, default=lambda: str(uuid.uuid4())[:30])
    parrain_id = Column(String(20), ForeignKey("users.id"), nullable=False, index=True)
    filleul_id = Column(String(20), ForeignKey("users.id"), nullable=False, index=True)
    
    reward_cdf = Column(Float, default=0.0, nullable=False)
    reward_usd = Column(Float, default=0.0, nullable=False)
    done = Column(Boolean, default=False, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    processed_at = Column(DateTime, nullable=True)
    
    # Relations
    parrain = relationship("User", foreign_keys=[parrain_id])
    filleul = relationship("User", foreign_keys=[filleul_id], back_populates="referral_rewards")

class Announcement(Base):
    __tablename__ = "announcements"
    
    id = Column(String(30), primary_key=True, default=lambda: str(uuid.uuid4())[:30])
    admin_id = Column(String(20), ForeignKey("users.id"), nullable=False, index=True)
    text = Column(Text, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)
    
    # Relations
    admin = relationship("User", back_populates="announcements")

class SystemConfig(Base):
    __tablename__ = "system_config"
    
    key = Column(String(50), primary_key=True, nullable=False)
    value = Column(Text, nullable=False)
    description = Column(Text, nullable=True)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

class SupportConfig(Base):
    __tablename__ = "support_config"
    
    id = Column(Integer, primary_key=True, autoincrement=True)
    whatsapp_number = Column(String(30), default="+243 900 000 001", nullable=False)
    whatsapp_group = Column(Text, default="https://chat.whatsapp.com/duochange-demo", nullable=False)
    agents_numbers = Column(Text, default="+243 900 000 111, +243 900 000 112", nullable=False)
    
    # Timestamps
    created_at = Column(DateTime, default=func.now(), nullable=False)
    updated_at = Column(DateTime, default=func.now(), onupdate=func.now(), nullable=False)

# Fonctions utilitaires
def generate_unique_referral_code(db_session):
    """Génère un code de parrainage unique"""
    while True:
        code = f"RF-{str(uuid.uuid4())[:8].upper()}"
        existing = db_session.query(User).filter(User.referral_code == code).first()
        if not existing:
            return code

def create_tables():
    """Crée toutes les tables de la base de données"""
    Base.metadata.create_all(bind=engine)
    print("Tables créées avec succès!")

def init_database():
    """Initialise la base de données avec les données de base"""
    db = SessionLocal()
    try:
        # Créer les tables
        create_tables()
        
        # Vérifier si l'admin existe déjà
        existing_admin = db.query(User).filter(User.email == "duo.change@drc.cd").first()
        if not existing_admin:
            # Créer l'admin par défaut
            admin = User(
                id="DC-84729156",
                role="admin",
                first_name="Super",
                last_name="Admin",
                gender="Masculin",
                birth_date="1990-01-01",
                email="duo.change@drc.cd",
                phone="+243000000000",
                password="743211",
                approved=True,
                rejected=False,
                referral_code="RF-ADMIN1",
                referral_reward_done=True,
                wallets_cdf=0.0,
                wallets_usd=0.0,
                base_cdf=0.0,
                base_usd=0.0,
                levels_cdf="-",
                levels_usd="-"
            )
            db.add(admin)
            
            # Créer la configuration système
            configs = [
                SystemConfig(key="official_rate", value="2300", description="Taux de change USD/CDF officiel"),
                SystemConfig(key="withdrawal_fee_rate", value="0.05", description="Taux de frais de retrait (5%)"),
                SystemConfig(key="exchange_fee_rate", value="0.005", description="Taux de frais de change (0.5%)"),
            ]
            
            for config in configs:
                db.add(config)
            
            # Créer la configuration support
            support_config = SupportConfig()
            db.add(support_config)
            
            # Créer l'annonce de bienvenue
            announcement = Announcement(
                admin_id=admin.id,
                text="Bienvenue sur DuoChange."
            )
            db.add(announcement)
            
            db.commit()
            print("Base de données initialisée avec succès!")
        else:
            print("Base de données déjà initialisée.")
            
    except Exception as e:
        print(f"Erreur lors de l'initialisation: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    init_database()
