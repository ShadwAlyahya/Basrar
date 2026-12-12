// html2canvas and jsPDF are heavy: they are loaded only when a PDF is actually exported.

function hexToRgb(hex, fallback) {
    if (!hex || typeof hex !== 'string') return fallback;
    const clean = hex.replace('#', '').trim();
    if (clean.length === 3) {
        return clean.split('').map((ch) => parseInt(ch + ch, 16));
    }
    if (clean.length === 6) {
        const num = parseInt(clean, 16);
        if (!Number.isNaN(num)) {
            return [(num >> 16) & 255, (num >> 8) & 255, num & 255];
        }
    }
    return fallback;
}

/**
 * Export a sequence of report/dashboard DOM blocks to A4.
 * Each block is captured independently and placed whole, so a chart, heading,
 * KPI card, or narrative section is never cut at a page boundary.
 */
export async function exportBlocksPdf(blocks, filename, metadata = {}) {
    const [{ default: html2canvas }, { default: jsPDF }] = await Promise.all([import('html2canvas'), import('jspdf')]);
    const PAGE_W = 210;
    const PAGE_H = 297;
    const MARGIN_X = 14;
    const TOP = 21;
    const BOTTOM = 18;
    const CONTENT_W = PAGE_W - MARGIN_X * 2;
    const MAX_H = PAGE_H - TOP - BOTTOM;
    const theme = metadata.theme || {};
    const primaryRgb = hexToRgb(theme.primary, [58, 77, 57]);
    const accentRgb = hexToRgb(theme.accent, [220, 214, 203]);
    const mutedRgb = hexToRgb(theme.muted, [100, 116, 139]);
    const darkBg = theme.bg || '#17231C';
    const lightBg = theme.surface || theme.bg || '#FFFFFF';
    const pdf = new jsPDF({ orientation: 'portrait', unit: 'mm', format: 'a4', compress: true });
    pdf.setProperties({
        title: metadata.title || 'Basrar Executive Report',
        subject: 'Evidence-grounded dataset analysis and business insights',
        author: 'Basrar Analytics',
        creator: 'Basrar Analytics Platform',
    });
    let y = TOP;
    let capturedBlocks = 0;

    for (const element of blocks) {
        if (!element) continue;
        const bounds = element.getBoundingClientRect();
        if (!bounds.width || !bounds.height) continue;

        const canvas = await html2canvas(element, {
            scale: 2,
            useCORS: true,
            backgroundColor: element.dataset.pdfSurface === 'dark' ? darkBg : lightBg,
            logging: false,
            windowWidth: Math.max(element.scrollWidth, 1200),
            ignoreElements: (el) => el.classList?.contains('no-export'),
        });
        if (!canvas.width || !canvas.height) continue;

        const naturalHeight = (canvas.height / canvas.width) * CONTENT_W;
        // An unusually tall block is scaled to one page instead of being sliced.
        const scale = Math.min(1, MAX_H / naturalHeight);
        const drawWidth = CONTENT_W * scale;
        const drawHeight = naturalHeight * scale;
        if (y + drawHeight > PAGE_H - BOTTOM && y > TOP) {
            pdf.addPage();
            y = TOP;
        }
        const x = (PAGE_W - drawWidth) / 2;
        pdf.addImage(canvas.toDataURL('image/jpeg', 0.93), 'JPEG', x, y, drawWidth, drawHeight, undefined, 'FAST');
        capturedBlocks += 1;
        y += drawHeight + 7;
    }
    if (!capturedBlocks) throw new Error('The report could not be rendered for PDF export. Please retry.');

    const totalPages = pdf.getNumberOfPages();
    for (let page = 1; page <= totalPages; page += 1) {
        pdf.setPage(page);
        pdf.setDrawColor(primaryRgb[0], primaryRgb[1], primaryRgb[2]);
        pdf.setLineWidth(0.35);
        pdf.line(MARGIN_X, 13, PAGE_W - MARGIN_X, 13);
        pdf.setFont('helvetica', 'bold');
        pdf.setFontSize(8);
        pdf.setTextColor(primaryRgb[0], primaryRgb[1], primaryRgb[2]);
        pdf.text('BASRAR  |  EXECUTIVE INTELLIGENCE', MARGIN_X, 10);
        pdf.setDrawColor(accentRgb[0], accentRgb[1], accentRgb[2]);
        pdf.line(MARGIN_X, PAGE_H - 12, PAGE_W - MARGIN_X, PAGE_H - 12);
        pdf.setFont('helvetica', 'normal');
        pdf.setFontSize(8);
        pdf.setTextColor(mutedRgb[0], mutedRgb[1], mutedRgb[2]);
        pdf.text('Confidential · Prepared by Basrar Analytics', MARGIN_X, PAGE_H - 7);
        pdf.text(`${page} / ${totalPages}`, PAGE_W - MARGIN_X, PAGE_H - 7, { align: 'right' });
    }

    pdf.save(filename);
    return { pages: totalPages };
}