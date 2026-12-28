import { useEffect, useRef, type ReactNode } from "react";

/** A Leiden canal street at dusk, drawn in layers that move at different speeds (parallax). */

const W = 1440;
const H = 900;

type Gable = "step" | "bell" | "neck" | "flat";

interface HouseSpec {
  x: number;
  w: number;
  h: number;
  gable: Gable;
  color: string;
}

function gablePath(x: number, w: number, top: number, kind: Gable): string {
  const r = x + w;
  switch (kind) {
    case "step": {
      const s = w / 5;
      return `M${x},${top + 60} L${x},${top + 48} L${x + s},${top + 48} L${x + s},${top + 32} L${x + 2 * s},${top + 32} L${x + 2 * s},${top + 14} L${x + 3 * s},${top + 14} L${x + 3 * s},${top + 32} L${x + 4 * s},${top + 32} L${x + 4 * s},${top + 48} L${r},${top + 48} L${r},${top + 60}`;
    }
    case "bell":
      return `M${x},${top + 60} C${x},${top + 30} ${x + w * 0.3},${top + 34} ${x + w * 0.3},${top + 12} Q${x + w / 2},${top - 6} ${x + w * 0.7},${top + 12} C${x + w * 0.7},${top + 34} ${r},${top + 30} ${r},${top + 60}`;
    case "neck":
      return `M${x},${top + 60} L${x},${top + 44} Q${x + w * 0.28},${top + 44} ${x + w * 0.28},${top + 24} L${x + w * 0.28},${top + 8} L${x + w * 0.5},${top - 4} L${x + w * 0.72},${top + 8} L${x + w * 0.72},${top + 24} Q${x + w * 0.72},${top + 44} ${r},${top + 44} L${r},${top + 60}`;
    default:
      return `M${x},${top + 60} L${x},${top + 30} L${r},${top + 30} L${r},${top + 60}`;
  }
}

function House({ x, w, h, gable, color, seed }: HouseSpec & { seed: number }) {
  const base = 690;
  const top = base - h;
  const cols = w > 110 ? 3 : 2;
  const rows = Math.max(2, Math.floor((h - 90) / 70));
  const windows: ReactNode[] = [];
  for (let row = 0; row < rows; row++) {
    for (let col = 0; col < cols; col++) {
      const ww = (w - 30) / cols - 12;
      const wx = x + 15 + col * ((w - 30) / cols) + 6;
      const wy = top + 78 + row * 70;
      const lit = (seed * 7 + row * 3 + col * 5) % 4 === 0;
      windows.push(
        <g key={`${row}-${col}`}>
          <rect x={wx} y={wy} width={ww} height={46} rx={ww / 2 > 10 ? 3 : 2}
                fill={lit ? "#FFE2B8" : "#163A3D"} opacity={lit ? 0.95 : 0.85} />
          <rect x={wx + ww / 2 - 1} y={wy} width={2} height={46} fill="#0F2C2E" opacity={0.6} />
          {lit && <rect x={wx - 8} y={wy - 8} width={ww + 16} height={62} fill="#FFE2B8" opacity={0.08} rx={8} />}
        </g>,
      );
    }
  }
  return (
    <g>
      <path d={`${gablePath(x, w, top, gable)} L${x + w},${base} L${x},${base} Z`} fill={color} />
      <rect x={x} y={top + 58} width={w} height={base - top - 58} fill={color} />
      {gable !== "flat" && <circle cx={x + w / 2} cy={top + 36} r={5} fill="#0F2C2E" opacity={0.5} />}
      {windows}
      <rect x={x + w / 2 - 13} y={base - 52} width={26} height={52} rx={3} fill="#0F2C2E" />
      <rect x={x} y={top + 58} width={w} height={4} fill="#000" opacity={0.12} />
    </g>
  );
}

const HOUSES: HouseSpec[] = [
  { x: -20, w: 120, h: 237, gable: "step", color: "#2E6E73" },
  { x: 100, w: 100, h: 273, gable: "bell", color: "#9C5A4C" },
  { x: 200, w: 130, h: 216, gable: "neck", color: "#C9B8A4" },
  { x: 330, w: 95, h: 259, gable: "step", color: "#1F4E52" },
  { x: 425, w: 125, h: 230, gable: "flat", color: "#B46E5E" },
  { x: 550, w: 105, h: 284, gable: "bell", color: "#3D7C80" },
  { x: 655, w: 120, h: 244, gable: "step", color: "#D3A28F" },
  { x: 775, w: 100, h: 266, gable: "neck", color: "#7A4840" },
  { x: 875, w: 135, h: 223, gable: "flat", color: "#5E9693" },
  { x: 1010, w: 105, h: 277, gable: "bell", color: "#C98B78" },
  { x: 1115, w: 120, h: 237, gable: "step", color: "#2B6266" },
  { x: 1235, w: 100, h: 259, gable: "neck", color: "#A8604F" },
  { x: 1335, w: 125, h: 230, gable: "step", color: "#2E6E73" },
];

function Bike({ x, flip = false }: { x: number; flip?: boolean }) {
  return (
    <g transform={`translate(${x},718) scale(${flip ? -1 : 1},1)`} stroke="#0C2224" strokeWidth={3} fill="none" strokeLinecap="round">
      <circle cx={0} cy={0} r={16} />
      <circle cx={46} cy={0} r={16} />
      <path d="M0,0 L18,-24 L40,-24 L46,0 M18,-24 L26,0 L40,-24 M14,-30 L24,-30 M40,-24 L36,-34 L44,-36" />
    </g>
  );
}

function Lamp({ x }: { x: number }) {
  return (
    <g>
      <circle cx={x} cy={566} r={60} fill="url(#lampGlow)" />
      <rect x={x - 3} y={570} width={6} height={168} fill="#0C2224" />
      <path d={`M${x - 14},572 L${x + 14},572 L${x + 8},556 L${x - 8},556 Z`} fill="#0C2224" />
      <rect x={x - 8} y={572} width={16} height={10} fill="#FFE2B8" />
    </g>
  );
}

function Car() {
  return (
    <g transform="translate(860,640)">
      <ellipse cx={170} cy={112} rx={190} ry={10} fill="#000" opacity={0.35} />
      <path d="M10,80 C10,58 24,50 50,46 L104,40 C128,14 150,6 196,6 L250,8 C278,10 296,26 318,44 L338,50 C352,54 356,66 356,80 L356,96 L10,96 Z" fill="#12B8B0" />
      <path d="M118,40 C138,20 156,16 194,16 L196,40 Z M206,16 L248,18 C268,20 282,30 300,42 L206,42 Z" fill="#CFEDEA" opacity={0.85} />
      <rect x={10} y={66} width={346} height={4} fill="#fff" opacity={0.08} />
      {/* rear lamp, cracked */}
      <rect x={10} y={58} width={14} height={16} rx={3} fill="#C0262D" />
      <path d="M17,60 L12,54 M17,66 L6,64 M17,70 L8,78 M18,62 L22,52" stroke="#FFE0E0" strokeWidth={1.6} />
      <path d="M30,76 C46,72 52,82 66,78" stroke="#C9D6E2" strokeWidth={1.5} fill="none" opacity={0.7} />
      <rect x={346} y={60} width={10} height={12} rx={2} fill="#FFE2B8" />
      {[70, 286].map((cx) => (
        <g key={cx}>
          <circle cx={cx} cy={96} r={26} fill="#0B1514" />
          <circle cx={cx} cy={96} r={11} fill="#7E8C90" />
        </g>
      ))}
    </g>
  );
}

function useParallax(ref: React.RefObject<HTMLElement>) {
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    let frame = 0;
    const update = () => {
      frame = 0;
      const offset = Math.max(0, -el.getBoundingClientRect().top);
      el.style.setProperty("--scroll", `${offset}px`);
    };
    const onScroll = () => { if (!frame) frame = requestAnimationFrame(update); };
    update();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => { window.removeEventListener("scroll", onScroll); cancelAnimationFrame(frame); };
  }, [ref]);
}

export function StreetScene({ children, className = "", still = false }: {
  children?: ReactNode;
  className?: string;
  still?: boolean;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useParallax(still ? { current: null } : ref);
  const svg = (depth: number, content: ReactNode) => (
    <svg className="scene-layer" style={{ ["--depth" as string]: depth }} viewBox={`0 0 ${W} ${H}`}
         preserveAspectRatio="xMidYMax slice" aria-hidden="true">
      {content}
    </svg>
  );
  return (
    <div ref={ref} className={`scene ${className}`}>
      {svg(0.7, (
        <>
          <defs>
            <linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#0C3236" />
              <stop offset="0.45" stopColor="#195A5F" />
              <stop offset="0.78" stopColor="#7E8C86" />
              <stop offset="1" stopColor="#D97F6C" />
            </linearGradient>
            <radialGradient id="sun" cx="0.5" cy="0.5" r="0.5">
              <stop offset="0" stopColor="#F3C9A8" stopOpacity="0.9" />
              <stop offset="1" stopColor="#F3C9A8" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width={W} height={H} fill="url(#sky)" />
          <circle cx={1060} cy={600} r={260} fill="url(#sun)" opacity={0.55} />
          {[[120, 90], [340, 160], [610, 70], [880, 130], [1180, 60], [1320, 190], [760, 220], [220, 260]].map(([cx, cy]) => (
            <circle key={`${cx}`} cx={cx} cy={cy} r={1.4} fill="#fff" opacity={0.7} />
          ))}
        </>
      ))}
      {svg(0.55, (
        <g fill="#174247" opacity={0.9}>
          {/* De Valk windmill */}
          <path d="M210,600 L236,430 L284,430 L310,600 Z" />
          <path d="M226,432 Q260,392 294,432 Z" />
          <g className="sails" style={{ transformOrigin: "260px 420px" }}>
            {[0, 90, 180, 270].map((a) => (
              <rect key={a} x={255} y={260} width={10} height={160} transform={`rotate(${a + 20} 260 420)`} />
            ))}
          </g>
          <circle cx={260} cy={420} r={9} fill="#123236" />
          {/* church spire */}
          <path d="M1210,600 L1210,420 L1240,380 L1270,420 L1270,600 Z M1222,380 L1240,250 L1258,380 Z" />
          <path d="M0,600 L0,560 L80,560 L100,540 L180,540 L180,600 Z M330,600 L330,570 L520,570 L540,552 L700,552 L700,600 Z M900,600 L900,566 L1100,566 L1120,550 L1200,550 L1200,600 Z M1280,600 L1280,560 L1440,560 L1440,600 Z" />
          <rect x={0} y={598} width={W} height={302} />
        </g>
      ))}
      {svg(0.35, (
        <g>
          {HOUSES.map((h, i) => <House key={i} {...h} seed={i} />)}
          <rect x={0} y={688} width={W} height={12} fill="#26302F" />
        </g>
      ))}
      {svg(0.15, (
        <g>
          <defs>
            <radialGradient id="lampGlow">
              <stop offset="0" stopColor="#FFE2B8" stopOpacity="0.55" />
              <stop offset="1" stopColor="#F3C9A8" stopOpacity="0" />
            </radialGradient>
            <linearGradient id="water" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0" stopColor="#1A4E52" />
              <stop offset="1" stopColor="#0B2628" />
            </linearGradient>
          </defs>
          <rect x={0} y={700} width={W} height={46} fill="#3D4644" />
          <rect x={0} y={744} width={W} height={6} fill="#5C6663" />
          <rect x={0} y={750} width={W} height={150} fill="url(#water)" />
          {Array.from({ length: 26 }, (_, i) => (
            <rect key={i} x={(i * 97) % W} y={772 + ((i * 37) % 110)} width={40 + ((i * 13) % 60)} height={3}
                  fill={i % 3 === 0 ? "#FFE2B8" : "#7FD3CE"} opacity={i % 3 === 0 ? 0.45 : 0.18} rx={1.5} />
          ))}
          <Lamp x={140} />
          <Lamp x={620} />
          <Lamp x={1330} />
          <Bike x={300} />
          <Bike x={372} flip />
          <Bike x={700} />
          <Car />
          <path d="M0,738 L1440,738" stroke="#0C2224" strokeWidth={4} />
          {Array.from({ length: 49 }, (_, i) => (
            <rect key={i} x={i * 30} y={724} width={4} height={16} fill="#0C2224" />
          ))}
        </g>
      ))}
      {svg(-0.12, (
        <g fill="#0A2224">
          <path d="M-40,-20 C60,40 120,30 200,90 C150,60 90,80 40,70 C90,100 60,130 0,120 Z" />
          <path d="M-20,60 C30,90 40,140 10,190 C0,150 -10,120 -30,110 Z" />
          {[[150, 70], [100, 95], [60, 120], [180, 95], [30, 160]].map(([cx, cy], i) => (
            <ellipse key={i} cx={cx} cy={cy} rx={26} ry={12} transform={`rotate(${i * 35} ${cx} ${cy})`} />
          ))}
          <path d="M1480,-20 C1380,30 1330,40 1250,100 C1310,70 1360,80 1400,72 C1360,100 1390,130 1450,120 Z" />
          {[[1290, 85], [1340, 100], [1390, 125], [1260, 110]].map(([cx, cy], i) => (
            <ellipse key={i} cx={cx} cy={cy} rx={24} ry={11} transform={`rotate(${-i * 40} ${cx} ${cy})`} />
          ))}
        </g>
      ))}
      <div className="scene-scrim" aria-hidden="true" />
      <div className="scene-content">{children}</div>
    </div>
  );
}
