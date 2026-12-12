
import { fmt, fmtFull, prepChart } from './chartUtils';
import {
    BarChart, Bar, LineChart, Line, PieChart, Pie, Cell,
    XAxis, YAxis, Tooltip, ResponsiveContainer,
    CartesianGrid, AreaChart, Area, Legend
} from 'recharts';

function ChartTip({ active, payload, label, theme, light }) {
    if (!active || !payload?.length) return null;

    const lightMode = light || !!theme.light;
    const bg = lightMode ? '#FFFFFF' : '#101A14';
    const fg = lightMode ? '#243247' : '#FFFFFF';

    return (
        <div role="tooltip" style={{
            backgroundColor: bg,
            border: `1px solid ${theme.accent}`,
            borderRadius: '10px',
            color: fg,
            boxShadow: '0 6px 18px rgba(0,0,0,0.15)',
            padding: '10px 12px',
            fontSize: '13px',
            maxWidth: '260px'
        }}>
            <div style={{ fontWeight: 700, marginBottom: '5px', color: fg }}>
                {label ?? payload[0]?.payload?.name}
            </div>
            {payload.filter((p) => p.value !== null && p.value !== undefined).map((p, i) => (
                <div key={i} style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                    padding: '2px 0',
                    color: fg,
                    fontWeight: 600
                }}>
                    <span aria-hidden="true" style={{
                        width: '10px',
                        height: '10px',
                        borderRadius: '2px',
                        flexShrink: 0,
                        backgroundColor: p.payload?.fill || p.color || theme.accent
                    }} />
                    {p.name && p.name !== 'value' && p.dataKey !== 'value'
                        ? <span style={{ opacity: 0.85 }}>{p.name}:</span>
                        : null}
                    <span>{fmtFull(p.value)}</span>
                </div>
            ))}
        </div>
    );
}

export function ChartView({ chart, theme, width, height = 290, light = false }) {
    const { rows, fc } = prepChart(chart);
    const lightMode = light || !!theme.light;

    const ink = lightMode ? (theme.text || '#334155') : '#FFFFFF';
    const labels = rows.map((r) => String(r.name));
    const maxLen = Math.max(0, ...labels.map((l) => l.length));
    const rotate = rows.length > 6 || maxLen > 9;

    const isTime = chart.type === 'line' || chart.type === 'area' || fc;
    const interval = isTime
        ? (rows.length <= 12 ? 0 : 'preserveStartEnd')
        : (rows.length <= 24 ? 0 : 'preserveStartEnd');

    const axis = {
        stroke: lightMode ? '#94A3B8' : '#94A3B8',
        tick: { fontSize: 12, fill: ink, fontWeight: '600' }
    };

    const xAxis = (
        <XAxis
            dataKey="name"
            {...axis}
            interval={interval}
            minTickGap={6}
            angle={rotate ? -35 : 0}
            textAnchor={rotate ? 'end' : 'middle'}
            height={rotate ? 74 : 32}
            tickMargin={8}
            tickFormatter={(v) =>
                String(v).length > 18 ? `${String(v).slice(0, 17)}…` : v
            }
        />
    );

    const yAxis = <YAxis {...axis} tickFormatter={fmt} width={54} />;

    const tip = (
        <Tooltip
            content={<ChartTip theme={theme} light={lightMode} />}
            cursor={{
                fill: `${theme.accent}22`,
                stroke: `${theme.accent}80`,
                strokeWidth: 1
            }}
            wrapperStyle={{ zIndex: 50, outline: 'none' }}
            isAnimationActive={false}
        />
    );

    const grid = (
        <CartesianGrid
            strokeDasharray="3 3"
            stroke={lightMode ? 'rgba(51,65,85,0.12)' : 'rgba(255,255,255,0.15)'}
            vertical={false}
        />
    );

    const margin = { top: 8, right: 12, left: 0, bottom: 4 };
    const common = { data: rows, margin, ...(width ? { width, height } : {}) };

    const palette = theme.palette;
    const lineColor = lightMode ? theme.primary : theme.accent;
    const forecastColor = lightMode ? theme.accent : theme.primary;

    let chartEl;

    if (fc) {
        chartEl = (
            <LineChart {...common}>
                {grid}{xAxis}{yAxis}{tip}<Legend />
                <Line type="monotone" dataKey="actual" name="Actual"
                    stroke={lineColor} strokeWidth={3} dot={false}
                    connectNulls={false} isAnimationActive={false} />
                <Line type="monotone" dataKey="forecast" name="Forecast"
                    stroke={forecastColor} strokeWidth={3}
                    strokeDasharray="6 5" dot={false}
                    connectNulls={false} isAnimationActive={false} />
            </LineChart>
        );
    } else if (chart.type === 'line') {
        chartEl = (
            <LineChart {...common}>
                {grid}{xAxis}{yAxis}{tip}
                <Line type="monotone" dataKey={chart.dataKey}
                    stroke={lineColor} strokeWidth={3}
                    dot={{ r: rows.length > 30 ? 2 : 4, fill: lineColor }}
                    isAnimationActive={false} />
            </LineChart>
        );
    } else if (chart.type === 'area') {
        chartEl = (
            <AreaChart {...common}>
                {grid}{xAxis}{yAxis}{tip}
                <Area type="monotone" dataKey={chart.dataKey}
                    stroke={lineColor}
                    fill={`${theme.primary}35`}
                    strokeWidth={3}
                    isAnimationActive={false} />
            </AreaChart>
        );
    } else if (chart.type === 'pie') {
        chartEl = (
            <PieChart {...(width ? { width, height } : {})}>
                {tip}<Legend />
                <Pie data={rows} dataKey={chart.dataKey} nameKey="name"
                    cx="50%" cy="50%" outerRadius={Math.min(95, height / 3)}
                    label={{ fill: ink, fontSize: 12, fontWeight: 700 }}
                    isAnimationActive={false}>
                    {rows.map((_, i) => (
                        <Cell key={i} fill={palette[i % palette.length]} />
                    ))}
                </Pie>
            </PieChart>
        );
    } else {
        chartEl = (
            <BarChart {...common}>
                {grid}{xAxis}{yAxis}{tip}
                <Bar dataKey={chart.dataKey}
                    radius={[6, 6, 0, 0]}
                    isAnimationActive={false}
                    activeBar={{
                        fill: theme.accent,
                        stroke: ink,
                        strokeWidth: 1
                    }}>
                    {rows.map((_, i) => (
                        <Cell key={i} fill={palette[i % palette.length]} />
                    ))}
                </Bar>
            </BarChart>
        );
    }

    if (width) return chartEl;

    return (
        <ResponsiveContainer width="100%" height="100%">
            {chartEl}
        </ResponsiveContainer>
    );
}
