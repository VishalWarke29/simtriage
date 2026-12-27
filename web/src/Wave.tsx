import type { Wave } from "./api";
import { bitPath, clockEdges, isBit, segments } from "./wave";

const ROW = 30;
const LEFT = 92;
const WIDTH = 900;

export function WaveView({ wave }: { wave: Wave }) {
  const x = (t: number) => LEFT + ((t - wave.start) / (wave.end - wave.start)) * (WIDTH - LEFT);
  const height = wave.signals.length * ROW + 24;
  const errorX = x(wave.error_at);
  return (
    <div className="scroll">
      <svg viewBox={`0 0 ${WIDTH} ${height}`} className="wave" role="img"
           aria-label={`Signals around the first error at ${wave.error_at / 1000} nanoseconds`}>
        {clockEdges(wave).map((t) => (
          <line key={t} x1={x(t)} x2={x(t)} y1={20} y2={height} className="edge" />
        ))}
        <line x1={errorX} x2={errorX} y1={16} y2={height} className="error-line" />
        <text x={errorX} y={12} textAnchor="middle" className="error-text">
          first error, {wave.error_at / 1000} ns
        </text>
        {wave.signals.map((signal, row) => {
          const top = 24 + row * ROW;
          const parts = segments(signal.points, wave.start, wave.end);
          return (
            <g key={signal.name}>
              <text x={0} y={top + 15}>{signal.name}</text>
              {isBit(signal.name) ? (
                <path d={bitPath(parts, x, top + 3, top + 20)} className="bit" />
              ) : (
                parts.map((p) => (
                  <g key={p.from}>
                    <rect x={x(p.from) + 1} y={top + 3} width={Math.max(x(p.to) - x(p.from) - 2, 1)}
                          height={17} className={p.value === "x" ? "bus unknown" : "bus"} />
                    {x(p.to) - x(p.from) > p.value.length * 8 + 4 && (
                      <text x={(x(p.from) + x(p.to)) / 2} y={top + 16} textAnchor="middle">{p.value}</text>
                    )}
                  </g>
                ))
              )}
            </g>
          );
        })}
      </svg>
    </div>
  );
}
