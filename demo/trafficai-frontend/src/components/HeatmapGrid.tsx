import { useEffect, useRef, useState } from "react";

export type HeatmapPalette = "traffic" | "error";

type RGB = [number, number, number];

const TRAFFIC_STOPS: RGB[] = [
  [251, 244, 232], // #FBF4E8 düşük akış
  [241, 206, 152], // #F1CE98
  [228, 150, 85],  // #E49655
  [197, 74, 52],   // #C54A34
  [145, 22, 16],   // #911610
  [58, 11, 9],     // #3A0B09 yüksek akış
];

const ERROR_STOPS: RGB[] = [
  [248, 239, 224], // #F8EFE0 0 hata
  [232, 184, 120], // #E8B878
  [204, 92, 42],   // #CC5C2A
  [166, 28, 20],   // #A61C14
  [64, 10, 12],    // #400A0C yüksek mutlak hata
];

function samplePalette(t: number, palette: HeatmapPalette): RGB {
  const stops = palette === "error" ? ERROR_STOPS : TRAFFIC_STOPS;
  const clamped = Math.max(0, Math.min(1, t));
  const scaled = clamped * (stops.length - 1);
  const idx = Math.min(stops.length - 2, Math.floor(scaled));
  const frac = scaled - idx;
  const a = stops[idx];
  const b = stops[idx + 1];
  return [
    Math.round(a[0] + (b[0] - a[0]) * frac),
    Math.round(a[1] + (b[1] - a[1]) * frac),
    Math.round(a[2] + (b[2] - a[2]) * frac),
  ];
}

export function computeGridRange(grids: (number[][] | null | undefined)[]): { min: number; max: number } {
  let min = Infinity;
  let max = -Infinity;
  for (const g of grids) {
    if (!g) continue;
    for (const row of g) {
      for (const v of row) {
        if (typeof v === "number" && Number.isFinite(v)) {
          if (v < min) min = v;
          if (v > max) max = v;
        }
      }
    }
  }
  if (!Number.isFinite(min) || !Number.isFinite(max)) {
    return { min: 0, max: 1 };
  }
  if (max === min) {
    return { min, max: min + 1 };
  }
  return { min, max };
}

interface HeatmapGridProps {
  grid: number[][];
  min: number;
  max: number;
  palette?: HeatmapPalette;
  title: string;
  subtitle?: string;
  footer?: string;
}

/**
 * 32x32 trafik / hata ısı haritası.
 * Haritanın yönü korunur: grid[row][col] -> (x=col, y=row), döndürme veya devrik alınmaz.
 */
export default function HeatmapGrid({
  grid,
  min,
  max,
  palette = "traffic",
  title,
  subtitle,
  footer,
}: HeatmapGridProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const [hover, setHover] = useState<{ row: number; col: number; value: number } | null>(null);

  const rows = grid.length;
  const cols = rows > 0 ? grid[0].length : 0;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas || rows === 0 || cols === 0) return;
    canvas.width = cols;
    canvas.height = rows;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const img = ctx.createImageData(cols, rows);
    const span = max - min || 1;
    for (let r = 0; r < rows; r++) {
      const rowData = grid[r];
      for (let c = 0; c < cols; c++) {
        const val = rowData[c];
        const norm = (val - min) / span;
        const [red, green, blue] = samplePalette(norm, palette);
        const offset = (r * cols + c) * 4;
        img.data[offset] = red;
        img.data[offset + 1] = green;
        img.data[offset + 2] = blue;
        img.data[offset + 3] = 255;
      }
    }
    ctx.putImageData(img, 0, 0);
  }, [grid, min, max, palette, rows, cols]);

  const handleMouseMove = (e: React.MouseEvent<HTMLCanvasElement>) => {
    const canvas = canvasRef.current;
    if (!canvas || rows === 0 || cols === 0) return;
    const rect = canvas.getBoundingClientRect();
    const col = Math.min(cols - 1, Math.max(0, Math.floor(((e.clientX - rect.left) / rect.width) * cols)));
    const row = Math.min(rows - 1, Math.max(0, Math.floor(((e.clientY - rect.top) / rect.height) * rows)));
    setHover({ row, col, value: grid[row][col] });
  };

  return (
    <div className="heatmap-card">
      <div className="heatmap-card-head">
        <strong>{title}</strong>
        {subtitle && <span>{subtitle}</span>}
      </div>
      <div className="heatmap-canvas-wrap">
        <canvas
          ref={canvasRef}
          className="heatmap-canvas"
          onMouseMove={handleMouseMove}
          onMouseLeave={() => setHover(null)}
        />
      </div>
      <div className="heatmap-hover-bar">
        {hover ? (
          <span>
            Hücre ({hover.row}, {hover.col}): <b>{hover.value.toFixed(2)}</b>
          </span>
        ) : (
          <span className="text-muted">{footer || `${rows}×${cols} hücre · üzerine gelin`}</span>
        )}
      </div>
    </div>
  );
}

export function HeatmapLegend({
  label,
  min,
  max,
  palette = "traffic",
  description,
}: {
  label: string;
  min: number;
  max: number;
  palette?: HeatmapPalette;
  description?: string;
}) {
  const mid = (min + max) / 2;
  return (
    <div className="heatmap-legend">
      <div className="heatmap-legend-top">
        <b>{label}</b>
        {description && <span>{description}</span>}
      </div>
      <div className={`heatmap-legend-bar ${palette === "error" ? "legend-error" : "legend-traffic"}`} />
      <div className="heatmap-legend-ticks">
        <span>{min.toFixed(1)}</span>
        <span>{mid.toFixed(1)}</span>
        <span>{max.toFixed(1)}</span>
      </div>
    </div>
  );
}
