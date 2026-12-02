"""Build the demo video: voiceover (macOS `say`), captions, music, timeline, then Remotion render.

Every number spoken or shown comes from runs/*/summary.json.
usage: python video/build.py --raw runs/raw_s7 --harness runs/harness_s7 [--voice Daniel]
"""
import argparse
import json
import os
import shutil
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
PUB = os.path.join(HERE, "public")
FPS = 30


def dur(path):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def captions(text, frames):
    words = text.split()
    chunks, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= 6 or w.endswith((".", ",", "?", ":")) and len(cur) >= 3:
            chunks.append(" ".join(cur)); cur = []
    if cur:
        chunks.append(" ".join(cur))
    total = sum(len(c) for c in chunks)
    out, t = [], 0
    for c in chunks:
        n = frames * len(c) / total
        out.append(dict(**{"from": int(t), "to": int(t + n)}, text=c))
        t += n
    return out


def _load_dotenv():
    p = os.path.join(os.path.dirname(HERE), ".env")
    if os.path.exists(p):
        for line in open(p):
            if "=" in line and not line.startswith("#"):
                k, v = line.strip().split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip("'\""))


def main():
    _load_dotenv()
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", required=True)
    ap.add_argument("--harness", required=True)
    ap.add_argument("--voice", default="Daniel")
    ap.add_argument("--rate", default="178")
    ap.add_argument("--eleven-voice", default="pNInz6obpgDQGcFmaJgB")
    ap.add_argument("--repo", default="github.com/sudhir-yadav28/doom-harness")
    a = ap.parse_args()
    os.makedirs(PUB, exist_ok=True)
    raw = json.load(open(os.path.join(a.raw, "summary.json")))
    har = json.load(open(os.path.join(a.harness, "summary.json")))
    shutil.copy(os.path.join(a.raw, "episode.mp4"), os.path.join(PUB, "raw.mp4"))
    shutil.copy(os.path.join(a.harness, "episode.mp4"), os.path.join(PUB, "harness.mp4"))

    def pct(s):
        return round(100 * s["accuracy"]) if s["accuracy"] is not None else 0

    results = dict(
        raw=dict(kills=raw["kills"], accuracy_pct=pct(raw), wasted=raw["shots"] - raw["kills"]),
        harness=dict(kills=har["kills"], accuracy_pct=pct(har), wasted=har["shots"] - har["kills"], vetoes=har["vetoes"] + har["patches"]),
        caption=f"{har['model']} · defend_the_center · seed {har['seed']} · {har['decisions']} vs {raw['decisions']} decisions · from runs/*/summary.json",
        repo=a.repo,
    )
    # real log lines for the architecture scene: first decision where the gate vetoed something
    for line in open(os.path.join(a.harness, "steps.jsonl")):
        st = json.loads(line)
        if any(v.startswith("VETO") for v in st["verdicts"]) and "error" not in st["proposal"]:
            prop = {k: v for k, v in st["proposal"].items() if k != "reason"}
            ex = [["LLM>  " + json.dumps(prop), "#5ad8ff"]]
            ex += [[v, "#ff3b3b" if v.startswith("VETO") else "#ffbf2e"] for v in st["verdicts"]]
            ex.append(["ACT   " + st["action"], "#ffffff"])
            out = f"fired {st['shots']}" + (" -> KILL" if st["kills_gained"] else " -> MISS") if st["shots"] else "no shot"
            ex.append(["OUT   " + out + f"   (real log, step {st['step']})", "#4dff7a"])
            results["example"] = ex[:6]
            break
    R, H = results["raw"], results["harness"]
    script = [
        ("hook", "Everyone is building AI that plays games. Almost all of them fail the same way."),
        ("problem", "Give a model a screenshot and three buttons, and this happens. It fires at walls, "
                    "turns blind, and wastes ammo. The model is not dumb. The harness is missing."),
        ("arch", "So we built the harness. It observes the true game state. The model proposes a plan as JSON. "
                 "Then a gate checks every proposal: hallucinated targets, wasted shots, the wrong threat. "
                 "Vetoed, patched, and compiled into pixel exact aim. Every outcome is tracked and fed back as memory."),
        ("demo", "This is an open model playing Doom through the harness. Green brackets are verified enemies. "
                 "Red lines are the harness catching the model's mistakes before they cost a life. "
                 "The game clock pauses while the model thinks, so latency never kills you."),
        ("results", f"Same model, same map, same seed. Raw: {R['kills']} kills at {R['accuracy_pct']} percent accuracy. "
                    f"With the harness: {H['kills']} kills at {H['accuracy_pct']} percent, "
                    f"and {H['vetoes']} mistakes caught before they happened."),
        ("outro", "The model proposes. The harness decides. Doom Harness. Open source."),
    ]
    segs, start = [], 0
    for sid, text in script:
        aiff = os.path.join(PUB, f"vo_{sid}.aiff")
        wav = os.path.join(PUB, f"vo_{sid}.wav")
        key = os.environ.get("ELEVENLABS_API_KEY")
        if key:  # ElevenLabs voice (Adam), cached per text so re-renders cost nothing
            import hashlib
            import urllib.request
            cache = os.path.join(HERE, "_work", hashlib.sha1(text.encode()).hexdigest() + ".mp3")
            os.makedirs(os.path.dirname(cache), exist_ok=True)
            if not os.path.exists(cache):
                req = urllib.request.Request(
                    f"https://api.elevenlabs.io/v1/text-to-speech/{a.eleven_voice}?output_format=mp3_44100_128",
                    data=json.dumps({"text": text, "model_id": "eleven_multilingual_v2",
                                     "voice_settings": {"stability": 0.45, "similarity_boost": 0.8, "style": 0.35}}).encode(),
                    headers={"xi-api-key": key, "Content-Type": "application/json"})
                open(cache, "wb").write(urllib.request.urlopen(req).read())
            aiff = cache
            af = "loudnorm=I=-15"
        else:
            subprocess.run(["say", "-v", a.voice, "-r", a.rate, "-o", aiff, text], check=True)
            af = "bass=g=4:f=140,acompressor=threshold=-18dB:ratio=3,loudnorm=I=-15"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", aiff, "-af", af, "-ar", "48000", wav], check=True)
        if aiff.endswith(".aiff"):
            os.remove(aiff)
        d = int((dur(wav) + 0.7) * FPS)
        if sid in ("problem", "demo"):
            d = max(d, 12 * FPS)
        segs.append(dict(id=sid, start=start, dur=d, text=text, captions=captions(text, d - 15)))
        start += d
    total = start
    # music: dark pulse bed generated from scratch (no third-party audio)
    secs = total / FPS + 1
    expr = ("0.5*sin(2*PI*55*t)*exp(-6*mod(t,0.5))"
            "+0.25*sin(2*PI*110*t)*exp(-3*mod(t,1))"
            "+0.08*(random(0)-0.5)*exp(-40*mod(t+0.25,0.5))")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"aevalsrc='{expr}':s=48000:d={secs}",
                    "-af", "lowpass=f=1800,afade=t=in:d=1,afade=t=out:st=" + str(secs - 2) + ":d=2",
                    os.path.join(PUB, "music.wav")], check=True)
    json.dump(dict(fps=FPS, total=total, segments=segs, results=results), open(os.path.join(PUB, "timeline.json"), "w"), indent=1)
    print(f"timeline: {total / FPS:.1f}s")


if __name__ == "__main__":
    main()
