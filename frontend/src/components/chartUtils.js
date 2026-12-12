// Pure helpers shared by the dashboard, the chart renderer and the PDF report.
export const fmt = (n) => (typeof n === 'number' ? new Intl.NumberFormat('en-US', { notation: 'compact', maximumFractionDigits: 1 }).format(n) : n);
export const fmtFull = (n) => (typeof n === 'number' ? n.toLocaleString('en-US', { maximumFractionDigits: 2 }) : n);

// The same evidence must never be drawn twice (belt and braces: the server already refuses duplicates).
export function dedupeCharts(charts = []) {
    const ev = new Set(); const ti = new Set();
    return charts.filter((c) => {
        const e = c.evidence_id; const t = String(c.title || '').trim().toLowerCase();
        if ((e && ev.has(e)) || ti.has(t)) return false;
        if (e) ev.add(e); ti.add(t); return true;
    });
}

// forecast rows ("2025-03 (fc)") become two series so the forecast is drawn dashed
export function prepChart(chart) {
    const rows = chart.data || [];
    if (!rows.some((r) => String(r.name).includes('(fc)'))) return { rows, fc: false };
    const out = rows.map((r) => { const f = String(r.name).includes('(fc)'); return { name: String(r.name).replace(' (fc)', ''), actual: f ? null : r.value, forecast: f ? r.value : null }; });
    const last = out.map((o) => o.actual !== null).lastIndexOf(true);
    if (last >= 0) out[last].forecast = out[last].actual;
    return { rows: out, fc: true };
}
