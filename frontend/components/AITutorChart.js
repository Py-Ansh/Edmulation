"use client";

export default function AITutorChart({ block }) {
    const data = block.data || [];

    if (!data.length) return null;

    const values = data.map(point => ({
        x: Number(point.x),
        y: Number(point.y),
    })).filter(point =>
        Number.isFinite(point.x) && Number.isFinite(point.y)
    );

    if (!values.length) return null;

    const width = 640;
    const height = 300;
    const padding = { top: 25, right: 25, bottom: 45, left: 55 };

    const minX = Math.min(...values.map(p => p.x));
    const maxX = Math.max(...values.map(p => p.x));
    const minY = Math.min(...values.map(p => p.y));
    const maxY = Math.max(...values.map(p => p.y));

    const xRange = maxX - minX || 1;
    const yRange = maxY - minY || 1;

    const x = value =>
        padding.left +
        ((value - minX) / xRange) *
        (width - padding.left - padding.right);

    const y = value =>
        height - padding.bottom -
        ((value - minY) / yRange) *
        (height - padding.top - padding.bottom);

    const points = values.map(p => `${x(p.x)},${y(p.y)}`).join(" ");

    const yTicks = Array.from({ length: 5 }, (_, i) =>
        minY + (yRange * i) / 4
    );

    const xTicks = Array.from({ length: 5 }, (_, i) =>
        minX + (xRange * i) / 4
    );

    return (
        <div className="my-5 rounded-xl border border-zinc-800 bg-[#111113] p-4">
            <h3 className="text-sm font-medium text-zinc-200">
                {block.title || "Graph"}
            </h3>

            <div className="mt-3 w-full overflow-hidden">
                <svg
                    viewBox={`0 0 ${width} ${height}`}
                    className="w-full h-auto"
                    role="img"
                    aria-label={block.title || "Graph"}
                >
                    {yTicks.map((tick, i) => (
                        <g key={`y-${i}`}>
                            <line
                                x1={padding.left}
                                y1={y(tick)}
                                x2={width - padding.right}
                                y2={y(tick)}
                                stroke="#27272a"
                                strokeDasharray="4 4"
                            />
                            <text
                                x={padding.left - 10}
                                y={y(tick) + 4}
                                textAnchor="end"
                                fill="#71717a"
                                fontSize="11"
                            >
                                {Number(tick.toFixed(2))}
                            </text>
                        </g>
                    ))}

                    {xTicks.map((tick, i) => (
                        <text
                            key={`x-${i}`}
                            x={x(tick)}
                            y={height - padding.bottom + 20}
                            textAnchor="middle"
                            fill="#71717a"
                            fontSize="11"
                        >
                            {Number(tick.toFixed(2))}
                        </text>
                    ))}

                    <line
                        x1={padding.left}
                        y1={padding.top}
                        x2={padding.left}
                        y2={height - padding.bottom}
                        stroke="#52525b"
                    />

                    <line
                        x1={padding.left}
                        y1={height - padding.bottom}
                        x2={width - padding.right}
                        y2={height - padding.bottom}
                        stroke="#52525b"
                    />

                    {block.chartType === "bar" ? (
                        values.map((point, i) => {
                            const barWidth = Math.max(
                                4,
                                ((width - padding.left - padding.right) /
                                    values.length) * 0.55
                            );

                            const zeroY = y(Math.max(0, minY));
                            const pointY = y(point.y);

                            return (
                                <rect
                                    key={i}
                                    x={x(point.x) - barWidth / 2}
                                    y={Math.min(pointY, zeroY)}
                                    width={barWidth}
                                    height={Math.max(1, Math.abs(zeroY - pointY))}
                                    rx="3"
                                    fill="#818cf8"
                                    opacity="0.85"
                                />
                            );
                        })
                    ) : (
                        <>
                            <polyline
                                points={points}
                                fill="none"
                                stroke="#818cf8"
                                strokeWidth="2.5"
                                strokeLinecap="round"
                                strokeLinejoin="round"
                            />

                            {values.map((point, i) => (
                                <circle
                                    key={i}
                                    cx={x(point.x)}
                                    cy={y(point.y)}
                                    r="3.5"
                                    fill="#a5b4fc"
                                />
                            ))}
                        </>
                    )}

                    <text
                        x={width / 2}
                        y={height - 5}
                        textAnchor="middle"
                        fill="#a1a1aa"
                        fontSize="12"
                    >
                        {block.xLabel || "X"}
                    </text>

                    <text
                        transform={`translate(14 ${height / 2}) rotate(-90)`}
                        textAnchor="middle"
                        fill="#a1a1aa"
                        fontSize="12"
                    >
                        {block.yLabel || "Y"}
                    </text>
                </svg>
            </div>
        </div>
    );
}