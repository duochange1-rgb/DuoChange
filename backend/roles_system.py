"""
Système de rôles et permissions pour DuoChange
Gestion des rôles admin/user avec permissions spécifiques
"""

from enum import Enum
from fastapi import HTTPException, Depends, status
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from database import get_db, User
from auth_server import get_current_user

# Enum des rôles
class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    MODERATOR = "moderator"  # Pour usage futur

# Enum des permissions
class Permission(str, Enum):
    # Permissions KYC
    VIEW_KYC_PENDING = "view_kyc_pending"
    APPROVE_KYC = "approve_kyc"
    REJECT_KYC = "reject_kyc"
    
    # Permissions soldes
    ADJUST_BALANCES = "adjust_balances"
    VIEW_ALL_BALANCES = "view_all_balances"
    
    # Permissions transactions
    VIEW_ALL_TRANSACTIONS = "view_all_transactions"
    APPROVE_WITHDRAWALS = "approve_withdrawals"
    
    # Permissions système
    MANAGE_ANNOUNCEMENTS = "manage_announcements"
    MANAGE_USERS = "manage_users"
    VIEW_STATISTICS = "view_statistics"
    
    # Permissions Mobile Money
    PROCESS_MOBILE_MONEY = "process_mobile_money"
    MANAGE_PAYMENT_METHODS = "manage_payment_methods"

# Mapping des rôles vers permissions
ROLE_PERMISSIONS = {
    UserRole.ADMIN: [
        # KYC
        Permission.VIEW_KYC_PENDING,
        Permission.APPROVE_KYC,
        Permission.REJECT_KYC,
        
        # Soldes
        Permission.ADJUST_BALANCES,
        Permission.VIEW_ALL_BALANCES,
        
        # Transactions
        Permission.VIEW_ALL_TRANSACTIONS,
        Permission.APPROVE_WITHDRAWALS,
        
        # Système
        Permission.MANAGE_ANNOUNCEMENTS,
        Permission.MANAGE_USERS,
        Permission.VIEW_STATISTICS,
        
        # Mobile Money
        Permission.PROCESS_MOBILE_MONEY,
        Permission.MANAGE_PAYMENT_METHODS,
    ],
    
    UserRole.USER: [
        # Les utilisateurs n'ont pas de permissions spéciales
        # Ils peuvent seulement gérer leur propre compte
    ],
    
    UserRole.MODERATOR: [
        # Les modérateurs peuvent voir et approuver KYC mais pas ajuster les soldes
        Permission.VIEW_KYC_PENDING,
        Permission.APPROVE_KYC,
        Permission.REJECT_KYC,
        Permission.VIEW_STATISTICS,
    ]
}

# Modèles Pydantic pour les rôles
class RoleResponse(BaseModel):
    role: str
    permissions: List[str]

class UserRoleUpdate(BaseModel):
    role: UserRole

class PermissionCheck(BaseModel):
    permission: Permission
    has_access: bool

# Fonctions utilitaires pour les rôles
def get_user_permissions(user: User) -> List[Permission]:
    """Récupère les permissions d'un utilisateur basées sur son rôle"""
    return ROLE_PERMISSIONS.get(user.role, [])

def has_permission(user: User, permission: Permission) -> bool:
    """Vérifie si un utilisateur a une permission spécifique"""
    user_permissions = get_user_permissions(user)
    return permission in user_permissions

def require_permission(permission: Permission):
    """Décorateur pour exiger une permission spécifique"""
    def permission_dependency(current_user: User = Depends(get_current_user)):
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Permission requise: {permission.value}"
            )
        return current_user
    return permission_dependency

# Dépendances pour les rôles spécifiques
def require_admin(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur est un administrateur"""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Accès administrateur requis"
        )
    return current_user

def require_kyc_manager(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur peut gérer les KYC"""
    if not has_permission(current_user, Permission.VIEW_KYC_PENDING):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission de gestion KYC requise"
        )
    return current_user

def require_balance_manager(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur peut ajuster les soldes"""
    if not has_permission(current_user, Permission.ADJUST_BALANCES):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission d'ajustement de soldes requise"
        )
    return current_user

def require_mobile_money_processor(current_user: User = Depends(get_current_user)) -> User:
    """Vérifie que l'utilisateur peut traiter les paiements Mobile Money"""
    if not has_permission(current_user, Permission.PROCESS_MOBILE_MONEY):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Permission de traitement Mobile Money requise"
        )
    return current_user

# Fonctions de gestion des rôles
def assign_role(user: User, new_role: UserRole, db: Session) -> User:
    """Assigne un nouveau rôle à un utilisateur"""
    user.role = new_role
    db.commit()
    db.refresh(user)
    return user

def get_all_users_with_roles(db: Session) -> List[User]:
    """Récupère tous les utilisateurs avec leurs rôles"""
    return db.query(User).all()

def get_users_by_role(role: UserRole, db: Session) -> List[User]:
    """Récupère tous les utilisateurs d'un rôle spécifique"""
    return db.query(User).filter(User.role == role).all()

# Validation des rôles
def validate_role_assignment(current_user: User, target_user: User, new_role: UserRole) -> bool:
    """Valide si l'utilisateur actuel peut assigner le rôle spécifié à l'utilisateur cible"""
    # Un admin peut assigner n'importe quel rôle sauf admin à un autre admin
    if current_user.role == UserRole.ADMIN:
        if target_user.role == UserRole.ADMIN and new_role != UserRole.ADMIN:
            # Un admin ne peut pas dégrader un autre admin
            return False
        return True
    
    # Les autres rôles ne peuvent pas assigner de rôles
    return False

# Middleware pour la vérification des permissions
class RoleMiddleware:
    """Middleware pour la vérification des rôles et permissions"""
    
    @staticmethod
    def check_permission(permission: Permission):
        """Vérifie si l'utilisateur a la permission requise"""
        def decorator(func):
            def wrapper(*args, **kwargs):
                # La vérification se fait via les dépendances FastAPI
                return func(*args, **kwargs)
            return wrapper
        return decorator
    
    @staticmethod
    def get_user_role_info(user: User) -> RoleResponse:
        """Retourne les informations de rôle d'un utilisateur"""
        permissions = get_user_permissions(user)
        return RoleResponse(
            role=user.role,
            permissions=[p.value for p in permissions]
        )

# Système de logs pour les actions sensibles
class RoleAuditLog:
    """Journalisation des actions sensibles liées aux rôles"""
    
    @staticmethod
    def log_role_change(admin_user: User, target_user: User, old_role: str, new_role: str):
        """Enregistre un changement de rôle"""
        # Implémenter la journalisation dans la base de données
        pass
    
    @staticmethod
    def log_permission_check(user: User, permission: Permission, result: bool):
        """Enregistre une vérification de permission"""
        # Implémenter la journalisation pour audit
        pass

# Constantes pour le système de rôles
class RoleConstants:
    """Constantes pour le système de rôles"""
    
    # Messages d'erreur
    INSUFFICIENT_PERMISSIONS = "Permissions insuffisantes pour cette action"
    ADMIN_REQUIRED = "Accès administrateur requis"
    ROLE_NOT_FOUND = "Rôle non trouvé"
    INVALID_ROLE_ASSIGNMENT = "Assignation de rôle invalide"
    
    # Noms de rôles pour l'affichage
    ROLE_DISPLAY_NAMES = {
        UserRole.ADMIN: "Administrateur",
        UserRole.USER: "Utilisateur",
        UserRole.MODERATOR: "Modérateur"
    }
    
    # Descriptions des permissions
    PERMISSION_DESCRIPTIONS = {
        Permission.VIEW_KYC_PENDING: "Voir les KYC en attente",
        Permission.APPROVE_KYC: "Approuver les KYC",
        Permission.REJECT_KYC: "Rejeter les KYC",
        Permission.ADJUST_BALANCES: "Ajuster les soldes",
        Permission.VIEW_ALL_BALANCES: "Voir tous les soldes",
        Permission.VIEW_ALL_TRANSACTIONS: "Voir toutes les transactions",
        Permission.APPROVE_WITHDRAWALS: "Approuver les retraits",
        Permission.MANAGE_ANNOUNCEMENTS: "Gérer les annonces",
        Permission.MANAGE_USERS: "Gérer les utilisateurs",
        Permission.VIEW_STATISTICS: "Voir les statistiques",
        Permission.PROCESS_MOBILE_MONEY: "Traiter les paiements Mobile Money",
        Permission.MANAGE_PAYMENT_METHODS: "Gérer les méthodes de paiement"
    }

# Export des fonctions et classes principales
__all__ = [
    'UserRole',
    'Permission',
    'ROLE_PERMISSIONS',
    'get_user_permissions',
    'has_permission',
    'require_permission',
    'require_admin',
    'require_kyc_manager',
    'require_balance_manager',
    'require_mobile_money_processor',
    'assign_role',
    'validate_role_assignment',
    'RoleMiddleware',
    'RoleAuditLog',
    'RoleConstants',
    'RoleResponse',
    'UserRoleUpdate',
    'PermissionCheck'
]
