# DOOM Harness: an LLM plays DOOM, and a harness catches every mistake it makes

> **The model proposes. The harness decides.**

Most "LLM plays a game" demos hand the model a screenshot and a set of buttons. The model then hallucinates enemies, fires at walls, turns blind and burns ammo. **The model isn't the problem. The missing harness is.**

DOOM Harness puts a five-stage loop between the LLM and the game:

```
 OBSERVE ──► THINK ──► GATE ──► ACT ──► TRACK ─┐
   ▲                                            │
   └──────────── outcome memory ◄───────────────┘
```

| Stage | File | What it does |
|---|---|---|
| **Observe** | `doomharness/env.py` | Reads the true game state from ViZDoom's labels buffer: every visible enemy with an id, its angle off the crosshair (pinhole projection, 90° FOV) and its distance band. Corpses are filtered out. |
| **Think** | `doomharness/agent.py` | The LLM (Qwen 3.8 27B on Groq, multimodal) gets the verified state plus the last 5 outcomes and returns a JSON *intent* (`attack #id` / `scan left`). It never presses a button itself. |
| **Gate** | `doomharness/gate.py` | Every proposal is checked against the real state. **VETO** catches illegal schemas, hallucinated targets (an id that isn't on screen), firing at nothing and firing on an empty magazine. **PATCH** enforces threat priority (a point-blank enemy outranks a far one) and overrules a scan when an enemy is visible. If the LLM errors or times out, the gate falls back to a safe policy, so the agent never freezes. |
| **Act** | `doomharness/gate.py` | Compiles the intent into exact controls: a turn of exactly the target's angle (`TURN_LEFT_RIGHT_DELTA`), and the trigger is pulled only if the target will sit inside a 4° fire cone. |
| **Track** | `doomharness/run.py` | Logs every decision to `runs/<mode>_s<seed>/steps.jsonl` (state, LLM text, verdicts, action, shots, kills, damage, latency), writes `summary.json`, and renders the episode with the harness HUD burnt in. Outcomes are fed back to the model as memory. |

The game runs in **synchronous mode**: the world freezes while the model thinks, so LLM latency never costs a frame.

## Baseline vs harness
`RawAgent` is the usual setup: a screenshot goes in and a button (`TURN_LEFT` / `TURN_RIGHT` / `ATTACK`) comes out, unchecked. `HarnessAgent` is the same model with the same map and the same seed, running through the loop above. The numbers are in [`RESULTS.md`](RESULTS.md), generated from `runs/*/summary.json`.

## Run it (macOS / Linux, Python 3.11)
You don't need to own DOOM: ViZDoom ships the free **Freedoom** assets.
```bash
python3.11 -m venv .venv && .venv/bin/pip install -r requirements.txt
echo 'GROQ_API_KEY=...' > .env           # gitignored
.venv/bin/python -m doomharness.run --mode harness --seed 7
.venv/bin/python -m doomharness.run --mode raw --seed 7
.venv/bin/python report.py                     # writes RESULTS.md
```
Set the model with `DOOM_MODEL` (default `qwen/qwen3.8-27b` on Groq; any OpenAI-compatible endpoint works).

## Demo video
`video/` is a Remotion project. `video/build.py` writes the voiceover (ElevenLabs, with macOS `say` as a fallback), captions, a generated music bed and a timeline from the real run summaries. Then `cd video && npm i && npm run render`.

## Credits
[ViZDoom](https://github.com/Farama-Foundation/ViZDoom) (MIT) and [Freedoom](https://freedoom.github.io/) (BSD) assets, and the `defend_the_center` scenario. DOOM is a trademark of id Software; this project is not affiliated with them.
