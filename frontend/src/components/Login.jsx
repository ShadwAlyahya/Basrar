import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Sparkles, Mail, Lock, User, KeyRound, ArrowRight, CheckCircle, AlertCircle, Globe, ShieldCheck } from 'lucide-react';
import logoImg from '../basrar-logo.jpg';
import { forgotPassword, guestInfo, guestLogin, errMsg, login, register, resendCode, resetPassword, verifyCode } from './api';
import { getLang, setIdentity } from './auth';

const L = {
    EN: {
        welcome: 'Welcome to Basrar', tagline: 'Where Analytics Meets Simplicity', verifyTitle: 'Verify Your Email', verifySub: 'Enter the 6-digit code sent to your email',
        resetTitle: 'Reset Your Password', resetSub: 'Enter the code we e-mailed you and choose a new password',
        name: 'Full Name', namePh: 'Your name', email: 'Email Address', password: 'Password', newPassword: 'New Password', code: 'Verification Code',
        passwordHint: 'At least 8 characters, with letters and numbers.', forgot: 'Forgot Password?', back: 'Back to Sign In', resend: 'Resend code',
        processing: 'Processing...', verify: 'Verify Code & Enter', sendReset: 'Send Reset Code', setPassword: 'Set New Password', signUp: 'Sign Up & Send Code', signIn: 'Sign In',
        haveAccount: 'Already have an account? Sign In', noAccount: "Don't have an account? Sign Up", guest: 'Continue without signing in (Guest)',
        guestNote: (g) => `Guest: ${g.max_analyses} analyses, ${g.max_upload_mb}MB per file, kept ${g.retention_hours}h. Create a free account to keep your history (${g.user_retention_days} days).`,
        expired: 'Your session expired. Please sign in again.', resetDone: 'Password updated. You can now sign in.', resent: 'A new code was sent if the account is waiting for verification.',
        guestFail: 'Guest access is not available right now. Please sign in or create an account.', switchLang: 'العربية',
    },
    AR: {
        welcome: 'أهلاً بك في بصرار', tagline: 'حيث تلتقي التحليلات بالبساطة', verifyTitle: 'تحقق من بريدك الإلكتروني', verifySub: 'أدخل الرمز المكوّن من 6 أرقام المرسل إلى بريدك',
        resetTitle: 'إعادة تعيين كلمة المرور', resetSub: 'أدخل الرمز المرسل إلى بريدك واختر كلمة مرور جديدة',
        name: 'الاسم الكامل', namePh: 'اسمك', email: 'البريد الإلكتروني', password: 'كلمة المرور', newPassword: 'كلمة المرور الجديدة', code: 'رمز التحقق',
        passwordHint: '8 أحرف على الأقل، وتحتوي على أحرف وأرقام.', forgot: 'نسيت كلمة المرور؟', back: 'العودة لتسجيل الدخول', resend: 'إعادة إرسال الرمز',
        processing: 'جارٍ المعالجة...', verify: 'تحقق وادخل', sendReset: 'إرسال رمز الاستعادة', setPassword: 'تعيين كلمة المرور الجديدة', signUp: 'إنشاء حساب وإرسال الرمز', signIn: 'تسجيل الدخول',
        haveAccount: 'لديك حساب؟ سجّل الدخول', noAccount: 'ليس لديك حساب؟ أنشئ حسابًا', guest: 'المتابعة بدون تسجيل (ضيف)',
        guestNote: (g) => `الضيف: ${g.max_analyses} تحاليل، ${g.max_upload_mb} ميجابايت للملف، وتُحفظ ${g.retention_hours} ساعة. أنشئ حسابًا مجانيًا للاحتفاظ بسجلك (${g.user_retention_days} يومًا).`,
        expired: 'انتهت جلستك. سجّل الدخول من جديد.', resetDone: 'تم تحديث كلمة المرور. يمكنك تسجيل الدخول الآن.', resent: 'أُرسل رمز جديد إن كان الحساب بانتظار التحقق.',
        guestFail: 'وضع الضيف غير متاح حاليًا. سجّل الدخول أو أنشئ حسابًا.', switchLang: 'English',
    },
};

const inputStyle = (extra = {}) => ({ width: '100%', padding: '12px 14px 12px 42px', borderRadius: '10px', border: '1px solid #1E293B', backgroundColor: '#0F172A', color: '#FFF', fontSize: '14px', outline: 'none', boxSizing: 'border-box', ...extra });
const labelStyle = { display: 'block', fontSize: '12px', fontWeight: '600', color: '#CBD5E1', marginBottom: '6px' };
const iconStyle = { position: 'absolute', left: '14px', width: '16px', height: '16px', color: '#64748B' };
const linkBtn = { background: 'none', border: 'none', color: '#38BDF8', fontSize: '12px', cursor: 'pointer', padding: 0 };

function Field({ id, label, icon: Icon, children }) {
    return (
        <div style={{ marginBottom: '16px' }}>
            <label htmlFor={id} style={labelStyle}>{label}</label>
            <div style={{ position: 'relative', display: 'flex', alignItems: 'center' }}>
                <Icon style={iconStyle} aria-hidden="true" />
                {children}
            </div>
        </div>
    );
}

export default function Login() {
    const navigate = useNavigate();
    const [lang, setLang] = useState(getLang());
    const t = L[lang]; const rtl = lang === 'AR';
    const [mode, setMode] = useState('signin');           // signin | signup | verify | forgot | reset
    const [email, setEmail] = useState(''); const [password, setPassword] = useState('');
    const [name, setName] = useState(''); const [code, setCode] = useState(''); const [newPassword, setNewPassword] = useState('');
    const [loading, setLoading] = useState(false); const [message, setMessage] = useState(null);
    const [error, setError] = useState(() => (new URLSearchParams(window.location.search).get('expired') ? L[getLang()].expired : null));
    const [guest, setGuest] = useState(null);

    useEffect(() => {
        guestInfo().then(setGuest).catch(() => setGuest(null));
    }, []);

    const toggleLang = () => { const n = lang === 'EN' ? 'AR' : 'EN'; localStorage.setItem('basrar_lang', n); setLang(n); setError(null); setMessage(null); };
    const go = (m) => { setMode(m); setError(null); setMessage(null); };
    const enter = (d) => { setIdentity({ token: d.access_token, kind: d.kind || 'user', email: d.email, username: d.username }); navigate('/upload'); };

    const handleSubmit = async (e) => {
        e.preventDefault(); setLoading(true); setError(null); setMessage(null);
        try {
            if (mode === 'verify') enter(await verifyCode(email, code.trim()));
            else if (mode === 'forgot') { const r = await forgotPassword(email, lang); setMessage(r.message); setMode('reset'); }
            else if (mode === 'reset') { await resetPassword(email, code.trim(), newPassword); setCode(''); setNewPassword(''); setPassword(''); setMode('signin'); setMessage(t.resetDone); }
            else if (mode === 'signup') { const r = await register(name.trim(), email, password, lang); setMessage(r.message); setMode('verify'); }
            else enter(await login(email, password));
        } catch (err) {
            const d = err?.response?.data?.detail;
            // signing in to an account that was never verified: take the user to the code step instead of a dead end
            if (mode === 'signin' && err?.response?.status === 403 && /not verified/i.test(String(d))) { setMode('verify'); setMessage(null); setError(String(d)); }
            else setError(errMsg(err));
        } finally { setLoading(false); }
    };

    const handleResend = async () => { setError(null); try { await resendCode(email, lang); setMessage(t.resent); } catch (err) { setError(errMsg(err)); } };
    const handleContinueAsGuest = async () => {
        setLoading(true); setError(null);
        try { enter(await guestLogin()); } catch (err) { setError(err?.response?.status === 403 ? t.guestFail : errMsg(err)); } finally { setLoading(false); }
    };

    const titles = { verify: [t.verifyTitle, t.verifySub], reset: [t.resetTitle, t.resetSub] };
    const [title, sub] = titles[mode] || [t.welcome, t.tagline];
    const submitLabel = loading ? t.processing : { verify: t.verify, forgot: t.sendReset, reset: t.setPassword, signup: t.signUp, signin: t.signIn }[mode];

    return (
        <div dir={rtl ? 'rtl' : 'ltr'} style={{ minHeight: '100vh', backgroundColor: '#EAE2D6', display: 'flex', alignItems: 'center', justifyContent: 'center', padding: '20px', fontFamily: 'system-ui, sans-serif', position: 'relative' }}>
            <button type="button" onClick={toggleLang} title="Switch language"
                style={{ position: 'absolute', top: '16px', insetInlineEnd: '20px', display: 'flex', alignItems: 'center', gap: '6px', padding: '7px 12px', borderRadius: '8px', border: 'none', backgroundColor: '#3A4D39', color: '#FFF', fontSize: '12px', fontWeight: '600', cursor: 'pointer', boxShadow: '0 2px 8px rgba(58,77,57,0.2)' }}>
                <Globe style={{ width: '13px', height: '13px' }} /> {t.switchLang}
            </button>
            <div style={{ backgroundColor: '#0B132B', color: '#FFFFFF', padding: '40px', borderRadius: '24px', width: '100%', maxWidth: '460px', boxShadow: '0 25px 50px rgba(0,0,0,0.3)', border: '1px solid rgba(212, 175, 55, 0.3)', textAlign: 'center', boxSizing: 'border-box' }}>
                <div style={{ width: '210px', height: '75px', maxWidth: '100%', margin: '0 auto 24px auto', borderRadius: '14px', overflow: 'hidden', display: 'flex', alignItems: 'center', justifyContent: 'center', backgroundColor: '#EAE2D6', padding: '6px', boxShadow: 'inset 0 2px 4px rgba(0,0,0,0.1)', boxSizing: 'border-box' }}>
                    <img src={logoImg} alt="Basrar AI" style={{ width: '100%', height: '100%', objectFit: 'contain' }} />
                </div>
                <h1 style={{ fontSize: '24px', fontWeight: 'bold', margin: '0 0 6px 0', color: '#FFFFFF' }}>{title}</h1>
                <p style={{ fontSize: '13px', color: '#94A3B8', margin: '0 0 28px 0', fontWeight: '500' }}>{sub}</p>

                <div role="status" aria-live="polite">
                    {message && (
                        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', backgroundColor: 'rgba(16, 185, 129, 0.2)', border: '1px solid #10B981', color: '#34D399', padding: '10px 14px', borderRadius: '10px', marginBottom: '20px', fontSize: '13px', textAlign: 'start' }}>
                            <CheckCircle style={{ width: '16px', height: '16px', flexShrink: 0 }} /><span>{message}</span>
                        </div>)}
                    {error && (
                        <div role="alert" style={{ display: 'flex', alignItems: 'center', gap: '8px', backgroundColor: 'rgba(239, 68, 68, 0.2)', border: '1px solid #EF4444', color: '#F87171', padding: '10px 14px', borderRadius: '10px', marginBottom: '20px', fontSize: '13px', textAlign: 'start' }}>
                            <AlertCircle style={{ width: '16px', height: '16px', flexShrink: 0 }} /><span>{error}</span>
                        </div>)}
                </div>

                <form onSubmit={handleSubmit} style={{ textAlign: 'start' }}>
                    {mode === 'signup' && <Field id="name" label={t.name} icon={User}><input id="name" type="text" required autoComplete="name" placeholder={t.namePh} value={name} onChange={(e) => setName(e.target.value)} style={inputStyle()} /></Field>}
                    {mode !== 'verify' && <Field id="email" label={t.email} icon={Mail}><input id="email" type="email" required autoComplete="email" placeholder="name@example.com" value={email} onChange={(e) => setEmail(e.target.value)} style={inputStyle({ direction: 'ltr' })} /></Field>}
                    {(mode === 'verify' || mode === 'reset') && (
                        <Field id="code" label={t.code} icon={KeyRound}>
                            <input id="code" type="text" required inputMode="numeric" autoComplete="one-time-code" maxLength="6" placeholder="123456" value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ''))} style={inputStyle({ fontSize: '16px', letterSpacing: '4px', direction: 'ltr' })} />
                        </Field>)}
                    {(mode === 'signin' || mode === 'signup') && (
                        <div style={{ marginBottom: '12px' }}>
                            <Field id="password" label={t.password} icon={Lock}>
                                <input id="password" type="password" required autoComplete={mode === 'signup' ? 'new-password' : 'current-password'} minLength={mode === 'signup' ? 8 : undefined} placeholder="••••••••" value={password} onChange={(e) => setPassword(e.target.value)} style={inputStyle({ direction: 'ltr' })} />
                            </Field>
                            {mode === 'signup' && <p style={{ margin: '-8px 0 8px', fontSize: '11px', color: '#94A3B8' }}>{t.passwordHint}</p>}
                        </div>)}
                    {mode === 'reset' && (
                        <div>
                            <Field id="newpw" label={t.newPassword} icon={Lock}><input id="newpw" type="password" required minLength={8} autoComplete="new-password" placeholder="••••••••" value={newPassword} onChange={(e) => setNewPassword(e.target.value)} style={inputStyle({ direction: 'ltr' })} /></Field>
                            <p style={{ margin: '-8px 0 8px', fontSize: '11px', color: '#94A3B8' }}>{t.passwordHint}</p>
                        </div>)}
                    {mode === 'signin' && (
                        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '20px' }}>
                            <button type="button" onClick={() => go('forgot')} style={linkBtn}>{t.forgot}</button>
                        </div>)}
                    {mode === 'verify' && (
                        <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '16px' }}>
                            <button type="button" onClick={handleResend} style={linkBtn}>{t.resend}</button>
                        </div>)}

                    <button type="submit" disabled={loading} style={{ width: '100%', backgroundColor: '#2563EB', color: '#FFFFFF', border: 'none', padding: '12px', borderRadius: '10px', fontWeight: '600', fontSize: '14px', cursor: loading ? 'wait' : 'pointer', opacity: loading ? 0.8 : 1, display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px', boxShadow: '0 4px 12px rgba(37, 99, 235, 0.4)' }}>
                        <Sparkles style={{ width: '16px', height: '16px' }} />{submitLabel}
                    </button>
                </form>

                {mode !== 'verify' && (
                    <div style={{ marginTop: '20px', borderTop: '1px solid #1E293B', paddingTop: '16px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                        {(mode === 'signin' || mode === 'signup') && (
                            <button type="button" onClick={() => go(mode === 'signup' ? 'signin' : 'signup')} style={{ background: 'none', border: 'none', color: '#CBD5E1', fontSize: '13px', cursor: 'pointer' }}>
                                {mode === 'signup' ? t.haveAccount : t.noAccount}
                            </button>)}
                        {(mode === 'forgot' || mode === 'reset') && <button type="button" onClick={() => go('signin')} style={{ ...linkBtn, fontSize: '13px' }}>{t.back}</button>}
                        {guest?.enabled !== false && (mode === 'signin' || mode === 'signup') && (
                            <>
                                <button type="button" onClick={handleContinueAsGuest} disabled={loading} style={{ backgroundColor: 'transparent', border: '1px solid rgba(255,255,255,0.2)', color: '#FFFFFF', padding: '10px', borderRadius: '10px', fontSize: '13px', fontWeight: '500', cursor: 'pointer', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '6px', marginTop: '6px' }}>
                                    <span>{t.guest}</span><ArrowRight style={{ width: '14px', height: '14px', transform: rtl ? 'scaleX(-1)' : 'none' }} />
                                </button>
                                {guest && <p style={{ margin: 0, fontSize: '11px', color: '#94A3B8', lineHeight: 1.6, display: 'flex', gap: '6px', alignItems: 'flex-start', textAlign: 'start' }}><ShieldCheck style={{ width: '13px', height: '13px', flexShrink: 0, marginTop: '2px' }} />{t.guestNote(guest)}</p>}
                            </>)}
                    </div>)}
            </div>
        </div>
    );
}
