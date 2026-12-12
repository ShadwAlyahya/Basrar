import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Globe, LogIn, LogOut, History, Sparkles, X, FileText, Trash2, Info, Loader2 } from 'lucide-react';
import { deleteSession, errMsg, getHistory, guestInfo } from './api';
import { clearIdentity, getLang, getUserName, isRegistered } from './auth';

export default function Header() {
    const navigate = useNavigate();

    // Real identity (see auth.js): a registered user, or a guest with a limited server-side session. No local "fake login" flag.
    const isAuthenticated = isRegistered();
    const userName = getUserName();
    const lang = getLang();

    // History window (server-side: registered users only; guests intentionally have no saved history)
    const [isHistoryOpen, setIsHistoryOpen] = useState(false);
    const [historyItems, setHistoryItems] = useState([]);
    const [historyState, setHistoryState] = useState('idle');        // idle | loading | error
    const [historyError, setHistoryError] = useState(null);
    const [retentionDays, setRetentionDays] = useState(null);
    const [confirmId, setConfirmId] = useState(null);

    const handleLoginToggle = () => {
        clearIdentity();            // signs a user out, or ends the guest session so the visitor can sign in / register
        navigate('/');
    };

    const handleLanguageToggle = () => {
        const newLang = lang === 'EN' ? 'AR' : 'EN';
        localStorage.setItem('basrar_lang', newLang);
        window.location.reload();
    };

    const openHistoryModal = async () => {
        setIsHistoryOpen(true); setHistoryState('loading'); setHistoryError(null); setConfirmId(null);
        guestInfo().then((g) => setRetentionDays(g.user_retention_days)).catch(() => { });
        try { setHistoryItems(await getHistory()); setHistoryState('idle'); }
        catch (e) { setHistoryState('error'); setHistoryError(errMsg(e)); }
    };

    const openAnalysis = (sid) => {
        localStorage.setItem('basrar_session', sid);
        setIsHistoryOpen(false);
        navigate('/dashboard', { state: { sid } });       // reopening shows the saved analysis; it never starts a new one
    };

    const removeAnalysis = async (sid) => {
        try { await deleteSession(sid); setHistoryItems((xs) => xs.filter((x) => x.session_id !== sid)); setConfirmId(null); if (localStorage.getItem('basrar_session') === sid) localStorage.removeItem('basrar_session'); }
        catch (e) { setHistoryError(errMsg(e)); }
    };

    const t = {
        EN: {
            greetingUser: `Hello, ${userName}`,
            greetingGuest: "Hi, Guest Analyst!",
            tagline: "Smart Analytics Engine",
            history: "History",
            signOut: "Sign Out",
            signIn: "Sign In / Register",
            historyTitle: "Analysis History",
            noHistory: "No previous analyses found. Upload a dataset to begin!",
            close: "Close", loading: "Loading your analyses...", retry: "Try again", del: "Delete", confirmDel: "Delete permanently?", yes: "Delete", no: "Cancel",
            retention: (d) => `Analyses are kept for ${d ?? 90} days and you can delete any of them at any time.`, offline: "Rule-based", ai: "AI", noResults: "No results yet"
        },
        AR: {
            greetingUser: `أهلاً بك، ${userName}`,
            greetingGuest: "أهلاً بك يا ضيفنا الكريم!",
            tagline: "محرك التحليلات الذكية",
            history: "السجل",
            signOut: "تسجيل الخروج",
            signIn: "تسجيل الدخول / التسجيل",
            historyTitle: "سجل التحليلات السابقة",
            noHistory: "لا توجد تحليلات سابقة. قم برفع مجموعة بيانات للبدء!",
            close: "إغلاق", loading: "جارٍ تحميل تحليلاتك...", retry: "إعادة المحاولة", del: "حذف", confirmDel: "حذف نهائي؟", yes: "حذف", no: "إلغاء",
            retention: (d) => `تُحفظ التحليلات ${d ?? 90} يومًا ويمكنك حذف أي تحليل في أي وقت.`, offline: "قائم على القواعد", ai: "ذكاء اصطناعي", noResults: "لا نتائج بعد"
        }
    };

    const currentText = t[lang];

    return (
        <>
            <header style={{
                width: '100%',
                padding: '12px clamp(12px, 4vw, 40px)',
                display: 'flex',
                flexWrap: 'wrap',
                gap: '10px',
                justifyContent: 'space-between',
                alignItems: 'center',
                backgroundColor: '#EAE2D6',
                borderBottom: '2px solid #3A4D39',
                boxSizing: 'border-box',
                position: 'sticky',
                top: 0,
                zIndex: 1000,
                fontFamily: 'system-ui, sans-serif',
                direction: lang === 'AR' ? 'rtl' : 'ltr'
            }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <Sparkles style={{ width: '16px', height: '16px', color: '#3A4D39' }} />
                    <span style={{ fontSize: '14px', fontWeight: '700', color: '#0F172A' }}>
                        {isAuthenticated ? currentText.greetingUser : currentText.greetingGuest}
                    </span>
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '14px', flexWrap: 'wrap' }}>
                    <div
                        style={{ cursor: 'pointer', textAlign: lang === 'AR' ? 'left' : 'right' }}
                        onClick={() => navigate('/upload')}
                    >
                        <span style={{ fontSize: '16px', fontWeight: '800', color: '#0F172A', letterSpacing: '0.5px' }}>
                            BASRAR
                        </span>
                        <span style={{ fontSize: '11px', fontWeight: '600', color: '#3A4D39', display: 'block' }}>
                            {currentText.tagline}
                        </span>
                    </div>

                    <button
                        onClick={handleLanguageToggle}
                        style={{
                            display: 'flex',
                            alignItems: 'center',
                            gap: '6px',
                            padding: '7px 12px',
                            borderRadius: '8px',
                            border: 'none',
                            backgroundColor: '#3A4D39',
                            color: '#FFF',
                            fontSize: '12px',
                            fontWeight: '600',
                            cursor: 'pointer',
                            boxShadow: '0 2px 8px rgba(58,77,57,0.2)'
                        }}
                    >
                        <Globe style={{ width: '13px', height: '13px' }} /> {lang === 'EN' ? 'العربية (AR)' : 'English (EN)'}
                    </button>

                    {isAuthenticated ? (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                            <button
                                onClick={openHistoryModal}
                                style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: '5px',
                                    padding: '7px 12px',
                                    borderRadius: '8px',
                                    border: '1px solid #3A4D39',
                                    backgroundColor: 'transparent',
                                    color: '#3A4D39',
                                    fontSize: '12px',
                                    fontWeight: '600',
                                    cursor: 'pointer'
                                }}
                            >
                                <History style={{ width: '13px', height: '13px' }} /> {currentText.history}
                            </button>

                            <button
                                onClick={handleLoginToggle}
                                style={{
                                    display: 'flex',
                                    alignItems: 'center',
                                    gap: '5px',
                                    padding: '7px 12px',
                                    borderRadius: '8px',
                                    border: 'none',
                                    backgroundColor: '#991B1B',
                                    color: '#FFF',
                                    fontSize: '12px',
                                    fontWeight: '600',
                                    cursor: 'pointer'
                                }}
                            >
                                <LogOut style={{ width: '13px', height: '13px' }} /> {currentText.signOut}
                            </button>
                        </div>
                    ) : (
                        <button
                            onClick={handleLoginToggle}
                            style={{
                                display: 'flex',
                                alignItems: 'center',
                                gap: '5px',
                                padding: '7px 12px',
                                borderRadius: '8px',
                                border: '1px solid #3A4D39',
                                backgroundColor: 'transparent',
                                color: '#3A4D39',
                                fontSize: '12px',
                                fontWeight: '600',
                                cursor: 'pointer'
                            }}
                        >
                            <LogIn style={{ width: '13px', height: '13px' }} /> {currentText.signIn}
                        </button>
                    )}
                </div>
            </header>

            {/* نافذة السجل المنبثقة (History Modal) */}
            {isHistoryOpen && (
                <div style={{
                    position: 'fixed',
                    top: 0,
                    left: 0,
                    width: '100vw',
                    height: '100vh',
                    backgroundColor: 'rgba(0, 0, 0, 0.6)',
                    display: 'flex',
                    justifyContent: 'center',
                    alignItems: 'center',
                    zIndex: 2000,
                    direction: lang === 'AR' ? 'rtl' : 'ltr'
                }}>
                    <div style={{
                        backgroundColor: '#0F172A',
                        padding: '30px',
                        borderRadius: '20px',
                        width: '90%',
                        maxWidth: '550px',
                        maxHeight: '80vh',
                        overflowY: 'auto',
                        border: '1px solid #D4AF3740',
                        color: '#FFF',
                        boxShadow: '0 25px 50px rgba(0,0,0,0.5)'
                    }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '20px', borderBottom: '1px solid #334155', paddingBottom: '12px' }}>
                            <h3 style={{ margin: 0, fontSize: '18px', fontWeight: '700', color: '#E2E8F0', display: 'flex', alignItems: 'center', gap: '8px' }}>
                                <History style={{ color: '#3B82F6', width: '20px', height: '20px' }} /> {currentText.historyTitle}
                            </h3>
                            <button
                                onClick={() => setIsHistoryOpen(false)}
                                style={{ background: 'transparent', border: 'none', color: '#94A3B8', cursor: 'pointer' }}
                            >
                                <X style={{ width: '20px', height: '20px' }} />
                            </button>
                        </div>

                        <p style={{ display: 'flex', gap: '6px', alignItems: 'flex-start', fontSize: '12px', color: '#94A3B8', margin: '0 0 14px', lineHeight: 1.6 }}>
                            <Info style={{ width: '14px', height: '14px', flexShrink: 0, marginTop: '2px', color: '#38BDF8' }} />{currentText.retention(retentionDays)}
                        </p>
                        {historyState === 'loading' ? (
                            <p style={{ textAlign: 'center', color: '#94A3B8', padding: '30px 0', fontSize: '14px' }}><Loader2 style={{ width: '16px', height: '16px', verticalAlign: 'middle' }} /> {currentText.loading}</p>
                        ) : historyState === 'error' ? (
                            <div style={{ textAlign: 'center', padding: '20px 0' }}>
                                <p role="alert" style={{ color: '#F87171', fontSize: '13px' }}>{historyError}</p>
                                <button onClick={openHistoryModal} style={{ padding: '8px 16px', borderRadius: '8px', border: '1px solid #334155', background: 'transparent', color: '#CBD5E1', cursor: 'pointer' }}>{currentText.retry}</button>
                            </div>
                        ) : historyItems.length === 0 ? (
                            <p style={{ textAlign: 'center', color: '#94A3B8', padding: '30px 0', fontSize: '14px' }}>
                                {currentText.noHistory}
                            </p>
                        ) : (
                            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                                {historyItems.map((item) => (
                                    <div key={item.session_id}
                                        style={{ backgroundColor: '#1E293B', padding: '16px', borderRadius: '12px', border: '1px solid #334155', transition: 'all 0.2s' }}>
                                        <div role="button" tabIndex={0} onClick={() => openAnalysis(item.session_id)} onKeyDown={(e) => { if (e.key === 'Enter' || e.key === ' ') openAnalysis(item.session_id); }} style={{ cursor: 'pointer' }}>
                                            <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', marginBottom: '6px' }}>
                                                <span style={{ fontSize: '14px', fontWeight: '700', color: '#E2E8F0', display: 'flex', alignItems: 'center', gap: '6px', minWidth: 0 }}>
                                                    <FileText style={{ width: '15px', height: '15px', color: '#10B981', flexShrink: 0 }} /> <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{item.filename}</span>
                                                </span>
                                                <span style={{ fontSize: '11px', color: '#94A3B8', whiteSpace: 'nowrap' }}>{item.created ? new Date(item.created * 1000).toLocaleDateString(lang === 'AR' ? 'ar' : 'en') : ''}</span>
                                            </div>
                                            <p style={{ fontSize: '12px', color: '#94A3B8', margin: 0, lineHeight: 1.6 }}>
                                                {item.has_results ? (item.summary || '') : currentText.noResults}
                                            </p>
                                        </div>
                                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '10px', gap: '8px' }}>
                                            <span style={{ fontSize: '11px', color: '#94A3B8' }}>{item.has_results ? (item.mode === 'offline' ? currentText.offline : currentText.ai) : ''}{item.rows ? ` · ${item.rows.toLocaleString()} ${lang === 'AR' ? 'صف' : 'rows'}` : ''}</span>
                                            {confirmId === item.session_id ? (
                                                <span style={{ display: 'flex', gap: '6px', alignItems: 'center', fontSize: '12px', color: '#FCA5A5' }}>
                                                    {currentText.confirmDel}
                                                    <button onClick={() => removeAnalysis(item.session_id)} style={{ padding: '4px 10px', borderRadius: '6px', border: 'none', backgroundColor: '#991B1B', color: '#FFF', cursor: 'pointer', fontSize: '12px' }}>{currentText.yes}</button>
                                                    <button onClick={() => setConfirmId(null)} style={{ padding: '4px 10px', borderRadius: '6px', border: '1px solid #334155', backgroundColor: 'transparent', color: '#CBD5E1', cursor: 'pointer', fontSize: '12px' }}>{currentText.no}</button>
                                                </span>
                                            ) : (
                                                <button onClick={() => setConfirmId(item.session_id)} aria-label={`${currentText.del} ${item.filename}`} style={{ display: 'flex', alignItems: 'center', gap: '4px', padding: '4px 8px', borderRadius: '6px', border: '1px solid #334155', backgroundColor: 'transparent', color: '#94A3B8', cursor: 'pointer', fontSize: '12px' }}>
                                                    <Trash2 style={{ width: '12px', height: '12px' }} /> {currentText.del}
                                                </button>
                                            )}
                                        </div>
                                    </div>
                                ))}
                            </div>
                        )}

                        <div style={{ marginTop: '20px', textAlign: 'center' }}>
                            <button
                                onClick={() => setIsHistoryOpen(false)}
                                style={{
                                    padding: '10px 24px',
                                    borderRadius: '10px',
                                    border: 'none',
                                    backgroundColor: '#3B82F6',
                                    color: '#FFF',
                                    fontWeight: '600',
                                    cursor: 'pointer',
                                    fontSize: '13px'
                                }}
                            >
                                {currentText.close}
                            </button>
                        </div>
                    </div>
                </div>
            )}
        </>
    );
}