// Client API pour communiquer avec le backend FastAPI
class DuoChangeAPI {
    constructor(baseURL = 'http://localhost:8000') {
        this.baseURL = baseURL;
        this.token = localStorage.getItem('auth_token') || null;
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
                throw new Error(data.detail || 'Erreur API');
            }

            return data;
        } catch (error) {
            console.error('Erreur API:', error);
            throw error;
        }
    }

    // Authentification
    async login(email, password) {
        const data = await this.request('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ email, password })
        });
        
        this.token = data.token;
        localStorage.setItem('auth_token', this.token);
        
        return data;
    }

    async register(userData) {
        return await this.request('/api/auth/register', {
            method: 'POST',
            body: JSON.stringify(userData)
        });
    }

    async getCurrentUser() {
        return await this.request('/api/auth/me');
    }

    // État de l'application
    async getState() {
        return await this.request('/api/state');
    }

    async updateState(state) {
        return await this.request('/api/state', {
            method: 'POST',
            body: JSON.stringify(state)
        });
    }

    // Opérations
    async exchange(fromCurrency, toCurrency, amount) {
        return await this.request('/api/exchange', {
            method: 'POST',
            body: JSON.stringify({
                from_currency: fromCurrency,
                to_currency: toCurrency,
                amount: amount
            })
        });
    }

    // Logout
    logout() {
        this.token = null;
        localStorage.removeItem('auth_token');
    }
}

// Exporter l'instance API
const api = new DuoChangeAPI();

// Adapter les fonctions existantes pour utiliser l'API
async function loadState() {
    try {
        const state = await api.getState();
        return state;
    } catch (error) {
        console.error('Erreur lors du chargement de l\'état:', error);
        // Fallback vers localStorage si l'API n'est pas disponible
        const raw = localStorage.getItem(STORAGE_KEY);
        return raw ? JSON.parse(raw) : getInitialState();
    }
}

async function saveState(state) {
    try {
        await api.updateState(state);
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
