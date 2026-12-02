"""TRACK layer + episode loop.  python -m doomharness.run --mode harness|raw --seed 7

Writes runs/<mode>_s<seed>/steps.jsonl, summary.json and a 720p video with the
harness HUD burnt in.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import time

import cv2
import numpy as np

from .agent import MODEL, HarnessAgent, RawAgent
from .env import DoomEnv, Obs
from .gate import gate, raw_plan

OUT_W, OUT_H = 1280, 720
GAME_W, GAME_H = 880, 660
GREEN, RED, AMBER, WHITE, GREY, CYAN = (80, 255, 120), (70, 70, 255), (0, 190, 255), (240, 240, 240), (140, 140, 140), (255, 220, 90)


def color_for(v: str):
    if v.startswith("VETO"):
        return RED
    if v.startswith("PATCH"):
        return AMBER
    if v.startswith("PASS"):
        return GREEN
    return GREY


class Recorder:
    def __init__(self, path: str, mode: str):
        self.tmp = path + ".tmp.mp4"
        self.path = path
        self.vw = cv2.VideoWriter(self.tmp, cv2.VideoWriter_fourcc(*"mp4v"), 35, (OUT_W, OUT_H))
        self.mode = mode
        self.log: list[tuple[str, tuple]] = []
        self.stats = {}
        self.target = None
        self.thinking = ""

    def push(self, text: str, col=WHITE):
        self.log.append((text, col))
        self.log = self.log[-14:]

    def frame(self, obs: Obs):
        canvas = np.zeros((OUT_H, OUT_W, 3), np.uint8)
        canvas[:] = (14, 12, 12)
        g = cv2.cvtColor(obs.frame, cv2.COLOR_RGB2BGR)
        sx, sy = GAME_W / g.shape[1], GAME_H / g.shape[0]
        g = cv2.resize(g, (GAME_W, GAME_H), interpolation=cv2.INTER_NEAREST)
        if self.mode == "harness":
            for e in obs.enemies:
                x, y, w, h = e.box
                x, y, w, h = int(x * sx), int(y * sy), int(w * sx), int(h * sy)
                c = GREEN if e.id == self.target else RED
                L = max(8, min(w, h) // 3)
                for (px, py, dx, dy) in [(x, y, 1, 1), (x + w, y, -1, 1), (x, y + h, 1, -1), (x + w, y + h, -1, -1)]:
                    cv2.line(g, (px, py), (px + dx * L, py), c, 2)
                    cv2.line(g, (px, py), (px, py + dy * L), c, 2)
                cv2.putText(g, f"#{e.id} {e.angle:+.0f}deg {e.distance}", (x, max(14, y - 6)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.45, c, 1, cv2.LINE_AA)
        canvas[30:30 + GAME_H, 20:20 + GAME_W] = g
        cv2.rectangle(canvas, (19, 29), (21 + GAME_W, 31 + GAME_H), (60, 60, 60), 1)
        # side panel
        x0 = 920
        title = "HARNESS AGENT" if self.mode == "harness" else "RAW LLM (screenshot -> button)"
        cv2.putText(canvas, title, (x0, 52), cv2.FONT_HERSHEY_DUPLEX, 0.7, GREEN if self.mode == "harness" else RED, 1, cv2.LINE_AA)
        cv2.putText(canvas, MODEL, (x0, 76), cv2.FONT_HERSHEY_SIMPLEX, 0.45, GREY, 1, cv2.LINE_AA)
        y = 112
        for k in ("kills", "health", "ammo", "shots", "accuracy", "vetoes", "patches"):
            if k in self.stats:
                cv2.putText(canvas, f"{k.upper():<9}", (x0, y), cv2.FONT_HERSHEY_SIMPLEX, 0.55, GREY, 1, cv2.LINE_AA)
                cv2.putText(canvas, str(self.stats[k]), (x0 + 130, y), cv2.FONT_HERSHEY_DUPLEX, 0.65, WHITE, 1, cv2.LINE_AA)
                y += 28
        y += 8
        cv2.line(canvas, (x0, y), (OUT_W - 20, y), (60, 60, 60), 1)
        y += 24
        for text, col in self.log:
            cv2.putText(canvas, text[:44], (x0, y), cv2.FONT_HERSHEY_SIMPLEX, 0.42, col, 1, cv2.LINE_AA)
            y += 22
        self.vw.write(canvas)

    def close(self):
        self.vw.release()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", self.tmp, "-c:v", "libx264", "-pix_fmt", "yuv420p",
                        "-crf", "20", self.path], check=True)
        os.remove(self.tmp)


def run(mode: str, seed: int, max_decisions: int, out_root: str = "runs", live: bool = False) -> dict:
    out = os.path.join(out_root, f"{mode}_s{seed}")
    os.makedirs(out, exist_ok=True)
    env = DoomEnv(seed=seed, live=live)
    agent = HarnessAgent() if mode == "harness" else RawAgent()
    rec = Recorder(os.path.join(out, "episode.mp4"), mode)
    obs = env.reset()
    memory: list[str] = []
    stats = dict(kills=0, health=int(obs.health), ammo=int(obs.ammo), shots=0, accuracy="-", vetoes=0, patches=0)
    if mode == "raw":
        stats.pop("vetoes"); stats.pop("patches")
    rec.stats = stats
    steps = open(os.path.join(out, "steps.jsonl"), "w")
    scan_dir = "right"
    lat = []
    llm_errors = 0
    t_start = time.time()
    for i in range(max_decisions):
        if env.done:
            break
        rec.frame(obs)
        d = agent.decide(obs, memory)
        lat.append(d["latency"])
        llm_errors += '"error"' in d["raw_text"]
        prop = d["proposal"]
        plan = gate(prop, obs, scan_dir) if mode == "harness" else raw_plan(prop)
        rec.target = plan.target
        # log to HUD
        if mode == "harness":
            rec.push(f"LLM> {json.dumps({k: v for k, v in prop.items() if k != 'reason'})}", CYAN)
            for v in plan.verdicts:
                rec.push(f"  {v}", color_for(v))
                stats["vetoes"] += v.startswith("VETO")
                stats["patches"] += v.startswith("PATCH")
            rec.push(f"  ACT {plan.label}", WHITE)
        else:
            rec.push(f"LLM> {plan.label}: {str(prop.get('reason', ''))[:30]}", CYAN)
        before = obs
        env.step(plan.left, plan.right, plan.attack, plan.delta, plan.tics, on_frame=rec.frame)
        obs = env.observe()
        if env.done:
            obs.frame = before.frame if obs.frame is None else obs.frame
        # outcome tracking
        shots = max(0, int(before.ammo - obs.ammo)) if not env.done else int(plan.attack)
        dk = obs.kills - before.kills
        dh = before.health - obs.health
        stats["shots"] += shots
        stats["kills"] = obs.kills
        stats["health"] = int(max(0, obs.health))
        stats["ammo"] = int(obs.ammo)
        stats["accuracy"] = f"{100 * stats['kills'] / stats['shots']:.0f}%" if stats["shots"] else "-"
        outcome = []
        if shots:
            outcome.append(f"fired {shots}" + (f" -> KILL x{dk}" if dk > 0 else " -> MISS"))
        elif dk > 0:
            outcome.append(f"KILL x{dk}")
        if dh > 0:
            outcome.append(f"took {dh:.0f} dmg")
        if not obs.enemies and plan.label.startswith("SCAN"):
            scan_dir = scan_dir  # keep sweeping the same way
        elif obs.enemies:
            scan_dir = "left" if obs.enemies[0].angle < 0 else "right"
        msg = f"t{i}: {plan.label}: " + (", ".join(outcome) or "no change")
        memory.append(msg)
        if mode == "harness" and outcome:
            rec.push(f"  OUTCOME {', '.join(outcome)}", GREEN if dk > 0 else (RED if dh > 0 or shots else GREY))
        steps.write(json.dumps(dict(step=i, tic=before.tic, health=before.health, ammo=before.ammo, kills=before.kills,
                                    enemies=[e.__dict__ for e in before.enemies], llm_text=d["raw_text"],
                                    proposal=prop, verdicts=plan.verdicts, action=plan.label, delta=plan.delta,
                                    attack=plan.attack, shots=shots, kills_gained=dk, damage_taken=dh,
                                    latency_s=round(d["latency"], 3))) + "\n")
        steps.flush()
    # hold last frame 1.5s
    last = obs if obs.frame is not None else before
    rec.push("EPISODE OVER" if env.done else "DECISION BUDGET REACHED", AMBER)
    for _ in range(50):
        rec.frame(last)
    rec.close()
    summary = dict(mode=mode, seed=seed, model=MODEL, cached_llm=False, decisions=i + 1, died=bool(env.done and obs.health <= 0),
                   kills=stats["kills"], shots=stats["shots"],
                   accuracy=round(stats["kills"] / stats["shots"], 3) if stats["shots"] else None,
                   final_health=stats["health"], ammo_left=stats["ammo"],
                   llm_errors=llm_errors, vetoes=stats.get("vetoes"), patches=stats.get("patches"),
                   mean_llm_latency_s=round(float(np.mean(lat)), 3) if lat else None,
                   wall_s=round(time.time() - t_start, 1))
    json.dump(summary, open(os.path.join(out, "summary.json"), "w"), indent=2)
    env.close()
    print(json.dumps(summary))
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["harness", "raw"], default="harness")
    ap.add_argument("--seed", type=int, default=7)
    ap.add_argument("--max-decisions", type=int, default=600)
    ap.add_argument("--live", action="store_true", help="open a DOOM window and watch it play")
    a = ap.parse_args()
    run(a.mode, a.seed, a.max_decisions, live=a.live)
