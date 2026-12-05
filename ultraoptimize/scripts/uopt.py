#!/usr/bin/env python3
import argparse, glob, json, math, os, platform, random, re, shutil, statistics, struct, subprocess, sys, time
from pathlib import Path
up, wh, med, gg, rm, rcp, isa, errw = struct.unpack_from, shutil.which, statistics.median, glob.glob, re.match, re.compile, isinstance, sys.stderr.write
_dec, _jd, _wt = lambda x: x.decode("utf-8", "replace"), lambda x: json.dumps(x, ensure_ascii=False) + "\n", lambda p, t: Path(p).write_text(t, encoding="utf-8")
_mt, _rt, _rf = lambda x: x.get("metrics", {}), lambda x: x.get("risk_tier", "low"), lambda x, n=3: round(float(x), n)
TM, SY, PO, PB, HM, LG, Z = "Target-Measured", "Synthetic", "PARETO_OPTIMAL", "primary_best", "high_risk_marginal", "-linux-gnu", b"\x00"
def _tx(p):
 try: return Path(p).read_text(errors="replace")
 except OSError: return ""
def _run(c, sh=False, to=5.0):
 try:
  p = subprocess.run(c, shell=sh, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", timeout=to, check=False)
  return p.returncode, p.stdout.strip(), p.stderr.strip()
 except (OSError, subprocess.SubprocessError) as e: return 127, "", str(e)
def _r1(p):
 try: return _dec(b.replace(Z, b" ")).splitlines()[0].strip() if (b := Path(p).read_bytes()) else ""
 except Exception: return ""
def _pct(s, p):
 if not s: return 0.0
 x = (len(s) - 1) * p / 100.0; lo, hi = int(x), math.ceil(x)
 return s[lo] + (s[hi] - s[lo]) * (x - lo)
def _out(a, d, md):
 t = _jd(d) if getattr(a, "format", "markdown") == "json" else "\n".join(md) + "\n"
 _wt(a.out, t) if getattr(a, "out", None) else sys.stdout.write(t)
_PFX = {int(k): v.split(",") for s in f"40:arm{LG}eabihf-,arm-none-eabi- 183:aarch64{LG}-,aarch64-none-elf- 243:riscv64{LG}-,riscv64-unknown-elf- 258:loongarch64{LG}- 62:x86_64{LG}- 3:i686{LG}-".split() for k, v in [s.split(":")]}
def _elf_hdr(b): return up(("<" if b[5] == 1 else ">") + "HH", b, 16) if len(b) >= 20 and b[:4] == b"\x7fELF" else (0, 0)
def _btool(b, t): return next((wh(x) for x in dict.fromkeys([p + t for p in _PFX.get(_elf_hdr(b)[1], ())] + [f"llvm-{t}", t]) if wh(x)), None)
def cmd_probe(a):
 w, os_n, S = [], platform.system(), "/sys/"
 info = {"os": os_n, "os_release": platform.release(), "arch": platform.machine(), "logical_cpus": os.cpu_count() or 1}
 if os_n == "Linux":
  info["model"] = _r1("/proc/device-tree/model") or _r1(S + "devices/virtual/dmi/id/product_name") or info["arch"]
  for ln in _tx("/proc/cpuinfo").splitlines():
   if ":" in ln:
    k, v = [x.strip() for x in ln.split(":", 1)]
    if k in ("model name", "Model", "Processor", "uarch") and "cpu_model" not in info: info["cpu_model"] = v
    elif k in ("flags", "Features", "isa") and "isa_features" not in info: info["isa_features"] = v.split()[:24]
  if pols := [{"p": Path(d).name, "gov": _r1(f"{d}/scaling_governor"), "max": _r1(f"{d}/cpuinfo_max_freq")} for d in sorted(gg(S + "devices/system/cpu/cpufreq/policy*"))]:
   info["cpufreq"] = pols; w += [f"CPU {p['p']}={p['gov']}" for p in pols if p["gov"] and p["gov"] != "performance"]
   if len({p["max"] for p in pols if p["max"]}) > 1: info["asymmetric_clusters"] = True; w.append(f"Asymmetric clusters; pin via {'taskset' if wh('taskset') else 'sched_setaffinity'}")
  if dfs := [{"dev": Path(d).name, "gov": _r1(f"{d}/governor")} for d in sorted(gg(S + "class/devfreq/*"))]:
   info["devfreq"] = dfs; w += [f"devfreq {d['dev']}={d['gov']}" for d in dfs if any(x in d["gov"] for x in ("ondemand", "powersave", "podgov"))]
  if ths := [{"z": _r1(f"{tz}/type") or Path(tz).name, "c": round(int(tr) / 1000, 1) if int(tr) > 1000 else float(tr)} for tz in sorted(gg(S + "class/thermal/thermal_zone*")) if (tr := _r1(f"{tz}/temp")).lstrip("-").isdigit()]:
   info["thermals"] = ths; w += [f"Thermal {t['z']}={t['c']}C" for t in ths if t["c"] >= 75]
  PN, D = "/proc/sys/net/", "/dev/"
  if sc := {k: v for k, fp in [("usbfs_memory_mb", S + "module/usbcore/parameters/usbfs_memory_mb"), ("rmem_max", PN + "core/rmem_max"), ("wmem_max", PN + "core/wmem_max"), ("tcp_slow_start_after_idle", PN + "ipv4/tcp_slow_start_after_idle")] if (v := _r1(fp))}:
   info["io_sysctls"] = sc
   if (u := sc.get("usbfs_memory_mb", "")).isdigit() and 0 < int(u) < 64: w.append(f"usbfs_memory_mb={u}<64MB")
   w += [f"net.core.{k}={sc[k]}<1MiB" for k in ("rmem_max", "wmem_max") if sc.get(k, "").isdigit() and int(sc[k]) < 1048576]
  info["hardware_subsystems"] = [k for s in f"dma_heap:{D}dma_heap/* v4l2:{D}video* drm:{D}dri/renderD* iio:{S}bus/iio/devices/iio:device* spidev:{D}spidev* can:{S}class/net/can* uio:{D}uio* jetson_gpu:{D}nvgpu/igpu*/ctrl nvhost:{D}nvhost-ctrl*".split() for k, p in [s.split(":")] if gg(p)]
  info["preempt_rt"] = _r1(S + "kernel/realtime") == "1"
 elif os_n == "Windows":
  if out := _run(["powershell", "-NoProfile", "-Command", "gcim Win32_Processor|select Name,NumberOfCores,L2CacheSize,L3CacheSize|ConvertTo-Json -Compress"], to=6.0)[1]:
   try: d = json.loads(out); d = d[0] if isa(d, list) else d; info |= {"cpu_model": str(d.get("Name", "")).strip(), "cores": d.get("NumberOfCores"), "l2_kb": d.get("L2CacheSize"), "l3_kb": d.get("L3CacheSize")}
   except json.JSONDecodeError: pass
  if sch := _run(["powercfg", "/getactivescheme"])[1]:
   info["power_scheme"], lo = sch, sch.lower()
   if any(k in lo for k in ("381b4222", "a1841308", "saver", "节能", "平衡")) or ("balanced" in lo and "high" not in lo): w.append(f"Balanced/Saver ({sch})")
 elif os_n == "Darwin" and (b := _run(["sysctl", "-n", "machdep.cpu.brand_string"])[1]): info["cpu_model"] = b
 info["available_tools"] = [t for t in "gcc clang cl rustc cargo go cmake perf wpr xctrace benchstat cyclictest taskset chrt renice sysctl llvm-mca llvm-objdump objdump nm arm-none-eabi-gcc pahole".split() if wh(t)]
 info["warnings"] = w
 _out(a, info, ["# Probe", f"- `{os_n} {info['os_release']}`|`{info['arch']}`|`{info.get('cpu_model','?')}` ({info['logical_cpus']} CPUs)", f"- Tools: `{', '.join(info['available_tools']) or 'none'}`"] + [f"- WARN: {x}" for x in w]); return 0
def _st(v, el=None, bm=None):
 s = sorted(v); md, mn = med(s), sum(s) / len(s); sd = statistics.stdev(s) if len(s) > 1 else 0.0
 r = {f"{k}_ms": round(x, 4) for k, x in [("min", s[0]), ("p50", md), ("mean", mn), ("p95", _pct(s, 95)), ("p99", _pct(s, 99)), ("max", s[-1]), ("iqr", _pct(s, 75) - _pct(s, 25)), ("stdev", sd)]} | {"runs": len(s), "cv_pct": round(sd / mn * 100 if mn > 0 else 0, 2)}
 if el and md > 0: r |= {"ns_per_elem": round(md * 1e6 / el, 4), "mops_per_s": round(el / md / 1e3, 4)}
 if bm and md > 0: r["gb_per_s"] = round(bm / md / 1e6, 4)
 return r
def cmd_bench(a):
 bc, cc, et, wm, _sh = a.baseline_cmd, a.candidate_cmd, a.evidence_tier, a.workload_mode, lambda c: _run(c, True, a.timeout)
 if a.check_cmd and (rc := _sh(a.check_cmd)[0]) != 0: errw(f"Hard Gate failed ({rc})\n"); return 2
 mrx, hk, bp = (rcp(a.metric_regex) if a.metric_regex else None), {"b": a.pre_baseline, "c": a.pre_candidate}, [("b", bc)] + ([("c", cc)] if cc else [])
 def _step(tg, c, timed):
  if hk[tg] and (rc := _sh(hk[tg])[0]) != 0: errw(f"Pre-hook ({rc})\n"); return 3, 0.0
  t0 = time.perf_counter_ns(); rc, o, e = _sh(c); dt = (time.perf_counter_ns() - t0) / 1e6
  if rc != 0: errw(f"Run ({rc}): {e}\n"); return (4 if timed else 3), 0.0
  if timed and mrx:
   if not (m := mrx.search(f"{o}\n{e}")): errw("Metric regex missed\n"); return 5, 0.0
   dt = float(m[1] if m.lastindex else m[0])
  return 0, dt
 for _ in range(max(0, a.warmup)):
  for tg, c in bp:
   if rc := _step(tg, c, False)[0]: return rc
 bs, cs, runs = [], [], max(1, a.runs)
 for i in range(runs):
  for tg, c in (list(reversed(bp)) if cc and i % 2 else bp):
   rc, dt = _step(tg, c, True)
   if rc: return rc
   (bs if tg == "b" else cs).append(dt)
 bst, w = _st(bs, a.elements, a.bytes_moved), []
 pay = {"evidence_tier": et, "workload_mode": wm, "schedule": "abba" if cc else "single", "timing_source": "metric_regex" if mrx else "wall_clock", "baseline": {"name": a.baseline_name, "cmd": bc, "stats": bst}, "warnings": w}
 sts = [bst]
 if cc:
  cst = _st(cs, a.elements, a.bytes_moved); sts.append(cst); rng = random.Random(42); b50, c50 = bst["p50_ms"], cst["p50_ms"]
  rat = sorted(med(rng.choice(bs) for _ in range(runs)) / max(1e-9, med(rng.choice(cs) for _ in range(runs))) for _ in range(1500))
  ci, sp = [round(_pct(rat, 2.5), 4), round(_pct(rat, 97.5), 4)], round(b50 / max(1e-9, c50), 4)
  pay |= {"candidate": {"name": a.candidate_name, "cmd": cc, "stats": cst}, "comparison": {"speedup_x": sp, "delta_pct": round((c50 - b50) / max(1e-9, b50) * 100, 2), "speedup_ci95": ci, "verdict": "WIN" if ci[0] > 1.01 else ("LOSS" if ci[1] < 0.99 else "NOISE")}}
 if not mrx and any(s["p50_ms"] < 20.0 for s in sts): w.append("p50<20ms: spawn noise; use native or --metric-regex")
 if a.json_out: _wt(a.json_out, _jd(pay))
 lns = ["# Bench", f"- `{et}`/`{wm}` (`{pay['timing_source']}`)", "|Var|p50|p95|p99|IQR|CV%|", "|---|---:|---:|---:|---:|---:|"] + [
  f"|{v['name']}|{s['p50_ms']:.3f}|{s['p95_ms']:.3f}|{s['p99_ms']:.3f}|{s['iqr_ms']:.3f}|{s['cv_pct']:.2f}%|" for k in ("baseline", "candidate") if (v := pay.get(k)) and (s := v["stats"])]
 if cp := pay.get("comparison"): lns.append(f"- `{cp['speedup_x']:.3f}x` (`{cp['delta_pct']:+.2f}%`) CI `{cp['speedup_ci95']}` -> **{cp['verdict']}**")
 _out(a, pay, lns + [f"- **WARN:** {x}" for x in w]); return 0
HAZ = {"soft_double_emulation": [f"__aeabi_{x}" for x in "dmul dadd dsub ddiv f2d d2f".split()] + [f"__{x}df3" for x in ("mul", "add", "div")],
 "soft_64bit_int_div": "__aeabi_uldivmod __aeabi_ldivmod __udivdi3 __divdi3".split(), "heap_fmt_unwind": "_malloc_r _printf_float _svfprintf_r __cxa_allocate_exception __gxx_personality_v0".split()}
def _secs(b):
 sec = {}
 if len(b) >= 52 and b[:4] == b"\x7fELF":
  cls, end = b[4], ("<" if b[5] == 1 else ">")
  if cls == 1: shoff, _, _, _, _, esz, num, sndx = up(end + "II6H", b, 32); fmt = end + "10I"
  elif cls == 2 and len(b) >= 64: shoff = up(end + "Q", b, 40)[0]; esz, num, sndx = up(end + "HHH", b, 58); fmt = end + "IIQQQQIIQQ"
  else: return sec
  if shoff and num and sndx < num:
   sh = up(fmt, b, shoff + sndx * esz); stab = b[sh[4] : sh[4] + sh[5]]
   for i in range(num):
    h = up(fmt, b, shoff + i * esz); z = stab.find(Z, h[0])
    if nm := _dec(stab[h[0] : (z if z != -1 else len(stab))]): sec[nm] = sec.get(nm, 0) + int(h[5])
 elif len(b) >= 64 and b[:2] == b"MZ" and (pe := up("<I", b, 60)[0]) + 24 <= len(b) and b[pe : pe + 4] == b"PE\x00\x00":
  ns, osz = up("<H", b, pe + 6)[0], up("<H", b, pe + 20)[0]; bs = pe + 24 + osz
  for i in range(ns):
   if bs + (i + 1) * 40 <= len(b): rn, vsz, _, rsz = up("<8sIII", b, bs + i * 40); sec[_dec(rn.split(Z, 1)[0])] = max(vsz, rsz)
 elif len(b) >= 32 and up("<I", b, 0)[0] == 0xFEEDFACF:
  off = 32
  for _ in range(up("<I", b, 16)[0]):
   if off + 8 > len(b): break
   cmd, csz = up("<II", b, off)
   if cmd == 25 and off + 72 <= len(b):
    for j in range(up("<I", b, off + 64)[0]):
     if (so := off + 72 + j * 80) + 48 <= len(b): sn, sz = up("<16s24xQ", b, so); nm = "." + _dec(sn.split(Z, 1)[0]).lstrip("_"); sec[nm] = sec.get(nm, 0) + int(sz)
   off += max(8, csz)
 return sec
def cmd_elf(a):
 p = Path(a.binary)
 if not p.is_file(): errw(f"Not found: {p}\n"); return 2
 blob = p.read_bytes(); sec = _secs(blob)
 txt, rod, dat, bss = bkts = [sum(v for k, v in sec.items() if k in g.split()) for g in (".text .isr_vector .vectors .ramfunc .itcm", ".rodata .rdata .const .cstring .ARM.exidx", ".data .sdata .dtcm_data", ".bss .sbss .common .noinit")]
 fl, rm, top, hay = txt + rod + dat, dat + bss, [], ""
 if nm_e := _btool(blob, "nm"):
  _, o1, _ = _run([nm_e, "--print-size", "--size-sort", "--radix=d", "-C", str(p)]); _, hay, _ = _run([nm_e, str(p)])
  top = sorted([{"size": int(x[1]), "type": x[2], "symbol": x[3]} for ln in o1.splitlines() if len(x := ln.split(None, 3)) == 4 and x[1].isdigit()], key=lambda d: d["size"], reverse=True)[:10]
 haz = {c: f for c, ns in HAZ.items() if (f := [n for n in ns if (n in hay if hay else n.encode() in blob)])}
 errs = [f"{n} {v}>{lim}" for n, v, lim in [("Flash", fl, a.flash_limit), ("RAM", rm, a.ram_limit)] if lim and v > lim]
 _out(a, {"file": str(p), "flash_bytes": fl, "ram_bytes": rm, "breakdown": dict(zip(("text", "rodata", "data", "bss"), bkts)), "top_symbols": top, "hazards": haz, "budget_errors": errs},
  [f"# ELF `{p.name}` (`Flash={fl:,}B` `RAM={rm:,}B`)"] + [f"- HAZARD `{k}`: `{','.join(v)}`" for k, v in haz.items()] + [f"- FAIL: {e}" for e in errs]); return 1 if errs else 0
AX = [(k, rcp(rx, re.I), l) for k, rx, l in [
 ("spills", r"\[(?:rsp|ebp|rbp|sp)\s*(?:,\s*#-?(?:0x[\da-f]+|\d+)|[+-]\s*(?:0x[\da-f]+|\d+))?\]|#-?\d+\]\!", "SPILL"),
 ("simd", r"\b(?:[xyz]mm\d+|q(?:1[0-5]|\d)|d(?:1[6-9]|2\d|3[01])|v\d+\.(?:\d+[bhsd]|[bhsd])|z\d+\.[bhsd]|v(?:fmadd|mov[ua]ps|ld[1-4](?:\.\d+)?|st[1-4]\.\d+|fmla|le\d+\.v)|v(?!cvt)\w+\.[isup]\d+)\b", ""),
 ("div", r"^\s*(?:u?div|i?div[qlwb]?|sdiv|remu?|vdiv[ps][sd]|vdiv\.f(?:32|64))(?:\.[nw])?\b", "DIV"),
 ("branches", r"^\s*(?:j(?:n?[ezs]|[glab]e?)|b\.?(?:eq|ne|[lg][te]|h[si]|l[os]|mi|pl|c[sc])(?:\.[nw])?|cbn?z(?:\.[nw])?|tbn?z)\b", ""),
 ("cmov", r"^\s*(?:cmov\w+|csel|csinc|csinv|vpblend\w+|vbsl)\b", ""), ("calls", r"^\s*(?:callq?|blx?(?:\.[nw])?|jalr?)\b", ""),
 ("ext_gather", r"^\s*(?:movsx[dwq]?|[su]xtw|vpgather\w+|vgathers\w+)\b", "EXT_GATHER"),
 ("panic", r"panic_bounds_check|slice_index_\w+_fail|__throw_out_of_range", "BOUNDS_PANIC"),
 ("soft_fp", r"__aeabi_(?:d\w+|f2d|d2f|[ui]?ldivmod|idiv)|__(?:mul|add|sub|div)df3|__u?divdi3", "SOFT_EMUL")]]
_PRO = rcp(r"^(?:v?push|v?pop|stp|ldp|stmdb|ldmia|(?:sub|add)(?:\.[nw])?\s+[er]?sp)\b", re.I)
_RHEX = rcp(r"^(?:[\da-f]{2}(?: [\da-f]{2})*|[\da-f]{4}(?: [\da-f]{4})?|[\da-f]{8})\s+(?=[a-z_.]+(?:\s|$))", re.I)
def cmd_asm(a):
 p, sym = Path(a.input), (a.symbol or "").lower()
 if not p.is_file(): errw(f"Not found: {p}\n"); return 2
 if p.suffix.lower() in (".s", ".asm", ".lst"): asm = _tx(p)
 else:
  hdr = p.read_bytes()[:64]; et, em = _elf_hdr(hdr)
  if exe := _btool(hdr, "objdump"):
   asm, flg = "", ["-d", "-C", "--no-show-raw-insn"]
   if sym and et in (2, 3) and (nm_e := _btool(hdr, "nm")):
    for df in ([], ["-D"]):
     rngs = []
     for ln in _run([nm_e, *df, "--defined-only", "-S", "-C", str(p)], to=10.0)[1].splitlines():
      if len(x := ln.split(None, 3)) == 4 and sym in x[3].lower():
       try:
        if (sz := int(x[1], 16)) > 0: rngs.append((int(x[0], 16) & (~1 if em == 40 else -1), sz))
       except ValueError: pass
     if rngs: asm = "\n".join(_run([exe, *flg, f"--start-address=0x{s:x}", f"--stop-address=0x{s+z:x}", str(p)], to=10.0)[1] for s, z in rngs[:5]); break
   if not asm.strip():
    rc, asm, err = _run([exe, *flg, str(p)], to=30.0)
    if rc != 0 and not asm: errw(f"Disasm failed: {err}\n"); return 3
  elif wh("dumpbin"): _, asm, _ = _run(["dumpbin", "/disasm:nobytes", str(p)], to=20.0)
  else: errw("No objdump/dumpbin\n"); return 3
 fn, cur = {}, "<top>"
 for raw in asm.splitlines():
  if m := rm(r"^[0-9a-fA-F]+\s+<([^>]+)>:\s*$", raw): cur = m[1].strip(); fn.setdefault(cur, [])
  elif (m := rm(r"^([a-zA-Z_.$][\w.$@<>:~, ]*):\s*(?:[#;@].*)?$", raw)) and not m[1].startswith((".L", "LBB", ".cfi")): cur = m[1].strip(); fn.setdefault(cur, [])
  elif cur != "<top>": fn[cur].append(raw)
 if not fn: fn["<listing>"] = asm.splitlines()
 if not (mt := {k: v for k, v in fn.items() if (not sym or sym in k.lower()) and v}): errw("No match\n"); return 4
 res = {}
 for nm, body in list(mt.items())[:5]:
  c, fl = dict.fromkeys(["insns"] + [x[0] for x in AX], 0), []
  for ln in body:
   s = _RHEX.sub("", m[1]).strip() if (m := rm(r"^[0-9a-fA-F]+:\s*(.*)$", ln.strip())) else ln.strip()
   if not s or s.startswith((".", "#", ";", "//")) or s.endswith(":"): continue
   c["insns"] += 1; tg = []
   for k, rx, lbl in AX:
    if rx.search(s) and (k != "spills" or not _PRO.match(s)):
     c[k] += 1
     if lbl: tg.append(lbl)
   if tg and len(fl) < 15: fl.append(f"[{','.join(tg)}] {s}")
  res[nm] = {"counts": c, "flagged": fl, "excerpt": body[: a.max_lines]}
 _out(a, res, [f"# ASM `{p.name}`"] + [f"## `{nm}`\n- `{d['counts']}`\n" + "\n".join(f"  - `{f}`" for f in d["flagged"]) for nm, d in res.items()]); return 0
DIRS = {**dict.fromkeys([f"latency_p{x}_ms" for x in (50, 95, 99)] + "ns_per_op cycles memory_kb bytes_per_op allocs_per_op binary_bytes flash_bytes sram_bytes dropped_samples".split(), "min"), "throughput_ops_s": "max", "bytes_per_s": "max", "gb_per_s": "max"}
GO_RE = rcp(r"^(Benchmark\S+)\s+\d+\s+([\d.]+)\s+ns/op(?:\s+([\d.]+)\s+B/op)?(?:\s+([\d.]+)\s+allocs/op)?")
_TM, U_MS = {"evidence_tier": TM, "workload_mode": SY, "correct": True}, {"ns": 1e-6, "us": 1e-3, "ms": 1.0, "s": 1e3}
OPS = {"<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "<": lambda a, b: a < b, ">": lambda a, b: a > b}
def _ingest(path):
 txt = _tx(path).strip()
 if not txt.startswith(("{", "[")):
  grp = {}
  for ln in txt.splitlines():
   if m := GO_RE.match(ln.strip()):
    g = grp.setdefault(m[1], {"ns": [], "b": [], "a": []}); g["ns"].append(float(m[2]))
    for i, k in [(3, "b"), (4, "a")]:
     if m[i]: g[k].append(float(m[i]))
  return [{"name": f"{path.stem}:{nm}", **_TM, "metrics": {"ns_per_op": _rf(med(v["ns"]))} | {f"{k}_per_op": _rf(med(v[s]), 2) for k, s in [("bytes", "b"), ("allocs", "a")] if v[s]}} for nm, v in grp.items()]
 raw = json.loads(txt)
 if isa(raw, list): return raw
 if isa(raw.get("benchmarks"), list):
  return [{"name": b.get("name", path.stem), **_TM, "metrics": {"latency_p50_ms": _rf(float(b.get("real_time", 0)) * U_MS.get(b.get("time_unit", "ns"), 1e-6), 6)} | {k: _rf(b[s], 2) for k, s in [("throughput_ops_s", "items_per_second"), ("bytes_per_s", "bytes_per_second")] if s in b}} for b in raw["benchmarks"] if not (b.get("run_type") == "aggregate" and b.get("aggregate_name") != "median")]
 if isa(raw.get("median"), dict) and "point_estimate" in raw["median"]:
  pn = path.parent.name; return [{"name": f"{path.parent.parent.name if pn in ('new', 'base') else path.stem}({pn})", **_TM, "metrics": {"ns_per_op": _rf(raw["median"]["point_estimate"])}}]
 if "baseline" in raw and "stats" in raw["baseline"]:
  return [{"name": raw[k]["name"], "evidence_tier": raw.get("evidence_tier", TM), "workload_mode": raw.get("workload_mode", SY), "correct": True, "metrics": {"latency_p50_ms": raw[k]["stats"]["p50_ms"], "latency_p99_ms": raw[k]["stats"]["p99_ms"]}} for k in ("baseline", "candidate") if k in raw]
 return [raw]
def _eps_dom(o, c, objs, eps, beps):
 mo, mc = _mt(o), _mt(c)
 if not (sh := [m for m in objs if m in mo and m in mc]): return False
 bt = False
 for m in sh:
  vo, vc, mn = float(mo[m]), float(mc[m]), objs[m] == "min"; tol, btol = abs(vc) * eps, abs(vc) * beps
  if (vo > vc + tol) if mn else (vo < vc - tol): return False
  if (vo < vc - btol) if mn else (vo > vc + btol): bt = True
 return bt
def cmd_pareto(a):
 objs, gates, eps = {**DIRS, **dict(s.split(":", 1) for s in a.objective)}, [], max(0.0, a.epsilon)
 for g in a.gate:
  if not (m := rm(r"^([a-zA-Z0-9_.-]+)\s*(<=|>=|==|<|>)\s*(-?\d+(?:\.\d+)?)$", g.strip())): errw(f"Bad --gate '{g}'\n"); return 2
  gates.append((m[1], m[2], float(m[3])))
 ev = []
 for c in [x for inp in a.inputs for x in _ingest(Path(inp))]:
  mt = _mt(c); fails = ([] if c.get("correct", True) else ["correct==False"]) + [f"missing '{k}'" if k not in mt else f"{k}={mt[k]}!{op}{rhs}" for k, op, rhs in gates if k not in mt or not OPS[op](float(mt[k]), rhs)]
  ev.append({**c, "gate_failures": fails, "status": "REJECTED" if fails else "ELIGIBLE", "dominated_by": [], PB: False, HM: False})
 elig = [c for c in ev if c["status"] == "ELIGIBLE"]
 for c in elig:
  dom = [o["name"] for o in elig if o is not c and _eps_dom(o, c, objs, eps, max(eps, a.risk_margin) if _rt(o) == "high" and _rt(c) == "low" else eps)]
  c["dominated_by"], c["status"] = dom, ("DOMINATED" if dom else PO)
 low_ok = [c for c in elig if c["status"] == PO and _rt(c) == "low"]
 for c in elig:
  if c["status"] == PO and _rt(c) == "high" and any(not _eps_dom(c, lo, objs, eps, a.risk_margin) for lo in low_ok): c[HM] = True
 if surv := [c for c in elig if c["status"] == PO and not c[HM] and a.primary and a.primary in _mt(c)]:
  (min if objs.get(a.primary, "min") == "min" else max)(surv, key=lambda x: float(_mt(x)[a.primary]))[PB] = True
 cols = list(dict.fromkeys(k for c in ev for k in _mt(c)))
 _out(a, ev, [f"# Pareto (eps={eps:g})", "|Cand|Tier/Mode|Status|" + "|".join(cols) + "|Notes|", "|---|---|---|" + "|".join(["---:"] * len(cols)) + "|---|"] + [
  f"|{c.get('name','?')}|`{c.get('evidence_tier','-')}`/`{c.get('workload_mode','-')}`|**{'PRIMARY_BEST' if c[PB] else c['status']}**|" + "|".join(str(_mt(c).get(k, "-")) for k in cols) + f"|{'; '.join(c['gate_failures']) or ', '.join(c['dominated_by']) or ('HIGH_RISK_MARGINAL' if c[HM] else 'Pareto Optimal')}|" for c in ev]); return 0
def main():
 cm = argparse.ArgumentParser(add_help=False); cm.add_argument("--format", choices=("markdown", "json"), default="markdown"); cm.add_argument("--out")
 ap = argparse.ArgumentParser(prog="uopt.py"); sub = ap.add_subparsers(dest="subcmd", required=True); sub.add_parser("probe", parents=[cm]).set_defaults(fn=cmd_probe)
 b = sub.add_parser("bench", parents=[cm]); b.set_defaults(fn=cmd_bench); ba = b.add_argument; ba("--timeout", type=float); ba("--baseline-cmd", required=True)
 for k in "baseline-name:Base candidate-cmd candidate-name:Cand pre-baseline pre-candidate metric-regex check-cmd json-out".split():
  n, *d = k.split(":"); ba(f"--{n}", default=d[0] if d else None)
 for k in "warmup:2 runs:10 elements bytes-moved".split():
  n, *d = k.split(":"); ba(f"--{n}", type=int, default=int(d[0]) if d else None)
 ba("--evidence-tier", choices=("Cross-Built", "Host-Simulated", TM), default=TM); ba("--workload-mode", choices=(SY, "Replay", "Live-IO"), default=SY)
 for nm, fn, arg in [("elf", cmd_elf, "binary"), ("asm", cmd_asm, "input"), ("pareto", cmd_pareto, "inputs")]:
  x = sub.add_parser(nm, parents=[cm]); xa = x.add_argument; xa(arg, **({"nargs": "+"} if nm == "pareto" else {})); x.set_defaults(fn=fn)
  if nm == "elf": xa("--flash-limit", type=int); xa("--ram-limit", type=int)
  elif nm == "asm": xa("--symbol"); xa("--max-lines", type=int, default=60)
  else:
   for k in ("--gate", "--objective"): xa(k, action="append", default=[])
   xa("--epsilon", type=float, default=0.015); xa("--risk-margin", type=float, default=0.10); xa("--primary")
 a = ap.parse_args(); return a.fn(a)
if __name__ == "__main__": raise SystemExit(main())
