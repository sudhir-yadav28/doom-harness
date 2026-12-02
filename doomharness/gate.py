"""GATE layer: the harness owns every pass/fail decision.

The LLM proposes an intent. The gate checks it against verified game state, then
compiles it into exact low-level controls. Every check that fires is logged as a
verdict the video and the report can show.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .env import Obs

FIRE_CONE_DEG = 4.0  # after aiming, the target must sit inside this cone to fire
MAX_TURN = 45.0


@dataclass
class Plan:
    left: bool = False
    right: bool = False
    attack: bool = False
    delta: float = 0.0
    tics: int = 4
    verdicts: list[str] = field(default_factory=list)  # e.g. "PASS", "VETO: ...", "PATCH: ..."
    target: int | None = None
    label: str = ""


def gate(proposal: dict, obs: Obs, scan_dir: str) -> Plan:
    p = Plan()
    ids = {e.id: e for e in obs.enemies}
    intent = proposal.get("intent")

    # 1. schema
    if intent not in ("attack", "scan"):
        p.verdicts.append(f"VETO schema: intent={intent!r} is not a legal action")
        intent = "attack" if obs.enemies else "scan"
        p.verdicts.append(f"PATCH -> {intent}")

    if intent == "attack":
        tid = proposal.get("target")
        try:
            tid = int(tid)
        except (TypeError, ValueError):
            tid = None
        # 2. hallucination: target must exist in the verified enemy list
        if tid not in ids:
            if obs.enemies:
                p.verdicts.append(f"VETO hallucination: enemy #{tid} is not on screen")
                tid = obs.enemies[0].id
                p.verdicts.append(f"PATCH -> retarget #{tid}")
            else:
                p.verdicts.append("VETO ammo-waste: attack with no enemy visible")
                intent = "scan"
                p.verdicts.append(f"PATCH -> scan {scan_dir}")
        if intent == "attack":
            # 3. threat priority: a point-blank enemy outranks a far one
            closest = max(obs.enemies, key=lambda e: e.size)
            if closest.id != tid and closest.size > 1.8 * ids[tid].size and closest.distance in ("close", "point-blank"):
                p.verdicts.append(f"PATCH threat: #{closest.id} is {closest.distance}, #{tid} is {ids[tid].distance}")
                tid = closest.id
            # 4. ammo
            if obs.ammo <= 0:
                p.verdicts.append("VETO ammo: magazine empty, cannot fire")
                p.delta = max(-MAX_TURN, min(MAX_TURN, ids[tid].angle))
                p.label = f"TRACK #{tid}"
                p.target = tid
                return p
            t = ids[tid]
            # 5. compile: exact aim, fire only if the target will be in the cone
            p.delta = max(-MAX_TURN, min(MAX_TURN, t.angle))
            residual = abs(t.angle - p.delta)
            p.attack = residual <= FIRE_CONE_DEG
            p.target = tid
            p.tics = 6 if p.attack else 3
            p.label = f"AIM {t.angle:+.0f}° -> FIRE #{tid}" if p.attack else f"AIM {t.angle:+.0f}° (no clear shot)"
            if not p.verdicts:
                p.verdicts.append("PASS")
            return p

    # scan
    d = proposal.get("direction", scan_dir) if proposal.get("intent") == "scan" else scan_dir
    d = d if d in ("left", "right") else scan_dir
    p.delta = -40.0 if d == "left" else 40.0
    p.tics = 3
    p.label = f"SCAN {d}"
    if not p.verdicts:
        if obs.enemies:
            p.verdicts.append(f"PATCH: enemy #{obs.enemies[0].id} visible, scan overruled")
            t = obs.enemies[0]
            p.delta, p.attack, p.target, p.tics = t.angle, abs(t.angle) <= MAX_TURN, t.id, 6
            p.label = f"AIM {t.angle:+.0f}° -> FIRE #{t.id}"
        else:
            p.verdicts.append("PASS")
    return p


def raw_plan(proposal: dict) -> Plan:
    """The raw baseline: whatever button the model names is pressed, unchecked."""
    b = str(proposal.get("button", "")).upper()
    p = Plan(tics=4, label=b or "NOOP")
    p.left, p.right, p.attack = b == "TURN_LEFT", b == "TURN_RIGHT", b == "ATTACK"
    p.verdicts.append("UNCHECKED")
    return p
