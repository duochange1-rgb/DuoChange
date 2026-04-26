# DuoChange Backend API

Backend FastAPI pour la plateforme d'échange USD/CDF DuoChange.

## Installation

1. Créer un environnement virtuel :
```bash
python -m venv venv
source venv/bin/activate  # Sur Windows: venv\Scripts\activate
```

2. Installer les dépendances :
```bash
pip install -r requirements.txt
```

## Démarrage

Lancer le serveur :
```bash
python main.py
```

Ou avec uvicorn :
```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

## Endpoints API

### Authentification
- `POST /api/auth/login` - Connexion
- `POST /api/auth/register` - Inscription
- `GET /api/auth/me` - Informations utilisateur courant

### État de l'application
- `GET /api/state` - Obtenir l'état complet
- `POST /api/state` - Mettre à jour l'état

### Opérations
- `POST /api/exchange` - Échange de devises

## Structure des données

### User
```json
{
  "id": "DC-84729156",
  "role": "admin|user",
  "firstName": "John",
  "lastName": "Doe",
  "gender": "Masculin|Féminin",
  "birthDate": "1990-01-01",
  "email": "user@example.com",
  "phone": "+243000000000",
  "password": "1234",
  "approved": true,
  "rejected": false,
  "rejectionReason": "",
  "kycImageData": "",
  "referralCode": "RF-XXXXX",
  "referredBy": "",
  "referralRewardDone": false,
  "referralsReceived": [],
  "wallets": {"cdf": 0, "usd": 0},
  "base": {"cdf": 0, "usd": 0},
  "levels": {"cdf": "-", "usd": "-"},
  "lastClicks": {"noonDate": "", "eveningDate": ""},
  "transactions": [],
  "firstDepositCdf": null,
  "firstDepositUsd": null,
  "createdAt": "2023-01-01T00:00:00"
}
```

## Configuration CORS

Le serveur accepte les requêtes depuis :
- http://localhost:3000
- http://127.0.0.1:5500
- http://localhost:5500
- file://

## Intégration avec le frontend

1. Inclure `api_client.js` dans votre projet frontend
2. Remplacer les appels `localStorage` par les appels API
3. Utiliser le client API pour les opérations d'authentification et d'échange

## Sécurité

- Token simple basé sur l'ID utilisateur (à remplacer par JWT en production)
- Validation des entrées avec Pydantic
- CORS configuré pour le frontend

## Déploiement

En production, utilisez :
- Base de données (PostgreSQL, MySQL) au lieu du fichier JSON
- JWT pour l'authentification
- HTTPS obligatoire
- Variables d'environnement pour la configuration
