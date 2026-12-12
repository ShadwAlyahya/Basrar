// Off-screen, print-oriented executive report. Every section is one `data-pdf-block` so the PDF paginator never cuts a table, chart or card.
// All numbers come from the SAME verified snapshot the dashboard shows (report.structured); nothing is recalculated here.
import { ChartView } from './charts';
import { dedupeCharts, fmtFull } from './chartUtils';
import logoImg from '../basrar-logo.jpg';

const RL = {
    EN: {
        brand: 'BASRAR · EXECUTIVE INTELLIGENCE', dataset: 'Dataset', date: 'Prepared', mode: 'Analysis mode', modeAI: 'AI-assisted, every number verified', modeLocal: 'Rule-based engine (no AI), every number verified',
        kpis: 'Key metrics', summary: 'Executive summary', quality: 'Data quality and cleaning', metric: 'Metric', before: 'Before cleaning', after: 'After cleaning', rows: 'Rows', dup: 'Duplicate rows', missing: (c) => `Missing values: ${c}`,
        flagged: 'Flagged for review (not changed)', clean: 'No missing values or duplicates remain after cleaning.', changes: 'Changes applied to your data', none: 'No changes were applied; the original data is untouched.',
        rejected: 'Rejected by you', auto: 'Automatic · safe', byYou: 'Approved by you', byYouEdited: 'Approved by you (edited)',
        high: 'High-confidence findings', limited: 'Important findings, with limitations', exploratory: 'Exploratory observations',
        interp: 'What it means', action: 'Suggested next step', limits: 'Limitations', evidence: 'Evidence', charts: 'Charts', recs: 'Recommendations',
        reliability: 'Reliability and statistical warnings', notPossible: 'Analyses not performed (the file does not support them)', provenance: 'Method and data provenance',
        provText: 'Every figure in this report was computed from your data by an auditable tool and is traceable to its evidence. Unsupported claims are rejected before they can appear.',
        sha: 'Original file SHA-256', fp: 'Cleaned-data fingerprint', rowsOrig: 'Original rows', rowsNow: 'Rows analysed', guard: 'Unsupported claims rejected', narrative: 'Analyst narrative', confidential: 'Confidential Executive Document',
        flagTypes: { extreme_outliers: 'extreme values', outliers_iqr: 'unusual values', negative_values: 'negative values' }, cont: 'continued', langNote: 'Note: the findings in this report were written in Arabic. Re-run the analysis in English to get them in English; every number is identical.', stale: 'Note: this report shows the last completed analysis.',
    },
    AR: {
        brand: 'بصرار · الذكاء التنفيذي', dataset: 'مجموعة البيانات', date: 'تاريخ الإعداد', mode: 'وضع التحليل', modeAI: 'بمساعدة الذكاء الاصطناعي، وكل رقم مُتحقَّق منه', modeLocal: 'المحرك القائم على القواعد (بدون ذكاء اصطناعي)، وكل رقم مُتحقَّق منه',
        kpis: 'المؤشرات الرئيسية', summary: 'الملخص التنفيذي', quality: 'جودة البيانات والتنظيف', metric: 'المؤشر', before: 'قبل التنظيف', after: 'بعد التنظيف', rows: 'الصفوف', dup: 'الصفوف المكررة', missing: (c) => `قيم مفقودة: ${c}`,
        flagged: 'مُعلَّمة للمراجعة (لم تُعدَّل)', clean: 'لا توجد قيم مفقودة أو مكررة بعد التنظيف.', changes: 'التعديلات المطبقة على بياناتك', none: 'لم تُطبَّق أي تعديلات؛ البيانات الأصلية كما هي.',
        rejected: 'رفضتَها', auto: 'تلقائي · آمن', byYou: 'وافقتَ عليها', byYouEdited: 'وافقتَ عليها (بعد تعديل)',
        high: 'نتائج عالية الثقة', limited: 'نتائج مهمة مع وجود قيود', exploratory: 'ملاحظات استكشافية',
        interp: 'ماذا تعني', action: 'الخطوة المقترحة', limits: 'القيود', evidence: 'الدليل', charts: 'الرسوم البيانية', recs: 'التوصيات',
        reliability: 'الموثوقية والتحذيرات الإحصائية', notPossible: 'تحليلات لم تُنفَّذ (الملف لا يدعمها)', provenance: 'المنهجية ومصدر البيانات',
        provText: 'كل رقم في هذا التقرير حُسب من بياناتك بأداة قابلة للتدقيق ويمكن تتبعه إلى دليله. تُرفض الادعاءات غير المدعومة قبل أن تظهر.',
        sha: 'بصمة الملف الأصلي SHA-256', fp: 'بصمة البيانات بعد التنظيف', rowsOrig: 'الصفوف الأصلية', rowsNow: 'الصفوف المحلَّلة', guard: 'ادعاءات غير مدعومة رُفضت', narrative: 'سرد المحلل', confidential: 'وثيقة تنفيذية سرية',
        flagTypes: { extreme_outliers: 'قيم متطرفة جدًا', outliers_iqr: 'قيم غير معتادة', negative_values: 'قيم سالبة' }, cont: 'متابعة', langNote: 'ملاحظة: كُتبت نتائج هذا التقرير بالإنجليزية. أعد تشغيل التحليل بالعربية للحصول عليها بالعربية؛ وجميع الأرقام متطابقة.', stale: 'ملاحظة: يعرض هذا التقرير آخر تحليل مكتمل.',
    },
};

const tierColor = { high: '#166534', limited: '#92400E', exploratory: '#6D28D9' };
const splitText = (value, max = 1400) => {
    const out = []; let cur = '';
    for (const w of String(value || '').trim().split(/(\s+)/)) { if ((cur + w).length > max && cur) { out.push(cur.trim()); cur = w.trimStart(); } else cur += w; }
    if (cur.trim()) out.push(cur.trim()); return out;
};

// The structured summary and the narrative introduction often say the same thing (always so in rule-based mode): print each idea once.
const distinctParagraphs = (parts) => {
    const norm = (x) => String(x || '').replace(/\s+/g, ' ').trim().toLowerCase();
    const kept = [];
    for (const p of parts.filter(Boolean)) {
        const n = norm(p);
        if (!n || kept.some((k) => norm(k).includes(n) || n.includes(norm(k)) && n.length === norm(k).length)) continue;
        const i = kept.findIndex((k) => n.includes(norm(k)));      // the new one contains an earlier one: keep the fuller text
        if (i >= 0) kept[i] = p; else kept.push(p);
    }
    return kept.join('\n\n');
};

function Table({ head, rows, thStyle, tdStyle }) {
    return (
        <table style={{ width: '100%', borderCollapse: 'collapse' }}>
            <thead><tr>{head.map((h, i) => <th key={i} style={thStyle}>{h}</th>)}</tr></thead>
            <tbody>{rows.map((r, i) => <tr key={i}>{r.map((c, j) => <td key={j} style={tdStyle}>{c}</td>)}</tr>)}</tbody>
        </table>
    );
}

export default function ReportDocument({ report, lang, reportRef, filename, theme: activeTheme }) {
    const R = RL[lang] || RL.EN; const rtl = lang === 'AR'; const s = report.structured || {};
    const date = new Intl.DateTimeFormat(lang === 'AR' ? 'ar-SA' : 'en-US', { dateStyle: 'long' }).format(new Date());
    const theme = {
        bg: activeTheme?.bg || '#F7F8F5',
        surface: activeTheme?.surface || '#FFFFFF',
        cardBg: activeTheme?.cardBg || '#FFFFFF',
        primary: activeTheme?.primary || '#3A4D39',
        accent: activeTheme?.accent || '#647B5B',
        text: activeTheme?.text || '#17231C',
        muted: activeTheme?.muted || '#64748B',
        light: activeTheme?.light ?? true,
        palette: activeTheme?.palette?.length ? activeTheme.palette : ['#3A4D39', '#647B5B', '#879B78', '#B7C4A8', '#EAE2D6'],
    };
    const isLight = !!theme.light;
    const INK = theme.text;
    const OLIVE = theme.primary;
    const SAGE = theme.accent;
    const block = { background: theme.surface, color: INK, padding: '18px 22px', borderRadius: '12px', border: `1px solid ${SAGE}45`, marginBottom: '12px' };
    const h3 = { fontSize: '14px', fontWeight: 800, color: OLIVE, margin: '0 0 10px', paddingBottom: '8px', borderBottom: `1px solid ${SAGE}35` };
    const th = { padding: '7px 10px', fontSize: '10.5px', fontWeight: 800, color: OLIVE, backgroundColor: isLight ? `${SAGE}22` : `${OLIVE}44`, textAlign: 'start', borderBottom: `1px solid ${SAGE}45` };
    const td = { padding: '7px 10px', fontSize: '11px', color: INK, borderBottom: `1px solid ${SAGE}25`, textAlign: 'start' };
    const offline = s.mode === 'offline'; const q = s.quality || { items: [], flagged_not_changed: [] }; const prov = s.provenance || {};
    const insights = s.insights || []; const charts = dedupeCharts(s.charts || []);
    const byTier = (k) => insights.filter((i) => (i.confidence || 'high') === k);
    const opLabel = (a) => (a.decision === 'rejected' ? R.rejected : String(a.approved_by).startsWith('auto') ? R.auto : a.approved_by === 'user(modified)' ? R.byYouEdited : R.byYou);
    const applied = (s.audit || []).filter((a) => a.op);
    const warnings = [...(s.caveats || []), ...insights.filter((i) => i.limitations && i.confidence !== 'high').map((i) => i.limitations)];
    const unique = [...new Set(warnings)];
    const narrative = !offline ? [report.data_understanding, report.eda_analysis].filter(Boolean).join('\n\n') : '';

    const Insight = ({ ins }) => (
        <section data-pdf-block style={{ ...block, borderInlineStart: `4px solid ${tierColor[ins.confidence || 'high']}` }}>
            <p style={{ margin: '0 0 8px', fontSize: '12px', lineHeight: 1.8, fontWeight: 700 }}>{ins.text}</p>
            {ins.interpretation && <p style={{ margin: '0 0 6px', fontSize: '11px', lineHeight: 1.8, color: theme.muted }}><strong>{R.interp}: </strong>{ins.interpretation}</p>}
            {ins.action && <p style={{ margin: '0 0 6px', fontSize: '11px', lineHeight: 1.8, color: theme.muted }}><strong>{R.action}: </strong>{ins.action}</p>}
            {ins.limitations && <p style={{ margin: '0 0 6px', fontSize: '10.5px', lineHeight: 1.8, color: '#7C4A03', background: '#FFF7E8', padding: '6px 10px', borderRadius: '8px' }}><strong>{R.limits}: </strong>{ins.limitations}</p>}
            <div style={{ fontSize: '9.5px', color: theme.muted, direction: 'ltr', textAlign: rtl ? 'right' : 'left' }}>{R.evidence}: {(ins.evidence_ids || []).join(', ')}</div>
        </section>
    );

    return (
        <div ref={reportRef} aria-hidden="true" dir={rtl ? 'rtl' : 'ltr'} style={{ position: 'fixed', left: '-12000px', top: 0, width: '210mm', padding: '16mm', pointerEvents: 'none', background: theme.bg, color: INK, fontFamily: 'Arial, sans-serif', boxSizing: 'border-box' }}>
            <div data-pdf-block style={{ background: OLIVE, color: '#FFFFFF', borderRadius: '18px', padding: '28px 30px', marginBottom: '14px', borderBottom: `5px solid ${SAGE}` }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '20px' }}>
                    <div style={{ flex: 1 }}>
                        <div style={{ color: '#FFFFFF', opacity: 0.85, fontSize: '10px', fontWeight: 700, letterSpacing: rtl ? 0 : '1.5px', marginBottom: '12px' }}>{R.brand}</div>
                        <h1 style={{ fontSize: '24px', lineHeight: 1.3, fontWeight: 800, margin: '0 0 10px' }}>{report.title}</h1>
                        <p style={{ margin: 0, color: '#FFFFFF', opacity: 0.9, fontSize: '11px', lineHeight: 1.8 }}>{R.dataset}: {filename || '-'} · {R.date}: {date}<br />{R.mode}: {offline ? R.modeLocal : R.modeAI}</p>
                        {s.stale && <p style={{ margin: '8px 0 0', color: '#FCD34D', fontSize: '10.5px' }}>{R.stale}</p>}
                        {s.lang && s.lang !== lang && <p style={{ margin: '8px 0 0', color: '#FCD34D', fontSize: '10.5px' }}>{s.lang === 'AR' ? RL.EN.langNote : RL.AR.langNote}</p>}
                    </div>
                    <img src={logoImg} alt="" style={{ width: '78px', height: '78px', objectFit: 'contain', background: '#EAE2D6', borderRadius: '14px', padding: '8px' }} />
                </div>
            </div>

            {(s.kpis || []).length > 0 && (
                <section data-pdf-block style={block}>
                    <h3 style={h3}>{R.kpis}</h3>
                    <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px' }}>
                        {s.kpis.map((k, i) => (
                            <div key={i} style={{ background: theme.cardBg, borderRadius: '10px', padding: '12px 14px', border: `1px solid ${SAGE}45` }}>
                                <div style={{ fontSize: '10px', color: theme.muted, fontWeight: 700, marginBottom: '4px' }}>{k.title}</div>
                                <div style={{ fontSize: '18px', fontWeight: 800, color: OLIVE, direction: 'ltr', textAlign: rtl ? 'right' : 'left' }}>{k.value}</div>
                            </div>))}
                    </div>
                </section>)}

            {splitText(distinctParagraphs([s.summary, report.introduction])).map((chunk, i) => (
                <section key={`sum${i}`} data-pdf-block style={{ ...block, borderInlineStart: `4px solid ${SAGE}` }}>
                    <h3 style={h3}>{R.summary}{i > 0 ? ` — ${R.cont}` : ''}</h3>
                    <p style={{ margin: 0, fontSize: '11px', lineHeight: 1.9, color: INK, whiteSpace: 'pre-wrap' }}>{chunk}</p>
                </section>))}

            <section data-pdf-block style={block}>
                <h3 style={h3}>{R.quality}</h3>
                <Table thStyle={th} tdStyle={td} head={[R.metric, R.before, R.after]} rows={q.items.map((it) => [it.key === 'rows' ? R.rows : it.key === 'duplicates' ? R.dup : R.missing(it.column), fmtFull(it.before), fmtFull(it.after)])} />
                {q.all_clear && <p style={{ margin: '10px 0 0', fontSize: '10.5px', color: '#166534' }}>{R.clean}</p>}
                {q.flagged_not_changed?.length > 0 && <p style={{ margin: '10px 0 0', fontSize: '10.5px', color: '#7C4A03' }}><strong>{R.flagged}: </strong>{q.flagged_not_changed.map((f) => `${f.column} — ${f.count} ${R.flagTypes[f.type] || f.type}`).join(' · ')}</p>}
            </section>

            <section data-pdf-block style={block}>
                <h3 style={h3}>{R.changes}</h3>
                {applied.length ? <Table thStyle={th} tdStyle={td} head={['', '', '']} rows={applied.map((a) => [String(a.op).replace(/_/g, ' ') + (a.params?.column ? ` (${a.params.column})` : ''),
                a.decision === 'rejected' ? '—' : `${fmtFull(a.rows_before)} → ${fmtFull(a.rows_after)}`, opLabel(a)])} /> : <p style={{ margin: 0, fontSize: '11px', color: theme.muted }}>{R.none}</p>}
            </section>

            {narrative && splitText(narrative).map((chunk, i) => (
                <section key={`nar${i}`} data-pdf-block style={block}>
                    <h3 style={h3}>{R.narrative}{i > 0 ? ` — ${R.cont}` : ''}</h3>
                    <p style={{ margin: 0, fontSize: '11px', lineHeight: 1.9, color: INK, whiteSpace: 'pre-wrap' }}>{chunk}</p>
                </section>))}

            {['high', 'limited', 'exploratory'].map((k) => byTier(k).length > 0 && (
                <div key={k}>
                    <div data-pdf-block style={{ ...block, background: isLight ? `${SAGE}22` : `${OLIVE}44`, padding: '10px 16px', marginBottom: '8px' }}><h3 style={{ ...h3, margin: 0, padding: 0, border: 'none', color: tierColor[k] }}>{R[k]}</h3></div>
                    {byTier(k).map((ins, i) => <Insight key={i} ins={ins} />)}
                </div>))}

            {charts.length > 0 && <div data-pdf-block style={{ ...block, background: isLight ? `${SAGE}22` : `${OLIVE}44`, padding: '10px 16px', marginBottom: '8px' }}><h3 style={{ ...h3, margin: 0, padding: 0, border: 'none' }}>{R.charts}</h3></div>}
            {charts.map((c, i) => (
                <section key={`ch${i}`} data-pdf-block style={block}>
                    <h4 style={{ margin: '0 0 8px', fontSize: '12px', fontWeight: 800, color: OLIVE }}>{c.title}</h4>
                    <div style={{ direction: 'ltr' }}><ChartView chart={c} theme={theme} light={isLight} width={640} height={250} /></div>
                    {c.description && <p style={{ margin: '8px 0 0', fontSize: '10.5px', color: theme.muted, lineHeight: 1.7 }}>{c.description}</p>}
                </section>))}

            {(s.recommendations || []).length > 0 && <div data-pdf-block style={{ ...block, background: isLight ? `${SAGE}22` : `${OLIVE}44`, padding: '10px 16px', marginBottom: '8px' }}><h3 style={{ ...h3, margin: 0, padding: 0, border: 'none' }}>{R.recs}</h3></div>}
            {(s.recommendations || []).map((r, i) => (
                <section key={`rc${i}`} data-pdf-block style={{ ...block, borderInlineStart: `4px solid ${SAGE}` }}>
                    <strong style={{ fontSize: '12px', color: OLIVE, display: 'block', marginBottom: '4px' }}>{i + 1}. {r.title}</strong>
                    <p style={{ margin: 0, fontSize: '11px', lineHeight: 1.8, color: theme.muted }}>{r.reasoning}</p>
                </section>))}

            {(unique.length > 0 || (s.coverage?.not_possible || []).length > 0) && (
                <section data-pdf-block style={{ ...block, background: '#FFF7E8', border: '1px solid #F3D49A' }}>
                    <h3 style={{ ...h3, color: '#7C4A03', borderBottomColor: '#F3D49A' }}>{R.reliability}</h3>
                    <ul style={{ margin: 0, paddingInlineStart: '18px', fontSize: '10.5px', lineHeight: 1.8, color: '#7C4A03' }}>{unique.map((w, i) => <li key={i}>{w}</li>)}</ul>
                    {(s.coverage?.not_possible || []).length > 0 && <>
                        <div style={{ margin: '10px 0 4px', fontSize: '10.5px', fontWeight: 800, color: '#7C4A03' }}>{R.notPossible}</div>
                        <ul style={{ margin: 0, paddingInlineStart: '18px', fontSize: '10.5px', lineHeight: 1.8, color: '#7C4A03' }}>{s.coverage.not_possible.map((n, i) => <li key={i}><strong>{n.analysis}:</strong> {n.reason}</li>)}</ul></>}
                </section>)}

            <section data-pdf-block style={block}>
                <h3 style={h3}>{R.provenance}</h3>
                <p style={{ margin: '0 0 8px', fontSize: '10.5px', lineHeight: 1.8, color: theme.muted }}>{R.provText}</p>
                <Table thStyle={th} tdStyle={td} head={['', '']} rows={[[R.rowsOrig, fmtFull(s.rows_original)], [R.rowsNow, fmtFull(s.rows_now)], [R.guard, fmtFull((s.rejected_claims || []).length)],
                ...(prov.original_sha256 ? [[R.sha, <span key="a" style={{ fontFamily: 'monospace', fontSize: '9px', direction: 'ltr', display: 'block', wordBreak: 'break-all' }}>{prov.original_sha256}</span>]] : []),
                ...(prov.data_fingerprint ? [[R.fp, <span key="b" style={{ fontFamily: 'monospace', fontSize: '9px', direction: 'ltr', display: 'block' }}>{prov.data_fingerprint}</span>]] : [])]} />
                <p style={{ margin: '10px 0 0', fontSize: '9.5px', color: theme.muted }}>{R.confidential}</p>
            </section>
        </div>
    );
}