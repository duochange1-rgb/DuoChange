"""
Configuration de l'application DuoChange
Charge les variables d'environnement depuis le fichier .env
"""

import os
from typing import Optional
from dotenv import load_dotenv

# Charger les variables d'environnement depuis le fichier .env
load_dotenv()

class Config:
    """Classe de configuration pour l'application"""
    
    # ===========================================
    # CONFIGURATION JWT ET SÉCURITÉ
    # ===========================================
    SECRET_KEY: str = os.getenv("SECRET_KEY", "votre-secret-key-par-defaut-a-changer")
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))
    REFRESH_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_MINUTES", "1440"))
    
    # ===========================================
    # CONFIGURATION BASE DE DONNÉES
    # ===========================================
    DATABASE_TYPE: str = os.getenv("DATABASE_TYPE", "sqlite")
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./duochange.db")
    
    # PostgreSQL
    POSTGRES_USER: Optional[str] = os.getenv("POSTGRES_USER")
    POSTGRES_PASSWORD: Optional[str] = os.getenv("POSTGRES_PASSWORD")
    POSTGRES_DB: Optional[str] = os.getenv("POSTGRES_DB")
    POSTGRES_HOST: Optional[str] = os.getenv("POSTGRES_HOST", "localhost")
    POSTGRES_PORT: int = int(os.getenv("POSTGRES_PORT", "5432"))
    
    # MySQL
    MYSQL_USER: Optional[str] = os.getenv("MYSQL_USER")
    MYSQL_PASSWORD: Optional[str] = os.getenv("MYSQL_PASSWORD")
    MYSQL_DB: Optional[str] = os.getenv("MYSQL_DB")
    MYSQL_HOST: Optional[str] = os.getenv("MYSQL_HOST", "localhost")
    MYSQL_PORT: int = int(os.getenv("MYSQL_PORT", "3306"))
    
    # ===========================================
    # CONFIGURATION SERVEUR
    # ===========================================
    HOST: str = os.getenv("HOST", "0.0.0.0")
    PORT: int = int(os.getenv("PORT", "8000"))
    DEBUG: bool = os.getenv("DEBUG", "false").lower() == "true"
    ENVIRONMENT: str = os.getenv("ENVIRONMENT", "development")
    
    # ===========================================
    # CONFIGURATION SUPPORT ET WHATSAPP
    # ===========================================
    WHATSAPP_SUPPORT_NUMBER: str = os.getenv("WHATSAPP_SUPPORT_NUMBER", "+243 900 000 001")
    WHATSAPP_GROUP_LINK: str = os.getenv("WHATSAPP_GROUP_LINK", "https://chat.whatsapp.com/duochange-demo")
    AGENTS_NUMBERS: str = os.getenv("AGENTS_NUMBERS", "+243 900 000 111, +243 900 000 112")
    SUPPORT_EMAIL: str = os.getenv("SUPPORT_EMAIL", "support@duochange.cd")
    
    # ===========================================
    # CONFIGURATION MOBILE MONEY
    # ===========================================
    ORANGE_MONEY_API_KEY: Optional[str] = os.getenv("ORANGE_MONEY_API_KEY")
    ORANGE_MONEY_API_SECRET: Optional[str] = os.getenv("ORANGE_MONEY_API_SECRET")
    AIRTEL_MONEY_API_KEY: Optional[str] = os.getenv("AIRTEL_MONEY_API_KEY")
    AIRTEL_MONEY_API_SECRET: Optional[str] = os.getenv("AIRTEL_MONEY_API_SECRET")
    M_PESA_API_KEY: Optional[str] = os.getenv("M_PESA_API_KEY")
    M_PESA_API_SECRET: Optional[str] = os.getenv("M_PESA_API_SECRET")
    
    # ===========================================
    # CONFIGURATION EMAIL
    # ===========================================
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: Optional[str] = os.getenv("SMTP_USER")
    SMTP_PASSWORD: Optional[str] = os.getenv("SMTP_PASSWORD")
    SMTP_TLS: bool = os.getenv("SMTP_TLS", "true").lower() == "true"
    EMAIL_FROM: str = os.getenv("EMAIL_FROM", "noreply@duochange.cd")
    EMAIL_FROM_NAME: str = os.getenv("EMAIL_FROM_NAME", "DuoChange")
    
    # ===========================================
    # CONFIGURATION FICHIERS ET UPLOADS
    # ===========================================
    MAX_FILE_SIZE: int = int(os.getenv("MAX_FILE_SIZE", "5242880"))  # 5MB
    UPLOAD_DIR: str = os.getenv("UPLOAD_DIR", "uploads")
    ALLOWED_EXTENSIONS: list = os.getenv("ALLOWED_EXTENSIONS", "jpg,jpeg,png,gif,bmp,webp").split(",")
    
    # ===========================================
    # CONFIGURATION TAUX ET FRAIS
    # ===========================================
    OFFICIAL_RATE: float = float(os.getenv("OFFICIAL_RATE", "2300"))
    WITHDRAWAL_FEE_RATE: float = float(os.getenv("WITHDRAWAL_FEE_RATE", "0.05"))
    EXCHANGE_FEE_RATE: float = float(os.getenv("EXCHANGE_FEE_RATE", "0.005"))
    MIN_CDF_FOR_CLICK: float = float(os.getenv("MIN_CDF_FOR_CLICK", "23000"))
    MIN_USD_FOR_CLICK: float = float(os.getenv("MIN_USD_FOR_CLICK", "10"))
    
    # ===========================================
    # CONFIGURATION ADMINISTRATEUR
    # ===========================================
    ADMIN_EMAIL: str = os.getenv("ADMIN_EMAIL", "duo.change@drc.cd")
    ADMIN_DEFAULT_PASSWORD: str = os.getenv("ADMIN_DEFAULT_PASSWORD", "743211")
    ADMIN_FIRST_NAME: str = os.getenv("ADMIN_FIRST_NAME", "Super")
    ADMIN_LAST_NAME: str = os.getenv("ADMIN_LAST_NAME", "Admin")
    
    # ===========================================
    # CONFIGURATION LOGGING
    # ===========================================
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_FILE: str = os.getenv("LOG_FILE", "logs/duochange.log")
    LOG_FORMAT: str = os.getenv("LOG_FORMAT", "%(asctime)s - %(name)s - %(levelname)s - %(message)s")
    
    # ===========================================
    # CONFIGURATION SÉCURITÉ
    # ===========================================
    ENABLE_CORS: bool = os.getenv("ENABLE_CORS", "true").lower() == "true"
    ALLOWED_ORIGINS: list = os.getenv("ALLOWED_ORIGINS", "http://localhost:3000,http://127.0.0.1:5500,http://localhost:5500,file://").split(",")
    ENABLE_HTTPS: bool = os.getenv("ENABLE_HTTPS", "false").lower() == "true"
    SSL_CERT_PATH: Optional[str] = os.getenv("SSL_CERT_PATH")
    SSL_KEY_PATH: Optional[str] = os.getenv("SSL_KEY_PATH")
    
    # ===========================================
    # CONFIGURATION MONITORING
    # ===========================================
    ENABLE_METRICS: bool = os.getenv("ENABLE_METRICS", "false").lower() == "true"
    METRICS_PORT: int = int(os.getenv("METRICS_PORT", "9090"))
    MONITORING_URL: Optional[str] = os.getenv("MONITORING_URL")
    
    # ===========================================
    # CONFIGURATION BACKUP
    # ===========================================
    ENABLE_AUTO_BACKUP: bool = os.getenv("ENABLE_AUTO_BACKUP", "false").lower() == "true"
    BACKUP_FREQUENCY: int = int(os.getenv("BACKUP_FREQUENCY", "24"))
    BACKUP_DIR: str = os.getenv("BACKUP_DIR", "backups")
    BACKUP_RETENTION_DAYS: int = int(os.getenv("BACKUP_RETENTION_DAYS", "30"))
    
    # ===========================================
    # CONFIGURATION DÉVELOPPEMENT
    # ===========================================
    AUTO_RELOAD: bool = os.getenv("AUTO_RELOAD", "true").lower() == "true"
    SHOW_SQL_QUERIES: bool = os.getenv("SHOW_SQL_QUERIES", "false").lower() == "true"
    ENABLE_PROFILING: bool = os.getenv("ENABLE_PROFILING", "false").lower() == "true"
    
    @classmethod
    def get_database_url(cls) -> str:
        """Génère l'URL de base de données selon le type"""
        if cls.DATABASE_TYPE.lower() == "postgresql":
            if all([cls.POSTGRES_USER, cls.POSTGRES_PASSWORD, cls.POSTGRES_DB, cls.POSTGRES_HOST]):
                return f"postgresql://{cls.POSTGRES_USER}:{cls.POSTGRES_PASSWORD}@{cls.POSTGRES_HOST}:{cls.POSTGRES_PORT}/{cls.POSTGRES_DB}"
        elif cls.DATABASE_TYPE.lower() == "mysql":
            if all([cls.MYSQL_USER, cls.MYSQL_PASSWORD, cls.MYSQL_DB, cls.MYSQL_HOST]):
                return f"mysql://{cls.MYSQL_USER}:{cls.MYSQL_PASSWORD}@{cls.MYSQL_HOST}:{cls.MYSQL_PORT}/{cls.MYSQL_DB}"
        
        # Par défaut, utiliser SQLite
        return cls.DATABASE_URL
    
    @classmethod
    def get_support_config(cls) -> dict:
        """Retourne la configuration du support"""
        return {
            "whatsapp_number": cls.WHATSAPP_SUPPORT_NUMBER,
            "whatsapp_group": cls.WHATSAPP_GROUP_LINK,
            "agents_numbers": cls.AGENTS_NUMBERS,
            "email": cls.SUPPORT_EMAIL
        }
    
    @classmethod
    def get_mobile_money_config(cls) -> dict:
        """Retourne la configuration Mobile Money"""
        return {
            "orange_money": {
                "api_key": cls.ORANGE_MONEY_API_KEY,
                "api_secret": cls.ORANGE_MONEY_API_SECRET
            },
            "airtel_money": {
                "api_key": cls.AIRTEL_MONEY_API_KEY,
                "api_secret": cls.AIRTEL_MONEY_API_SECRET
            },
            "m_pesa": {
                "api_key": cls.M_PESA_API_KEY,
                "api_secret": cls.M_PESA_API_SECRET
            }
        }
    
    @classmethod
    def get_email_config(cls) -> dict:
        """Retourne la configuration email"""
        return {
            "host": cls.SMTP_HOST,
            "port": cls.SMTP_PORT,
            "user": cls.SMTP_USER,
            "password": cls.SMTP_PASSWORD,
            "tls": cls.SMTP_TLS,
            "from_email": cls.EMAIL_FROM,
            "from_name": cls.EMAIL_FROM_NAME
        }
    
    @classmethod
    def validate_config(cls) -> list:
        """Valide la configuration et retourne les erreurs"""
        errors = []
        
        # Valider les clés secrètes
        if cls.SECRET_KEY == "votre-secret-key-par-defaut-a-changer":
            errors.append("SECRET_KEY doit être changé en production")
        
        # Valider la configuration base de données
        if cls.DATABASE_TYPE in ["postgresql", "mysql"]:
            if cls.DATABASE_TYPE == "postgresql":
                if not all([cls.POSTGRES_USER, cls.POSTGRES_PASSWORD, cls.POSTGRES_DB]):
                    errors.append("Configuration PostgreSQL incomplète")
            elif cls.DATABASE_TYPE == "mysql":
                if not all([cls.MYSQL_USER, cls.MYSQL_PASSWORD, cls.MYSQL_DB]):
                    errors.append("Configuration MySQL incomplète")
        
        # Valider la configuration email
        if cls.SMTP_USER and not cls.SMTP_PASSWORD:
            errors.append("SMTP_PASSWORD requis si SMTP_USER est défini")
        
        return errors

# Instance globale de configuration
config = Config()

# Validation au démarrage
if __name__ == "__main__":
    errors = config.validate_config()
    if errors:
        print("⚠️  Erreurs de configuration:")
        for error in errors:
            print(f"   - {error}")
    else:
        print("✅ Configuration valide")
