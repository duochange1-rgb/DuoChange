const API_URL = 'http://127.0.0.1:8000';
const STORAGE_KEY = "duochange_state_v1";

const CDF_LEVELS = [
  { level: "M1", threshold: 23000 },
  { level: "M2", threshold: 230000 },
  { level: "M3", threshold: 575000 },
  { level: "M4", threshold: 805000 },
  { level: "M5", threshold: 1150000 },
  { level: "M6", threshold: 1850000 },
  { level: "M7", threshold: 2760000 },
  { level: "M8", threshold: 3450000 },
  { level: "M9", threshold: 4150000 },
  { level: "M10", threshold: 5000000 },
];

const USD_LEVELS = [
  { level: "M1", threshold: 10 },
  { level: "M2", threshold: 100 },
  { level: "M3", threshold: 250 },
  { level: "M4", threshold: 350 },
  { level: "M5", threshold: 500 },
  { level: "M6", threshold: 804.35 },
  { level: "M7", threshold: 1200 },
  { level: "M8", threshold: 1500 },
  { level: "M9", threshold: 1804.35 },
  { level: "M10", threshold: 2173.91 },
];

const METHODS = ["Orange Money", "Airtel Money", "M-Pesa"];
const WITHDRAWAL_FEE_RATE = 0.05;
const EXCHANGE_FEE_RATE = 0.005; // 0,5% de frais de change

const appState = loadState();
migrateState(appState);

const authView = document.getElementById("auth-view");
const appView = document.getElementById("app-view");
const landingPage = document.getElementById("landing-page");
const authSection = document.getElementById("auth-section");

// Fonctions de navigation pour la landing page
window.showLogin = function() {
  landingPage.classList.add("hidden");
  authSection.classList.remove("hidden");
  renderAuth();
  setTimeout(() => showLoginForm(), 100);
};

window.showRegister = function() {
  landingPage.classList.add("hidden");
  authSection.classList.remove("hidden");
  renderAuth();
  setTimeout(() => showRegisterForm(), 100);
};

window.backToLanding = function() {
  landingPage.classList.remove("hidden");
  authSection.classList.add("hidden");
  appView.classList.add("hidden");
};

// Vérifier si l'utilisateur est déjà connecté
if (currentUser()) {
  landingPage.classList.add("hidden");
  authSection.classList.remove("hidden");
  render();
} else {
  landingPage.classList.remove("hidden");
  authSection.classList.add("hidden");
}

// Fonction générique pour les appels API
async function apiFetch(endpoint, method = 'GET', body = null) {
  const config = {
    method: method,
    headers: {
      'Content-Type': 'application/json',
    }
  };

  // Ajouter le token d'authentification si disponible
  const token = localStorage.getItem('auth_token');
  if (token) {
    config.headers['Authorization'] = `Bearer ${token}`;
  }

  // Ajouter le body pour les requêtes POST/PUT
  if (body && (method === 'POST' || method === 'PUT')) {
    config.body = JSON.stringify(body);
  }

  try {
    const response = await fetch(`${API_URL}${endpoint}`, config);
    
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
    }

    return await response.json();
  } catch (error) {
    console.error(`API Error (${method} ${endpoint}):`, error);
    throw error;
  }
}

async function loadState() {
  // Essayer de charger depuis l'API si authentifié
  const token = localStorage.getItem('auth_token');
  if (token) {
    try {
      const state = await apiFetch('/api/state');
      return state;
    } catch (error) {
      console.warn('Impossible de charger l\'état depuis l\'API, utilisation du localStorage:', error);
    }
  }

  // Fallback vers localStorage
  const raw = localStorage.getItem(STORAGE_KEY);
  if (raw) return JSON.parse(raw);

  // État initial par défaut
  const init = {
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

  init.users.push({
    id: "DC-84729156",
    role: "admin",
    firstName: "Super",
    lastName: "Admin",
    gender: "Masculin",
    birthDate: "1990-01-01",
    email: "duo.change@drc.cd",
    phone: "+243000000000",
    password: "743211",
    approved: true,
    rejected: false,
    rejectionReason: "",
    kycImageData: "",
    referralCode: "RF-ADMIN1",
    referredBy: "",
    referralRewardDone: true,
    referralsReceived: [],
    wallets: { cdf: 0, usd: 0 },
    base: { cdf: 0, usd: 0 },
    levels: { cdf: "-", usd: "-" },
    lastClicks: { noonDate: "", eveningDate: "" },
    transactions: [],
    createdAt: nowIso(),
  });
  localStorage.setItem(STORAGE_KEY, JSON.stringify(init));
  return init;
}

function migrateState(s) {
  if (!s) return;
  if (!Array.isArray(s.withdrawalRequests)) s.withdrawalRequests = [];
  if (s.adminViewUserId === undefined) s.adminViewUserId = null;
  
  // Mettre à jour l'admin existant avec les nouvelles coordonnées
  const adminUser = s.users.find(u => u.role === "admin");
  if (adminUser) {
    adminUser.email = "duo.change@drc.cd";
    adminUser.password = "743211";
  }
  
  s.users.forEach((u) => {
    if (u.firstDepositCdf === undefined) u.firstDepositCdf = null;
    if (u.firstDepositUsd === undefined) u.firstDepositUsd = null;
    if (!Array.isArray(u.referralsReceived)) u.referralsReceived = [];
    if (u.role === "admin" || u.rejected) return;
    if (!u.approved) u.referralCode = null;
    else if (!u.referralCode) u.referralCode = generateUniqueReferralCode();
  });
  s.users.forEach((u) => mergeParainRewardsFromTransactions(u));
  saveState();
}

async function saveState() {
  // Essayer de sauvegarder vers l'API si authentifié
  const token = localStorage.getItem('auth_token');
  if (token) {
    try {
      await apiFetch('/api/state', 'POST', appState);
      return; // Succès, ne pas continuer vers localStorage
    } catch (error) {
      console.warn('Impossible de sauvegarder l\'état vers l\'API, utilisation du localStorage:', error);
    }
  }

  // Fallback vers localStorage
  localStorage.setItem(STORAGE_KEY, JSON.stringify(appState));
}

function nowIso() {
  return new Date().toISOString();
}

function uid() {
  return Math.random().toString(36).slice(2, 10);
}

function generateUniqueReferralCode() {
  let code;
  for (let i = 0; i < 50; i += 1) {
    code = `RF-${uid().slice(0, 6).toUpperCase()}`;
    if (!appState.users.some((u) => u.referralCode === code)) return code;
  }
  return `RF-${uid().toUpperCase()}`;
}

function referralFullUrl(code) {
  if (!code) return "";
  const base = `${location.origin}${location.pathname}`.split("?")[0];
  return `${base}?ref=${encodeURIComponent(code)}`;
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function getFirstRegisteredDeposit(user, currency) {
  if (currency === "USD") {
    const v = user.firstDepositUsd;
    return typeof v === "number" && v > 0 ? v : null;
  }
  const v = user.firstDepositCdf;
  return typeof v === "number" && v > 0 ? v : null;
}

function canRequestWithdrawal(user, currency, amountGross) {
  if (amountGross <= 0) return { ok: false, msg: "Montant invalide." };
  const first = getFirstRegisteredDeposit(user, currency);
  if (first == null) {
    return {
      ok: false,
      msg: "Aucun premier depôt n'est enregistre sur cette devise. Un credit doit d'abord etre ajoute par l'administrateur apres preuve de paiement.",
    };
  }
  const balance = currency === "USD" ? user.wallets.usd : user.wallets.cdf;
  if (amountGross > balance) {
    return { ok: false, msg: "Solde insuffisant pour ce montant." };
  }
  const double = 2 * first;
  if (!(balance > double)) {
    const ccy = currency === "USD" ? "USD" : "CDF";
    return {
      ok: false,
      msg: `Retrait refusé : le solde ${ccy} doit être strictement supérieur à deux fois votre premier depôt (>${
        double.toFixed(currency === "USD" ? 2 : 0)
      } ${ccy}, premier depôt: ${first.toFixed(currency === "USD" ? 2 : 0)}). Solde actuel: ${balance.toFixed(
        currency === "USD" ? 2 : 0,
      )} ${ccy}.`,
    };
  }
  return { ok: true, msg: "", first, double, balance };
}

function applyReferralBonusOnFirstAdminCredit(user, dC, dU) {
  if (user.referralRewardDone) return;
  if (!user.referredBy) return;
  if (dC <= 0 && dU <= 0) return;
  const sponsor = appState.users.find((x) => x.id === user.referredBy);
  if (!sponsor) return;
  let addC = 0;
  let addU = 0;
  if (dC > 0) {
    addC = dC * 0.05;
    sponsor.wallets.cdf += addC;
    pushTx(sponsor, "BONUS_PARRAINAGE", `+5% sur le premier credit (CDF) de ${user.id}: +${addC.toFixed(0)} CDF`, "OK");
  }
  if (dU > 0) {
    addU = dU * 0.05;
    sponsor.wallets.usd += addU;
    pushTx(sponsor, "BONUS_PARRAINAGE", `+5% sur le premier credit (USD) de ${user.id}: +${addU.toFixed(2)} USD`, "OK");
  }
  if (addC > 0 || addU > 0) {
    addParainRewardFromFilleul(sponsor, user.id, addC, addU);
  }
  user.referralRewardDone = true;
  pushTx(
    user,
    "PARRAINAGE",
    `Bonus 5% du premier credit (manuel) verse au parrain ${user.referredBy}.`,
    "OK",
  );
  refreshUserLevels(sponsor);
}

function applyAdminWalletsToClient(target, newCdf, newUsd) {
  if (target.role === "admin") return;
  const oldC = target.wallets.cdf;
  const oldU = target.wallets.usd;
  const dC = newCdf - oldC;
  const dU = newUsd - oldU;
  if (dC < 0 || dU < 0) {
    if (!window.confirm("Diminuer un solde (manuel). Continuer ?")) return;
  }
  if (dC > 0 && (target.firstDepositCdf == null || target.firstDepositCdf === 0)) {
    target.firstDepositCdf = dC;
  }
  if (dU > 0 && (target.firstDepositUsd == null || target.firstDepositUsd === 0)) {
    target.firstDepositUsd = dU;
  }

  target.wallets.cdf = newCdf;
  target.wallets.usd = newUsd;
  refreshUserLevels(target);
  pushTx(
    target,
    "CREDIT_MANUEL",
    `Solde: CDF ${oldC} -> ${newCdf} | USD ${oldU} -> ${newUsd} (apres preuve de paiement)`,
    "OK",
  );
  applyReferralBonusOnFirstAdminCredit(target, dC, dU);
  saveState();
}

function fmt(n, currency) {
  const options = currency === "CDF"
    ? { style: "currency", currency: "CDF", maximumFractionDigits: 0 }
    : { style: "currency", currency: "USD" };
  return Number(n || 0).toLocaleString("fr-FR", options);
}

/** Identifiants non séquentiels (chiffres aléatoires), pour limiter l'énumération des comptes. */
function generateAccountId() {
  const taken = new Set(appState.users.map((u) => u.id));
  for (let i = 0; i < 250; i += 1) {
    const n = 10000000 + Math.floor(Math.random() * 90000000);
    const id = `DC-${n}`;
    if (!taken.has(id)) {
      taken.add(id);
      return id;
    }
  }
  for (let j = 0; j < 80; j += 1) {
    const digits = `${Date.now()}`.slice(-8) + `${Math.floor(Math.random() * 10)}`;
    const candidate = `DC-${digits}`;
    if (!taken.has(candidate)) return candidate;
  }
  return `DC-${Date.now()}${Math.floor(Math.random() * 100)}`;
}

function addParainRewardFromFilleul(sponsor, filleulId, rewardCdf, rewardUsd) {
  if (!sponsor || !filleulId) return;
  sponsor.referralsReceived = sponsor.referralsReceived || [];
  let row = sponsor.referralsReceived.find((r) => r.filleulId === filleulId);
  if (!row) {
    row = { filleulId, rewardCdf: 0, rewardUsd: 0 };
    sponsor.referralsReceived.push(row);
  }
  row.rewardCdf += Number(rewardCdf) || 0;
  row.rewardUsd += Number(rewardUsd) || 0;
}

/** Remplit les stats parrain depuis l'historique des transactions (une fois, si encore vide). */
function mergeParainRewardsFromTransactions(sponsor) {
  if (!sponsor) return;
  sponsor.referralsReceived = sponsor.referralsReceived || [];
  if (sponsor.referralsReceived.length > 0) return;
  const byId = new Map();
  for (const t of sponsor.transactions || []) {
    if (t.type !== "BONUS_PARRAINAGE") continue;
    const d = t.description || "";
    const mC = d.match(/premier credit \(CDF\) de (DC-\d+): \+([\d.]+)/);
    const mU = d.match(/premier credit \(USD\) de (DC-\d+): \+([\d.]+)/);
    if (mC) {
      const fid = mC[1];
      const amt = Number(mC[2]) || 0;
      const cur = byId.get(fid) || { filleulId: fid, rewardCdf: 0, rewardUsd: 0 };
      cur.rewardCdf += amt;
      byId.set(fid, cur);
    }
    if (mU) {
      const fid = mU[1];
      const amt = Number(mU[2]) || 0;
      const cur = byId.get(fid) || { filleulId: fid, rewardCdf: 0, rewardUsd: 0 };
      cur.rewardUsd += amt;
      byId.set(fid, cur);
    }
  }
  sponsor.referralsReceived = Array.from(byId.values());
}

function render() {
  const user = currentUser();
  if (!user) {
    renderAuth();
    return;
  }
  renderApp(user);
}

function currentUser() {
  return appState.users.find((u) => u.id === appState.sessionUserId) || null;
}

function renderAuth() {
  appView.classList.add("hidden");
  authView.classList.remove("hidden");

  const t = document.getElementById("auth-template");
  authView.innerHTML = "";
  authView.appendChild(t.content.cloneNode(true));

  const urlCode = new URLSearchParams(window.location.search).get("ref");
  if (urlCode) {
    const refInput = authView.querySelector('input[name="referralCode"]');
    if (refInput) refInput.value = urlCode;
  }

  authView.querySelector("#login-form").addEventListener("submit", onLogin);
  authView.querySelector("#register-form").addEventListener("submit", onRegister);
}

// Fonction pour afficher le formulaire d'inscription
window.showRegisterForm = function() {
  const loginForm = document.querySelector('.modern-auth:not(#register-form-container)');
  const registerForm = document.getElementById('register-form-container');
  
  if (loginForm) loginForm.style.display = 'none';
  if (registerForm) registerForm.style.display = 'block';
};

// Fonction pour afficher le formulaire de connexion
window.showLoginForm = function() {
  const loginForm = document.querySelector('.modern-auth:not(#register-form-container)');
  const registerForm = document.getElementById('register-form-container');
  
  if (loginForm) loginForm.style.display = 'block';
  if (registerForm) registerForm.style.display = 'none';
};

function onLogin(e) {
  e.preventDefault();
  const data = new FormData(e.target);
  const email = String(data.get("email")).toLowerCase().trim();
  const password = String(data.get("password"));

  // Afficher un message de chargement
  const submitBtn = e.target.querySelector('button[type="submit"]');
  const originalText = submitBtn.textContent;
  submitBtn.textContent = "Connexion en cours...";
  submitBtn.disabled = true;

  // Envoyer à l'API backend
  fetch(`${API_URL}/login`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      login: email,
      password: password
    })
  })
  .then(async response => {
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
    }
    return await response.json();
  })
  .then(response => {
    // Stocker le Token JWT renvoyé par le serveur
    if (response.token) {
      localStorage.setItem('auth_token', response.token);
    }
    if (response.access_token) {
      localStorage.setItem('auth_token', response.access_token);
    }
    if (response.refresh_token) {
      localStorage.setItem('refresh_token', response.refresh_token);
    }
    
    // Stocker l'utilisateur dans l'état local pour compatibilité
    if (response.user && response.user.id) {
      appState.sessionUserId = response.user.id;
      saveState();
    }
    
    // Appeler initApp() pour afficher le tableau de bord
    initApp();
  })
  .catch(error => {
    console.error('Erreur de connexion:', error);
    alert(`Erreur de connexion: ${error.message}`);
  })
  .finally(() => {
    submitBtn.textContent = originalText;
    submitBtn.disabled = false;
  });
}

function onRegister(e) {
  e.preventDefault();
  const f = new FormData(e.target);
  
  const pwd = String(f.get("password"));
  if (!/^\d{4,}$/.test(pwd)) return alert("Le mot de passe doit contenir au moins 4 chiffres.");

  const confirmPassword = String(f.get("confirmPassword"));
  if (pwd !== confirmPassword) return alert("Les mots de passe ne correspondent pas.");

  const file = f.get("kycImage");
  if (!(file instanceof File) || file.size === 0) return alert("Image KYC obligatoire.");

  // Créer FormData pour l'envoi multipart/form-data
  const formData = new FormData();
  
  // Ajouter les champs textuels
  formData.append('username', String(f.get("email")).toLowerCase().trim());
  formData.append('password', pwd);
  formData.append('phone', String(f.get("phone")).trim());
  formData.append('idType', String(f.get("idType")));
  formData.append('firstName', String(f.get("firstName")).trim());
  formData.append('lastName', String(f.get("lastName")).trim());
  formData.append('gender', String(f.get("gender")));
  formData.append('birthDate', String(f.get("birthDate")));
  
  // Ajouter le code de parrainage s'il existe
  const referralCode = String(f.get("referredBy") || "").trim().toUpperCase();
  if (referralCode) {
    formData.append('referralCode', referralCode);
  }
  
  // Ajouter le fichier image KYC
  formData.append('kyc_image', file);

  // Afficher un message de chargement
  const submitBtn = e.target.querySelector('button[type="submit"]');
  const originalText = submitBtn.textContent;
  submitBtn.textContent = "Inscription en cours...";
  submitBtn.disabled = true;

  // Envoyer la requête POST vers /register en multipart/form-data
  fetch(`${API_URL}/register`, {
    method: 'POST',
    // NE PAS définir Content-Type manuellement pour FormData
    // Le navigateur le définira automatiquement avec boundary
    body: formData
  })
  .then(async response => {
    if (!response.ok) {
      const errorData = await response.json().catch(() => ({}));
      throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
    }
    return await response.json();
  })
  .then(response => {
    // Le serveur confirme la création
    alert(`Compte créé avec succès! ID: ${response.id || response.userId || 'Nouveau compte'}. En attente d'approbation.`);
    
    // Réinitialiser le formulaire
    e.target.reset();
    
    // Rediriger vers l'écran de connexion
    showLoginForm();
  })
  .catch(error => {
    console.error('Erreur d\'inscription:', error);
    alert(`Erreur d'inscription: ${error.message}`);
  })
  .finally(() => {
    submitBtn.textContent = originalText;
    submitBtn.disabled = false;
  });
}

function renderApp(user) {
  authView.classList.add("hidden");
  appView.classList.remove("hidden");
  appView.innerHTML = `
    <div class="app-shell">
      <header class="app-topbar">
        <button type="button" class="nav-toggle" id="nav-toggle" aria-expanded="false" aria-label="Ouvrir le menu">
          <span></span><span></span><span></span>
        </button>
        <div class="app-topbar-center">
          <span class="app-topbar-brand">DuoChange</span>
        </div>
        <span class="pill app-topbar-id">${user.id}</span>
      </header>
      <div class="nav-overlay" id="nav-overlay" hidden></div>
      <aside class="nav-drawer card" id="nav-drawer" aria-hidden="true">
        <div class="nav-drawer-head">
          <h3>${user.firstName} ${user.lastName}</h3>
          <p class="muted" style="margin:0 0 8px;font-size:12px;">Menu — choisissez une rubrique</p>
        </div>
        <nav class="menu">
          <button type="button" data-tab="dashboard">Tableau de bord</button>
          <button type="button" data-tab="exchange">Exchange + Clic</button>
          <button type="button" data-tab="retrait">Retraits</button>
          <button type="button" data-tab="profile">Profil</button>
          <button type="button" data-tab="parrain">Filleuls / Recompenses</button>
          <button type="button" data-tab="contact">Support / Communique</button>
          ${user.role === "admin" ? '<button type="button" data-tab="admin">Back-office</button>' : ""}
        </nav>
        <button type="button" id="logout-btn" class="danger nav-logout">Deconnexion</button>
      </aside>
      <main id="tab-content" class="card app-main" role="main"></main>
    </div>
  `;

  const shell = appView.querySelector(".app-shell");
  const toggleBtn = appView.querySelector("#nav-toggle");
  const overlay = appView.querySelector("#nav-overlay");
  const drawer = appView.querySelector("#nav-drawer");

  const setNavOpen = (open) => {
    shell.classList.toggle("is-nav-open", open);
    toggleBtn.setAttribute("aria-expanded", open ? "true" : "false");
    toggleBtn.setAttribute("aria-label", open ? "Fermer le menu" : "Ouvrir le menu");
    drawer.setAttribute("aria-hidden", open ? "false" : "true");
    if (open) {
      overlay.removeAttribute("hidden");
      document.body.classList.add("nav-scroll-lock");
    } else {
      overlay.setAttribute("hidden", "");
      document.body.classList.remove("nav-scroll-lock");
    }
  };

  toggleBtn.addEventListener("click", () => setNavOpen(!shell.classList.contains("is-nav-open")));
  overlay.addEventListener("click", () => setNavOpen(false));

  appView.querySelectorAll(".menu button[data-tab]").forEach((btn) => {
    btn.addEventListener("click", () => {
      renderTab(user, btn.dataset.tab);
      setNavOpen(false);
    });
  });
  appView.querySelector("#logout-btn").addEventListener("click", () => {
    setNavOpen(false);
    appState.sessionUserId = null;
    saveState();
    document.body.classList.remove("nav-scroll-lock");
    render();
  });
  renderTab(user, "dashboard");
}

function recentTx(user, limit = 10) {
  return [...user.transactions].sort((a, b) => b.at.localeCompare(a.at)).slice(0, limit);
}

function renderTab(user, tab) {
  const box = appView.querySelector("#tab-content");
  if (tab === "dashboard") {
    refreshUserLevels(user);
    const txRows = recentTx(user).map((t) => `
      <tr><td>${new Date(t.at).toLocaleString("fr-FR")}</td><td>${t.type}</td><td>${t.description}</td><td>${t.status || "OK"}</td></tr>
    `).join("");
    
    box.innerHTML = `
      <div class="dashboard-welcome">
        <h2>Bonjour, ${user.firstName} !</h2>
        <p>Bienvenue sur votre tableau de bord</p>
      </div>
      
      <div class="wallet-cards">
        <div class="wallet-card usd-card">
          <div class="card-header">
            <h3>$${fmt(user.wallets.usd, "USD").replace('$', '').replace('USD', '')}</h3>
            <span class="change positive">+2.4%</span>
          </div>
          <p class="card-label">Solde disponible</p>
          <div class="mini-chart">
            <svg width="40" height="20" viewBox="0 0 40 20">
              <polyline points="0,15 10,12 20,8 30,10 40,5" fill="none" stroke="white" stroke-width="2"/>
            </svg>
          </div>
        </div>
        
        <div class="wallet-card cdf-card">
          <div class="card-header">
            <h3>${fmt(user.wallets.cdf, "CDF").replace('CDF', '').trim()} FC</h3>
            <span class="change negative">-0.8%</span>
          </div>
          <p class="card-label">Solde disponible</p>
          <div class="mini-chart">
            <svg width="40" height="20" viewBox="0 0 40 20">
              <polyline points="0,5 10,8 20,12 30,10 40,15" fill="none" stroke="white" stroke-width="2"/>
            </svg>
          </div>
        </div>
      </div>
      
      <div class="exchange-rate-section">
        <h3>Taux de change USD/CDF</h3>
        <div class="rate-display">
          <span class="rate-amount">${appState.officialRate} FC</span>
          <span class="rate-unit">pour 1 USD</span>
        </div>
        <div class="rate-chart">
          <canvas id="rateChart" width="300" height="150"></canvas>
        </div>
      </div>
      
      <div class="dashboard-grid">
        <div class="dashboard-card">
          <h3>Niveaux investissement</h3>
          <p>CDF: <b>${user.levels.cdf}</b> | Base: ${fmt(user.base.cdf, "CDF")}</p>
          <p>USD: <b>${user.levels.usd}</b> | Base: ${fmt(user.base.usd, "USD")}</p>
        </div>
        <div class="dashboard-card">
          <h3>Parrainage</h3>
          ${
  user.referralCode
    ? `<p class="status-ok">Lien actif (genere a l'approbation du compte)</p>
            <input readonly class="ref-input" value="${escapeHtml(referralFullUrl(user.referralCode))}" />
            <p><b>Code:</b> ${escapeHtml(user.referralCode)}</p>
            <small>Bonus: 5% du premier credit (ajoute manuellement par l'admin apres preuve) credite une fois au parrain.</small>`
    : '<p class="status-warn">Aucun lien tant que le compte n\'est pas approuve par l\'administrateur.</p>'
}
        </div>
      </div>
      
      <div class="investment-zone">
        <div class="zone-header">
          <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
            <polygon points="13 2 3 14 12 14 11 22 21 10 12 10 13 2"></polygon>
          </svg>
          <h3>Zone de Clic-Investissement</h3>
        </div>
        
        <div class="status-card">
          <div class="status-header">
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <circle cx="12" cy="12" r="10"></circle>
              <polyline points="12 6 12 12 16 14"></polyline>
            </svg>
            <h4>Statut actuel</h4>
          </div>
          <p>Attendez 12h00 pour la prochaine fenêtre</p>
          <div class="countdown" id="countdown">03:07:56</div>
          <p class="windows-info">Fenêtres : 12h00-12h59 et 18h00-18h59 (Gain 2% par clic)</p>
        </div>
        
        <div class="min-investment-card">
          <p>Investissement minimum requis :</p>
          <p class="min-amount">10 USD ou 23.000 FC</p>
        </div>
        
        <div class="action-buttons">
          <button class="btn-action btn-exchange" onclick="renderTab(currentUser(), 'exchange')">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <polyline points="23 4 23 10 17 10"></polyline>
              <polyline points="1 20 1 14 7 14"></polyline>
              <path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"></path>
            </svg>
            Échanger USD/CDF
          </button>
          <button class="btn-action btn-withdraw" onclick="renderTab(currentUser(), 'retrait')">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">
              <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"></path>
              <polyline points="7 10 12 15 17 10"></polyline>
              <line x1="12" y1="15" x2="12" y2="3"></line>
            </svg>
            Retrait
          </button>
        </div>
      </div>
      
      <h3>10 dernieres transactions</h3>
      <table>
        <thead><tr><th>Date</th><th>Type</th><th>Description</th><th>Statut</th></tr></thead>
        <tbody>${txRows || "<tr><td colspan='4'>Aucune transaction</td></tr>"}</tbody>
      </table>
    `;
    
    // Dessiner le graphique de taux de change
    setTimeout(() => drawRateChart(), 100);
    return;
  }

  if (tab === "retrait") {
    const mine = appState.withdrawalRequests.filter((w) => w.userId === user.id).slice().sort((a, b) => b.createdAt.localeCompare(a.createdAt));
    const rows = mine.map((w) => {
      const st = w.status || "PENDING";
      const stClass = st === "PENDING"
        ? "status-warn"
        : st === "ACCOMPLI" || st === "APPROUVE"
          ? "status-ok"
          : "status-bad";
      return `<tr>
        <td>${new Date(w.createdAt).toLocaleString("fr-FR")}</td>
        <td>${w.currency}</td>
        <td>${w.amountGross}</td>
        <td>-${(w.fee || 0).toFixed(2)}</td>
        <td>${(w.net || 0).toFixed(2)}</td>
        <td>${w.method}</td>
        <td>${w.phone || ""}</td>
        <td><span class="${stClass}">${st}</span>${w.refuseReason ? `<br/><small class="muted">${escapeHtml(w.refuseReason)}</small>` : ""}</td>
      </tr>`;
    }).join("");

    const fdC = getFirstRegisteredDeposit(user, "CDF");
    const fdU = getFirstRegisteredDeposit(user, "USD");

    box.innerHTML = `
      <h2>Retrait vers le portefeuille enregistre</h2>
      <p class="notice">Les fonds sont envoyes sur le <b>numero de telephone + portefeuille mobile</b> de votre fiche: <b>${escapeHtml(user.phone)}</b></p>
      <p class="muted">
        <b>Regle:</b> un retrait est <b>refuse automatiquement</b> si votre solde sur la devise choisie n'est pas
        <b>strictement supérieur à deux fois votre premier depôt</b> enregistré sur cette devise (premier credit manuel par l'admin).
        Si la regle est respectee, le <b>solde diminue tout de suite</b> du <b>montant brut</b> demande; les <b>${WITHDRAWAL_FEE_RATE * 100}%</b> de frais sont prélevés sur ce brut (montant net vers le portable = brut &times; ${(1 - WITHDRAWAL_FEE_RATE).toFixed(2)}).
      </p>
      <p class="muted">
        Premier depôt enregistré — CDF: <b>${fdC != null ? fmt(fdC, "CDF") : "—"}</b>
        &nbsp;|&nbsp; USD: <b>${fdU != null ? fmt(fdU, "USD") : "—"}</b>
        &nbsp;|&nbsp; Seuils 2&times;: CDF <b>${fdC != null ? fmt(2 * fdC, "CDF") : "—"}</b>, USD <b>${
  fdU != null ? (2 * fdU).toFixed(2) + " USD" : "—"
}</b> (votre solde doit etre <b>au-dessus</b> de ce seuil pour retirer).
      </p>
      <form id="withdraw-form" class="grid-2">
        <label>Devise
          <select name="currency" required>
            <option value="CDF">CDF</option>
            <option value="USD">USD</option>
          </select>
        </label>
        <label>Montant brut (debit de votre compte) <input type="number" min="0.01" step="0.01" name="amount" required /></label>
        <label>Methode
          <select name="method" required onchange="updateWithdrawPhoneFields()">${METHODS.map((m) => `<option value="${m}">${m}</option>`).join("")}</select>
        </label>
        <label>Numero de retrait pour cette methode
          <input type="tel" name="withdrawPhone" placeholder="Entrez le numero pour ce retrait" required />
        </label>
        <div>
          <p id="w-preview" class="muted">Frais et net seront indiques ici.</p>
          <button type="submit" class="accent">Valider le retrait (si les conditions sont remplies)</button>
        </div>
      </form>
      <h3>Historique des retraits</h3>
      <table>
        <thead>
          <tr>
            <th>Date</th><th>Devise</th><th>Brut</th><th>Frais</th><th>Net vers portable</th><th>Methode</th><th>Telephone</th><th>Statut</th>
          </tr>
        </thead>
        <tbody>${rows || "<tr><td colspan='8'>Aucune demande</td></tr>"}</tbody>
      </table>
    `;
    const form = box.querySelector("#withdraw-form");
    const amt = form.querySelector('input[name="amount"]');
    const cur = form.querySelector('select[name="currency"]');
    const preview = box.querySelector("#w-preview");
    const updatePrev = () => {
      const g = Number(amt.value) || 0;
      if (g <= 0) {
        preview.textContent = "Saisir un montant.";
        return;
      }
      const fee = g * WITHDRAWAL_FEE_RATE;
      const net = g * (1 - WITHDRAWAL_FEE_RATE);
      preview.textContent = `Frais (${WITHDRAWAL_FEE_RATE * 100}%): ${fee.toFixed(2)} | Net remis sur le portable: ${net.toFixed(2)} ${cur.value}`;
    };
    amt.addEventListener("input", updatePrev);
    cur.addEventListener("change", updatePrev);
    updatePrev();
    window.updateWithdrawPhoneFields = function() {
      const methodSelect = box.querySelector('select[name="method"]');
      const phoneInput = box.querySelector('input[name="withdrawPhone"]');
      if (methodSelect && phoneInput) {
        const method = methodSelect.value;
        phoneInput.placeholder = `Entrez votre numero ${method}`;
      }
    };
    
    form.addEventListener("submit", (e) => {
      e.preventDefault();
      const f = new FormData(form);
      const currency = String(f.get("currency"));
      const amountGross = Number(f.get("amount"));
      const method = String(f.get("method"));
      const withdrawPhone = String(f.get("withdrawPhone")).trim();
      
      if (!withdrawPhone) {
        return alert("Veuillez entrer un numero de retrait valide.");
      }
      
      const fee = amountGross * WITHDRAWAL_FEE_RATE;
      const net = amountGross * (1 - WITHDRAWAL_FEE_RATE);
      const chk = canRequestWithdrawal(user, currency, amountGross);
      if (!chk.ok) {
        const req = {
          id: uid(),
          userId: user.id,
          currency,
          amountGross,
          fee,
          net,
          method,
          phone: withdrawPhone,
          status: "REFUS_AUTO",
          createdAt: nowIso(),
          refuseReason: chk.msg,
        };
        appState.withdrawalRequests.push(req);
        pushTx(user, "RETRAIT_REFUS", `Retrait refuse automatiquement: ${chk.msg}`, "REFUS");
        saveState();
        renderTab(user, "retrait");
        return alert(chk.msg);
      }
      const key = currency === "USD" ? "usd" : "cdf";
      user.wallets[key] -= amountGross;
      refreshUserLevels(user);
      const req = {
        id: uid(),
        userId: user.id,
        currency,
        amountGross,
        fee,
        net,
        method,
        phone: withdrawPhone,
        status: "ACCOMPLI",
        createdAt: nowIso(),
        processedAt: nowIso(),
      };
      appState.withdrawalRequests.push(req);
      pushTx(
        user,
        "RETRAIT",
        `Retrait effectue: -${amountGross} ${currency} sur le compte. Frais ${(fee).toFixed(2)} ${currency} (5%), net ${net.toFixed(2)} ${currency} vers ${withdrawPhone} / ${method}.`,
        "ACCOMPLI",
      );
      saveState();
      renderTab(user, "retrait");
      alert(
        `Retrait accepte. Votre solde a ete reduit de ${amountGross} ${currency} (dont ${(fee).toFixed(2)} de frais de ${WITHDRAWAL_FEE_RATE * 100}%). Net envoye sur le portable: ${net.toFixed(2)} ${currency}.`,
      );
    });
    
    // Initialiser le placeholder
    updateWithdrawPhoneFields();
    return;
  }

  if (tab === "exchange") {
    refreshUserLevels(user);
    // Rendre la fonction async pour l'appel API
    renderExchangeTab(user, box);
    return;
  }
}

async function renderExchangeTab(user, box) {
  const clickState = await getClickAvailability(user);
  box.innerHTML = `
      <h2>Echange de devises + Zone Clic-Investissement</h2>
      <div class="grid-2">
        <div class="card">
          <h3>Conversion USD/CDF</h3>
          <form id="ex-form">
            <label>De
              <select name="from">
                <option value="USD">USD</option>
                <option value="CDF">CDF</option>
              </select>
            </label>
            <label>Montant <input type="number" min="0.01" step="0.01" name="amount" required /></label>
            <button type="submit">Convertir</button>
          </form>
          <small>Taux applique: 1 USD = ${appState.officialRate} CDF</small>
        </div>
        <div class="card">
          <h3>CHANGER LA MONNAIE (clic)</h3>
          <p class="${clickState.active ? "status-ok" : "status-warn"}">${clickState.message}</p>
          <p>Niveau CDF: ${user.levels.cdf} | Gain potentiel: ${fmt(calcGain(user, "CDF", clickState.percent), "CDF")}</p>
          <p>Niveau USD: ${user.levels.usd} | Gain potentiel: ${fmt(calcGain(user, "USD", clickState.percent), "USD")}</p>
          <button id="click-btn" class="${clickState.active ? "ok" : "secondary"}" ${clickState.active ? "" : "disabled"}>
            ${clickState.active ? `Cliquer (+${clickState.percent}%)` : "Pas d'acces"}
          </button>
          <p class="muted">Fenetre: 12:00-12:59 (+2%) et 18:00-18:59 (+5%).</p>
        </div>
      </div>
    `;

    box.querySelector("#ex-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      const from = String(f.get("from"));
      const amount = Number(f.get("amount"));
      if (amount <= 0) return alert("Montant invalide.");
      const fee = amount * EXCHANGE_FEE_RATE;
      const netAmount = amount - fee;
      if (from === "USD") {
        if (user.wallets.usd < amount) return alert("Solde USD insuffisant.");
        user.wallets.usd -= amount;
        const received = netAmount * appState.officialRate;
        user.wallets.cdf += received;
        pushTx(user, "EXCHANGE", `${amount} USD -> ${received.toFixed(2)} CDF (frais: ${fee.toFixed(2)} USD = ${(EXCHANGE_FEE_RATE * 100).toFixed(1)}%)`, "OK");
        alert(`Echange effectue: ${amount} USD -> ${received.toFixed(2)} CDF\nFrais de change: ${fee.toFixed(2)} USD (${(EXCHANGE_FEE_RATE * 100).toFixed(1)}%)\nNet recu: ${received.toFixed(2)} CDF`);
      } else {
        if (user.wallets.cdf < amount) return alert("Solde CDF insuffisant.");
        user.wallets.cdf -= amount;
        const usd = netAmount / appState.officialRate;
        user.wallets.usd += usd;
        pushTx(user, "EXCHANGE", `${amount} CDF -> ${usd.toFixed(2)} USD (frais: ${fee.toFixed(2)} CDF = ${(EXCHANGE_FEE_RATE * 100).toFixed(1)}%)`, "OK");
        alert(`Echange effectue: ${amount} CDF -> ${usd.toFixed(2)} USD\nFrais de change: ${fee.toFixed(2)} CDF (${(EXCHANGE_FEE_RATE * 100).toFixed(1)}%)\nNet recu: ${usd.toFixed(2)} USD`);
      }
      refreshUserLevels(user);
      saveState();
      renderTab(user, "dashboard");
    });

    box.querySelector("#click-btn").addEventListener("click", async () => {
      if (!clickState.active) return;
      
      // Désactiver le bouton pendant le traitement
      const clickBtn = box.querySelector("#click-btn");
      const originalText = clickBtn.textContent;
      clickBtn.textContent = "Traitement...";
      clickBtn.disabled = true;
      
      try {
        // Faire un appel POST vers /invest (le backend calcule le gain)
        const response = await fetch(`${API_URL}/invest`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            'Authorization': `Bearer ${localStorage.getItem('auth_token')}`
          },
          body: JSON.stringify({})
        });
        
        if (!response.ok) {
          const errorData = await response.json().catch(() => ({}));
          throw new Error(errorData.detail || `HTTP ${response.status}: ${response.statusText}`);
        }
        
        const result = await response.json();
        
        // Mettre à jour l'affichage (UI) uniquement après avoir reçu la réponse du serveur
        if (result.success && result.new_balance) {
          // Mettre à jour l'utilisateur local avec les nouvelles données du serveur
          const userIndex = appState.users.findIndex(u => u.id === user.id);
          if (userIndex !== -1) {
            // Mettre à jour les soldes et le décompte depuis la réponse du serveur
            appState.users[userIndex].wallets.cdf = result.new_balance.cdf;
            appState.users[userIndex].wallets.usd = result.new_balance.usd;
            
            // Mettre à jour le décompte pour le prochain clic
            if (result.next_click_date) {
              const today = new Date().toISOString().slice(0, 10);
              if (clickState.windowKey === "noonDate") {
                appState.users[userIndex].lastClicks.noonDate = today;
              } else if (clickState.windowKey === "eveningDate") {
                appState.users[userIndex].lastClicks.eveningDate = today;
              }
            }
            
            // Afficher le message de succès avec les gains du serveur
            alert(`Gain appliqué avec succès!\nCDF: +${result.gain_cdf || 0}\nUSD: +${result.gain_usd || 0}\nNouveau solde CDF: ${result.new_balance.cdf}\nNouveau solde USD: ${result.new_balance.usd}`);
            
            // Rafraîchir l'affichage
            renderTab(appState.users[userIndex], "dashboard");
          }
        } else {
          alert("Erreur lors du clic-investissement: " + (result.message || "Réponse invalide"));
        }
      } catch (error) {
        console.error('Erreur lors du clic-investissement:', error);
        alert(`Erreur: ${error.message}`);
      } finally {
        // Réactiver le bouton
        clickBtn.textContent = originalText;
        clickBtn.disabled = false;
      }
    });
    return;
  }

  if (tab === "profile") {
    box.innerHTML = `
      <h2>Profil</h2>
      <div class="grid-2">
        <div>
          <p><b>Nom:</b> ${user.firstName} ${user.lastName}</p>
          <p><b>Email:</b> ${user.email}</p>
          <p><b>Telephone:</b> ${user.phone}</p>
          <p><b>ID:</b> ${user.id}</p>
          <p>
            <b>Code / lien de parrainage:</b>
            ${
  user.referralCode
    ? `${escapeHtml(user.referralCode)} &mdash; <a href="${escapeHtml(referralFullUrl(user.referralCode))}" target="_blank" rel="noopener">Lien</a>`
    : "<span class=\"status-warn\">Actif seulement apres approbation KYC (genere par l'administrateur).</span>"
}
          </p>
          ${user.referredBy ? `<p><b>Parrain (ID):</b> ${user.referredBy}</p>` : ""}
        </div>
        <div>
          <h3>Changer mot de passe</h3>
          <form id="pwd-form">
            <label>Nouveau mot de passe (4+ chiffres)
              <input name="newPwd" type="password" pattern="\\d{4,}" required />
            </label>
            <button type="submit">Mettre a jour</button>
          </form>
        </div>
      </div>
    `;
    box.querySelector("#pwd-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const p = String(new FormData(e.target).get("newPwd"));
      if (!/^\d{4,}$/.test(p)) return alert("Format invalide.");
      user.password = p;
      saveState();
      alert("Mot de passe mis a jour.");
      e.target.reset();
    });
    return;
  }

  if (tab === "parrain") {
    const filleuls = appState.users.filter(
      (u) => u.role === "user" && u.referredBy === user.id,
    );
    const stats = user.referralsReceived || [];
    const rows = filleuls.map((f) => {
      const st = stats.find((r) => r.filleulId === f.id);
      const rc = st ? Number(st.rewardCdf) || 0 : 0;
      const ru = st ? Number(st.rewardUsd) || 0 : 0;
      const stLabel = f.rejected ? "Rejete" : f.approved ? "Actif" : "En attente KYC";
      return `<tr>
        <td><b>${escapeHtml(f.id)}</b></td>
        <td>${escapeHtml(f.firstName)} ${escapeHtml(f.lastName)}</td>
        <td>${stLabel}</td>
        <td>${fmt(rc, "CDF")}</td>
        <td>${fmt(ru, "USD")}</td>
      </tr>`;
    }).join("");
    const totalC = stats.reduce((s, r) => s + (Number(r.rewardCdf) || 0), 0);
    const totalU = stats.reduce((s, r) => s + (Number(r.rewardUsd) || 0), 0);
    box.innerHTML = `
      <h2>Filleuls et recompenses (parrainage)</h2>
      <p class="muted">Liste des comptes inscrits avec votre lien ou code. La recompense est le <b>5 %</b> verse sur le <b>premier credit manuel</b> de chaque filleul (une fois par filleul).</p>
      <div class="grid-2" style="margin-bottom:12px">
        <div class="card"><div class="muted">Total recompenses CDF</div><div class="value">${fmt(totalC, "CDF")}</div></div>
        <div class="card"><div class="muted">Total recompenses USD</div><div class="value">${fmt(totalU, "USD")}</div></div>
      </div>
      <table>
        <thead>
          <tr>
            <th>ID compte filleul</th>
            <th>Nom</th>
            <th>Statut</th>
            <th>Recompense CDF</th>
            <th>Recompense USD</th>
          </tr>
        </thead>
        <tbody>${filleuls.length ? rows : "<tr><td colspan='5'>Aucun filleul pour le moment.</td></tr>"}</tbody>
      </table>
    `;
    return;
  }

  if (tab === "contact") {
    const notices = appState.announcements.slice(-8).reverse();
    box.innerHTML = `
      <h2>Support client / Communiques</h2>
      <p>WhatsApp service client: <b>${appState.support.whatsappNumber}</b></p>
      <p>Lien groupe: <a href="${appState.support.whatsappGroup}" target="_blank">${appState.support.whatsappGroup}</a></p>
      <p>Numeros agents: <b>${appState.support.agentsNumbers}</b></p>
      <h3>Informations du gestionnaire</h3>
      ${notices.map((n) => `<div class="notice">${n.text}<br/><small>${new Date(n.createdAt).toLocaleString("fr-FR")}</small></div>`).join("")}
    `;
    return;
  }

  if (tab === "admin" && user.role === "admin") {
    const pending = appState.users.filter((u) => u.role === "user" && !u.approved && !u.rejected);
    const allClients = appState.users.filter((u) => u.role === "user");
    const wPending = (appState.withdrawalRequests || []).filter((w) => w.status === "PENDING");
    const wHistory = (appState.withdrawalRequests || [])
      .slice()
      .sort((a, b) => b.createdAt.localeCompare(a.createdAt))
      .slice(0, 25);
    const sel = appState.adminViewUserId
      ? appState.users.find((u) => u.id === appState.adminViewUserId)
      : null;
    if (sel && sel.role !== "user") appState.adminViewUserId = null;
    const selected = appState.adminViewUserId
      ? appState.users.find((u) => u.id === appState.adminViewUserId)
      : null;

    // Filtrer les clients selon la recherche
    const searchTerm = appState.adminSearchTerm || "";
    const filteredClients = searchTerm 
      ? allClients.filter(c => c.id.toLowerCase().includes(searchTerm.toLowerCase()))
      : allClients;

    const clientRows = filteredClients.map((c) => {
      const st = c.rejected ? "Rejete" : c.approved ? "Actif" : "En attente KYC";
      return `<tr>
        <td>${c.id}</td>
        <td>${escapeHtml(c.firstName)} ${escapeHtml(c.lastName)}</td>
        <td>${escapeHtml(c.email)}</td>
        <td>${st}</td>
        <td>${fmt(c.wallets.cdf, "CDF")}</td>
        <td>${fmt(c.wallets.usd, "USD")}</td>
        <td><button type="button" class="secondary" data-open-client="${c.id}">Gerer compte</button></td>
      </tr>`;
    }).join("");

    const selBlock = !selected
      ? "<p class=\"muted\">Selectionnez un client dans la liste pour ajuster manuellement les soldes (apres preuve de paiement).</p>"
      : (() => {
        refreshUserLevels(selected);
        const lastTx = recentTx(selected, 8).map((t) => `<tr><td>${new Date(t.at).toLocaleString("fr-FR")}</td><td>${t.type}</td><td>${t.description}</td><td>${t.status || ""}</td></tr>`).join("");
        return `<div class="card">
          <h3>Compte: ${escapeHtml(selected.firstName)} ${escapeHtml(selected.lastName)} (${selected.id})</h3>
          <p>Email: ${escapeHtml(selected.email)} | Tel / portefeuille: <b>${escapeHtml(selected.phone)}</b></p>
          <p>Statut: ${selected.rejected ? "Rejete" : selected.approved ? "Approuve" : "En attente"} | Parrain: ${selected.referredBy || "-"}</p>
          <p><b>Mot de passe actuel:</b> ${escapeHtml(selected.password)}</p>
          <p class="muted">Reference retraits — 1er depôt (CDF): <b>${selected.firstDepositCdf != null && selected.firstDepositCdf > 0 ? fmt(selected.firstDepositCdf, "CDF") : "—"}</b>
            | 1er depôt (USD): <b>${
  selected.firstDepositUsd != null && selected.firstDepositUsd > 0
    ? fmt(selected.firstDepositUsd, "USD")
    : "—"
}</b> (enregistre au premier <i>credit</i> manuel sur la devise)</p>
          ${selected.kycImageData ? `<img src="${selected.kycImageData}" alt="KYC" style="max-width:100%;max-height:220px;border-radius:8px;" />` : ""}
          <form id="admin-bal-form" class="grid-2" style="margin-top:8px">
            <label>Solde CDF <input name="cdf" type="number" min="0" step="0.01" value="${selected.wallets.cdf}" required /></label>
            <label>Solde USD <input name="usd" type="number" min="0" step="0.01" value="${selected.wallets.usd}" required /></label>
            <button type="submit" class="ok">Enregistrer soldes (manuel)</button>
            <button type="button" id="admin-close-sel" class="secondary">Fermer</button>
          </form>
          
          <form id="admin-pwd-form" style="margin-top:12px">
            <h4>Changer le mot de passe du client</h4>
            <label>Nouveau mot de passe (4+ chiffres)
              <input name="newPwd" type="password" pattern="\\d{4,}" placeholder="Entrez le nouveau mot de passe" required />
            </label>
            <button type="submit" class="ok">Mettre à jour le mot de passe</button>
          </form>
          <h4>Dernieres operations</h4>
          <table><thead><tr><th>Date</th><th>Type</th><th>Detail</th><th>St.</th></tr></thead>
          <tbody>${lastTx || "<tr><td colspan='4'>Aucune</td></tr>"}</tbody></table>
        </div>`;
      })();

    const wPendingRows = wPending.length
      ? wPending.map((w) => {
        const c = appState.users.find((u) => u.id === w.userId);
        const name = c ? `${c.firstName} ${c.lastName}` : w.userId;
        return `<tr>
          <td>${new Date(w.createdAt).toLocaleString("fr-FR")}</td>
          <td>${escapeHtml(name)}</td>
          <td>${w.currency}</td>
          <td>${w.amountGross}</td>
          <td>${(w.fee || 0).toFixed(2)}</td>
          <td>${(w.net || 0).toFixed(2)}</td>
          <td>${escapeHtml(w.method || "")}</td>
          <td>${escapeHtml(w.phone || "")}</td>
          <td>
            <button type="button" class="ok" data-approve-w="${w.id}">Valider retrait (debite le solde)</button>
            <button type="button" class="danger" data-reject-w="${w.id}">Refuser</button>
          </td>
        </tr>`;
      }).join("")
      : "<tr><td colspan='9'>Aucune (les nouveaux retraits sont regles cote client)</td></tr>";

    const wHistRows = wHistory.length
      ? wHistory.map((w) => {
        const c = appState.users.find((u) => u.id === w.userId);
        const name = c ? `${c.firstName} ${c.lastName}` : w.userId;
        return `<tr>
          <td>${new Date(w.createdAt).toLocaleString("fr-FR")}</td>
          <td>${escapeHtml(name)}</td>
          <td>${w.status || ""}</td>
          <td>${w.currency}</td>
          <td>${w.amountGross}</td>
          <td>${(w.fee || 0).toFixed(2)}</td>
          <td>${(w.net || 0).toFixed(2)}</td>
          <td>${escapeHtml(w.method || "")}</td>
        </tr>`;
      }).join("")
      : "<tr><td colspan='8'>Aucun</td></tr>";

    // Ajouter la propriété de recherche si elle n'existe pas
    if (appState.adminSearchTerm === undefined) {
      appState.adminSearchTerm = "";
    }

    box.innerHTML = `
      <h2>Back-office gestionnaire</h2>
      <div class="grid-2">
        <div class="card">
          <h3>Supports & agents</h3>
          <div class="grid-2">
            <div>
              <label>WhatsApp service
                <div style="display:flex;gap:8px;align-items:center">
                  <input id="wa-input" value="${escapeHtml(appState.support.whatsappNumber)}" readonly />
                  <button type="button" class="secondary" id="edit-wa-btn">Modifier</button>
                </div>
              </label>
            </div>
            <div>
              <label>Lien groupe WhatsApp
                <div style="display:flex;gap:8px;align-items:center">
                  <input id="gr-input" value="${escapeHtml(appState.support.whatsappGroup)}" readonly />
                  <button type="button" class="secondary" id="edit-gr-btn">Modifier</button>
                </div>
              </label>
            </div>
          </div>
          <form id="support-form" style="margin-top:12px">
            <label>Numeros des agents (modification)
              <textarea name="ag" rows="3" required>${escapeHtml(appState.support.agentsNumbers)}</textarea>
            </label>
            <button type="submit">Enregistrer</button>
          </form>
        </div>
        <div class="card">
          <h3>Parametres systeme</h3>
          <form id="rate-form">
            <label>Taux officiel USD/CDF <input type="number" min="1" name="rate" value="${appState.officialRate}" /></label>
            <button type="submit">Mettre a jour</button>
          </form>
          <form id="announce-form" style="margin-top:8px">
            <label>Communique
              <textarea name="text" rows="3" required></textarea>
            </label>
            <button type="submit">Publier</button>
          </form>
          <h4>Publications existantes</h4>
          <div id="announcements-list">
            ${appState.announcements.slice(-10).reverse().map((a) => `
              <div class="card" style="margin-bottom:8px">
                <p>${escapeHtml(a.text)}</p>
                <small class="muted">${new Date(a.createdAt).toLocaleString("fr-FR")}</small>
                <div style="margin-top:8px">
                  <button type="button" class="secondary" data-edit-announce="${a.id}">Modifier</button>
                  <button type="button" class="danger" data-delete-announce="${a.id}">Supprimer</button>
                </div>
              </div>
            `).join("")}
          </div>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h3>Comptes en attente KYC (${pending.length})</h3>
          ${pending.length ? pending.map((u) => `
            <div class="card">
              <p><b>${escapeHtml(u.firstName)} ${escapeHtml(u.lastName)}</b> (${u.id})</p>
              <p>${escapeHtml(u.email)} - ${escapeHtml(u.phone)}</p>
              <p class="muted">Lien de parrainage: genere automatiquement a l'approbation</p>
              ${u.referredBy ? `<p>Code / ID parrain saisi: ${escapeHtml(u.referredBy)}</p>` : ""}
              ${u.kycImageData ? `<img src="${u.kycImageData}" alt="KYC" style="max-width:100%;border-radius:8px;" />` : ""}
              <button data-approve="${u.id}" class="ok">Approuver</button>
              <button data-reject="${u.id}" class="danger">Rejeter</button>
            </div>
          `).join("") : "<p class=\"muted\">Aucun compte en attente.</p>"}
        </div>
        <div class="card">
          <h3>Comptes clients (acces soldes manuels)</h3>
          <div class="search-bar" style="margin-bottom: 1rem;">
            <input 
              type="text" 
              id="client-search" 
              placeholder="Rechercher un client par ID..." 
              style="width: 100%; padding: 0.5rem; border: 1px solid #ccc; border-radius: 4px;"
            />
            <small style="color: #666;">Entrez l'ID du client pour le trouver rapidement</small>
          </div>
          <table>
            <thead>
              <tr>
                <th>ID</th><th>Nom</th><th>Email</th><th>Statut</th><th>Solde CDF</th><th>Solde USD</th><th></th>
              </tr>
            </thead>
            <tbody>${clientRows || ""}</tbody>
          </table>
          ${searchTerm && filteredClients.length === 0 ? '<p style="color: #ff6b35; text-align: center; padding: 1rem;">Aucun client trouvé avec cet ID</p>' : ''}
        </div>
      </div>

      ${selBlock}

      <h3>Demandes de retrait (anciennes, encore en PENDING)</h3>
      <p class="muted">Les <b>nouveaux</b> retraits sont <b>acceptes ou refusés automatiquement</b> chez le client (solde &gt; 2× premier depôt, sinon refus; si accepte, solde reduit de suite). Validez ici seulement les vieilles demandes restantes.</p>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>Date</th><th>Client</th><th>Dev.</th><th>Brut</th><th>Frais</th><th>Net</th><th>Methode</th><th>Telephone</th><th>Actions</th>
            </tr>
          </thead>
          <tbody>${wPendingRows}</tbody>
        </table>
      </div>
      <h3>Historique recent des retraits (lecture seule)</h3>
      <div style="overflow-x:auto">
        <table>
          <thead>
            <tr>
              <th>Date</th><th>Client</th><th>Statut</th><th>Dev.</th><th>Brut</th><th>Frais</th><th>Net</th><th>Methode</th>
            </tr>
          </thead>
          <tbody>${wHistRows}</tbody>
        </table>
      </div>
    `;

    box.querySelector("#support-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const f = new FormData(e.target);
      appState.support.agentsNumbers = String(f.get("ag")).trim();
      saveState();
      alert("Numeros des agents enregistres.");
    });
    box.querySelector("#edit-wa-btn").addEventListener("click", () => {
      const input = box.querySelector("#wa-input");
      const currentValue = input.value;
      const newValue = prompt("Modifier le numéro WhatsApp service:", currentValue);
      if (newValue && newValue.trim() !== currentValue) {
        appState.support.whatsappNumber = newValue.trim();
        input.value = newValue.trim();
        saveState();
        alert("Numéro WhatsApp mis à jour.");
      }
    });
    box.querySelector("#edit-gr-btn").addEventListener("click", () => {
      const input = box.querySelector("#gr-input");
      const currentValue = input.value;
      const newValue = prompt("Modifier le lien du groupe WhatsApp:", currentValue);
      if (newValue && newValue.trim() !== currentValue) {
        appState.support.whatsappGroup = newValue.trim();
        input.value = newValue.trim();
        saveState();
        alert("Lien du groupe WhatsApp mis à jour.");
      }
    });
    box.querySelector("#rate-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const r = Number(new FormData(e.target).get("rate"));
      if (r <= 0) return alert("Taux invalide.");
      appState.officialRate = r;
      saveState();
      alert("Taux mis a jour.");
    });
    box.querySelector("#announce-form").addEventListener("submit", (e) => {
      e.preventDefault();
      const text = String(new FormData(e.target).get("text")).trim();
      if (!text) return;
      appState.announcements.push({ id: uid(), text, createdAt: nowIso() });
      saveState();
      renderTab(user, "contact");
    });
    box.querySelectorAll("[data-approve]").forEach((b) => b.addEventListener("click", () => {
      const target = appState.users.find((u) => u.id === b.dataset.approve);
      if (!target) return;
      target.referralCode = generateUniqueReferralCode();
      target.approved = true;
      const url = referralFullUrl(target.referralCode);
      pushTx(
        target,
        "SYSTEME",
        `Compte approuve. Lien de parrainage: ${url}`,
        "APPROUVE",
      );
      saveState();
      renderTab(user, "admin");
    }));
    box.querySelectorAll("[data-reject]").forEach((b) => b.addEventListener("click", () => {
      const target = appState.users.find((u) => u.id === b.dataset.reject);
      if (!target) return;
      const reason = prompt("Motif de rejet ?") || "KYC invalide";
      target.rejected = true;
      target.referralCode = null;
      target.rejectionReason = reason;
      pushTx(target, "SYSTEME", `Compte rejete: ${reason}`, "REJETE");
      saveState();
      renderTab(user, "admin");
    }));
    // Ajouter l'écouteur d'événement pour la recherche de clients
    const searchInput = box.querySelector("#client-search");
    if (searchInput) {
      searchInput.addEventListener("input", (e) => {
        appState.adminSearchTerm = e.target.value;
        saveState();
        renderTab(user, "admin");
      });
      
      // Restaurer la valeur de recherche précédente
      searchInput.value = appState.adminSearchTerm || "";
    }

    box.querySelectorAll("[data-open-client]").forEach((b) => b.addEventListener("click", () => {
      appState.adminViewUserId = b.dataset.openClient;
      saveState();
      renderTab(user, "admin");
    }));
    const balForm = box.querySelector("#admin-bal-form");
    if (balForm) {
      balForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const t = appState.users.find((u) => u.id === appState.adminViewUserId);
        if (!t || t.role !== "user") return;
        const f = new FormData(balForm);
        const nC = Number(f.get("cdf"));
        const nU = Number(f.get("usd"));
        if (Number.isNaN(nC) || Number.isNaN(nU) || nC < 0 || nU < 0) return alert("Montants invalides.");
        applyAdminWalletsToClient(t, nC, nU);
        renderTab(user, "admin");
        alert("Soldes enregistres.");
      });
    }

    // Ajouter l'écouteur d'événement pour le formulaire de mot de passe
    const pwdForm = box.querySelector("#admin-pwd-form");
    if (pwdForm) {
      pwdForm.addEventListener("submit", (e) => {
        e.preventDefault();
        const t = appState.users.find((u) => u.id === appState.adminViewUserId);
        if (!t || t.role !== "user") return;
        
        const f = new FormData(pwdForm);
        const newPwd = String(f.get("newPwd"));
        
        if (!/^\d{4,}$/.test(newPwd)) {
          return alert("Le mot de passe doit contenir au moins 4 chiffres.");
        }
        
        const oldPwd = t.password;
        t.password = newPwd;
        saveState();
        
        pushTx(t, "ADMIN_PWD_CHANGE", `Mot de passe changé par l'admin: ${oldPwd} -> ${newPwd}`, "OK");
        renderTab(user, "admin");
        
        alert(`Le mot de passe du client ${t.firstName} ${t.lastName} (${t.id}) a été changé avec succès.\nAncien: ${oldPwd}\nNouveau: ${newPwd}`);
        pwdForm.reset();
      });
    }
    const closeBtn = box.querySelector("#admin-close-sel");
    if (closeBtn) {
      closeBtn.addEventListener("click", () => {
        appState.adminViewUserId = null;
        saveState();
        renderTab(user, "admin");
      });
    }
    box.querySelectorAll("[data-approve-w]").forEach((b) => b.addEventListener("click", () => {
      const w = appState.withdrawalRequests.find((x) => x.id === b.dataset.approveW);
      if (!w || w.status !== "PENDING") return;
      const target = appState.users.find((u) => u.id === w.userId);
      if (!target) return;
      const key = w.currency === "USD" ? "usd" : "cdf";
      if (target.wallets[key] < w.amountGross) {
        return alert("Solde client insuffisant. Ajuster le solde ou refuser la demande.");
      }
      target.wallets[key] -= w.amountGross;
      refreshUserLevels(target);
      w.status = "APPROUVE";
      w.processedAt = nowIso();
      pushTx(
        target,
        "RETRAIT",
        `Retrait valide: ${w.amountGross} ${w.currency} bruts (net ${(w.net || 0).toFixed(2)} vers ${w.phone} / ${w.method} ; frais ${(w.fee || 0).toFixed(2)})`,
        "APPROUVE",
      );
      saveState();
      renderTab(user, "admin");
    }));
    box.querySelectorAll("[data-reject-w]").forEach((b) => b.addEventListener("click", () => {
      const w = appState.withdrawalRequests.find((x) => x.id === b.dataset.rejectW);
      if (!w || w.status !== "PENDING") return;
      const target = appState.users.find((u) => u.id === w.userId);
      w.status = "REFUSE";
      w.processedAt = nowIso();
      w.rejectReason = prompt("Motif (optionnel)") || "";
      if (target) {
        pushTx(target, "RETRAIT", `Demande de retrait refusee par l'administrateur.`, "REFUSE");
      }
      saveState();
      renderTab(user, "admin");
    }));
    box.querySelectorAll("[data-edit-announce]").forEach((b) => b.addEventListener("click", () => {
      const announce = appState.announcements.find((a) => a.id === b.dataset.editAnnounce);
      if (!announce) return;
      const newText = prompt("Modifier le texte de la publication:", announce.text);
      if (newText && newText.trim() !== announce.text) {
        announce.text = newText.trim();
        saveState();
        renderTab(user, "admin");
      }
    }));
    box.querySelectorAll("[data-delete-announce]").forEach((b) => b.addEventListener("click", () => {
      const announceId = b.dataset.deleteAnnounce;
      if (!confirm("Êtes-vous sûr de vouloir supprimer cette publication ?")) return;
      const index = appState.announcements.findIndex((a) => a.id === announceId);
      if (index !== -1) {
        appState.announcements.splice(index, 1);
        saveState();
        renderTab(user, "admin");
      }
    }));
  }
}

function pushTx(user, type, description, status = "OK") {
  user.transactions.push({ id: uid(), at: nowIso(), type, description, status });
}

function refreshUserLevels(user) {
  const cLevel = getLevel(CDF_LEVELS, user.wallets.cdf);
  const uLevel = getLevel(USD_LEVELS, user.wallets.usd);
  user.levels.cdf = cLevel.level;
  user.levels.usd = uLevel.level;
  user.base.cdf = cLevel.threshold;
  user.base.usd = uLevel.threshold;
}

function getLevel(levels, amount) {
  let current = { level: "-", threshold: 0 };
  for (const l of levels) {
    if (amount >= l.threshold) current = l;
  }
  return current;
}

async function getClickAvailability(user) {
  try {
    // Utiliser l'API backend pour obtenir la disponibilité
    const availability = await apiFetch('/api/click-invest/availability');
    return {
      active: availability.active,
      message: availability.message,
      percent: availability.percent,
      windowKey: availability.window_key
    };
  } catch (error) {
    console.error('Erreur lors de la vérification de disponibilité:', error);
    // Fallback vers la logique locale si l'API n'est pas disponible
    return getClickAvailabilityLocal(user);
  }
}

// Garder la fonction locale comme fallback
function getClickAvailabilityLocal(user) {
  const now = new Date();
  const hour = now.getHours();
  const min = now.getMinutes();
  const today = now.toISOString().slice(0, 10);

  if (hour === 12) {
    if (user.lastClicks.noonDate === today) return { active: false, message: "Clic de 12h deja effectue aujourd'hui.", percent: 2, windowKey: "noonDate" };
    return { active: canClick(user), message: canClick(user) ? "Fenetre active 12h (2%)." : "Minimum non atteint (23 000 CDF ou 10 USD).", percent: 2, windowKey: "noonDate" };
  }
  if (hour === 18) {
    if (user.lastClicks.eveningDate === today) return { active: false, message: "Clic de 18h deja effectue aujourd'hui.", percent: 5, windowKey: "eveningDate" };
    return { active: canClick(user), message: canClick(user) ? "Fenetre active 18h (5%)." : "Minimum non atteint (23 000 CDF ou 10 USD).", percent: 5, windowKey: "eveningDate" };
  }
  if (hour > 12 && hour < 18) return { active: false, message: `Pas d'acces. Attendre 18h00 (actuel ${hour}:${String(min).padStart(2, "0")}).`, percent: 0, windowKey: "" };
  return { active: false, message: "Pas d'acces. Attendre la fenetre de 12h00.", percent: 0, windowKey: "" };
}

function canClick(user) {
  return user.wallets.cdf >= 23000 || user.wallets.usd >= 10;
}

function calcGain(user, currency, percent) {
  if (!percent) return 0;
  const base = currency === "CDF" ? user.base.cdf : user.base.usd;
  return (base || 0) * (percent / 100);
}

function applyClickGain(user, key, percent) {
  const today = new Date().toISOString().slice(0, 10);
  const cGain = calcGain(user, "CDF", percent);
  const uGain = calcGain(user, "USD", percent);
  if (cGain > 0) user.wallets.cdf += cGain;
  if (uGain > 0) user.wallets.usd += uGain;
  user.lastClicks[key] = today;
  refreshUserLevels(user);
  pushTx(user, "CLIC_GAIN", `Gain de clic ${percent}%: +${cGain.toFixed(2)} CDF / +${uGain.toFixed(2)} USD`, "OK");
}

function drawRateChart() {
  const canvas = document.getElementById('rateChart');
  if (!canvas) return;
  
  const ctx = canvas.getContext('2d');
  const width = canvas.width;
  const height = canvas.height;
  
  // Données simulées pour la semaine
  const data = [2250, 2280, 2320, 2290, 2310, 2300, 2330];
  const days = ['Lun', 'Mar', 'Mer', 'Jeu', 'Ven', 'Sam', 'Dim'];
  
  // Effacer le canvas
  ctx.clearRect(0, 0, width, height);
  
  // Configurer le style
  ctx.strokeStyle = '#2e70d9';
  ctx.lineWidth = 2;
  ctx.fillStyle = '#2e70d9';
  ctx.font = '12px Arial';
  ctx.textAlign = 'center';
  
  // Calculer les points
  const padding = 20;
  const chartWidth = width - 2 * padding;
  const chartHeight = height - 2 * padding;
  const stepX = chartWidth / (data.length - 1);
  const minValue = Math.min(...data) - 50;
  const maxValue = Math.max(...data) + 50;
  const range = maxValue - minValue;
  
  // Dessiner la ligne
  ctx.beginPath();
  data.forEach((value, index) => {
    const x = padding + index * stepX;
    const y = padding + chartHeight - ((value - minValue) / range) * chartHeight;
    
    if (index === 0) {
      ctx.moveTo(x, y);
    } else {
      ctx.lineTo(x, y);
    }
  });
  ctx.stroke();
  
  // Dessiner les points
  data.forEach((value, index) => {
    const x = padding + index * stepX;
    const y = padding + chartHeight - ((value - minValue) / range) * chartHeight;
    
    ctx.beginPath();
    ctx.arc(x, y, 4, 0, 2 * Math.PI);
    ctx.fill();
    
    // Étiquettes des jours
    ctx.fillStyle = '#666';
    ctx.fillText(days[index], x, height - 5);
    ctx.fillStyle = '#2e70d9';
  });
  
  // Ligne de base pour le taux actuel
  const currentY = padding + chartHeight - ((appState.officialRate - minValue) / range) * chartHeight;
  ctx.strokeStyle = '#28a745';
  ctx.lineWidth = 2;
  ctx.setLineDash([5, 5]);
  ctx.beginPath();
  ctx.moveTo(padding, currentY);
  ctx.lineTo(width - padding, currentY);
  ctx.stroke();
  ctx.setLineDash([]);
}

// Fonction de compte à rebours pour les fenêtres de clic
function updateCountdown() {
  const now = new Date();
  const currentHour = now.getHours();
  const currentMinute = now.getMinutes();
  const currentSecond = now.getSeconds();
  
  let nextWindow, nextHour, nextMinute;
  
  // Calculer la prochaine fenêtre (12h00 ou 18h00)
  if (currentHour < 12) {
    nextWindow = "12h00";
    nextHour = 12;
    nextMinute = 0;
  } else if (currentHour >= 12 && currentHour < 18) {
    if (currentHour === 12 && currentMinute < 60) {
      // Fenêtre actuelle de 12h00-12h59
      nextWindow = "Fenêtre active";
      nextHour = 12;
      nextMinute = 59;
    } else {
      nextWindow = "18h00";
      nextHour = 18;
      nextMinute = 0;
    }
  } else if (currentHour >= 18 && currentHour < 24) {
    if (currentHour === 18 && currentMinute < 60) {
      // Fenêtre actuelle de 18h00-18h59
      nextWindow = "Fenêtre active";
      nextHour = 18;
      nextMinute = 59;
    } else {
      nextWindow = "12h00 (demain)";
      nextHour = 12;
      nextMinute = 0;
    }
  } else {
    // Après minuit
    nextWindow = "12h00";
    nextHour = 12;
    nextMinute = 0;
  }
  
  // Calculer le temps restant
  const nextTime = new Date();
  nextTime.setHours(nextHour, nextMinute, 0, 0);
  
  // Si l'heure est passée pour aujourd'hui, aller au lendemain
  if (nextTime <= now) {
    nextTime.setDate(nextTime.getDate() + 1);
  }
  
  const diff = nextTime - now;
  const hours = Math.floor(diff / (1000 * 60 * 60));
  const minutes = Math.floor((diff % (1000 * 60 * 60)) / (1000 * 60));
  const seconds = Math.floor((diff % (1000 * 60)) / 1000);
  
  const countdownElement = document.getElementById('countdown');
  if (countdownElement) {
    if (nextWindow === "Fenêtre active") {
      const remainingMinutes = 59 - currentMinute;
      const remainingSeconds = 59 - currentSecond;
      countdownElement.textContent = `${String(remainingMinutes).padStart(2, '0')}:${String(remainingSeconds).padStart(2, '0')}`;
      countdownElement.style.color = '#28a745';
    } else {
      countdownElement.textContent = `${String(hours).padStart(2, '0')}:${String(minutes).padStart(2, '0')}:${String(seconds).padStart(2, '0')}`;
      countdownElement.style.color = '#ff6b35';
    }
  }
  
  // Mettre à jour le statut
  const statusElement = document.querySelector('.status-card p');
  if (statusElement) {
    if (nextWindow === "Fenêtre active") {
      statusElement.textContent = "Fenêtre active - Cliquez maintenant !";
    } else {
      statusElement.textContent = `Attendez ${nextWindow} pour la prochaine fenêtre`;
    }
  }
}

// Démarrer le compte à rebours
setInterval(updateCountdown, 1000);
updateCountdown();

