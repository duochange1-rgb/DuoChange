#!/usr/bin/env python3
"""
Script d'initialisation de la base de données avec authentification
Crée la base de données et l'admin avec mot de passe haché
"""

import sys
import os
from pathlib import Path

# Ajouter le répertoire courant au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent))

from database import init_database, create_tables, engine
from sqlalchemy import text
from passlib.context import CryptContext

def init_auth_database():
    """Initialise la base de données avec l'admin authentifié"""
    print("Initialisation de la base de données avec authentification...")
    
    # Créer les tables
    create_tables()
    
    # Configuration du hachage
    pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
    
    # Vérifier si l'admin existe déjà
    from database import SessionLocal, User
    
    db = SessionLocal()
    try:
        existing_admin = db.query(User).filter(User.email == "duo.change@drc.cd").first()
        if not existing_admin:
            # Hacher le mot de passe de l'admin
            hashed_password = pwd_context.hash("743211")
            
            # Créer l'admin par défaut avec mot de passe haché
            from database import User, SystemConfig, SupportConfig, Announcement
            import uuid
            from datetime import datetime
            
            admin = User(
                id="DC-84729156",
                role="admin",
                first_name="Super",
                last_name="Admin",
                gender="Masculin",
                birth_date="1990-01-01",
                email="duo.change@drc.cd",
                phone="+243000000000",
                password=hashed_password,  # Mot de passe haché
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
            print("Admin créé avec mot de passe haché.")
            print("Email: duo.change@drc.cd")
            print("Mot de passe: 743211")
        else:
            print("Base de données déjà initialisée.")
            
    except Exception as e:
        print(f"Erreur lors de l'initialisation: {e}")
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    init_auth_database()
