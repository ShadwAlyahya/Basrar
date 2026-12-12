import { useState, useRef, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { UploadCloud, FileSpreadsheet, ArrowRight, CheckCircle2, Cpu, Loader2, Sparkles, AlertCircle } from 'lucide-react';
import Header from './Header';
import logoImg from '../basrar-logo.jpg';
import { T } from './i18n';
import { createSession, suggest, errMsg, getLimits } from './api';
import { getLang, isGuest, clearIdentity } from './auth';
import { CSS, chip } from './uiShared';
export default function Upload() {
    const navigate = useNavigate();
    const lang = getLang(); const t = T[lang]; const rtl = lang === 'AR'; const guest = isGuest();
    const [limits, setLimits] = useState(null); const maxMb = limits?.max_upload_mb ?? 50;
    useEffect(() => { getLimits().then(setLimits).catch(() => { }); }, []);
    const exhausted = guest && limits && limits.analyses_used >= limits.analyses_allowed;
    const [file, setFile] = useState(null); const [session, setSession] = useState(null);
    const [goal, setGoal] = useState(''); const [questions, setQuestions] = useState([]);
    const [reading, setReading] = useState(false); const [suggesting, setSuggesting] = useState(false); const [starting, setStarting] = useState(false);
    const [error, setError] = useState(null); const [drag, setDrag] = useState(false); const input = useRef(null);

    const pick = async (f) => {
        if (!f) return;
        if (!/\.(csv|xlsx|xls)$/i.test(f.name)) { setError(t.badFormat); return; }
        if (f.size > maxMb * 1024 * 1024) { setError(t.fileTooBig(maxMb)); return; }
        if (exhausted) { setError(t.limitReached); return; }
        setError(null); setFile(f); setSession(null); setQuestions([]); setReading(true);
        try { setSession(await createSession(f)); getLimits().then(setLimits).catch(() => { }); } catch (e) { setError(errMsg(e)); setFile(null); } finally { setReading(false); }
    };
    const getSuggestions = async () => {
        setSuggesting(true); setError(null);
        try { setQuestions(await suggest(session.session_id, goal)); } catch (e) { setError(errMsg(e)); } finally { setSuggesting(false); }
    };
    const start = (e) => {
        e.preventDefault(); if (!session) return; setStarting(true);
        const sid = session.session_id; localStorage.setItem('basrar_session', sid);
        navigate('/dashboard', { state: { sid, goal, autoRun: true } });
    };

    const cols = session?.columns || []; const prev = session?.preview?.slice(0, 5) || [];
    return (
        <div style={{ minHeight: '100vh', backgroundColor: '#EAE2D6', display: 'flex', flexDirection: 'column', alignItems: 'center', fontFamily: 'system-ui, sans-serif', direction: rtl ? 'rtl' : 'ltr' }}>
            <style>{CSS}</style><Header />
            <div style={{ width: '100%', display: 'flex', flexDirection: 'column', alignItems: 'center', padding: '44px 20px 120px', boxSizing: 'border-box' }}>
                <div style={{ textAlign: 'center', marginBottom: '28px', width: '100%', maxWidth: '900px' }}>
                    <img src={logoImg} alt="Basrar AI" style={{ width: '100%', maxHeight: '200px', objectFit: 'contain', display: 'block', margin: '0 auto' }} />
                    <p style={{ fontSize: '15px', color: '#0F172A', fontWeight: 600, margin: '14px 0 0 0', lineHeight: 1.6 }}>{t.whoText}</p>
                </div>

                <form onSubmit={start} className="bz-fade" style={{ backgroundColor: '#0F172A', padding: '34px', borderRadius: '24px', width: '100%', maxWidth: '620px', border: '1px solid #D4AF3740', boxShadow: '0 20px 50px rgba(0,0,0,0.25)', color: '#FFF', boxSizing: 'border-box' }}>
                    <div onDragOver={(e) => { e.preventDefault(); setDrag(true); }} onDragLeave={() => setDrag(false)} onDrop={(e) => { e.preventDefault(); setDrag(false); pick(e.dataTransfer.files?.[0]); }} onClick={() => input.current?.click()}
                        style={{ border: `2px dashed ${drag ? '#D4AF37' : '#3B82F6'}`, borderRadius: '16px', padding: '28px 20px', textAlign: 'center', backgroundColor: drag ? 'rgba(212,175,55,0.08)' : 'rgba(30,41,59,0.5)', marginBottom: '18px', cursor: 'pointer', transition: 'all .2s' }}>
                        <input ref={input} type="file" accept=".csv,.xlsx,.xls" onChange={(e) => pick(e.target.files?.[0])} style={{ display: 'none' }} />
                        {reading ? <Loader2 className="bz-spin" style={{ width: '40px', height: '40px', color: '#3B82F6' }} /> : <UploadCloud style={{ width: '42px', height: '42px', color: '#3B82F6' }} />}
                        <h4 style={{ margin: '10px 0 4px 0', fontSize: '15px', color: '#E2E8F0' }}>{reading ? t.uploadingF : file ? file.name : t.pickFile}</h4>
                        <p style={{ margin: 0, fontSize: '12px', color: '#94A3B8' }}>CSV · XLSX · {maxMb}MB</p>
                    </div>

                    {error && <div style={{ display: 'flex', gap: '8px', alignItems: 'center', padding: '10px 14px', borderRadius: '10px', backgroundColor: 'rgba(239,68,68,0.12)', border: '1px solid rgba(239,68,68,0.4)', color: '#FCA5A5', fontSize: '13px', marginBottom: '16px' }}><AlertCircle style={{ width: '16px', height: '16px', flexShrink: 0 }} />{error}</div>}

                    {session && (
                        <div className="bz-fade" style={{ backgroundColor: '#1E293B', padding: '14px', borderRadius: '12px', marginBottom: '20px', border: '1px solid #334155' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '10px' }}>
                                <FileSpreadsheet style={{ width: '18px', height: '18px', color: '#10B981' }} />
                                <span style={{ fontSize: '13px', color: '#E2E8F0', flex: 1, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{file.name}</span>
                                <span style={chip('#34D399', 'rgba(16,185,129,0.12)', 'rgba(16,185,129,0.3)')}><CheckCircle2 style={{ width: '12px', height: '12px' }} />{session.rows.toLocaleString()} × {cols.length} {t.colsLabel}</span>
                            </div>
                            <div style={{ fontSize: '11px', color: '#94A3B8', textTransform: 'uppercase', letterSpacing: '.5px', marginBottom: '6px' }}>{t.preview}</div>
                            <div style={{ overflowX: 'auto', borderRadius: '8px', border: '1px solid #334155' }}>
                                <table style={{ borderCollapse: 'collapse', fontSize: '11.5px', width: '100%', direction: 'ltr' }}>
                                    <thead><tr>{cols.slice(0, 8).map((c) => <th key={c} style={{ padding: '6px 10px', textAlign: 'start', color: '#93C5FD', backgroundColor: '#0F172A', whiteSpace: 'nowrap' }}>{c}</th>)}</tr></thead>
                                    <tbody>{prev.map((r, i) => <tr key={i}>{cols.slice(0, 8).map((c) => <td key={c} style={{ padding: '5px 10px', color: '#CBD5E1', borderTop: '1px solid #334155', whiteSpace: 'nowrap', maxWidth: '140px', overflow: 'hidden', textOverflow: 'ellipsis' }}>{r[c]}</td>)}</tr>)}</tbody>
                                </table>
                            </div>
                        </div>)}

                    <div style={{ marginBottom: '18px', opacity: session ? 1 : 0.85 }}>
                        <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px', color: '#CBD5E1', marginBottom: '8px', fontWeight: 600 }}><Cpu style={{ width: '15px', height: '15px', color: '#3B82F6' }} />{t.objective}</label>
                        <input type="text" value={goal} disabled={!session} onChange={(e) => setGoal(e.target.value)} placeholder={t.objectivePh}
                            style={{ width: '100%', padding: '12px 14px', borderRadius: '10px', border: '1px solid #334155', backgroundColor: '#1E293B', color: '#FFF', fontSize: '13px', outline: 'none', boxSizing: 'border-box' }} />
                        {session && <button type="button" className="bz-btn" onClick={getSuggestions} disabled={suggesting} style={{ marginTop: '10px', ...chip('#FBBF24', 'rgba(212,175,55,0.1)', 'rgba(212,175,55,0.4)'), padding: '6px 12px' }}>
                            {suggesting ? <Loader2 className="bz-spin" style={{ width: '12px', height: '12px' }} /> : <Sparkles style={{ width: '12px', height: '12px' }} />}{t.suggestQ}</button>}
                        {questions.length > 0 && <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', marginTop: '10px' }}>
                            {questions.map((q, i) => <button key={i} type="button" className="bz-btn bz-fade" onClick={() => setGoal(q)} style={{ textAlign: 'start', padding: '8px 12px', borderRadius: '10px', border: '1px solid #334155', backgroundColor: 'rgba(255,255,255,0.04)', color: '#E2E8F0', fontSize: '12.5px', lineHeight: 1.5 }}>{q}</button>)}</div>}
                    </div>

                    <button type="submit" className="bz-btn" disabled={!session || starting} style={{ width: '100%', padding: '13px', borderRadius: '10px', border: 'none', backgroundColor: session ? '#2563EB' : '#334155', color: '#FFF', fontWeight: 'bold', fontSize: '14px', boxShadow: session ? '0 4px 16px rgba(59,130,246,0.35)' : 'none', display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '8px' }}>
                        {starting ? t.startingF : t.runAI}<ArrowRight style={{ width: '16px', height: '16px', transform: rtl ? 'scaleX(-1)' : 'none' }} />
                    </button>
                </form>

                {limits && (
                    <div role="note" style={{ width: '100%', maxWidth: '620px', marginTop: '14px', padding: '12px 16px', borderRadius: '12px', backgroundColor: 'rgba(15,23,42,0.06)', border: '1px solid rgba(58,77,57,0.25)', fontSize: '12.5px', color: '#0F172A', lineHeight: 1.7, boxSizing: 'border-box' }}>
                        <div>{guest ? t.limitGuest(limits.analyses_used, limits.analyses_allowed, limits.retention_hours) : t.limitUser(limits.retention_days)}</div>
                        <div style={{ color: '#3A4D39' }}>{t.privacyNote}</div>
                        {guest && <button type="button" onClick={() => { clearIdentity(); navigate('/'); }} style={{ marginTop: '6px', padding: 0, border: 'none', background: 'none', color: '#1D4ED8', fontWeight: 700, cursor: 'pointer', fontSize: '12.5px', textDecoration: 'underline' }}>{t.createAccount}</button>}
                    </div>)}

                <div style={{ textAlign: 'center', marginTop: '90px', maxWidth: '540px' }}>
                    <h3 style={{ fontSize: '20px', fontWeight: 800, color: '#000', margin: '0 0 10px 0' }}>{t.whoTitle}</h3>
                    <p style={{ fontSize: '14px', color: '#111827', lineHeight: 1.7, margin: 0, fontWeight: 500 }}>{t.whoText}</p>
                </div>
            </div>
        </div>
    );
}