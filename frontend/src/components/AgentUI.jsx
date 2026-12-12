import { useState, useEffect, useRef } from 'react';
import { Loader2, Bot, Check, X, Pencil, Send, ShieldCheck, ShieldAlert, Activity, Info } from 'lucide-react';
import { getEvidence } from './api';
import { T, TOOL_LABELS } from './i18n';
import { chip } from './uiShared';

/* ---------------- live agent activity ---------------- */
export function AgentActivity({ live, kind, lang, theme }) {
    const t = T[lang]; const labels = TOOL_LABELS[lang];
    const [sec, setSec] = useState(0);
    useEffect(() => { const id = setInterval(() => setSec((x) => x + 1), 1000); return () => clearInterval(id); }, []);
    const phase = kind === 'approve' ? t.phaseApprove : kind === 'chat' ? t.phaseChat : t.phaseRun;
    const recent = [...(live?.recent_tools || [])].reverse().slice(0, 6);
    const stat = (label, v, warn) => (
        <div style={{ flex: '1 1 120px', padding: '10px 12px', borderRadius: '12px', backgroundColor: 'rgba(255,255,255,0.05)', border: `1px solid ${warn && v > 0 ? '#F59E0B' : 'rgba(255,255,255,0.1)'}` }}>
            <div style={{ fontSize: '20px', fontWeight: 800, color: warn && v > 0 ? '#FBBF24' : '#FFF' }}>{v ?? 0}</div>
            <div style={{ fontSize: '11px', color: '#94A3B8', marginTop: '2px' }}>{label}</div>
        </div>
    );
    const row = (tool, i) => {
        const bad = tool.status === 'rejected', err = tool.status === 'error', wait = tool.status === 'awaiting_user_approval';
        const color = bad ? '#FBBF24' : err ? '#F87171' : wait ? '#60A5FA' : '#34D399';
        return (
            <div key={i} className="bz-fade" style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '12.5px', color: i === 0 ? '#F8FAFC' : '#94A3B8', padding: '4px 0' }}>
                <span style={{ color, fontWeight: 800, width: '14px' }}>{bad ? '⚠' : err ? '↻' : wait ? '⏸' : '✓'}</span>
                <span>{labels[tool.name] || tool.name}</span>
                {bad && <span style={{ color: '#FBBF24', fontSize: '11px' }}>· {t.rejected}</span>}
                {err && <span style={{ color: '#F87171', fontSize: '11px' }}>· {t.recovering}</span>}
            </div>
        );
    };
    return (
        <div className="bz-fade" style={{ backgroundColor: '#0F172A', color: '#FFF', padding: '24px', borderRadius: '18px', border: `1px solid ${theme.accent}55`, boxShadow: theme.glow, marginBottom: '24px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px', flexWrap: 'wrap' }}>
                <Loader2 className="bz-spin" style={{ width: '22px', height: '22px', color: theme.accent }} />
                <div style={{ flex: 1, minWidth: '200px' }}>
                    <div style={{ fontWeight: 800, fontSize: '16px' }}>{t.working}</div>
                    <div className="bz-pulse" style={{ fontSize: '12.5px', color: '#94A3B8' }}>{phase}…</div>
                </div>
                <span style={chip('#CBD5E1', 'rgba(255,255,255,0.08)')}>{t.elapsed}: {Math.floor(sec / 60)}:{String(sec % 60).padStart(2, '0')}</span>
            </div>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', marginBottom: '16px' }}>
                {stat(t.steps, live?.steps)}{stat(t.toolCalls, live?.tool_calls)}{stat(t.guard, live?.rejections, true)}{stat(t.reviews, live?.critic_rounds)}
            </div>
            <div style={{ fontSize: '11px', letterSpacing: '.6px', textTransform: 'uppercase', color: '#94A3B8', marginBottom: '6px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                <Activity style={{ width: '12px', height: '12px' }} /> {t.live}
            </div>
            <div style={{ minHeight: '60px' }}>{recent.length ? recent.map(row) : <div className="bz-pulse" style={{ fontSize: '12.5px', color: '#94A3B8' }}>…</div>}</div>
        </div>
    );
}

/* ---------------- approval cards ---------------- */
export function ApprovalPanel({ pending, note, lang, busy, onSubmit, theme }) {
    const t = T[lang];
    const [choice, setChoice] = useState({});
    const [edits, setEdits] = useState({});
    const allDecided = pending.every((p) => choice[p.id]);
    const setAll = (v) => setChoice(Object.fromEntries(pending.map((p) => [p.id, v])));
    const submit = () => {
        const d = {};
        pending.forEach((p) => { d[p.id] = choice[p.id] === 'reject' ? false : (edits[p.id] || true); });
        onSubmit(d);
    };
    const pickMethod = (p, m) => {
        setEdits((e) => { const n = { ...e }; if (m === (p.params.method || 'median')) delete n[p.id]; else n[p.id] = { method: m }; return n; });
        setChoice((c) => ({ ...c, [p.id]: 'approve' }));
    };
    const btn = (active, color, onClick, icon, label) => (
        <button className="bz-btn" onClick={onClick} style={{
            display: 'flex', alignItems: 'center', gap: '6px', padding: '8px 16px', borderRadius: '10px', fontSize: '13px', fontWeight: 700,
            border: `1.5px solid ${color}`, backgroundColor: active ? color : 'transparent', color: active ? '#FFF' : color
        }}>{icon}{label}</button>
    );
    return (
        <div className="bz-fade" style={{ backgroundColor: '#FFFFFF', border: `2px solid ${theme?.accent || '#D4AF37'}`, borderRadius: '18px', padding: '26px', marginBottom: '24px', boxShadow: '0 8px 28px rgba(212,175,55,0.18)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px' }}>
                <ShieldCheck style={{ width: '24px', height: '24px', color: theme?.primary || '#3A4D39' }} />
                <h3 style={{ margin: 0, fontSize: '19px', fontWeight: 800, color: '#0F172A' }}>{t.needsYou}</h3>
            </div>
            <p style={{ margin: '0 0 14px 0', fontSize: '13px', color: '#475569' }}>{t.needsYouSub}</p>
            {note && (
                <div style={{ display: 'flex', gap: '10px', padding: '12px 14px', borderRadius: '12px', backgroundColor: '#F1F5F9', marginBottom: '16px', fontSize: '13.5px', lineHeight: 1.7, color: '#1E293B' }}>
                    <Bot style={{ width: '18px', height: '18px', flexShrink: 0, marginTop: '3px', color: theme?.primary || '#3A4D39' }} />
                    <div><strong style={{ display: 'block', fontSize: '11px', color: '#475569', textTransform: 'uppercase', letterSpacing: '.5px' }}>{t.agentSays}</strong>{note}</div>
                </div>
            )}
            <div style={{ display: 'grid', gap: '14px' }}>
                {pending.map((p) => {
                    const pv = p.preview || {}; const pct = pv.rows_before ? ((pv.affected / pv.rows_before) * 100).toFixed(1) : '0';
                    const drift = Object.entries(pv.column_sum_drift_pct || {}); const ch = choice[p.id];
                    const method = edits[p.id]?.method || p.params.method;
                    return (
                        <div key={p.id} style={{ border: `1.5px solid ${ch === 'approve' ? '#10B981' : ch === 'reject' ? '#EF4444' : '#E2E8F0'}`, borderRadius: '14px', padding: '16px', backgroundColor: '#F8FAFC' }}>
                            <div style={{ display: 'flex', justifyContent: 'space-between', gap: '10px', flexWrap: 'wrap', marginBottom: '6px' }}>
                                <strong style={{ fontSize: '15px', color: '#0F172A' }}>{t.ops[p.operation] || p.operation}</strong>
                                <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                                    {p.params.column && <span style={chip('#1D4ED8', '#DBEAFE')}>{t.column}: {p.params.column}</span>}
                                    {method && <span style={chip('#6D28D9', '#EDE9FE')}>{t.methods[method] || method}</span>}
                                </div>
                            </div>
                            <div style={{ fontSize: '12.5px', color: '#475569', marginBottom: '8px' }}>{t.opHelp[p.operation]}</div>
                            {p.reason && <div style={{ fontSize: '13px', color: '#334155', marginBottom: '10px', paddingInlineStart: '10px', borderInlineStart: `3px solid ${theme?.accent || '#D4AF37'}` }}>{p.reason}</div>}
                            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '12px' }}>
                                <span style={chip('#0F172A', '#E2E8F0')}>{t.rows}: {pv.rows_before} → <strong>{pv.rows_after}</strong></span>
                                <span style={chip('#92400E', '#FEF3C7')}>{pv.affected} {t.affected} ({pct}%)</span>
                                {drift.map(([c, v]) => <span key={c} style={chip(Math.abs(v) >= 5 ? '#991B1B' : '#475569', Math.abs(v) >= 5 ? '#FEE2E2' : '#F1F5F9')}>{t.sumShift}: {c} {v > 0 ? '+' : ''}{v}%</span>)}
                            </div>
                            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
                                {btn(ch === 'approve', '#047857', () => setChoice({ ...choice, [p.id]: 'approve' }), <Check style={{ width: '15px', height: '15px' }} />, t.approve)}
                                {btn(ch === 'reject', '#DC2626', () => setChoice({ ...choice, [p.id]: 'reject' }), <X style={{ width: '15px', height: '15px' }} />, t.reject)}
                                {p.operation === 'impute' && (
                                    <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '12.5px', color: '#475569' }}>
                                        <Pencil style={{ width: '13px', height: '13px' }} /> {t.method}:
                                        <select value={method || 'median'} onChange={(e) => pickMethod(p, e.target.value)} style={{ padding: '5px 8px', borderRadius: '8px', border: '1px solid #CBD5E1', backgroundColor: '#FFF', fontSize: '12.5px' }}>
                                            {['median', 'mean', 'mode'].map((m) => <option key={m} value={m}>{t.methods[m]}</option>)}
                                        </select>
                                    </label>
                                )}
                            </div>
                        </div>
                    );
                })}
            </div>
            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center', marginTop: '20px' }}>
                <button className="bz-btn" onClick={submit} disabled={!allDecided || busy} style={{ padding: '11px 22px', borderRadius: '12px', border: 'none', backgroundColor: theme?.primary || '#3A4D39', color: '#FFF', fontWeight: 800, fontSize: '14px', boxShadow: theme?.glow || '0 4px 14px rgba(58,77,57,0.35)' }}>
                    {t.apply}
                </button>
                {pending.length > 1 && <>
                    <button className="bz-btn" onClick={() => setAll('approve')} style={{ padding: '9px 14px', borderRadius: '10px', border: '1px solid #059669', background: 'none', color: '#047857', fontWeight: 700, fontSize: '12.5px' }}>{t.approveAll}</button>
                    <button className="bz-btn" onClick={() => setAll('reject')} style={{ padding: '9px 14px', borderRadius: '10px', border: '1px solid #DC2626', background: 'none', color: '#DC2626', fontWeight: 700, fontSize: '12.5px' }}>{t.rejectAll}</button>
                </>}
                {!allDecided && <span style={{ fontSize: '12px', color: '#475569' }}>{t.decideAll}</span>}
            </div>
        </div>
    );
}

/* ---------------- chat ---------------- */
export function ChatPanel({ lang, theme, messages, busy, onSend, suggestions, onEvidence }) {
    const t = T[lang]; const [text, setText] = useState(''); const end = useRef(null);
    useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'nearest' }); }, [messages, busy]);
    const send = (v) => { const m = (v ?? text).trim(); if (!m || busy) return; setText(''); onSend(m); };
    return (
        <div style={{ backgroundColor: '#0F172A', color: '#FFF', borderRadius: '20px', padding: '26px', marginTop: '24px', border: `1px solid ${theme.accent}40`, boxShadow: theme.glow }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '4px' }}>
                <Bot style={{ width: '22px', height: '22px', color: theme.accent }} />
                <h3 style={{ margin: 0, fontSize: '18px', fontWeight: 800 }}>{t.chatTitle}</h3>
            </div>
            <p style={{ margin: '0 0 16px 0', fontSize: '12.5px', color: '#94A3B8' }}>{t.chatHint}</p>
            <div className="bz-scroll" role="log" aria-live="polite" style={{ maxHeight: '420px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '12px', paddingInlineEnd: '4px', marginBottom: '14px' }}>
                {messages.length === 0 && (
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                        {(suggestions?.length ? suggestions : t.sugg).map((q) => <button key={q} className="bz-btn" onClick={() => send(q)} style={{ ...chip('#E2E8F0', 'rgba(255,255,255,0.07)', 'rgba(255,255,255,0.15)'), padding: '8px 14px', fontSize: '12.5px' }}>{q}</button>)}
                    </div>
                )}
                {messages.map((m, i) => (
                    <div key={i} className="bz-fade" style={{ alignSelf: m.role === 'user' ? 'flex-end' : 'flex-start', maxWidth: '88%' }}>
                        <div style={{
                            padding: '12px 16px', borderRadius: '16px', fontSize: '14px', lineHeight: 1.75, whiteSpace: 'pre-wrap',
                            backgroundColor: m.role === 'user' ? theme.primary : 'rgba(255,255,255,0.08)', color: '#FFF', border: m.role === 'user' ? 'none' : '1px solid rgba(255,255,255,0.1)'
                        }}>{m.text}</div>
                        {m.role === 'assistant' && (m.engine === 'offline' || m.sources?.length > 0) && (
                            <div style={{ marginTop: '6px', display: 'flex', gap: '6px', flexWrap: 'wrap', alignItems: 'center' }}>
                                {m.engine === 'offline' && <span style={chip('#FBBF24', 'rgba(245,158,11,0.12)', 'rgba(245,158,11,0.4)')}>{t.chatLocal}</span>}
                                {m.sources?.length > 0 && <span style={{ fontSize: '11px', color: '#94A3B8' }}>{t.chatSources}:</span>}
                                {(m.sources || []).slice(0, 6).map((e) => <button key={e} type="button" className="bz-btn" onClick={() => onEvidence?.(e)} style={chip('#CBD5E1', 'rgba(255,255,255,0.07)', 'rgba(255,255,255,0.15)')}>{e}</button>)}
                            </div>
                        )}
                        {m.role === 'assistant' && m.verification && (
                            <div style={{ marginTop: '6px' }}>
                                {m.verification.ok
                                    ? <span style={chip('#34D399', 'rgba(16,185,129,0.12)', 'rgba(16,185,129,0.35)')}><ShieldCheck style={{ width: '12px', height: '12px' }} /> {t.chatOk}</span>
                                    : <span style={chip('#FBBF24', 'rgba(245,158,11,0.12)', 'rgba(245,158,11,0.4)')}><ShieldAlert style={{ width: '12px', height: '12px' }} /> {m.verification.unverified_numbers.length} {t.chatBad}</span>}
                            </div>
                        )}
                    </div>
                ))}
                {busy && <div className="bz-pulse" style={{ display: 'flex', gap: '8px', alignItems: 'center', fontSize: '13px', color: '#94A3B8' }}><Loader2 className="bz-spin" style={{ width: '14px', height: '14px' }} /> {t.thinking}</div>}
                <div ref={end} />
            </div>
            <div style={{ display: 'flex', gap: '10px' }}>
                <input value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => e.key === 'Enter' && send()} placeholder={t.placeholder} disabled={busy} aria-label={t.chatTitle} maxLength={2000}
                    style={{ flex: 1, padding: '13px 16px', borderRadius: '12px', border: '1px solid #334155', backgroundColor: '#1E293B', color: '#FFF', fontSize: '14px', outline: 'none' }} />
                <button className="bz-btn" onClick={() => send()} disabled={busy || !text.trim()} aria-label="Send" style={{ padding: '0 18px', borderRadius: '12px', border: 'none', backgroundColor: theme.primary, color: '#FFF' }}>
                    <Send style={{ width: '18px', height: '18px', transform: lang === 'AR' ? 'scaleX(-1)' : 'none' }} />
                </button>
            </div>
        </div>
    );
}

/* ---------------- evidence modal ---------------- */
export function EvidenceModal({ sid, eid, lang, theme, onClose }) {
    const t = T[lang]; const [ev, setEv] = useState(null); const [err, setErr] = useState(null);
    useEffect(() => { getEvidence(sid, eid).then(setEv).catch((e) => setErr(e.message)); }, [sid, eid]);
    const rows = ev?.result?.rows;
    return (
        <div onClick={onClose} style={{ position: 'fixed', inset: 0, backgroundColor: 'rgba(0,0,0,0.65)', backdropFilter: 'blur(5px)', display: 'flex', justifyContent: 'center', alignItems: 'center', zIndex: 1000, padding: '16px' }}>
            <div onClick={(e) => e.stopPropagation()} className="bz-fade" style={{ backgroundColor: '#0F172A', border: `2px solid ${theme.accent}`, borderRadius: '16px', padding: '26px', width: '560px', maxWidth: '100%', maxHeight: '85vh', overflowY: 'auto', color: '#FFF' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
                    <h3 style={{ margin: 0, fontSize: '17px', color: theme.accent }}>{t.evTitle} {eid}</h3>
                    <button onClick={onClose} style={{ background: 'none', border: 'none', color: '#94A3B8', cursor: 'pointer' }}><X style={{ width: '20px', height: '20px' }} /></button>
                </div>
                {!ev && !err && <div style={{ color: '#94A3B8' }}>{t.loading}</div>}
                {err && <div style={{ color: '#F87171' }}>{err}</div>}
                {ev && <>
                    <div style={{ fontSize: '13px', color: '#CBD5E1', marginBottom: '10px' }}>{t.evTool}: <code style={{ color: theme.accent }}>{ev.tool}</code></div>
                    <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginBottom: '14px' }}>
                        {Object.entries(ev.args || {}).filter(([, v]) => v !== null && v !== undefined).map(([k, v]) => <span key={k} style={chip('#E2E8F0', 'rgba(255,255,255,0.08)')}>{k}={String(v)}</span>)}
                    </div>
                    {Array.isArray(rows) ? (
                        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '13px' }}><tbody>
                            {rows.slice(0, 14).map((r, i) => <tr key={i} style={{ borderBottom: '1px solid rgba(255,255,255,0.08)' }}><td style={{ padding: '6px 4px', color: '#CBD5E1' }}>{typeof r === 'object' ? r.name : r}</td><td style={{ padding: '6px 4px', textAlign: 'end', fontWeight: 700 }}>{typeof r === 'object' ? Number(r.value).toLocaleString('en-US', { maximumFractionDigits: 2 }) : ''}</td></tr>)}
                        </tbody></table>
                    ) : <pre style={{ fontSize: '12px', color: '#CBD5E1', whiteSpace: 'pre-wrap', margin: 0 }}>{JSON.stringify(ev.result, null, 2).slice(0, 1200)}</pre>}
                    {Array.isArray(rows) && rows.length > 14 && <div style={{ fontSize: '11px', color: '#94A3B8', marginTop: '8px' }}><Info style={{ width: '11px', height: '11px' }} /> {t.evMore}</div>}
                </>}
            </div>
        </div>
    );
}
