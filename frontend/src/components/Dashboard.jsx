import { useState, useEffect, useRef } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Sparkles, CheckCircle, AlertCircle, DollarSign, Database, Download, FileText, TrendingUp, Menu, X, ArrowLeft, ArrowRight, Wrench, ShieldCheck, ShieldAlert, Lightbulb, Info, Link2, Loader2, Bot, RefreshCw, AlertTriangle, Trash2, Globe } from 'lucide-react';
import { exportBlocksPdf } from './pdfExport';
import { ChartView } from './charts';
import { dedupeCharts, fmtFull } from './chartUtils';
import ReportDocument from './ReportDocument';
import { getLang } from './auth';
import logoImg from '../basrar-logo.jpg';
import { T } from './i18n';
import { runAgent, approve, chat as sendChat, getDashboard, getMetrics, getReport, getAudit, downloadCleaned, errMsg, deleteSession } from './api';
import { CSS, chip } from './uiShared';
import { AgentActivity, ApprovalPanel, ChatPanel, EvidenceModal } from './AgentUI';

const COLOR_PRESETS = [
    {
        name: 'Basrar Signature',
        bg: '#F3EDE2',
        primary: '#334B68',
        accent: '#B08D57',
        cardBg: 'rgba(255, 255, 255, 0.94)',
        glow: '0 4px 18px rgba(51, 75, 104, 0.08)',
        light: true,
        text: '#243B5A',
        muted: '#405675',
        surface: '#FFFFFF',
        palette: ['#243B53', '#334B68', '#526D82', '#8C9EAD', '#B08D57']
    },
    {
        name: 'Midnight Blue & Gold',
        bg: '#0F172A',
        primary: '#3B82F6',
        accent: '#D4AF37',
        cardBg: 'rgba(30, 41, 59, 0.75)',
        glow: '0 0 20px rgba(59, 130, 246, 0.25)',
        light: false,
        text: '#F8FAFC',
        muted: '#CBD5E1',
        surface: '#1E293B',
        palette: ['#1D4ED8', '#3B82F6', '#60A5FA', '#93C5FD', '#BFDBFE']
    },
    {
        name: 'Dark Olive & Orange',
        bg: '#EDF4E8',
        primary: '#EA580C',
        accent: '#789477',
        cardBg: 'rgba(255, 255, 255, 0.92)',
        glow: '0 4px 18px rgba(120, 148, 119, 0.12)',
        light: true,
        text: '#C2410C',
        muted: '#9A3412',
        surface: '#FFFFFF',
        palette: ['#C2410C', '#EA580C', '#F97316', '#FB923C', '#FDBA74']
    },
    {
        name: 'Obsidian & Purple',
        bg: '#120E1E',
        primary: '#8B5CF6',
        accent: '#C084FC',
        cardBg: 'rgba(18, 14, 30, 0.8)',
        glow: '0 0 20px rgba(139, 92, 246, 0.25)',
        light: false,
        text: '#F8FAFC',
        muted: '#CBD5E1',
        surface: '#1E1633',
        palette: ['#5B21B6', '#7C3AED', '#8B5CF6', '#A78BFA', '#C4B5FD']
    },
    {
        name: 'Baby Pink & Sky',
        bg: '#EAF5FF',
        primary: '#DB2777',
        accent: '#38BDF8',
        cardBg: 'rgba(255, 255, 255, 0.94)',
        glow: '0 4px 18px rgba(219, 39, 119, 0.10)',
        light: true,
        text: '#9D174D',
        muted: '#831843',
        surface: '#FFFFFF',
        palette: ['#BE185D', '#DB2777', '#EC4899', '#F472B6', '#F9A8D4']
    }
];

const hasResultFor = (d) => !!(d && (d.kpis?.length || d.charts?.length));

export default function Dashboard() {
    const navigate = useNavigate(); const location = useLocation();
    const lang = getLang(); const t = T[lang]; const rtl = lang === 'AR';
    const sid = location.state?.sid || localStorage.getItem('basrar_session');

    const [preset, setPreset] = useState(() => { const n = Number(localStorage.getItem('basrar_theme')); return Number.isInteger(n) && n >= 0 && n < COLOR_PRESETS.length ? n : 0; });   // Basrar Signature is the default
    const theme = COLOR_PRESETS[preset];
    const isLight = !!theme.light;
    const fg = theme.text || (isLight ? '#0F172A' : '#F8FAFC');
    const subFg = theme.muted || (isLight ? '#475569' : '#CBD5E1');
    const softBorder = isLight ? 'rgba(15, 23, 42, 0.14)' : 'rgba(255, 255, 255, 0.16)';
    const softFill = isLight ? 'rgba(15, 23, 42, 0.05)' : 'rgba(255, 255, 255, 0.07)';
    const choosePreset = (i) => { setPreset(i); localStorage.setItem('basrar_theme', String(i)); };
    const [data, setData] = useState(null); const [pending, setPending] = useState([]); const [agentNote, setAgentNote] = useState('');
    const [busy, setBusy] = useState(null); const [live, setLive] = useState(null); const [error, setError] = useState(null); const [expired, setExpired] = useState(false);
    const [messages, setMessages] = useState([]); const [fallback, setFallback] = useState(null);
    const [menu, setMenu] = useState(false); const [exporting, setExporting] = useState(false);
    const [reportData, setReportData] = useState(null); const [modalChart, setModalChart] = useState(null); const [evidenceId, setEvidenceId] = useState(null);
    const reportRef = useRef(null); const chatLoaded = useRef(false);
    const goal = location.state?.goal || '';

    const fail = (e) => { const m = errMsg(e); if (m === 'SESSION_EXPIRED') setExpired(true); else setError(m); };
    const refresh = async () => {
        try {
            const d = await getDashboard(sid); setData(d); setPending(d.pending || []);
            if (!chatLoaded.current) {      // reopening an analysis brings its Ask-your-data conversation back
                chatLoaded.current = true;
                setMessages((d.chat_log || []).map((m) => ({ role: m.role, text: m.text, verification: m.verification, sources: m.sources, engine: m.engine })));
            }
        } catch (e) { fail(e); }
    };

    // run an agent call while polling live metrics
    const track = async (kind, fn) => {
        setBusy(kind); setError(null); setLive(null);
        const poll = setInterval(async () => { try { setLive(await getMetrics(sid)); } catch { /* ignore */ } }, 1500);
        try {
            const r = await fn();
            if (r.fallback_reason) setFallback(r.fallback_reason);
            if (r.status === 'needs_approval') { setPending(r.pending || []); setAgentNote(r.message || ''); }
            else { setAgentNote(''); if (r.message && kind === 'chat') setMessages((m) => [...m, { role: 'assistant', text: r.message, verification: r.verification, sources: r.sources, engine: r.engine }]); }
            if (r.status === 'max_steps') setError(r.message);
            await refresh(); return r;
        } catch (e) { fail(e); return null; }
        finally { clearInterval(poll); setBusy(null); setLive(null); }
    };

    const startRun = (offline = false, rerun = false) => track('run', () => runAgent(sid, goal || data?.goal || '', offline, rerun));
    const submitDecisions = (d) => track('approve', () => approve(sid, d));
    const askChat = async (text) => {
        setMessages((m) => [...m, { role: 'user', text }]);
        const r = await track('chat', () => sendChat(sid, text));
        if (!r) setMessages((m) => [...m, { role: 'assistant', text: t.chatFail }]);
    };

    useEffect(() => {
        if (!sid) return;
        const key = `bz_started_${sid}`;
        const timer = setTimeout(() => {
            if (location.state?.autoRun && !sessionStorage.getItem(key)) {
                sessionStorage.setItem(key, '1');
                startRun(false);
            } else {
                refresh();
            }
        }, 0);
        return () => clearTimeout(timer);
        // eslint-disable-next-line react-hooks/exhaustive-deps
    }, [sid]);

    /* ---------- exports ---------- */
    const exportPDF = async (rLang) => {
        setMenu(false); setExporting(true); setError(null);
        try {
            const rep = await getReport(sid, rLang);
            setReportData({ ...rep, lang: rLang });
            // let React render the report blocks and charts before capture
            await new Promise((resolve) => requestAnimationFrame(() => requestAnimationFrame(resolve)));
            await new Promise((resolve) => setTimeout(resolve, 250));
            if (document.fonts?.ready) await document.fonts.ready;
            const blocks = [...(reportRef.current?.querySelectorAll('[data-pdf-block]') || [])];
            await exportBlocksPdf(blocks, `Basrar_Executive_Report_${rLang}.pdf`, { title: rep.title || `Basrar Executive Report (${rLang})`, theme });        } catch (e) { fail(e); } finally { setExporting(false); setReportData(null); }
    };
    const [confirmDelete, setConfirmDelete] = useState(false);
    const removeThis = async () => { try { await deleteSession(sid); localStorage.removeItem('basrar_session'); navigate('/upload'); } catch (e) { fail(e); } };
    const exportAudit = async () => {
        setMenu(false);
        try {
            const a = await getAudit(sid);
            const url = URL.createObjectURL(new Blob([JSON.stringify(a, null, 2)], { type: 'application/json' }));
            const l = document.createElement('a'); l.href = url; l.download = 'Basrar_Audit_Log.json'; l.click(); URL.revokeObjectURL(url);
        } catch (e) { fail(e); }
    };
    const handleExportAction = (action) => {
        if (action === 'pdf_en') return exportPDF('EN');
        if (action === 'pdf_ar') return exportPDF('AR');
        if (action === 'csv') {
            setMenu(false);
            return downloadCleaned(sid).catch(fail);
        }
        if (action === 'audit') return exportAudit();
    };

    /* ---------- small renderers ---------- */
    const kpiIcon = (k) => (k === 'dollar' ? <DollarSign style={{ width: '24px', height: '24px' }} /> : k === 'database' ? <Database style={{ width: '24px', height: '24px' }} /> : k === 'activity' ? <TrendingUp style={{ width: '24px', height: '24px' }} /> : <Sparkles style={{ width: '24px', height: '24px' }} />);
    const opName = (op) => t.ops[op] || String(op).replace(/_/g, ' ');
    const who = (a) => (a.decision === 'rejected' ? [t.rejectedByYou, '#991B1B', '#FEE2E2'] : String(a.approved_by).startsWith('auto') ? [t.auto, '#1D4ED8', '#DBEAFE'] : a.approved_by === 'user(modified)' ? [t.byYouEdited, '#6D28D9', '#EDE9FE'] : [t.byYou, '#166534', '#DCFCE7']);
    const review = data?.review; const offlineMode = data?.mode === 'offline';
    const q = data?.quality; const cov = data?.coverage || {};
    const insightsBy = (k) => (data?.insights || []).filter((i) => (i.confidence || 'high') === k);
    const showFallback = (fallback || data?.fallback_reason) && !data?.offline_forced;
    const guardN = (data?.rejected_claims || []).length;
    const facts = data?.facts || {};
    const suggestions = hasResultFor(data) ? [facts.primary_dimension && facts.metric ? t.suggDim(facts.primary_dimension, facts.metric) : null, facts.date && facts.metric ? t.suggTrend(facts.metric) : null,
    facts.metric ? t.suggCorr(facts.metric) : null, t.suggQuality, t.suggAction].filter(Boolean) : []; const hasResult = hasResultFor(data);      // a real boolean: a numeric length here rendered a stray "0" in the page
    const rv = !review ? null : review.verdict === 'skipped' ? [t.rvSkipped, '#475569', '#E2E8F0'] : review.verdict === 'revise' ? [t.rvConcern, '#92400E', '#FEF3C7'] : (review.issues?.length ? [t.rvNotes, '#92400E', '#FEF3C7'] : [t.rvApproved, '#166534', '#DCFCE7']);
    const card = { backgroundColor: '#FFFFFF', padding: '28px', borderRadius: '16px', boxShadow: '0 4px 12px rgba(0,0,0,0.04)', marginBottom: '24px', border: '1px solid #D8CEC0' };
    const outBtn = { display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 14px', borderRadius: '8px', fontSize: '13px', fontWeight: 700 };

    if (!sid || expired) return (
        <div style={{ padding: '60px 20px', minHeight: '100vh', backgroundColor: '#EAE2D6', direction: rtl ? 'rtl' : 'ltr', fontFamily: 'system-ui, sans-serif', textAlign: 'center' }}>
            <style>{CSS}</style>
            <div style={{ ...card, maxWidth: '460px', margin: '60px auto' }}>
                <AlertCircle style={{ width: '40px', height: '40px', color: '#3A4D39' }} />
                <h2 style={{ color: '#0F172A' }}>{expired ? t.expired : t.noSession}</h2>
                {!expired && <p style={{ color: '#475569' }}>{t.noSessionSub}</p>}
                <button className="bz-btn" onClick={() => navigate('/upload')} style={{ ...outBtn, margin: '12px auto 0', border: 'none', backgroundColor: '#3A4D39', color: '#FFF' }}>{t.goUpload}</button>
            </div>
        </div>
    );

    const exportMenuItems = [
        { id: 'pdf_en', label: t.pdfEn, color: '#3A4D39', Icon: FileText },
        { id: 'pdf_ar', label: t.pdfAr, color: '#3A4D39', Icon: FileText },
        { id: 'csv', label: t.csv, color: '#10B981', Icon: Download },
        { id: 'audit', label: t.auditJson, color: '#6366F1', Icon: FileText },
    ];

    return (
        <div style={{ padding: '32px', minHeight: '100vh', backgroundColor: '#EAE2D6', color: '#1E293B', fontFamily: 'system-ui, sans-serif', direction: rtl ? 'rtl' : 'ltr' }}>
            <style>{CSS}</style>

            {/* top bar */}
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', backgroundColor: '#FFF', padding: '18px 24px', borderRadius: '16px', boxShadow: '0 4px 12px rgba(0,0,0,0.04)', marginBottom: '24px', border: '1px solid #D8CEC0', flexWrap: 'wrap', gap: '14px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
                    <button className="bz-btn" onClick={() => navigate('/upload')} style={{ ...outBtn, border: '1px solid #3A4D39', backgroundColor: 'transparent', color: '#3A4D39' }}>
                        {rtl ? <ArrowRight style={{ width: '15px', height: '15px' }} /> : <ArrowLeft style={{ width: '15px', height: '15px' }} />}{t.back}
                    </button>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}><Sparkles style={{ width: '20px', height: '20px' }} /><h2 style={{ fontSize: '18px', fontWeight: 'bold', margin: 0 }}>{t.title}</h2></div>
                </div>
                <div style={{ display: 'flex', gap: '10px', position: 'relative', flexWrap: 'wrap' }}>
                    <button className="bz-btn" onClick={() => { localStorage.setItem('basrar_lang', lang === 'EN' ? 'AR' : 'EN'); window.location.reload(); }} title="Switch language" style={{ ...outBtn, border: '1px solid #3A4D39', background: 'none', color: '#3A4D39' }}><Globe style={{ width: '14px', height: '14px' }} />{lang === 'EN' ? 'العربية' : 'English'}</button>
                    {confirmDelete ? (
                        <span role="alertdialog" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '13px', color: '#991B1B', fontWeight: 600 }}>
                            {t.confirmDelete}
                            <button className="bz-btn" onClick={removeThis} style={{ ...outBtn, border: 'none', backgroundColor: '#991B1B', color: '#FFF' }}>{t.deleteYes}</button>
                            <button className="bz-btn" onClick={() => setConfirmDelete(false)} style={{ ...outBtn, border: '1px solid #94A3B8', background: 'none', color: '#475569' }}>{t.deleteNo}</button>
                        </span>
                    ) : (
                        <button className="bz-btn" onClick={() => setConfirmDelete(true)} disabled={!!busy} aria-label={t.deleteAnalysis} style={{ ...outBtn, border: '1px solid #CBD5E1', background: 'none', color: '#64748B' }}><Trash2 style={{ width: '14px', height: '14px' }} />{t.deleteAnalysis}</button>)}
                    <button className="bz-btn" onClick={() => setMenu(!menu)} disabled={exporting || !!busy || !hasResult} style={{ ...outBtn, border: '1px solid #3A4D39', backgroundColor: '#3A4D39', color: '#FFF', boxShadow: '0 2px 8px rgba(58,77,57,0.3)' }}>
                        {exporting ? <Loader2 className="bz-spin" style={{ width: '14px', height: '14px' }} /> : <Download style={{ width: '14px', height: '14px' }} />}{exporting ? t.exporting : `${t.export} ▾`}
                    </button>
                    {menu && <>
                        <div onClick={() => setMenu(false)} style={{ position: 'fixed', inset: 0, zIndex: 99 }} />
                        <div style={{ position: 'absolute', insetInlineEnd: 0, top: '42px', backgroundColor: '#FFF', border: '1px solid #CBD5E1', borderRadius: '10px', boxShadow: '0 8px 24px rgba(0,0,0,0.15)', zIndex: 100, width: '260px', overflow: 'hidden' }}>
                            {exportMenuItems.map((item, i) => {
                                const IconComp = item.Icon;
                                return (
                                    <button key={item.id} type="button" onClick={() => handleExportAction(item.id)} style={{ width: '100%', padding: '11px 14px', textAlign: 'start', border: 'none', borderTop: i ? '1px solid #F1F5F9' : 'none', background: 'none', cursor: 'pointer', fontSize: '13px', display: 'flex', alignItems: 'center', gap: '8px', color: '#1E293B' }}>
                                        <IconComp style={{ width: '14px', height: '14px', color: item.color }} />{item.label}
                                    </button>
                                );
                            })}
                        </div></>}
                </div>
            </div>

            {error && <div style={{ display: 'flex', alignItems: 'center', gap: '10px', backgroundColor: '#FEF2F2', border: '1px solid #FCA5A5', color: '#991B1B', padding: '12px 16px', borderRadius: '12px', marginBottom: '24px', fontSize: '14px', flexWrap: 'wrap' }}>
                <AlertCircle style={{ width: '18px', height: '18px' }} /><span style={{ flex: 1 }}>{error}</span>
                <button className="bz-btn" onClick={() => startRun(true, true)} style={{ ...outBtn, border: '1px solid #991B1B', background: 'none', color: '#991B1B' }}>{t.runOffline}</button></div>}
            {showFallback && <div role="status" style={{ display: 'flex', alignItems: 'center', gap: '10px', backgroundColor: '#FFFBEB', border: '1px solid #FCD34D', color: '#92400E', padding: '10px 16px', borderRadius: '12px', marginBottom: '24px', fontSize: '13px' }}><Info style={{ width: '16px', height: '16px', flexShrink: 0 }} />{t.fallbackNote}</div>}
            {data?.stale && <div role="status" style={{ display: 'flex', alignItems: 'center', gap: '10px', backgroundColor: '#FEF2F2', border: '1px solid #FCA5A5', color: '#991B1B', padding: '10px 16px', borderRadius: '12px', marginBottom: '24px', fontSize: '13px', flexWrap: 'wrap' }}><AlertTriangle style={{ width: '16px', height: '16px', flexShrink: 0 }} /><span style={{ flex: 1 }}>{t.staleBanner}</span>
                <button className="bz-btn" onClick={() => startRun(false, true)} disabled={!!busy} style={{ ...outBtn, border: '1px solid #991B1B', background: 'none', color: '#991B1B' }}><RefreshCw style={{ width: '13px', height: '13px' }} />{t.rerun}</button></div>}
            {hasResultFor(data) && data?.lang && data.lang !== lang && <div role="status" style={{ display: 'flex', alignItems: 'center', gap: '10px', backgroundColor: '#F0F9FF', border: '1px solid #7DD3FC', color: '#0C4A6E', padding: '10px 16px', borderRadius: '12px', marginBottom: '24px', fontSize: '13px', flexWrap: 'wrap' }}><Globe style={{ width: '16px', height: '16px', flexShrink: 0 }} /><span style={{ flex: 1 }}>{t.langMismatch}</span>
                <button className="bz-btn" onClick={() => startRun(data.mode === 'offline', true)} disabled={!!busy} style={{ ...outBtn, border: '1px solid #0C4A6E', background: 'none', color: '#0C4A6E' }}><RefreshCw style={{ width: '13px', height: '13px' }} />{t.rerunInLang}</button></div>}
            {data?.restore_unverified && <div role="status" style={{ display: 'flex', alignItems: 'center', gap: '10px', backgroundColor: '#EFF6FF', border: '1px solid #93C5FD', color: '#1E3A8A', padding: '10px 16px', borderRadius: '12px', marginBottom: '24px', fontSize: '13px' }}><Info style={{ width: '16px', height: '16px', flexShrink: 0 }} />{t.restoreUnverified}</div>}

            {busy && <AgentActivity live={live} kind={busy} lang={lang} theme={theme} />}
            {!busy && pending.length > 0 && <ApprovalPanel key={pending.map((p) => p.id).join(',')} pending={pending} note={agentNote} lang={lang} busy={!!busy} onSubmit={submitDecisions} theme={theme} />}

            {!busy && data && !hasResult && pending.length === 0 && (
                <div style={{ ...card, textAlign: 'center' }}>
                    <Bot style={{ width: '36px', height: '36px', color: '#3A4D39' }} /><h3 style={{ margin: '8px 0' }}>{t.noAnalysis}</h3>
                    <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', flexWrap: 'wrap' }}>
                        <button className="bz-btn" onClick={() => startRun(false, true)} style={{ ...outBtn, border: 'none', backgroundColor: '#3A4D39', color: '#FFF' }}>{t.runNow}</button>
                        <button className="bz-btn" onClick={() => startRun(true, true)} style={{ ...outBtn, border: '1px solid #3A4D39', background: 'none', color: '#3A4D39' }}>{t.runOffline}</button>
                    </div>
                </div>
            )}

            {/* data understanding & cleaning */}
            {data && (data.audit?.length > 0 || hasResult) && (
                <div style={card}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px', flexWrap: 'wrap' }}>
                        <Wrench style={{ width: '20px', height: '20px', color: '#3B82F6' }} /><h3 style={{ fontSize: '18px', fontWeight: 'bold', margin: 0, flex: 1 }}>{t.quality}</h3>
                        <span style={chip('#166534', '#DCFCE7')}><ShieldCheck style={{ width: '12px', height: '12px' }} /> {t.origKept}</span>
                    </div>
                    {q && (
                        <div style={{ marginBottom: '18px' }}>
                            <div style={{ overflowX: 'auto', borderRadius: '10px', border: '1px solid #E2E8F0' }}>
                                <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: 'clamp(12px, 3.4vw, 13.5px)', tableLayout: 'fixed' }}>
                                    <colgroup><col style={{ width: '44%' }} /><col style={{ width: '28%' }} /><col style={{ width: '28%' }} /></colgroup>
                                    <thead><tr style={{ backgroundColor: '#F1F5F9' }}>{[t.qMetric, t.qBefore, t.qAfter].map((h) => <th key={h} scope="col" style={{ padding: '10px clamp(6px, 2vw, 14px)', textAlign: 'start', color: '#475569', fontSize: '12px', fontWeight: 800, overflowWrap: 'anywhere' }}>{h}</th>)}</tr></thead>
                                    <tbody>{q.items.map((it, i) => {
                                        const improved = it.key !== 'rows' && it.after < it.before;
                                        return (<tr key={i} style={{ borderTop: '1px solid #E2E8F0' }}>
                                            <th scope="row" style={{ padding: '10px clamp(6px, 2vw, 14px)', textAlign: 'start', fontWeight: 600, color: '#0F172A', overflowWrap: 'anywhere' }}>{it.key === 'rows' ? t.qRows : it.key === 'duplicates' ? t.qDupRows : t.qMissingOf(it.column)}</th>
                                            <td style={{ padding: '10px clamp(6px, 2vw, 14px)', color: '#475569', fontVariantNumeric: 'tabular-nums' }}>{fmtFull(it.before)}</td>
                                            <td style={{ padding: '10px clamp(6px, 2vw, 14px)', fontWeight: 700, fontVariantNumeric: 'tabular-nums', color: improved ? '#166534' : '#0F172A' }}>{fmtFull(it.after)}</td>
                                        </tr>);
                                    })}</tbody>
                                </table>
                            </div>
                            <p style={{ margin: '10px 0 0', fontSize: '12.5px', color: q.all_clear ? '#166534' : '#475569' }}>{q.items.length === 2 && q.all_clear ? t.qNoIssues : q.items.some((x) => x.key !== 'rows') && q.items.filter((x) => x.key !== 'rows').every((x) => x.after === 0) ? t.qClear : ''}</p>
                            {q.flagged_not_changed?.length > 0 && (
                                <div style={{ marginTop: '10px', padding: '10px 14px', borderRadius: '10px', backgroundColor: '#FFFBEB', border: '1px solid #FCD34D', fontSize: '12.5px', color: '#92400E', lineHeight: 1.8 }}>
                                    <strong>{t.qFlagged}: </strong>{q.flagged_not_changed.map((f) => `${f.column} — ${f.count} ${t.flagTypes[f.type] || f.type}`).join(' · ')}
                                </div>)}
                        </div>)}
                    <div style={{ borderTop: '1px solid #E2E8F0', paddingTop: '14px' }}>
                        <h4 style={{ margin: '0 0 10px 0', fontSize: '14px' }}>{t.audit}</h4>
                        {data.audit?.length ? data.audit.map((a, i) => {
                            const [lab, c, bg] = who(a); return (
                                <div key={i} style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap', padding: '8px 0', borderBottom: '1px dashed #E2E8F0', fontSize: '13px' }}>
                                    <strong>{opName(a.op)}</strong>{a.params?.column && <span style={chip('#1D4ED8', '#DBEAFE')}>{a.params.column}</span>}
                                    {a.decision !== 'rejected' && <span style={{ color: '#475569' }}>{a.rows_before} → {a.rows_after} · {a.affected} {t.affected}</span>}
                                    <span style={{ ...chip(c, bg), marginInlineStart: 'auto' }}>{lab}</span>
                                </div>);
                        }) : <p style={{ margin: 0, color: '#475569', fontSize: '13px' }}>{t.noChanges}</p>}
                    </div>
                </div>
            )}

            {reportData?.structured && <ReportDocument report={reportData} lang={reportData.lang} reportRef={reportRef} filename={data?.filename} theme={theme} />}            {/* main dashboard */}
            {hasResult && (
                <div style={{ backgroundColor: theme.bg, color: fg, padding: '36px', borderRadius: '20px', boxShadow: `0 15px 50px rgba(0,0,0,0.2), ${theme.glow}`, border: `1px solid ${theme.accent}40`, transition: 'all .4s ease' }}>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '26px', borderBottom: `1px solid ${theme.accent}30`, paddingBottom: '18px', flexWrap: 'wrap', gap: '16px' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
                            <div style={{ padding: '6px 14px', borderRadius: '12px', backgroundColor: '#EAE2D6', border: `1px solid ${theme.accent}`, boxShadow: theme.glow }}><img src={logoImg} alt="Basrar AI" style={{ height: '42px', objectFit: 'contain', display: 'block' }} /></div>
                            <div><div style={{ fontSize: '13px', color: theme.accent, fontWeight: 700 }}>www.basrar-analytics.com</div><div style={{ fontSize: '11px', color: subFg, marginTop: '2px' }}>{t.exec}</div></div>
                        </div>
                        <div className="no-export" style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                            {COLOR_PRESETS.map((p, i) => <button key={i} className="bz-btn" type="button" aria-pressed={preset === i} onClick={() => choosePreset(i)} style={{ padding: '6px 12px', fontSize: '11px', fontWeight: 700, borderRadius: '8px', border: preset === i ? `2px solid ${p.primary || p.accent}` : `1px solid ${p.light ? 'rgba(15,23,42,0.18)' : 'rgba(255,255,255,0.2)'}`, backgroundColor: p.bg, color: p.text || '#FFF', boxShadow: preset === i ? p.glow : 'none' }}>{t.themeNames?.[i] || p.name}</button>)}
                        </div>
                    </div>

                    {/* trust banner */}
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '22px' }}>
                        {offlineMode ? <span style={chip(isLight ? '#92400E' : '#FBBF24', isLight ? '#FEF3C7' : 'rgba(245,158,11,0.12)', isLight ? '#FCD34D' : 'rgba(245,158,11,0.4)')}><Info style={{ width: '12px', height: '12px' }} />{t.offline}</span>
                            : rv && <span style={chip(rv[1], rv[2])}>{review.verdict === 'skipped' ? <ShieldAlert style={{ width: '12px', height: '12px' }} /> : <ShieldCheck style={{ width: '12px', height: '12px' }} />}{t.review}: {rv[0]}</span>}
                        <span style={chip(isLight ? '#166534' : '#34D399', isLight ? '#DCFCE7' : 'rgba(16,185,129,0.12)', isLight ? '#86EFAC' : 'rgba(16,185,129,0.35)')}><CheckCircle style={{ width: '12px', height: '12px' }} />{t.verified}</span>
                        {guardN > 0 && <span style={chip(isLight ? '#92400E' : '#FBBF24', isLight ? '#FEF3C7' : 'rgba(245,158,11,0.12)', isLight ? '#FCD34D' : 'rgba(245,158,11,0.4)')}><ShieldAlert style={{ width: '12px', height: '12px' }} />{t.guardCaught(guardN)}</span>}
                        <button className="bz-btn no-export" onClick={() => startRun(false, true)} disabled={!!busy} title={t.rerunHint} style={chip(fg, softFill, softBorder)}><RefreshCw style={{ width: '11px', height: '11px' }} />{t.rerunAI}</button>
                        <button className="bz-btn no-export" onClick={() => startRun(true, true)} disabled={!!busy} title={t.rerunHint} style={chip(fg, softFill, softBorder)}><RefreshCw style={{ width: '11px', height: '11px' }} />{t.rerunLocal}</button>
                    </div>
                    {offlineMode && <p style={{ margin: '-8px 0 22px 0', fontSize: '12.5px', color: subFg }}>{t.offlineSub}</p>}

                    {data.ai_insights && <p style={{ fontSize: '15px', lineHeight: 1.8, color: fg, margin: '0 0 26px 0', padding: '16px 18px', borderRadius: '12px', backgroundColor: theme.cardBg, border: `1px solid ${theme.accent}35` }}>{data.ai_insights}</p>}

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '20px', marginBottom: '30px' }}>
                        {data.kpis.map((k, i) => (
                            <div key={i} className="bz-card" style={{ backgroundColor: theme.cardBg, backdropFilter: 'blur(12px)', padding: '22px', borderRadius: '16px', border: `1px solid ${theme.accent}35`, display: 'flex', justifyContent: 'space-between', alignItems: 'center', boxShadow: theme.glow }}>
                                <div>
                                    <p style={{ margin: '0 0 8px 0', fontSize: '13px', color: subFg, fontWeight: 700 }}>{k.title}</p>
                                    <h3 style={{ margin: 0, fontSize: '26px', fontWeight: 'bold', color: fg }}>{k.value}</h3>
                                    {k.change && <span style={{ fontSize: '12px', color: theme.primary, fontWeight: 600, marginTop: '6px', display: 'inline-block' }}>{k.change}</span>}
                                    {k.evidence_id && <button className="no-export" onClick={() => setEvidenceId(k.evidence_id)} title={`${t.backedBy} ${k.evidence_id}`} style={{ display: 'block', marginTop: '8px', background: 'none', border: 'none', cursor: 'pointer', color: subFg, fontSize: '11px', padding: 0 }}><Link2 style={{ width: '10px', height: '10px' }} /> {k.evidence_id}</button>}
                                </div>
                                <div style={{ padding: '14px', borderRadius: '14px', backgroundColor: `${theme.primary}22`, border: `1px solid ${theme.primary}40`, color: theme.primary }}>{kpiIcon(k.icon)}</div>
                            </div>))}
                    </div>

                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 440px), 1fr))', gap: '26px', marginBottom: '32px' }}>
                        {dedupeCharts(data.charts).map((chart) => (
                            <div key={chart.evidence_id || chart.title} className="bz-card" style={{ backgroundColor: theme.cardBg, backdropFilter: 'blur(12px)', padding: '26px', borderRadius: '18px', border: `1px solid ${theme.accent}35`, boxShadow: theme.glow }}>
                                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '16px', gap: '8px' }}>
                                    <h4 style={{ fontSize: '16px', fontWeight: 'bold', margin: 0, color: fg }}>{chart.title}</h4>
                                    <button className="no-export" onClick={() => setModalChart(chart)} title={t.viewInsights} style={{ background: 'none', border: 'none', cursor: 'pointer', color: theme.primary, padding: '4px' }}><Menu style={{ width: '18px', height: '18px' }} /></button>
                                </div>
                                <div style={{ height: chart.data?.length > 6 ? '330px' : '290px', width: '100%' }}><ChartView chart={chart} theme={theme} /></div>
                                {chart.description && <p style={{ margin: '14px 0 0 0', fontSize: '12.5px', color: subFg, lineHeight: 1.7 }}>{chart.description}</p>}
                            </div>))}
                    </div>

                    {data.insights?.length > 0 && <>
                        <h3 style={{ fontSize: '18px', margin: '0 0 6px 0', color: fg, display: 'flex', alignItems: 'center', gap: '8px' }}><Lightbulb style={{ width: '20px', height: '20px', color: theme.primary }} />{t.insights}</h3>
                        {[['high', t.confHigh, t.confHighSub, isLight ? '#15803D' : '#34D399', t.tierHigh], ['limited', t.confLimited, t.confLimitedSub, isLight ? '#B45309' : '#FBBF24', t.tierLimited], ['exploratory', t.confExploratory, t.confExploratorySub, isLight ? '#6D28D9' : '#C4B5FD', t.tierExploratory]].map(([k, title, sub, col, tier]) => insightsBy(k).length > 0 && (
                            <section key={k} style={{ marginBottom: '26px' }} aria-label={title}>
                                <div style={{ margin: '14px 0 12px' }}><div style={{ fontSize: '14px', fontWeight: 800, color: col }}>{title}</div><div style={{ fontSize: '12px', color: subFg }}>{sub}</div></div>
                                <div style={{ display: 'grid', gap: '12px' }}>
                                    {insightsBy(k).map((ins, i) => (
                                        <div key={i} style={{ backgroundColor: theme.cardBg, padding: '16px 18px', borderRadius: '14px', border: `1px solid ${theme.accent}30`, borderInlineStart: `4px solid ${col}` }}>
                                            <p style={{ margin: '0 0 8px 0', fontSize: '14.5px', lineHeight: 1.75, color: fg, fontWeight: 600 }}>{ins.text}</p>
                                            {ins.interpretation && <p style={{ margin: '0 0 6px 0', fontSize: '13px', lineHeight: 1.7, color: subFg }}><strong style={{ color: fg }}>{t.interpretation}: </strong>{ins.interpretation}</p>}
                                            {ins.action && <p style={{ margin: '0 0 8px 0', fontSize: '13px', lineHeight: 1.7, color: subFg }}><strong style={{ color: theme.primary }}>{t.action}: </strong>{ins.action}</p>}
                                            {ins.limitations && <p style={{ margin: '0 0 10px 0', fontSize: '12.5px', lineHeight: 1.7, color: isLight ? '#92400E' : '#FDE68A', backgroundColor: isLight ? 'rgba(245,158,11,0.12)' : 'rgba(245,158,11,0.10)', border: '1px solid rgba(245,158,11,0.32)', padding: '8px 12px', borderRadius: '10px' }}><strong>{t.limitations}: </strong>{ins.limitations}</p>}
                                            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', alignItems: 'center' }}>
                                                <span style={chip(col, softFill, softBorder)}><CheckCircle style={{ width: '11px', height: '11px' }} />{tier} · {t.verified}</span>
                                                {(ins.evidence_ids || []).map((e) => <button key={e} className="bz-btn no-export" onClick={() => setEvidenceId(e)} style={{ ...chip(fg, softFill, softBorder) }}><Link2 style={{ width: '10px', height: '10px' }} />{t.evidence} {e}</button>)}
                                            </div>
                                        </div>))}
                                </div>
                            </section>))}</>}

                    {data.recommendations?.length > 0 && <>
                        <h3 style={{ fontSize: '18px', margin: '0 0 14px 0', color: fg }}>{t.recs}</h3>
                        <div style={{ display: 'grid', gap: '12px', marginBottom: '24px' }}>
                            {data.recommendations.map((r, i) => (
                                <div key={i} style={{ backgroundColor: theme.cardBg, padding: '14px 18px', borderRadius: '10px', border: `1px solid ${theme.accent}30`, borderInlineStart: `4px solid ${theme.primary}` }}>
                                    <strong style={{ fontSize: '14px', color: theme.primary, display: 'block', marginBottom: '4px' }}>{r.title}</strong>
                                    <p style={{ margin: 0, fontSize: '13px', color: subFg, lineHeight: 1.6 }}><strong style={{ color: fg }}>{t.reasoning}:</strong> {r.reasoning}</p>
                                </div>))}
                        </div></>}

                    {cov.not_possible?.length > 0 && (
                        <div style={{ padding: '16px 18px', borderRadius: '12px', backgroundColor: theme.cardBg, border: `1px solid ${softBorder}`, marginBottom: '16px' }}>
                            <h4 style={{ margin: '0 0 4px 0', fontSize: '14px', color: fg, display: 'flex', alignItems: 'center', gap: '6px' }}><Info style={{ width: '15px', height: '15px' }} />{t.notPossible}</h4>
                            <p style={{ margin: '0 0 8px 0', fontSize: '12px', color: subFg }}>{t.notPossibleSub}</p>
                            <ul style={{ margin: 0, paddingInlineStart: '20px', fontSize: '13px', color: fg, lineHeight: 1.8 }}>{cov.not_possible.map((n, i) => <li key={i}><strong>{n.analysis}:</strong> {n.reason}</li>)}</ul>
                        </div>)}

                    {data.caveats?.length > 0 && (
                        <div style={{ padding: '16px 18px', borderRadius: '12px', backgroundColor: isLight ? 'rgba(245,158,11,0.10)' : 'rgba(245,158,11,0.08)', border: '1px solid rgba(245,158,11,0.35)' }}>
                            <h4 style={{ margin: '0 0 8px 0', fontSize: '14px', color: isLight ? '#92400E' : '#FBBF24', display: 'flex', alignItems: 'center', gap: '6px' }}><Info style={{ width: '15px', height: '15px' }} />{t.caveats}</h4>
                            <ul style={{ margin: 0, paddingInlineStart: '20px', fontSize: '13px', color: fg, lineHeight: 1.8 }}>{data.caveats.map((c, i) => <li key={i}>{c}</li>)}</ul>
                        </div>)}
                </div>
            )}

            {hasResult && <ChatPanel lang={lang} theme={theme} messages={messages} busy={busy === 'chat'} onSend={askChat} suggestions={suggestions} onEvidence={setEvidenceId} />}

            {modalChart && (
                <div onClick={() => setModalChart(null)} style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.6)', backdropFilter: 'blur(5px)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 1000, padding: '16px' }}>
                    <div onClick={(e) => e.stopPropagation()} className="bz-fade" style={{ backgroundColor: theme.surface || (isLight ? '#FFFFFF' : '#0F172A'), border: `2px solid ${theme.primary}`, padding: '28px', borderRadius: '16px', width: '480px', maxWidth: '100%', color: fg, position: 'relative' }}>
                        <button onClick={() => setModalChart(null)} style={{ position: 'absolute', top: '16px', insetInlineEnd: '16px', background: 'none', border: 'none', color: subFg, cursor: 'pointer' }}><X style={{ width: '20px', height: '20px' }} /></button>
                        <h3 style={{ margin: '0 0 14px 0', fontSize: '18px', color: theme.primary }}>{t.aiAnalysis}: {modalChart.title}</h3>
                        <p style={{ fontSize: '14px', lineHeight: 1.8, color: subFg, margin: '0 0 18px 0' }}>{modalChart.description}</p>
                        {modalChart.evidence_id && <button className="bz-btn" onClick={() => { setEvidenceId(modalChart.evidence_id); setModalChart(null); }} style={{ ...chip(fg, softFill, softBorder), marginBottom: '16px' }}><Link2 style={{ width: '11px', height: '11px' }} />{t.evidence} {modalChart.evidence_id}</button>}
                        <button className="bz-btn" onClick={() => setModalChart(null)} style={{ display: 'block', width: '100%', padding: '10px', backgroundColor: theme.primary, color: '#FFF', border: 'none', borderRadius: '8px', fontWeight: 600 }}>{t.close}</button>
                    </div>
                </div>)}
            {evidenceId && <EvidenceModal sid={sid} eid={evidenceId} lang={lang} theme={theme} onClose={() => setEvidenceId(null)} />}
        </div>
    );
}
