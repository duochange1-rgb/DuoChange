#!/usr/bin/env python3
"""
Script de démarrage pour le serveur DuoChange API
"""

import uvicorn
import os
import sys
from pathlib import Path

# Ajouter le répertoire courant au PYTHONPATH
sys.path.insert(0, str(Path(__file__).parent))

def main():
    print("Démarrage du serveur DuoChange API...")
    print("URL: http://localhost:8000")
    print("Documentation: http://localhost:8000/docs")
    print("Appuyez sur Ctrl+C pour arrêter le serveur")
    
    # Configuration du serveur
    config = uvicorn.Config(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,  # Recharge automatique en développement
        log_level="info"
    )
    
    # Démarrer le serveur
    server = uvicorn.Server(config)
    server.run()

if __name__ == "__main__":
    main()
