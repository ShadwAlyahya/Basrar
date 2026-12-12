import axios from 'axios';
import { API_BASE, clearIdentity, getLang, getToken } from './auth';

export { API_BASE };
const attach = (cfg) => { const tk = getToken(); if (tk) cfg.headers.Authorization = `Bearer ${tk}`; return cfg; };
// 401 means the token is missing/expired/invalid: drop it and send the user to sign in (not for the sign-in calls themselves)
const onAuthFailure = (e) => {
    if (e?.response?.status === 401 && getToken() && !String(e.config?.url || '').startsWith('/login')) {
        clearIdentity();
        if (window.location.pathname !== '/') window.location.assign('/?expired=1');
    }
    return Promise.reject(e);
};

export const api = axios.create({ baseURL: `${API_BASE}/agent` });   // no timeout: an analysis can take minutes
export const authApi = axios.create({ baseURL: `${API_BASE}/auth`, timeout: 30000 });
api.interceptors.request.use(attach); authApi.interceptors.request.use(attach);
api.interceptors.response.use((r) => r, onAuthFailure); authApi.interceptors.response.use((r) => r, onAuthFailure);

const MSG = {
    EN: { network: 'Cannot reach the Basrar server. Check your connection and try again.', server: 'Something went wrong on our side. Your previous results are unchanged.', busy: 'Another operation is still running on this analysis. Please wait a moment.' },
    AR: { network: 'تعذّر الاتصال بخادم بصرار. تحقق من اتصالك وحاول مجددًا.', server: 'حدث خطأ من جانبنا. نتائجك السابقة لم تتغير.', busy: 'هناك عملية أخرى قيد التنفيذ على هذا التحليل. انتظر قليلًا.' },
};
export const errMsg = (e) => {
    const L = MSG[getLang()]; const st = e?.response?.status; const d = e?.response?.data?.detail;
    if (!e?.response) return L.network;
    if (st === 404) return 'SESSION_EXPIRED';
    if (st === 409 && typeof d === 'string' && /still working/i.test(d)) return L.busy;
    if (st >= 500) return L.server;
    if (Array.isArray(d)) return d.map((x) => x.msg || '').filter(Boolean).join('; ') || L.server;     // validation errors
    if (typeof d === 'string') return d;
    return d ? JSON.stringify(d) : e?.message || 'Unknown error';
};

// ---- auth
export const guestLogin = () => authApi.post('/guest').then((r) => r.data);
export const login = (email, password) => authApi.post('/login', { email, password }).then((r) => r.data);
export const register = (username, email, password, lang) => authApi.post('/register', { username, email, password, lang: lang.toLowerCase() }).then((r) => r.data);
export const verifyCode = (email, code) => authApi.post('/verify-code', { email, code }).then((r) => r.data);
export const resendCode = (email, lang) => authApi.post('/resend-code', { email, lang: lang.toLowerCase() }).then((r) => r.data);
export const forgotPassword = (email, lang) => authApi.post('/forgot-password', { email, lang: lang.toLowerCase() }).then((r) => r.data);
export const resetPassword = (email, code, new_password) => authApi.post('/reset-password', { email, code, new_password }).then((r) => r.data);

// ---- analysis
export const getLimits = () => api.get('/limits').then((r) => r.data);
export const getHistory = () => api.get('/history').then((r) => r.data);
export const deleteSession = (sid) => api.delete(`/sessions/${sid}`).then((r) => r.data);
export const createSession = (file) => { const fd = new FormData(); fd.append('file', file); return api.post('/sessions', fd).then((r) => r.data); };
export const suggest = (sid, goal) => api.post(`/sessions/${sid}/suggest`, { goal }).then((r) => r.data.questions);
// rerun=false: opening/refreshing an analysed session returns it instead of recomputing (server-enforced)
export const runAgent = (sid, goal, offline = false, rerun = false) => api.post(`/sessions/${sid}/run`, { goal, offline, rerun, lang: getLang() }).then((r) => r.data);
export const approve = (sid, decisions) => api.post(`/sessions/${sid}/approvals`, { decisions, lang: getLang() }).then((r) => r.data);
export const chat = (sid, message) => api.post(`/sessions/${sid}/chat`, { message, lang: getLang() }).then((r) => r.data);
export const getChatLog = (sid) => api.get(`/sessions/${sid}/chat`).then((r) => r.data);
export const getDashboard = (sid) => api.get(`/sessions/${sid}/dashboard`).then((r) => r.data);
export const getMetrics = (sid) => api.get(`/sessions/${sid}/metrics`).then((r) => r.data);
export const getReport = (sid, lang) => api.get(`/sessions/${sid}/report`, { params: { lang } }).then((r) => r.data);
export const getEvidence = (sid, eid) => api.get(`/sessions/${sid}/evidence/${eid}`).then((r) => r.data);
export const getAudit = (sid) => api.get(`/sessions/${sid}/audit`).then((r) => r.data);

export const downloadCleaned = async (sid) => {
    const r = await api.get(`/sessions/${sid}/cleaned.csv`, { responseType: 'blob' });
    const url = URL.createObjectURL(r.data);
    const a = document.createElement('a'); a.href = url; a.download = 'Basrar_Cleaned_Data.csv';
    document.body.appendChild(a); a.click(); document.body.removeChild(a); URL.revokeObjectURL(url);
};
export const guestInfo = () => authApi.get('/guest-info').then((r) => r.data);
