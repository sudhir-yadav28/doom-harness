"""OBSERVE + ACT layer: wraps ViZDoom (Freedoom assets, no DOOM purchase needed).

The game runs in synchronous mode: the world is frozen while the agent thinks,
so LLM latency never costs the agent a frame.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import numpy as np
import vizdoom as vzd

W, H = 640, 480
HFOV = 90.0  # degrees, Doom default

ENEMY_HINTS = ("Marine", "Zombie", "Imp", "Demon", "Shotgun", "Chaingun", "Baron", "Cacodemon")


@dataclass
class Enemy:
    id: int
    name: str
    angle: float  # degrees off crosshair; negative = left
    size: float  # bbox height in px, proxy for proximity
    box: tuple[int, int, int, int]

    @property
    def distance(self) -> str:
        if self.size > 150:
            return "point-blank"
        if self.size > 80:
            return "close"
        if self.size > 40:
            return "mid"
        return "far"


@dataclass
class Obs:
    tic: int
    health: float
    ammo: float
    kills: int
    enemies: list[Enemy] = field(default_factory=list)
    frame: np.ndarray | None = None  # H x W x 3 RGB


class DoomEnv:
    def __init__(self, scenario: str = "defend_the_center", seed: int = 7, raw_buttons: bool = False, live: bool = False):
        g = vzd.DoomGame()
        g.load_config(os.path.join(vzd.scenarios_path, f"{scenario}.cfg"))
        g.set_window_visible(live)
        self.live = live
        g.set_screen_resolution(vzd.ScreenResolution.RES_640X480)
        g.set_screen_format(vzd.ScreenFormat.RGB24)
        g.set_labels_buffer_enabled(True)
        g.set_render_hud(True)
        g.set_render_crosshair(True)
        g.set_render_weapon(True)
        g.set_render_particles(True)
        g.set_seed(seed)
        # Fine-grained aim: a delta button lets the harness turn an exact number of degrees.
        g.set_available_buttons([vzd.Button.TURN_LEFT, vzd.Button.TURN_RIGHT, vzd.Button.ATTACK,
                                 vzd.Button.TURN_LEFT_RIGHT_DELTA])
        g.add_available_game_variable(vzd.GameVariable.KILLCOUNT)
        g.init()
        self.g = g
        self.raw_buttons = raw_buttons
        self.seen_dead: set[int] = set()

    def reset(self) -> Obs:
        self.g.new_episode()
        return self.observe()

    @property
    def done(self) -> bool:
        return self.g.is_episode_finished()

    def observe(self) -> Obs:
        s = self.g.get_state()
        if s is None:
            return Obs(tic=self.g.get_episode_time(), health=0, ammo=0, kills=int(self.g.get_game_variable(vzd.GameVariable.KILLCOUNT)))
        ammo, health, kills = s.game_variables[:3]
        enemies = []
        for l in s.labels:
            if not any(h in l.object_name for h in ENEMY_HINTS):
                continue
            cx = l.x + l.width / 2
            # pinhole projection: angle = atan((cx - W/2) / f), f = (W/2)/tan(HFOV/2)
            f = (W / 2) / np.tan(np.radians(HFOV / 2))
            ang = float(np.degrees(np.arctan((cx - W / 2) / f)))
            enemies.append(Enemy(id=int(l.object_id), name=l.object_name.replace("Vzd", ""),
                                 angle=round(ang, 1), size=float(l.height),
                                 box=(l.x, l.y, l.width, l.height)))
        # Corpses keep their label; a corpse is short and wide. Filter them out.
        enemies = [e for e in enemies if e.box[3] >= e.box[2] * 0.9]
        frame = np.ascontiguousarray(s.screen_buffer)
        return Obs(tic=s.tic, health=float(health), ammo=float(ammo), kills=int(kills),
                   enemies=sorted(enemies, key=lambda e: abs(e.angle)), frame=frame)

    def step(self, left: bool, right: bool, attack: bool, delta_deg: float, tics: int, on_frame=None) -> float:
        """Run `tics` game tics one at a time so every frame can be recorded."""
        total = 0.0
        action = [float(left), float(right), float(attack), float(delta_deg)]
        for i in range(tics):
            if self.done:
                break
            # apply the exact turn only on the first tic
            a = action if i == 0 else [action[0], action[1], action[2], 0.0]
            total += self.g.make_action(a, 1)
            if self.live:
                time.sleep(1 / 35)  # real game speed so humans can watch
            if on_frame and not self.done:
                on_frame(self.observe())
        return total

    def close(self):
        self.g.close()
