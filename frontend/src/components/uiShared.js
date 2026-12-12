export const CSS = `
@keyframes bzspin{to{transform:rotate(360deg)}}
@keyframes bzfade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}
@keyframes bzpulse{0%,100%{opacity:.45}50%{opacity:1}}
.bz-spin{animation:bzspin 1s linear infinite}.bz-fade{animation:bzfade .35s ease both}.bz-pulse{animation:bzpulse 1.4s ease infinite}
.bz-btn{transition:all .2s;cursor:pointer}.bz-btn:hover:not(:disabled){filter:brightness(1.1);transform:translateY(-1px)}
.bz-btn:disabled{opacity:.5;cursor:not-allowed}.bz-card{transition:transform .2s,box-shadow .2s}.bz-card:hover{transform:translateY(-2px)}
.bz-scroll::-webkit-scrollbar{width:6px}.bz-scroll::-webkit-scrollbar-thumb{background:rgba(148,163,184,.4);border-radius:6px}
`;

export const chip = (color, bg, border) => ({
    display: 'inline-flex', alignItems: 'center', gap: '4px', padding: '3px 9px', borderRadius: '999px',
    fontSize: '11px', fontWeight: 600, color, backgroundColor: bg, border: `1px solid ${border || bg}`,
});