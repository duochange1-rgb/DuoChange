# DuoChange - Plateforme d'Échange USD/CDF

Plateforme d'échange de devises avec système d'investissement, KYC, et gestion des comptes utilisateurs.

## 🚀 Fonctionnalités

- **Authentification JWT** : Système sécurisé avec tokens
- **Système de rôles** : Admin, User, Moderator avec permissions granulaires
- **KYC** : Validation des identités avec upload d'images
- **Investissement par clic** : Gains de 2% à 5% selon les fenêtres temporelles
- **Gestion des soldes** : Ajustements manuels et paiements Mobile Money
- **Support Mobile Money** : Orange Money, Airtel Money, M-Pesa
- **Tableau de bord** : Interface complète pour utilisateurs et administrateurs

## 📋 Prérequis

- Python 3.8+
- Base de données (SQLite par défaut, PostgreSQL/MySQL optionnelles)
- Fichier `.env` avec les configurations

## 🛠️ Installation

### 1. Cloner le projet

```bash
git clone <repository-url>
cd DUOCHANGE
```

### 2. Configurer l'environnement

```bash
# Copier le fichier d'exemple
cp backend/.env.example backend/.env

# Éditer les configurations
nano backend/.env
```

### 3. Installer les dépendances

```bash
cd backend
pip install -r requirements.txt
```

### 4. Initialiser la base de données

```bash
python init_auth_db.py
```

### 5. Démarrer le serveur

```bash
python auth_server.py
```

L'API sera disponible sur `http://localhost:8000`

## 🔧 Configuration

### Variables d'environnement principales

```bash
# Sécurité
SECRET_KEY=votre-clé-secrète-très-longue
JWT_ALGORITHM=HS256

# Base de données
DATABASE_URL=sqlite:///./duochange.db
# Ou pour PostgreSQL:
# DATABASE_URL=postgresql://user:password@localhost:5432/duochange

# Serveur
HOST=0.0.0.0
PORT=8000
ENVIRONMENT=production

# Support
WHATSAPP_SUPPORT_NUMBER=+243 900 000 001
SUPPORT_EMAIL=support@duochange.cd
```

### Configuration complète

Voir `backend/.env` pour toutes les options disponibles.

## 🌐 Déploiement sur Render

### 1. Préparer le projet

Le projet est déjà configuré pour Render :

- ✅ `requirements.txt` complet
- ✅ `.gitignore` configuré
- ✅ Variables d'environnement supportées
- ✅ Support de `$PORT` pour Render

### 2. Créer le service sur Render

1. Connectez-vous à [Render](https://render.com)
2. Créez un nouveau **Web Service**
3. Connectez votre repository GitHub
4. Configurez les variables d'environnement :

```bash
# Variables Render obligatoires
SECRET_KEY=votre-clé-secrète-production
DATABASE_URL=postgresql://user:password@host:5432/db
ENVIRONMENT=production
PORT=10000  # Render assigne automatiquement

# Support
WHATSAPP_SUPPORT_NUMBER=+243 900 000 001
SUPPORT_EMAIL=support@duochange.cd
```

5. Définissez la commande de démarrage :

```bash
cd backend && python auth_server.py
```

6. Déployez !

### 3. Vérifier le déploiement

- L'API sera disponible sur `https://votre-app.onrender.com`
- Documentation : `https://votre-app.onrender.com/docs`
- Health check : `https://votre-app.onrender.com/`

## 📊 API Endpoints

### Authentification
- `POST /api/auth/login` - Connexion
- `POST /api/auth/register` - Inscription
- `POST /api/auth/refresh` - Rafraîchir token

### KYC (Admin)
- `GET /api/admin/kyc/pending` - Liste KYC en attente
- `POST /api/admin/kyc/approve` - Approuver KYC
- `POST /api/admin/kyc/reject` - Rejeter KYC

### Soldes (Admin)
- `POST /api/admin/balance/adjust` - Ajuster solde
- `POST /api/admin/mobile-money/process` - Traiter paiement Mobile Money
- `GET /api/admin/balance/all-users` - Voir tous les soldes

### Investissement
- `GET /api/click-invest/availability` - Disponibilité clic
- `POST /api/click-invest` - Effectuer clic
- `POST /api/invest` - Investissement (alternative)

## 🏗️ Architecture

```
DUOCHANGE/
├── backend/                 # API FastAPI
│   ├── auth_server.py      # Serveur principal
│   ├── config.py          # Configuration
│   ├── database.py        # Modèles SQLAlchemy
│   ├── crud.py           # Opérations CRUD
│   ├── models.py          # Modèles Pydantic
│   ├── roles_system.py    # Système de rôles
│   ├── admin_routes.py    # Routes admin KYC
│   ├── admin_balance_routes.py # Routes soldes
│   ├── file_handler.py    # Upload fichiers KYC
│   ├── click_invest_api.py # API clic-invest
│   └── requirements.txt   # Dépendances Python
├── app.js                # Frontend JavaScript
├── index.html            # Interface principale
├── .env                  # Configuration (non versionné)
├── .gitignore           # Fichiers ignorés par Git
└── README.md             # Documentation
```

## 🔐 Sécurité

- **JWT Tokens** : Authentification sécurisée avec expiration
- **Password Hashing** : Bcrypt pour les mots de passe
- **Role-Based Access** : Permissions granulaires par rôle
- **CORS** : Configuration des origines autorisées
- **File Validation** : Validation stricte des uploads KYC
- **SQL Injection Protection** : SQLAlchemy ORM

## 📱 Support Mobile Money

La plateforme supporte :

- **Orange Money** : API Orange RDC
- **Airtel Money** : API Airtel RDC  
- **M-Pesa** : API M-Pesa RDC

Configuration dans `.env` :

```bash
ORANGE_MONEY_API_KEY=votre_api_key
AIRTEL_MONEY_API_KEY=votre_api_key
M_PESA_API_KEY=votre_api_key
```

## 🧪 Tests

### Tests locaux

```bash
# Démarrer en mode développement
cd backend
python auth_server.py

# Tests API
curl http://localhost:8000/
```

### Tests de production

```bash
# Validation configuration
python config.py

# Tests base de données
python -c "from database import init_database; init_database()"
```

## 📝 Développement

### Ajouter une nouvelle route

1. Créer le modèle dans `models.py`
2. Ajouter les opérations CRUD dans `crud.py`
3. Créer la route dans `auth_server.py`
4. Ajouter les permissions si nécessaire

### Système de rôles

```python
from roles_system import require_admin, Permission

@app.post("/api/admin/new-route")
async def new_route(
    admin_user: User = Depends(require_admin)
):
    # Logique protégée
    pass
```

## 🚨 Dépannage

### Problèmes courants

1. **Base de données** : Vérifiez `DATABASE_URL`
2. **Permissions** : Configurez `SECRET_KEY`
3. **Uploads** : Vérifiez dossier `uploads/`
4. **CORS** : Configurez `ALLOWED_ORIGINS`

### Logs

```bash
# Voir les logs
tail -f logs/duochange.log

# Mode debug
DEBUG=true python auth_server.py
```

## 📈 Monitoring

### Métriques disponibles

- Health check : `GET /`
- Documentation : `GET /docs`
- Statistiques : `GET /api/stats` (admin)

## 🔄 Mises à jour

### v3.0.0
- Système de rôles complet
- Gestion des soldes admin
- Support Mobile Money
- Configuration par environnement
- Déploiement Ready

## 📞 Support

- **Email** : support@duochange.cd
- **WhatsApp** : +243 900 000 001
- **Documentation** : [API Docs](http://localhost:8000/docs)

## 📄 Licence

Ce projet est sous licence MIT. Voir le fichier `LICENSE` pour plus de détails.

---

**Développé avec ❤️ pour l'écosystème financier RDC**

- **Dépôts côté client** : la rubrique « Dépôts » n’existe plus. Les crédits sont saisis par **l’administrateur** (après preuve de paiement reçue hors ligne).
- **Identifiants compte** : nouveaux comptes reçoivent un ID du type `DC-` suivi de **8 chiffres aléatoires** (pas de numérotation `000001`, `000002`, etc.).
- **Parrainage** : le **code et le lien** sont **créés automatiquement à l’approbation** du compte (KYC). Le bonus **5 %** est versé au parrain sur le **premier crédit manuel** (ajustement des soldes par l’admin) du filleul, une seule fois. Rubrique **« Filleuls / Récompenses »** : liste des **ID filleuls** et des **montants reçus** (CDF / USD) par personne, plus totaux.
- **Retraits** : le **premier dépôt** par devise est le **montant du premier crédit manuel** (admin). Un retrait est **refusé automatiquement** si le solde sur cette devise n’est **pas strictement supérieur à deux fois** ce premier dépôt. Sinon le retrait est **exécuté tout de suite** : le **solde baisse du montant brut** ; les **5 % de frais** sont déduits **de ce brut** (le **net** vers le portable = 95 % du brut). L’admin ne voit plus de file d’attente pour les nouveaux retraits (historique en lecture seule), sauf d’anciennes entrées encore « PENDING ».
- **Back-office** : taux BCC, communiqués, **numéros agents / WhatsApp** modifiables, file KYC, **gestion des comptes** (volumes CDF/USD, suivi des « 1er dépôts ») et **historique des retraits**.

## Lancer

Ouvrez `index.html` dans le navigateur (ou serveur local `py -m http.server`).

## Compte admin de test

- Email : `admin@duochange.cd`
- Mot de passe : `1234`

## Notes

- Données en **localStorage** (démo). Pour un usage réel : backend, base de données, authentification solide, pièces jointes, audit des soldes, anti-fraude, etc.
