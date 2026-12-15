import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip, Legend } from "recharts";
import type { CountByKeyResponse } from "@features/dashboard";

interface DonutChartProps {
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    data: CountByKeyResponse[] | any[]; 
    title: string;
    colorMap?: Record<string, string>;
    labelMap?: Record<string, string>;
}

const DEFAULT_COLORS = ["#ea580c", "#2563eb", "#16a34a", "#9333ea", "#dc2626", "#ca8a04"];

const DEFAULT_LABEL_MAP: Record<string, string> = {
    ai: "IA",
    manual: "Manual",

    easy: "Fácil",
    medium: "Media",
    hard: "Difícil",

    approved: "Aprobado",
    pending: "Pendiente",
    rejected: "Rechazado",
    cancelled: "Cancelado",

    unknown: "Sin categoría",
    other: "Otro",
};

type ChartRow = {
    key: string;
    name: string;
    value: number;
    color: string;
    code?: string;
};

const RADIAN = Math.PI / 180;

// Count (and optional short code) printed on each slice, so the chart can be
// read without relying on colour alone.
// eslint-disable-next-line @typescript-eslint/no-explicit-any
const renderSliceLabel = ({ cx, cy, midAngle, innerRadius, outerRadius, payload, value }: any) => {
    const r = innerRadius + (outerRadius - innerRadius) / 2;
    const x = cx + r * Math.cos(-midAngle * RADIAN);
    const y = cy + r * Math.sin(-midAngle * RADIAN);
    const code = (payload as ChartRow | undefined)?.code;
    return (
        <text x={x} y={y} fill="#ffffff" textAnchor="middle" dominantBaseline="central" fontSize={code ? 10 : 13} fontWeight={700}>
            {code ? `${code} ${value}` : value}
        </text>
    );
};

const normalizeKey = (raw: string): string => {
    const s = String(raw ?? "").trim();
    const snake = s.replace(/([a-z0-9])([A-Z])/g, "$1_$2");
    const withAnd = snake.replace(/&/g, "and");
    const noDiacritics = withAnd.normalize("NFD").replace(/[\u0300-\u036f]/g, "");
    const cleaned = noDiacritics.replace(/[^\p{L}\p{N}]+/gu, "_");

    return cleaned.replace(/^_+|_+$/g, "").toLowerCase();
};

const prettifyFallback = (key: string): string => {
    const words = key.split("_").filter(Boolean);
    return words.map((w) => w.charAt(0).toUpperCase() + w.slice(1)).join(" ");
};

const CustomTooltip = ({
    active,
    payload,
    total,
// eslint-disable-next-line @typescript-eslint/no-explicit-any
}: any) => {
    if (!active || !payload || payload.length === 0) return null;

    const row = payload[0]?.payload as ChartRow | undefined;
    if (!row) return null;

    const percentage = total > 0 ? ((row.value / total) * 100).toFixed(1) : "0.0";

    return (
        <div className="bg-white/95 backdrop-blur-sm px-4 py-2 rounded-xl shadow-lg border border-gray-200">
            <p className="text-xs font-semibold text-gray-600">{row.name}</p>
            <p className="text-sm font-bold text-gray-800 mt-1">
                {row.value} ({percentage}%)
            </p>
        </div>
    );
};

export const DonutChart = ({ data, title, colorMap, labelMap = DEFAULT_LABEL_MAP }: DonutChartProps) => {
    if (!data || data.length === 0) {
        return (
            <div className="bg-white/90 backdrop-blur-sm rounded-2xl p-5 sm:p-6 border border-gray-100 shadow-xl">
                <h3 className="text-lg font-bold text-gray-800 mb-4">{title}</h3>
                <div className="flex flex-col items-center justify-center py-12">
                    <div className="bg-gray-100 rounded-full p-6 mb-4">
                        <svg className="w-12 h-12 text-gray-400" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M11 3.055A9.001 9.001 0 1020.945 13H11V3.055z" />
                            <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M20.488 9H15V3.512A9.025 9.025 0 0120.488 9z" />
                        </svg>
                    </div>
                    <p className="text-sm font-semibold text-gray-600">No hay datos disponibles</p>
                    <p className="text-xs text-gray-500 mt-1">Los datos aparecerán cuando haya registros</p>
                </div>
            </div>
        );
    }

    const total = data.reduce((sum, item) => sum + item.count, 0);

    const formattedData: ChartRow[] = data.map((item, index) => {
        const raw = String((item as unknown as { key?: string; status?: string }).key ?? (item as unknown as { status?: string }).status ?? "unknown");
        const key = normalizeKey(raw);
        const row = item as unknown as { label?: string; color?: string; code?: string };
        const name = row.label ?? labelMap[key] ?? prettifyFallback(key);
        const color = row.color || (colorMap && (colorMap[raw] ?? colorMap[key])) || DEFAULT_COLORS[index % DEFAULT_COLORS.length];

        return { key, name, value: item.count, color, code: row.code };
    });

    const legendHeight = Math.max(80, formattedData.length * 26);

    return (
        <div className="bg-white/90 backdrop-blur-sm rounded-2xl p-5 sm:p-6 border border-gray-100 shadow-xl">
            <h3 className="text-lg font-bold text-gray-800 mb-4">{title}</h3>

            <ResponsiveContainer width="100%" height={220 + legendHeight}>
                <PieChart>
                    <Pie
                        data={formattedData}
                        cx="50%"
                        cy="50%"
                        innerRadius={56}
                        outerRadius={98}
                        paddingAngle={2}
                        dataKey="value"
                        nameKey="name"
                        label={renderSliceLabel}
                        labelLine={false}
                        isAnimationActive={false}
                    >
                        {formattedData.map((entry, index) => (
                            <Cell key={`cell-${entry.key}-${index}`} fill={entry.color} />
                        ))}
                    </Pie>

                    <Tooltip content={<CustomTooltip total={total} />} />

                    <Legend
                        verticalAlign="bottom"
                        height={legendHeight}
                        iconType="circle"
                        // keep the legend in data order (recharts sorts by name by default)
                        // eslint-disable-next-line @typescript-eslint/no-explicit-any
                        itemSorter={(item: any) => formattedData.findIndex((r) => r.name === String(item?.value))}
                        formatter={(value: string | number, entry) => {
                            const payload = entry?.payload as ChartRow | undefined;
                            const v = payload?.value ?? 0;
                            return <span className="text-xs text-gray-700">{String(value)} ({v})</span>;
                        }}
                    />
                </PieChart>
            </ResponsiveContainer>
        </div>
    );
};