"""
Gestion du téléchargement des fichiers KYC
Upload sécurisé des images vers le dossier uploads/kyc/
"""

import os
import uuid
from datetime import datetime
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException
from PIL import Image
import aiofiles
from pathlib import Path

# Configuration des uploads
UPLOAD_DIR = Path("uploads")
KYC_DIR = UPLOAD_DIR / "kyc"

# Extensions autorisées
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp"}
# Taille maximale (5MB)
MAX_FILE_SIZE = 5 * 1024 * 1024
# Dimensions maximales (pour optimiser)
MAX_WIDTH = 1024
MAX_HEIGHT = 1024

def ensure_upload_dirs():
    """Crée les dossiers d'upload s'ils n'existent pas"""
    KYC_DIR.mkdir(parents=True, exist_ok=True)
    return KYC_DIR

def validate_file(file: UploadFile) -> Tuple[bool, str]:
    """Valide un fichier uploadé"""
    # Vérifier l'extension
    file_ext = Path(file.filename).suffix.lower()
    if file_ext not in ALLOWED_EXTENSIONS:
        return False, f"Extension non autorisée. Extensions autorisées: {', '.join(ALLOWED_EXTENSIONS)}"
    
    # Vérifier la taille
    if file.size > MAX_FILE_SIZE:
        return False, f"Fichier trop volumineux. Taille maximale: {MAX_FILE_SIZE // (1024*1024)}MB"
    
    return True, "Fichier valide"

def generate_filename(user_id: str, original_filename: str) -> str:
    """Génère un nom de fichier unique pour le KYC"""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_ext = Path(original_filename).suffix.lower()
    unique_id = str(uuid.uuid4())[:8]
    return f"kyc_{user_id}_{timestamp}_{unique_id}{file_ext}"

async def save_kyc_image(file: UploadFile, user_id: str) -> str:
    """
    Sauvegarde une image KYC et retourne le chemin relatif
    """
    # Valider le fichier
    is_valid, message = validate_file(file)
    if not is_valid:
        raise HTTPException(status_code=400, detail=message)
    
    # Créer les dossiers
    ensure_upload_dirs()
    
    # Générer le nom de fichier
    filename = generate_filename(user_id, file.filename)
    file_path = KYC_DIR / filename
    
    try:
        # Lire et optimiser l'image
        contents = await file.read()
        
        # Optimiser l'image si c'est une image
        optimized_contents = await optimize_image(contents, file_path.suffix)
        
        # Sauvegarder le fichier
        async with aiofiles.open(file_path, 'wb') as f:
            await f.write(optimized_contents)
        
        # Retourner le chemin relatif pour la base de données
        return str(file_path.relative_to(UPLOAD_DIR))
        
    except Exception as e:
        # Nettoyer en cas d'erreur
        if file_path.exists():
            file_path.unlink()
        raise HTTPException(status_code=500, detail=f"Erreur lors de la sauvegarde: {str(e)}")

async def optimize_image(contents: bytes, file_ext: str) -> bytes:
    """
    Optimise une image pour réduire la taille et les dimensions
    """
    try:
        # Ouvrir l'image avec PIL
        image = Image.open(io.BytesIO(contents))
        
        # Convertir en RGB si nécessaire (pour les images avec transparence)
        if image.mode in ('RGBA', 'LA', 'P'):
            background = Image.new('RGB', image.size, (255, 255, 255))
            if image.mode == 'P':
                image = image.convert('RGBA')
            background.paste(image, mask=image.split()[-1] if image.mode == 'RGBA' else None)
            image = background
        
        # Redimensionner si nécessaire
        width, height = image.size
        if width > MAX_WIDTH or height > MAX_HEIGHT:
            # Calculer les nouvelles dimensions en conservant le ratio
            ratio = min(MAX_WIDTH / width, MAX_HEIGHT / height)
            new_width = int(width * ratio)
            new_height = int(height * ratio)
            image = image.resize((new_width, new_height), Image.Resampling.LANCZOS)
        
        # Sauvegarder dans un buffer
        buffer = io.BytesIO()
        
        # Choisir le format de sortie
        if file_ext.lower() in ['.jpg', '.jpeg']:
            image.save(buffer, format='JPEG', quality=85, optimize=True)
        elif file_ext.lower() == '.png':
            image.save(buffer, format='PNG', optimize=True)
        elif file_ext.lower() == '.webp':
            image.save(buffer, format='WEBP', quality=85, optimize=True)
        else:
            # Format par défaut
            image.save(buffer, format='JPEG', quality=85, optimize=True)
        
        return buffer.getvalue()
        
    except Exception:
        # Si l'optimisation échoue, retourner l'original
        return contents

def delete_kyc_image(file_path: str) -> bool:
    """
    Supprime une image KYC
    """
    try:
        full_path = UPLOAD_DIR / file_path
        if full_path.exists() and full_path.is_file():
            full_path.unlink()
            return True
        return False
    except Exception:
        return False

def get_kyc_image_url(file_path: str) -> str:
    """
    Génère l'URL pour accéder à une image KYC
    """
    if not file_path:
        return None
    return f"/api/files/{file_path}"

def cleanup_old_kyc_images(days: int = 30) -> int:
    """
    Nettoie les anciennes images KYC (optionnel pour maintenance)
    """
    try:
        cutoff_date = datetime.now().timestamp() - (days * 24 * 3600)
        deleted_count = 0
        
        for file_path in KYC_DIR.glob("*"):
            if file_path.is_file() and file_path.stat().st_mtime < cutoff_date:
                file_path.unlink()
                deleted_count += 1
        
        return deleted_count
    except Exception:
        return 0

# Importer io pour les buffers
import io
