"""Pairwise A/B tuner — the human gate for Half 2's aesthetic knobs.

Phase B has no metric oracle: stretch strength, Hα weight, saturation have no single
correct value, only a *preferred* one. So this is the RLHF/DPO loop made concrete — render
candidate values of one knob, a human picks, the pick is logged to `preferences.jsonl` (a
reusable preference dataset) and the winner written back to config.toml. Tuning the whole
image is coordinate descent: one knob at a time, each step a one-line config diff.

Two sub-commands, matched to an agent-in-the-loop where the human views images out-of-band:
  show:  render N values of a knob -> full-res PNGs + a labelled contact sheet (you compare)
  pick:  log the chosen value -> preferences.jsonl  AND  write it back into config.toml

Only Phase-B knobs (stretch/lrgb/hablend/finish) are tunable here — they re-render from the
cached Phase-A linears in seconds. Phase-A knobs (colour calibration, gradient) are metric-
gated upstream and would need a full phase_a re-run, so they're refused with a clear message.

  show:  python -m m51pipeline.tune.pairwise --knob stretch.rgb.D --values 0.7,1.0,1.3
  pick:  python -m m51pipeline.tune.pairwise --knob stretch.rgb.D --pick 1.0
  bt:    python -m m51pipeline.tune.pairwise --fit-bt
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import time
import tomllib

from . import render

PHASE_B_PREFIXES = ("color", "stretch", "lrgb", "hablend", "finish")
# Knobs whose effect is gated by a sibling — tuning them must also free the gate, or the
# sweep (and any --pick) silently no-ops. hablend.w is dead while recipe names a band
# (subtle/bold/dramatic map to fixed weights); recipe="custom" routes phase_b to raw w.
COUPLINGS = {"hablend.w": ("hablend.recipe", "custom")}
# Sensible default sweeps when --values is omitted (around the shipped baseline).
DEFAULT_SWEEPS = {
    "stretch.rgb.D": [0.7, 1.0, 1.4], "stretch.superL.D": [0.9, 1.2, 1.6],
    "stretch.rgb.b": [-1.5, -1.0, -0.5], "stretch.superL.b": [-2.0, -1.5, -1.0],
    "stretch.black_pct": [40.0, 50.0, 60.0],
    "lrgb.saturation": [1.1, 1.3, 1.6], "lrgb.L_weight": [0.7, 0.9, 1.0],
    "hablend.w": [0.25, 0.4, 0.6], "hablend.recipe": ["subtle", "bold", "dramatic"],
    "finish.saturation": [1.0, 1.15, 1.3], "finish.local_contrast": [0.0, 0.3, 0.5],
}


def _parse_scalar(s):
    """CLI token -> typed value (int, float, bool, or str), matching TOML scalar types."""
    s = str(s).strip()
    if s.lower() in ("true", "false"):
        return s.lower() == "true"
    try:
        return int(s)
    except ValueError:
        pass
    try:
        return float(s)
    except ValueError:
        return s


def _fmt(v):
    """Typed value -> TOML literal (strings quoted, bools lowercased)."""
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, str):
        return f'"{v}"'
    return repr(v)


def _apply(cfg, knob, value):
    """Set cfg['half2'].<dotted knob> = value on a (caller-owned) config dict."""
    node = cfg["half2"]
    parts = knob.split(".")
    for p in parts[:-1]:
        node = node[p]
    node[parts[-1]] = value


def set_toml_value(path, knob, value):
    """Rewrite one `[half2.<section>]` key in place, preserving layout + inline comments.

    Hand-rolled rather than depending on a TOML *writer* (stdlib only reads): we scan for the
    section header, then the first matching `key =` line within it, and splice the new literal
    between the existing prefix and any trailing comment.
    """
    parts = knob.split(".")
    section, key = "half2." + ".".join(parts[:-1]), parts[-1]
    secpat = re.compile(r"^\s*\[([^\]]+)\]\s*$")
    keypat = re.compile(rf"^(\s*{re.escape(key)}\s*=[ \t]*)([^#\n]*?)([ \t]*)(#.*)?(\r?\n?)$")
    cur, done, out = None, False, []
    with open(path) as f:
        lines = f.readlines()
    for ln in lines:
        m = secpat.match(ln)
        if m:
            cur = m.group(1).strip()
        elif cur == section and not done:
            mm = keypat.match(ln)
            if mm:
                tail = (mm.group(3) + mm.group(4)) if mm.group(4) else ""
                ln = f"{mm.group(1)}{_fmt(value)}{tail}{mm.group(5)}"
                done = True
        out.append(ln)
    if not done:
        raise KeyError(f"{section}.{key} not found in {path}")
    with open(path, "w") as f:
        f.writelines(out)


def render_variant(cfg, out_root, knob, value, tag):
    """Deep-copy config, override one knob, render via phase_b. Returns the colour-PNG path."""
    c = copy.deepcopy(cfg)
    _apply(c, knob, value)
    if knob in COUPLINGS:
        _apply(c, *COUPLINGS[knob])             # free the gate so the override actually bites
    c["half2"]["finish"]["export"] = ["png8"]   # skip the slow 16-bit TIFF per candidate
    render.phase_b(c, out_root, out_name=tag)
    return os.path.join(out_root, "half2", "phaseB", f"{tag}_color.png")


def contact_sheet(png_paths, labels, out_path, thumb_w=560, gutter=10):
    """Lay variant PNGs side-by-side, each under a label bar, into one comparison image."""
    from PIL import Image, ImageDraw

    tiles = []
    for p, lab in zip(png_paths, labels):
        im = Image.open(p).convert("RGB")
        h = max(1, round(im.height * thumb_w / im.width))
        im = im.resize((thumb_w, h))
        tile = Image.new("RGB", (thumb_w, h + 22), (0, 0, 0))
        tile.paste(im, (0, 22))
        ImageDraw.Draw(tile).text((6, 6), lab, fill=(255, 230, 120))
        tiles.append(tile)
    H = max(t.height for t in tiles)
    W = sum(t.width for t in tiles) + gutter * (len(tiles) - 1)
    sheet = Image.new("RGB", (W, H), (30, 30, 30))
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.width + gutter
    sheet.save(out_path)
    return out_path


def log_preference(tune_dir, knob, shown, chosen):
    """Append one comparison to the preference dataset (chosen value beat the others shown)."""
    os.makedirs(tune_dir, exist_ok=True)
    rec = {"knob": knob, "shown": shown, "chosen": chosen, "ts": time.time()}
    with open(os.path.join(tune_dir, "preferences.jsonl"), "a") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def fit_bt(records, iters=200):
    """Bradley-Terry utilities per knob via the MM (Zermelo) update — optional analysis.

    Each record says `chosen` beat every other `shown` value (one pairwise win each). Per knob
    we solve for strengths p where P(i>j)=p_i/(p_i+p_j); the ranking suggests the next value to
    try. This is read-only telemetry over the log, never required to ship.
    """
    from collections import defaultdict

    by_knob = defaultdict(list)
    for r in records:
        by_knob[r["knob"]].append(r)
    out = {}
    for knob, recs in by_knob.items():
        vals = sorted({str(v) for r in recs for v in r["shown"]})
        idx = {v: i for i, v in enumerate(vals)}
        wins = [0.0] * len(vals)
        pair = [[0] * len(vals) for _ in vals]
        for r in recs:
            ch = str(r["chosen"])
            for v in r["shown"]:
                v = str(v)
                if v == ch:
                    continue
                wins[idx[ch]] += 1
                pair[idx[ch]][idx[v]] += 1
                pair[idx[v]][idx[ch]] += 1
        p = [1.0] * len(vals)
        for _ in range(iters):
            for i in range(len(vals)):
                denom = sum(pair[i][j] / (p[i] + p[j]) for j in range(len(vals)) if j != i)
                p[i] = (wins[i] / denom) if denom > 0 else p[i]
            s = sum(p) or 1.0
            p = [x / s for x in p]
        out[knob] = sorted(zip(vals, p), key=lambda t: -t[1])
    return out


def main():
    ap = argparse.ArgumentParser(prog="m51pipeline.tune.pairwise")
    ap.add_argument("--config", default="m51pipeline/config.toml")
    ap.add_argument("--knob", help="dotted Phase-B knob, e.g. stretch.rgb.D")
    ap.add_argument("--values", help="comma-separated candidates; default = a baseline sweep")
    ap.add_argument("--pick", help="record this value as the winner (logs + writes config)")
    ap.add_argument("--fit-bt", action="store_true", help="print Bradley-Terry ranking of the log")
    args = ap.parse_args()

    with open(args.config, "rb") as f:
        cfg = tomllib.load(f)
    out_root = cfg["paths"]["output_root"]
    tune_dir = os.path.join(out_root, "tune")
    os.makedirs(tune_dir, exist_ok=True)

    if args.fit_bt:
        path = os.path.join(tune_dir, "preferences.jsonl")
        recs = [json.loads(l) for l in open(path)] if os.path.exists(path) else []
        for knob, rank in fit_bt(recs).items():
            print(f"\n{knob}:")
            for v, u in rank:
                print(f"  {v:>10}  utility={u:.3f}")
        return 0

    if not args.knob:
        ap.error("--knob is required (or use --fit-bt)")
    if not args.knob.split(".")[0] in PHASE_B_PREFIXES:
        ap.error(f"'{args.knob}' is not a Phase-B knob {PHASE_B_PREFIXES}; "
                 "Phase-A knobs are metric-gated — retune via acceptance2, not pairwise.")

    if args.pick is not None:
        value = _parse_scalar(args.pick)
        shown = [_parse_scalar(v) for v in args.values.split(",")] if args.values else [value]
        log_preference(tune_dir, args.knob, shown, value)
        set_toml_value(args.config, args.knob, value)
        if args.knob in COUPLINGS:
            ck, cv = COUPLINGS[args.knob]
            set_toml_value(args.config, ck, cv)   # else the pick is overridden on the next render
            print(f"  (also set {ck} = {cv!r} so the value takes effect)")
        print(f"picked {args.knob} = {value!r}  ->  logged + written to {args.config}")
        return 0

    values = [_parse_scalar(v) for v in args.values.split(",")] if args.values \
        else DEFAULT_SWEEPS.get(args.knob)
    if not values:
        ap.error(f"no --values and no default sweep for '{args.knob}'")
    safe = args.knob.replace(".", "_")
    pngs, labels = [], []
    for i, v in enumerate(values):
        tag = f"tune_{safe}_{i}"
        pngs.append(render_variant(cfg, out_root, args.knob, v, tag))
        labels.append(f"{args.knob} = {v}")
    sheet = contact_sheet(pngs, labels, os.path.join(tune_dir, f"sheet_{safe}.png"))
    print(json.dumps({"knob": args.knob, "values": values, "variants": pngs,
                      "contact_sheet": sheet}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
