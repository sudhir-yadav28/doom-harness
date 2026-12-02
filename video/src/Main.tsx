import React from "react";
import {
  AbsoluteFill, Audio, Img, interpolate, Loop, OffthreadVideo, Sequence, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import timeline from "../public/timeline.json";

const RED = "#ff3b3b", GREEN = "#4dff7a", AMBER = "#ffbf2e", CYAN = "#5ad8ff", BG = "#07070a";
const FONT = "'Helvetica Neue', Helvetica, Arial, sans-serif";
const MONO = "Menlo, 'SF Mono', monospace";

type Seg = { id: string; start: number; dur: number; text: string; captions: { from: number; to: number; text: string }[] };
const T = timeline as { fps: number; total: number; segments: Seg[]; results: any };

const Grain: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ pointerEvents: "none", opacity: 0.07, mixBlendMode: "screen",
      backgroundImage: "repeating-linear-gradient(0deg, #fff 0px, #fff 1px, transparent 1px, transparent 3px)",
      transform: `translateY(${(f % 3)}px)` }} />
  );
};

const Pop: React.FC<{ children: React.ReactNode; delay?: number; style?: React.CSSProperties }> = ({ children, delay = 0, style }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const s = spring({ frame: f - delay, fps, config: { damping: 14, stiffness: 160 } });
  return <div style={{ transform: `scale(${0.6 + 0.4 * s}) translateY(${(1 - s) * 40}px)`, opacity: s, ...style }}>{children}</div>;
};

const Glitch: React.FC<{ text: string; size: number; color?: string }> = ({ text, size, color = "#fff" }) => {
  const f = useCurrentFrame();
  const j = f % 17 < 2 ? 6 : 0;
  return (
    <div style={{ position: "relative", fontFamily: FONT, fontWeight: 900, fontSize: size, letterSpacing: -2, color, lineHeight: 1 }}>
      <span style={{ position: "absolute", left: j, top: 0, color: RED, opacity: 0.7, mixBlendMode: "screen" }}>{text}</span>
      <span style={{ position: "absolute", left: -j, top: 0, color: CYAN, opacity: 0.7, mixBlendMode: "screen" }}>{text}</span>
      <span style={{ position: "relative" }}>{text}</span>
    </div>
  );
};

const Hook: React.FC = () => {
  const f = useCurrentFrame();
  return (
    <AbsoluteFill style={{ background: BG, justifyContent: "center", alignItems: "center" }}>
      <AbsoluteFill style={{ opacity: 0.25, filter: "blur(2px) saturate(1.4)" }}>
        <OffthreadVideo src={staticFile("harness.mp4")} muted startFrom={60} style={{ width: "100%", height: "100%", objectFit: "cover" }} />
      </AbsoluteFill>
      <AbsoluteFill style={{ background: "radial-gradient(circle, transparent 20%, #000 85%)" }} />
      <Pop><Glitch text="AN LLM" size={210} /></Pop>
      <Pop delay={10}><Glitch text="PLAYS DOOM." size={210} color={RED} /></Pop>
      <Pop delay={28} style={{ marginTop: 30, fontFamily: MONO, fontSize: 34, color: "#aaa" }}>
        and a harness that catches every mistake it makes
      </Pop>
      <div style={{ position: "absolute", bottom: 60, fontFamily: MONO, color: "#555", fontSize: 22 }}>
        {"// " + "real gameplay · real LLM calls · nothing scripted".slice(0, Math.floor(f * 1.5))}
      </div>
    </AbsoluteFill>
  );
};

const Clip: React.FC<{ src: string; tag: string; tagColor: string; startFrom?: number; badge?: string; len: number }> = ({ src, tag, tagColor, startFrom = 0, badge, len }) => {
  const f = useCurrentFrame();
  const z = interpolate(f, [0, 400], [1.0, 1.06], { extrapolateRight: "clamp" });
  return (
    <AbsoluteFill style={{ background: BG }}>
      <AbsoluteFill style={{ transform: `scale(${z})` }}>
        <Loop durationInFrames={Math.max(30, len - startFrom - 2)}>
          <OffthreadVideo src={staticFile(src)} muted startFrom={startFrom} style={{ width: "100%", height: "100%" }} />
        </Loop>
      </AbsoluteFill>
      <div style={{ position: "absolute", top: 36, left: 40, padding: "10px 22px", background: tagColor, color: "#000",
        fontFamily: FONT, fontWeight: 900, fontSize: 30, letterSpacing: 1 }}>{tag}</div>
      {badge && <div style={{ position: "absolute", top: 40, right: 50, fontFamily: MONO, color: "#ddd", fontSize: 24,
        background: "rgba(0,0,0,.6)", padding: "8px 16px" }}>{badge}</div>}
    </AbsoluteFill>
  );
};

const WHY = [
  ["01", "It sees pixels, not state.", "so it guesses where enemies are", CYAN],
  ["02", "Nothing checks its actions.", "so hallucinations become button presses", AMBER],
  ["03", "It forgets what just happened.", "so it repeats the same mistake", RED],
] as const;

const Why: React.FC = () => {
  const { durationInFrames } = useVideoConfig();
  return (
    <AbsoluteFill style={{ background: BG, padding: "90px 130px", fontFamily: FONT }}>
      <Pop><div style={{ color: "#777", fontFamily: MONO, fontSize: 30 }}>WHY GAME AGENTS FAIL</div></Pop>
      <Pop delay={6}><div style={{ color: "#fff", fontSize: 72, fontWeight: 900, marginTop: 10 }}>It's not intelligence. It's the harness.</div></Pop>
      <div style={{ marginTop: 60 }}>
        {WHY.map(([n, h, d, c], i) => (
          <Pop key={n} delay={60 + i * 85} style={{ display: "flex", alignItems: "baseline", gap: 40, marginBottom: 40 }}>
            <div style={{ color: c, fontSize: 90, fontWeight: 900, width: 150 }}>{n}</div>
            <div>
              <div style={{ color: "#fff", fontSize: 60, fontWeight: 800 }}>{h}</div>
              <div style={{ color: "#888", fontSize: 32, fontFamily: MONO, marginTop: 6 }}>{d}</div>
            </div>
          </Pop>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const STAGES = [
  { k: "OBSERVE", c: CYAN, d: "reads true game state:\nenemies, angles, distance" },
  { k: "THINK", c: "#c58bff", d: "the LLM proposes an\nintent as JSON" },
  { k: "GATE", c: AMBER, d: "vetoes hallucinations,\nwasted ammo, bad targets" },
  { k: "ACT", c: GREEN, d: "compiles intent to\nexact aim + trigger" },
  { k: "TRACK", c: RED, d: "logs outcome, feeds\nmemory back" },
];

const Arch: React.FC = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const active = Math.floor(f / 22) % 5;
  const lines = (T.results.example as [string, string][] | undefined) ?? [
    ["LLM>  {intent: attack, target: 9}", CYAN],
    ["VETO  hallucination: enemy #9 is not on screen", RED],
    ["PATCH retarget #3 (closest, 12° left)", AMBER],
    ["ACT   AIM -12° -> FIRE #3", "#fff"],
    ["OUT   fired 1 -> KILL", GREEN],
  ];
  return (
    <AbsoluteFill style={{ background: BG, padding: 80, fontFamily: FONT }}>
      <Pop><div style={{ color: "#fff", fontSize: 64, fontWeight: 900 }}>The model proposes. <span style={{ color: AMBER }}>The harness decides.</span></div></Pop>
      <div style={{ display: "flex", gap: 22, marginTop: 70, alignItems: "center" }}>
        {STAGES.map((s, i) => {
          const sp = spring({ frame: f - 8 - i * 6, fps, config: { damping: 12 } });
          const on = i === active;
          return (
            <React.Fragment key={s.k}>
              <div style={{ flex: 1, border: `3px solid ${s.c}`, padding: "26px 18px", transform: `scale(${sp * (on ? 1.07 : 1)})`,
                background: on ? s.c + "22" : "transparent", boxShadow: on ? `0 0 40px ${s.c}88` : "none", opacity: sp }}>
                <div style={{ color: s.c, fontSize: 36, fontWeight: 900 }}>{s.k}</div>
                <div style={{ color: "#bbb", fontSize: 21, marginTop: 12, whiteSpace: "pre-line", fontFamily: MONO }}>{s.d}</div>
              </div>
              {i < 4 && <div style={{ color: "#555", fontSize: 40 }}>→</div>}
            </React.Fragment>
          );
        })}
      </div>
      <div style={{ marginTop: 70, background: "#0f0f14", border: "1px solid #222", padding: 30, fontFamily: MONO, fontSize: 28 }}>
        {lines.map(([t, c], i) => {
          const start = 50 + i * 28;
          const n = Math.max(0, Math.floor((f - start) * 2.2));
          return <div key={i} style={{ color: c, minHeight: 42 }}>{t.slice(0, n)}{n > 0 && n < t.length ? "▌" : ""}</div>;
        })}
      </div>
    </AbsoluteFill>
  );
};

const Counter: React.FC<{ to: number; delay: number; suffix?: string; color: string; decimals?: number }> = ({ to, delay, suffix = "", color, decimals = 0 }) => {
  const f = useCurrentFrame();
  const v = interpolate(f, [delay, delay + 30], [0, to], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  return <span style={{ color }}>{v.toFixed(decimals)}{suffix}</span>;
};

const Results: React.FC = () => {
  const r = T.results;
  const rows: [string, number, number, string, number][] = [
    ["KILLS", r.raw.kills, r.harness.kills, "", 0],
    ["ACCURACY", r.raw.accuracy_pct, r.harness.accuracy_pct, "%", 0],
    ["SHOTS WASTED", r.raw.wasted, r.harness.wasted, "", 0],
    ["MISTAKES CAUGHT", 0, r.harness.vetoes, "", 0],
  ];
  return (
    <AbsoluteFill style={{ background: BG, padding: "70px 120px", fontFamily: FONT }}>
      <Pop><div style={{ color: "#fff", fontSize: 58, fontWeight: 900 }}>Same model. Same map. Same seed.</div></Pop>
      <div style={{ color: "#777", fontFamily: MONO, fontSize: 24, marginTop: 10 }}>{r.caption}</div>
      <div style={{ display: "grid", gridTemplateColumns: "1.4fr 1fr 1fr", marginTop: 50, rowGap: 26, fontSize: 52, fontWeight: 900 }}>
        <div /> <div style={{ color: RED, fontSize: 32 }}>RAW LLM</div> <div style={{ color: GREEN, fontSize: 32 }}>+ HARNESS</div>
        {rows.map(([k, a, b, s], i) => (
          <React.Fragment key={k}>
            <Pop delay={10 + i * 10}><div style={{ color: "#aaa", fontSize: 34, paddingTop: 12 }}>{k}</div></Pop>
            <Pop delay={10 + i * 10}><Counter to={a} delay={14 + i * 10} suffix={s} color={RED} /></Pop>
            <Pop delay={10 + i * 10}><Counter to={b} delay={14 + i * 10} suffix={s} color={GREEN} /></Pop>
          </React.Fragment>
        ))}
      </div>
    </AbsoluteFill>
  );
};

const Outro: React.FC = () => (
  <AbsoluteFill style={{ background: BG, justifyContent: "center", alignItems: "center", fontFamily: FONT }}>
    <Pop><Glitch text="DOOM HARNESS" size={150} /></Pop>
    <Pop delay={12} style={{ fontFamily: MONO, color: AMBER, fontSize: 38, marginTop: 30 }}>observe · think · gate · act · track</Pop>
    <Pop delay={24} style={{ fontFamily: MONO, color: "#888", fontSize: 30, marginTop: 40 }}>{T.results.repo}</Pop>
  </AbsoluteFill>
);

const Captions: React.FC<{ seg: Seg }> = ({ seg }) => {
  const f = useCurrentFrame();
  const c = seg.captions.find((c) => f >= c.from && f < c.to);
  if (!c) return null;
  return (
    <div style={{ position: "absolute", bottom: 70, width: "100%", display: "flex", justifyContent: "center" }}>
      <div style={{ background: "rgba(0,0,0,.78)", padding: "14px 30px", borderRadius: 10, fontFamily: FONT, fontWeight: 800,
        fontSize: 44, color: "#fff", maxWidth: 1500, textAlign: "center" }}>{c.text}</div>
    </div>
  );
};

const SCENES: Record<string, React.FC> = {
  hook: Hook,
  problem: () => <Clip src="raw.mp4" tag="RAW LLM: SCREENSHOT → BUTTON" tagColor={RED} startFrom={30} badge="no harness" len={T.results.raw_frames} />,
  why: Why,
  arch: Arch,
  demo: () => <Clip src="harness.mp4" tag="LLM + DOOM HARNESS" tagColor={GREEN} startFrom={20} badge="live run · game clock pauses while the model thinks" len={T.results.harness_frames} />,
  results: Results,
  outro: Outro,
};

export const Main: React.FC = () => (
  <AbsoluteFill style={{ background: BG }}>
    <Audio src={staticFile("music.wav")} volume={0.22} />
    {T.segments.map((s) => {
      const S = SCENES[s.id];
      return (
        <Sequence key={s.id} from={s.start} durationInFrames={s.dur}>
          <S />
          <Audio src={staticFile(`vo_${s.id}.wav`)} />
          <Captions seg={s} />
        </Sequence>
      );
    })}
    <Grain />
  </AbsoluteFill>
);
