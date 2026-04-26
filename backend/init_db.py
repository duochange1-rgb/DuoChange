#!/usr/bin/env python3
"""
Script d'initialisation de la base de données DuoChange
Exécutez ce script pour créer les tables et insérer les données initiales
"""

import sys
import os
from pathlib import Path

# Ajouter le répertoire courant au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent))

from database import init_database, create_tables, engine
from sqlalchemy import text

def reset_database():
    """Réinitialise complètement la base de données (DANGER!)"""
    print("ATTENTION: Ceci va supprimer toutes les données existantes!")
    confirm = input("Êtes-vous sûr de vouloir continuer? (oui/non): ")
    
    if confirm.lower() != "oui":
        print("Opération annulée.")
        return
    
    try:
        # Supprimer toutes les tables
        from database import Base
        Base.metadata.drop_all(bind=engine)
        print("Tables supprimées.")
        
        # Recréer les tables et initialiser
        init_database()
        print("Base de données réinitialisée avec succès!")
        
    except Exception as e:
        print(f"Erreur lors de la réinitialisation: {e}")

def check_database():
    """Vérifie l'état de la base de données"""
    from database import SessionLocal, User, Transaction, WithdrawalRequest
    
    db = SessionLocal()
    try:
        # Statistiques
        user_count = db.query(User).count()
        admin_count = db.query(User).filter(User.role == "admin").count()
        transaction_count = db.query(Transaction).count()
        withdrawal_count = db.query(WithdrawalRequest).count()
        
        print(f"=== État de la base de données ===")
        print(f"Utilisateurs totaux: {user_count}")
        print(f"Administrateurs: {admin_count}")
        print(f"Transactions: {transaction_count}")
        print(f"Demandes de retrait: {withdrawal_count}")
        
        # Vérifier l'admin par défaut
        admin = db.query(User).filter(User.email == "duo.change@drc.cd").first()
        if admin:
            print(f"Admin par défaut trouvé: {admin.first_name} {admin.last_name} ({admin.id})")
        else:
            print("ATTENTION: Admin par défaut non trouvé!")
            
    except Exception as e:
        print(f"Erreur lors de la vérification: {e}")
    finally:
        db.close()

def create_sample_data():
    """Crée des données de test pour le développement"""
    from database import SessionLocal, User, Transaction, generate_unique_referral_code
    
    db = SessionLocal()
    try:
        # Créer des utilisateurs de test
        test_users = [
            {
                "first_name": "Jean",
                "last_name": "Dupont",
                "email": "jean.dupont@test.com",
                "phone": "+243812345678",
                "password": "1234",
                "gender": "Masculin",
                "birth_date": "1985-05-15"
            },
            {
                "first_name": "Marie",
                "last_name": "Mbala",
                "email": "marie.mbala@test.com",
                "phone": "+243898765432",
                "password": "1234",
                "gender": "Féminin",
                "birth_date": "1990-08-22"
            },
            {
                "first_name": "Pierre",
                "last_name": "Mukendi",
                "email": "pierre.mukendi@test.com",
                "phone": "+243823456789",
                "password": "1234",
                "gender": "Masculin",
                "birth_date": "1988-03-10"
            }
        ]
        
        for user_data in test_users:
            # Vérifier si l'utilisateur existe déjà
            existing = db.query(User).filter(User.email == user_data["email"]).first()
            if not existing:
                user = User(
                    role="user",
                    approved=True,
                    rejected=False,
                    referral_code=generate_unique_referral_code(db),
                    wallets_cdf=50000.0,
                    wallets_usd=25.0,
                    base_cdf=50000.0,
                    base_usd=25.0,
                    **user_data
                )
                db.add(user)
                print(f"Utilisateur de test créé: {user.email}")
        
        db.commit()
        print("Données de test créées avec succès!")
        
    except Exception as e:
        print(f"Erreur lors de la création des données de test: {e}")
        db.rollback()
    finally:
        db.close()

def main():
    """Menu principal"""
    print("=== Script d'initialisation DuoChange ===")
    print("1. Initialiser la base de données")
    print("2. Réinitialiser la base de données (DANGER!)")
    print("3. Vérifier l'état de la base de données")
    print("4. Créer des données de test")
    print("5. Quitter")
    
    while True:
        choice = input("\nChoisissez une option (1-5): ").strip()
        
        if choice == "1":
            init_database()
        elif choice == "2":
            reset_database()
        elif choice == "3":
            check_database()
        elif choice == "4":
            create_sample_data()
        elif choice == "5":
            print("Au revoir!")
            break
        else:
            print("Option invalide. Veuillez choisir entre 1 et 5.")

if __name__ == "__main__":
    main()
