"""THINK layer: the LLM proposes, it never executes.

Two policies, same model, same game seed:
  RawAgent      - screenshot in, button out. What most "LLM plays a game" demos do.
  HarnessAgent  - structured observation + memory in, JSON intent out, then the GATE.
"""
from __future__ import annotations

import base64
import io
import json
import os
import re
import time

from openai import OpenAI
from PIL import Image

from .env import Obs

def _load_dotenv():
    path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".env")
    if os.path.exists(path):
        for line in open(path):
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ[k.strip()] = v.strip().strip("'\"")


_load_dotenv()
# Groq (OpenAI-compatible). Qwen 3.8 is multimodal, so the raw screenshot baseline
# and the harness agent use the exact same model.
MODEL = os.environ.get("DOOM_MODEL", "qwen/qwen3.8-27b")
_client = OpenAI(base_url="https://api.groq.com/openai/v1", api_key=os.environ.get("GROQ_API_KEY"))


def _call(system: str, content, max_tokens: int = 100) -> tuple[str, float]:
    t0 = time.time()
    for attempt in range(8):
        try:
            r = _client.chat.completions.create(model=MODEL, max_tokens=max_tokens, temperature=0.3,
                                                messages=[{"role": "system", "content": system},
                                                          {"role": "user", "content": content}])
            text = r.choices[0].message.content or ""
            return re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip(), time.time() - t0
        except Exception as e:  # rate limits / transient errors
            if attempt == 7:
                return f'{{"error": "{type(e).__name__}"}}', time.time() - t0
            time.sleep(min(20, 1.5 * 2 ** attempt))
    return "", time.time() - t0


def _json(text: str) -> dict | None:
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except json.JSONDecodeError:
        return None


def _png_b64(frame) -> str:
    im = Image.fromarray(frame).resize((192, 144))
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode()


RAW_SYSTEM = """You are playing DOOM. You are in the center of a room; monsters approach from all sides.
Each turn, look at the screenshot and pick ONE button: TURN_LEFT, TURN_RIGHT or ATTACK.
Reply with JSON only: {"button": "...", "reason": "<8 words"}"""


class RawAgent:
    name = "raw"

    def decide(self, obs: Obs, memory: list[str]) -> dict:
        text, dt = _call(RAW_SYSTEM, [
            {"type": "image_url", "image_url": {"url": "data:image/png;base64," + _png_b64(obs.frame)}},
            {"type": "text", "text": f"Health {obs.health:.0f}. Ammo {obs.ammo:.0f}. Your move."}])
        j = _json(text) or {}
        return {"raw_text": text, "latency": dt, "proposal": j}


HARNESS_SYSTEM = """You are the tactical brain of a DOOM agent. A harness handles perception and aiming for you.
You get a structured, verified list of visible enemies (id, angle off your crosshair in degrees, distance)
and a log of what happened after your last decisions. Monsters come from all sides; you have limited ammo.

Return JSON only, one of:
  {"intent": "attack", "target": <enemy id>, "reason": "<10 words"}
  {"intent": "scan", "direction": "left"|"right", "reason": "<10 words"}
Rules: prioritise the closest threat. Never waste ammo on nothing. If nobody is visible, scan."""


class HarnessAgent:
    name = "harness"

    def decide(self, obs: Obs, memory: list[str]) -> dict:
        lines = [f"HEALTH {obs.health:.0f} | AMMO {obs.ammo:.0f} | KILLS {obs.kills}"]
        if obs.enemies:
            lines.append("VISIBLE ENEMIES (verified by harness):")
            for e in obs.enemies:
                side = "left" if e.angle < 0 else "right"
                lines.append(f"  id={e.id} {e.name} {abs(e.angle):.0f}deg {side}, {e.distance}")
        else:
            lines.append("VISIBLE ENEMIES: none")
        if memory:
            lines.append("RECENT OUTCOMES:")
            lines += [f"  {m}" for m in memory[-5:]]
        text, dt = _call(HARNESS_SYSTEM, "\n".join(lines))
        j = _json(text) or {}
        return {"raw_text": text, "latency": dt, "proposal": j, "prompt": "\n".join(lines)}
