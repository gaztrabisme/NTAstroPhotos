"""AI tail orchestration — owned rsync + ssh + docker glue to the m51-ai box. No new math.

This is the ONLY code that reaches off-machine, and it is deliberately optional: if the GPU box
is unreachable or an op is disabled, every entry point returns the *input* path unchanged and
logs a skip, so the render always completes on owned data. The AI tail can never crash the
pipeline — it is a comparison layer, not a dependency (AGENTS.md §1 "log it as a choice").

Seams (see ai/SPIKE.md): decon/denoise run on LINEAR super-L FITS via GraXpert; starless runs on
a STRETCHED PNG/TIFF via StarNet2. The remote env is ai/Dockerfile (image m51-ai:cpu-2.5.1).
Hosts are tried LAN-first then Tailscale (CLAUDE.md SSH strategy). stdlib subprocess only — no
paramiko: the box has ssh/rsync/docker and `bppc` is in the docker group.
"""
from __future__ import annotations

import os
import subprocess

_SSH_OPTS = ["-o", "ConnectTimeout=4", "-o", "BatchMode=yes"]
_RSYNC_RSH = "ssh -o ConnectTimeout=4 -o BatchMode=yes"


def _hosts(cfg):
    """AI host list, LAN-first. Explicit `hosts=[...]` wins; else fall back to gpu_host."""
    ai = cfg["half2"]["ai"]
    return list(ai.get("hosts") or [ai.get("gpu_host", "bppc@100.106.185.34")])


def reachable(host):
    """True if `ssh host echo ok` succeeds within the timeout (no exceptions escape)."""
    try:
        r = subprocess.run(["ssh", *_SSH_OPTS, host, "echo ok"],
                           capture_output=True, text=True, timeout=8)
        return r.returncode == 0 and "ok" in r.stdout
    except Exception:
        return False


def pick_host(cfg):
    """First reachable AI host (LAN before Tailscale), or None if the box is down."""
    for h in _hosts(cfg):
        if reachable(h):
            return h
    return None


def run_remote(local_in, local_out, op, cfg, mask_out=None):
    """Run ONE op {decon,denoise,starless} on the box; return local_out, or local_in on any skip.

    Pure orchestration: ensure remote dir -> rsync input up -> `docker run` run.py --op -> rsync
    result(s) back. Order (decon before denoise) is the CALLER's job; this runs exactly one op.
    """
    ai = cfg["half2"]["ai"]
    host = pick_host(cfg)
    if host is None:
        print(f"[ai_tail] no GPU host reachable -> skip {op!r}, using owned input")
        return local_in
    rdir = ai.get("remote_dir", "/home/bppc/projects/USAC/m51-ai/io")
    cache = ai.get("cache_dir", "/home/bppc/projects/USAC/m51-ai/cache/GraXpert")
    image = ai.get("image", "m51-ai:cpu-2.5.1")
    rin, rout = f"{rdir}/{os.path.basename(local_in)}", f"{rdir}/{os.path.basename(local_out)}"
    try:
        subprocess.run(["ssh", *_SSH_OPTS, host, f"mkdir -p {rdir} {cache} && chmod 777 {rdir}"],
                       check=True, timeout=20)
        subprocess.run(["rsync", "-az", "-e", _RSYNC_RSH, local_in, f"{host}:{rin}"],
                       check=True, timeout=120)
        argv = ["--op", op, "--in", os.path.basename(local_in), "--out", os.path.basename(local_out)]
        if mask_out:
            argv += ["--mask", os.path.basename(mask_out)]
        # GraXpert wants its model cache mounted (download paid once); StarNet2 needs no cache.
        dcmd = (f"docker run --rm -v {rdir}:/work -v {cache}:/root/.local/share/GraXpert "
                f"{image} " + " ".join(argv))
        subprocess.run(["ssh", *_SSH_OPTS, host, dcmd], check=True, timeout=900)
        subprocess.run(["rsync", "-az", "-e", _RSYNC_RSH, f"{host}:{rout}", local_out],
                       check=True, timeout=120)
        if mask_out:
            subprocess.run(["rsync", "-az", "-e", _RSYNC_RSH,
                            f"{host}:{rdir}/{os.path.basename(mask_out)}", mask_out], timeout=120)
    except Exception as e:
        print(f"[ai_tail] {op!r} failed ({type(e).__name__}: {e}) -> using owned input")
        return local_in
    if not os.path.exists(local_out):
        print(f"[ai_tail] {op!r} produced no local output -> using owned input")
        return local_in
    print(f"[ai_tail] {op} on {host} -> {local_out}")
    return local_out
