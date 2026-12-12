// One place for "who is signed in". Uses the same localStorage keys the app already used (token, is_guest, user_email).
export const API_BASE = (import.meta.env.VITE_API_URL || 'http://localhost:8000').replace(/\/$/, '');   // set VITE_API_URL for deployment

export const getLang = () => ((localStorage.getItem('basrar_lang') || 'EN').toUpperCase() === 'AR' ? 'AR' : 'EN');

const payload = (tk) => { try { return JSON.parse(atob(tk.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'))); } catch { return null; } };

export const getToken = () => localStorage.getItem('token');
export const tokenExpired = (tk = getToken()) => { const p = tk && payload(tk); return !p || (p.exp && p.exp * 1000 < Date.now() - 5000); };
export const isSignedIn = () => { const tk = getToken(); return !!tk && !tokenExpired(tk); };
export const isGuest = () => isSignedIn() && localStorage.getItem('is_guest') === 'true';
export const isRegistered = () => isSignedIn() && !isGuest();
export const getUserName = () => localStorage.getItem('basrar_user_name') || (localStorage.getItem('user_email') || '').split('@')[0] || '';

export function setIdentity({ token, kind, email, username }) {
    clearIdentity();
    localStorage.setItem('token', token);
    localStorage.setItem('is_guest', kind === 'guest' ? 'true' : 'false');
    if (email) localStorage.setItem('user_email', email);
    if (username) localStorage.setItem('basrar_user_name', username);
}

export function clearIdentity() {
    ['token', 'is_guest', 'user_email', 'basrar_user_name', 'basrar_session', 'basrar_auth', 'basrar_history'].forEach((k) => localStorage.removeItem(k));
    Object.keys(sessionStorage).filter((k) => k.startsWith('basrar')).forEach((k) => sessionStorage.removeItem(k));
}
