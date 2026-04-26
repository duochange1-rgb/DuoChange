// Client API amélioré avec gestion JWT et authentification
class DuoChangeAPI {
    constructor(baseURL = 'http://localhost:8000') {
        this.baseURL = baseURL;
        this.token = localStorage.getItem('auth_token') || null;
        this.refreshToken = localStorage.getItem('refresh_token') || null;
    }

    async request(endpoint, options = {}) {
        const url = `${this.baseURL}${endpoint}`;
        const config = {
            headers: {
                'Content-Type': 'application/json',
                ...options.headers
            },
            ...options
        };

        if (this.token) {
            config.headers['Authorization'] = `Bearer ${this.token}`;
        }

        try {
            const response = await fetch(url, config);
            const data = await response.json();

            if (!response.ok) {
                if (response.status === 401 && this.refreshToken) {
                    // Tentative de rafraîchir le token
                    const refreshed = await this.refreshTokenRequest();
                    if (refreshed) {
                        // Réessayer la requête originale
                        config.headers['Authorization'] = `Bearer ${this.token}`;
                        const retryResponse = await fetch(url, config);
                        const retryData = await retryResponse.json();
                        if (!retryResponse.ok) {
                            throw new Error(retryData.detail || 'Erreur API');
                        }
                        return retryData;
                    }
                }
                throw new Error(data.detail || 'Erreur API');
            }

            return data;
        } catch (error) {
            console.error('Erreur API:', error);
            throw error;
        }
    }

    async refreshTokenRequest() {
        try {
            const response = await fetch(`${this.baseURL}/api/auth/refresh`, {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                },
                body: JSON.stringify({
                    refresh_token: this.refreshToken
                })
            });

            if (response.ok) {
                const data = await response.json();
                this.token = data.access_token;
                localStorage.setItem('auth_token', this.token);
                return true;
            }
        } catch (error) {
            console.error('Erreur lors du rafraîchissement du token:', error);
        }

        // Si le rafraîchissement échoue, déconnecter l'utilisateur
        this.logout();
        return false;
    }

    // Authentification avec JWT
    async login(email, password) {
        const data = await this.request('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ email, password })
        });
        
        this.token = data.access_token;
        this.refreshToken = data.refresh_token;
        localStorage.setItem('auth_token', this.token);
        localStorage.setItem('refresh_token', this.refreshToken);
        
        return data;
    }

    async register(userData) {
        // Utiliser FormData pour l'upload de fichiers
        const formData = new FormData();
        
        // Ajouter les champs textuels
        formData.append('first_name', userData.firstName);
        formData.append('last_name', userData.lastName);
        formData.append('gender', userData.gender);
        formData.append('birth_date', userData.birthDate);
        formData.append('email', userData.email);
        formData.append('phone', userData.phone);
        formData.append('password', userData.password);
        
        if (userData.referredBy) {
            formData.append('referred_by', userData.referredBy);
        }
        
        // Ajouter le fichier KYC
        if (userData.kycImage) {
            formData.append('kyc_image', userData.kycImage);
        }
        
        try {
            const response = await fetch(`${this.baseURL}/api/auth/register`, {
                method: 'POST',
                body: formData,
                // Ne pas définir Content-Type, il sera défini automatiquement pour FormData
                headers: this.token ? { 'Authorization': `Bearer ${this.token}` } : {}
            });
            
            if (!response.ok) {
                const errorData = await response.json();
                throw new Error(errorData.detail || 'Erreur lors de l\'inscription');
            }
            
            return await response.json();
        } catch (error) {
            console.error('Erreur API:', error);
            throw error;
        }
    }

    async getCurrentUser() {
        return await this.request('/api/auth/me');
    }

    async logout() {
        try {
            await this.request('/api/auth/logout', { method: 'POST' });
        } catch (error) {
            console.error('Erreur lors de la déconnexion:', error);
        } finally {
            this.token = null;
            this.refreshToken = null;
            localStorage.removeItem('auth_token');
            localStorage.removeItem('refresh_token');
        }
    }

    // Utilitaire pour convertir les fichiers en base64
    fileToBase64(file) {
        return new Promise((resolve, reject) => {
            const reader = new FileReader();
            reader.readAsDataURL(file);
            reader.onload = () => resolve(reader.result);
            reader.onerror = error => reject(error);
        });
    }

    // Vérifier si l'utilisateur est authentifié
    isAuthenticated() {
        return !!this.token;
    }

    // Obtenir le token pour les requêtes
    getAuthToken() {
        return this.token;
    }
}

// Exporter l'instance API
const api = new DuoChangeAPI();

// Adapter les fonctions existantes pour utiliser l'API avec JWT
async function loadState() {
    try {
        if (api.isAuthenticated()) {
            const state = await api.getState();
            return state;
        } else {
            // Retourner un état vide si non authentifié
            return getInitialState();
        }
    } catch (error) {
        console.error('Erreur lors du chargement de l\'état:', error);
        // Fallback vers localStorage si l'API n'est pas disponible
        const raw = localStorage.getItem(STORAGE_KEY);
        return raw ? JSON.parse(raw) : getInitialState();
    }
}

async function saveState(state) {
    try {
        if (api.isAuthenticated()) {
            await api.updateState(state);
        } else {
            // Fallback vers localStorage si non authentifié
            localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
        }
    } catch (error) {
        console.error('Erreur lors de la sauvegarde de l\'état:', error);
        // Fallback vers localStorage si l'API n'est pas disponible
        localStorage.setItem(STORAGE_KEY, JSON.stringify(state));
    }
}

function getInitialState() {
    return {
        officialRate: 2300,
        users: [],
        sessionUserId: null,
        withdrawalRequests: [],
        adminViewUserId: null,
        support: {
            whatsappNumber: "+243 900 000 001",
            whatsappGroup: "https://chat.whatsapp.com/duochange-demo",
            agentsNumbers: "+243 900 000 111, +243 900 000 112",
        },
        announcements: [
            { id: uid(), text: "Bienvenue sur DuoChange.", createdAt: nowIso() },
        ],
    };
}

// Fonctions d'authentification globales
window.apiLogin = async function(email, password) {
    try {
        const result = await api.login(email, password);
        return result;
    } catch (error) {
        throw error;
    }
};

window.apiRegister = async function(formData) {
    try {
        const result = await api.register(formData);
        return result;
    } catch (error) {
        throw error;
    }
};

window.apiLogout = async function() {
    try {
        await api.logout();
        return true;
    } catch (error) {
        // Forcer la déconnexion locale même si l'API échoue
        api.logout();
        return true;
    }
};

window.getCurrentUser = async function() {
    try {
        if (api.isAuthenticated()) {
            return await api.getCurrentUser();
        }
        return null;
    } catch (error) {
        console.error('Erreur lors de la récupération de l\'utilisateur:', error);
        return null;
    }
};

// Fonctions pour le clic-investissement
window.getClickAvailability = async function() {
    try {
        if (!api.isAuthenticated()) {
            throw new Error("Non authentifié");
        }
        return await api.request('/api/click-invest/availability');
    } catch (error) {
        console.error('Erreur lors de la vérification de disponibilité:', error);
        throw error;
    }
};

window.performClickInvest = async function() {
    try {
        if (!api.isAuthenticated()) {
            throw new Error("Non authentifié");
        }
        return await api.request('/api/click-invest', {
            method: 'POST',
            body: JSON.stringify({})
        });
    } catch (error) {
        console.error('Erreur lors du clic-investissement:', error);
        throw error;
    }
};

window.getClickInvestStats = async function() {
    try {
        if (!api.isAuthenticated()) {
            throw new Error("Non authentifié");
        }
        return await api.request('/api/click-invest/stats');
    } catch (error) {
        console.error('Erreur lors de la récupération des statistiques:', error);
        throw error;
    }
};
