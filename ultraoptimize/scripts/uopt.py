#!/usr/bin/env python3
from __future__ import annotations
import argparse, glob, json, math, os, platform, random, re, shutil, statistics, struct, subprocess, sys, time
from pathlib import Path
from typing import Any
def _run(c: list[str] | str, sh: bool = False, to: float | None = 5.0) -> tuple[int, str, str]:
 try:
  p = subprocess.run(c, shell=sh, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", timeout=to, check=False)
  return p.returncode, p.stdout.strip(), p.stderr.strip()
 except (OSError, subprocess.SubprocessError) as e:
  return 127, "", str(e)
def _r1(p: str | Path) -> str:
 try: return Path(p).read_bytes().replace(b"\x00", b" ").decode("utf-8", errors="replace").splitlines()[0].strip()
 except (OSError, IndexError): return ""
def _pct(s: list[float], p: float) -> float:
 if not s: return 0.0
 x = (len(s) - 1) * (p / 100.0); lo, hi = int(math.floor(x)), int(math.ceil(x))
 return s[lo] if lo == hi else s[lo] + (s[hi] - s[lo]) * (x - lo)
def _out(args: argparse.Namespace, d: Any, md: list[str]) -> None:
 t = json.dumps(d, ensure_ascii=False) + "\n" if getattr(args, "format", "markdown") == "json" else "\n".join(md) + "\n"
 Path(args.out).write_text(t, encoding="utf-8") if getattr(args, "out", None) else sys.stdout.write(t)
def cmd_probe(args: argparse.Namespace) -> int:
 w: list[str] = []; os_n = platform.system()
 info: dict[str, Any] = {"os": os_n, "os_release": platform.release(), "arch": platform.machine(), "logical_cpus": os.cpu_count() or 1}
 if os_n == "Linux":
  info["model"] = _r1("/proc/device-tree/model") or _r1("/sys/devices/virtual/dmi/id/product_name") or info["arch"]
  try:
   for ln in Path("/proc/cpuinfo").read_text(errors="replace").splitlines():
    if ":" in ln:
     k, v = [x.strip() for x in ln.split(":", 1)]
     if k in ("model name", "Model", "Processor", "uarch") and "cpu_model" not in info: info["cpu_model"] = v
     elif k in ("flags", "Features", "isa") and "isa_features" not in info: info["isa_features"] = v.split()[:24]
  except OSError: pass
  pols, mxs = [], set()
  for d in sorted(glob.glob("/sys/devices/system/cpu/cpufreq/policy*")):
   p = Path(d); gov, mx = _r1(p / "scaling_governor"), _r1(p / "cpuinfo_max_freq"); pols.append({"p": p.name, "gov": gov, "max": mx})
   if gov and gov != "performance": w.append(f"CPU {p.name}={gov}")
   if mx: mxs.add(mx)
  if pols: info["cpufreq"] = pols
  if len(mxs) > 1: info["asymmetric_clusters"] = True; w.append("Asymmetric clusters; pin via taskset")
  dfs = [{"dev": Path(d).name, "gov": _r1(f"{d}/governor")} for d in sorted(glob.glob("/sys/class/devfreq/*"))]
  w += [f"devfreq {d['dev']}={d['gov']}" for d in dfs if any(x in d["gov"] for x in ("ondemand", "powersave", "userspace"))]
  if dfs: info["devfreq"] = dfs
  ths = [{"z": _r1(f"{tz}/type") or Path(tz).name, "c": round(int(tr) / 1000, 1) if int(tr) > 1000 else float(tr)} for tz in sorted(glob.glob("/sys/class/thermal/thermal_zone*")) if (tr := _r1(f"{tz}/temp")).lstrip("-").isdigit()]
  w += [f"Thermal {t['z']}={t['c']}C" for t in ths if t["c"] >= 75]
  if ths: info["thermals"] = ths
  info["hardware_subsystems"] = [n for n, pat in [("dma_heap", "/dev/dma_heap/*"), ("v4l2", "/dev/video*"), ("drm", "/dev/dri/renderD*"), ("iio", "/sys/bus/iio/devices/iio:device*"), ("spidev", "/dev/spidev*"), ("can", "/sys/class/net/can*"), ("uio", "/dev/uio*")] if glob.glob(pat)]
  info["preempt_rt"] = _r1("/sys/kernel/realtime") == "1"
 elif os_n == "Windows":
  if out := _run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Processor|Select-Object Name,NumberOfCores,L2CacheSize,L3CacheSize|ConvertTo-Json -Compress"], to=6.0)[1]:
   try:
    d = json.loads(out); d = d[0] if isinstance(d, list) else d
    info |= {"cpu_model": str(d.get("Name", "")).strip(), "cores": d.get("NumberOfCores"), "l2_kb": d.get("L2CacheSize"), "l3_kb": d.get("L3CacheSize")}
   except json.JSONDecodeError: pass
  if sch := _run(["powercfg", "/getactivescheme"])[1]:
   info["power_scheme"] = sch; lo = sch.lower()
   if any(k in lo for k in ("381b4222", "a1841308", "saver", "节能", "平衡")) or ("balanced" in lo and "high" not in lo): w.append(f"Balanced/Saver ({sch})")
 elif os_n == "Darwin" and (b := _run(["sysctl", "-n", "machdep.cpu.brand_string"])[1]): info["cpu_model"] = b
 info["available_tools"] = [t for t in "gcc clang cl rustc cargo go cmake perf wpr xctrace benchstat cyclictest llvm-mca llvm-objdump objdump nm arm-none-eabi-gcc pahole".split() if shutil.which(t)]
 info["warnings"] = w
 _out(args, info, ["# Probe", f"- `{info['os']} {info['os_release']}`|`{info['arch']}`|`{info.get('cpu_model','?')}` ({info['logical_cpus']} CPUs)", f"- Tools: `{', '.join(info['available_tools']) or 'none'}`"] + [f"- WARN: {x}" for x in w])
 return 0
def _st(v: list[float], el: int | None = None, bm: int | None = None) -> dict[str, float]:
 s = sorted(v); md, mn = statistics.median(s), sum(s) / len(s); sd = statistics.stdev(s) if len(s) >= 2 else 0.0
 r = {k: round(x, 4) for k, x in [("min_ms", s[0]), ("p50_ms", md), ("mean_ms", mn), ("p95_ms", _pct(s, 95)), ("p99_ms", _pct(s, 99)),
  ("max_ms", s[-1]), ("iqr_ms", _pct(s, 75) - _pct(s, 25)), ("stdev_ms", sd)]} | {"runs": len(s), "cv_pct": round(sd / mn * 100 if mn > 0 else 0, 2)}
 if el and md > 0: r["ns_per_elem"] = round(md * 1e6 / el, 4); r["mops_per_s"] = round((el / 1e6) / (md / 1e3), 4)
 if bm and md > 0: r["gb_per_s"] = round((bm / 1e9) / (md / 1e3), 4)
 return r
def cmd_bench(args: argparse.Namespace) -> int:
 if args.check_cmd and (rc := _run(args.check_cmd, sh=True, to=args.timeout)[0]) != 0:
  sys.stderr.write(f"Hard Gate failed ({rc})\n"); return 2
 cmds = [args.baseline_cmd] + ([args.candidate_cmd] if args.candidate_cmd else [])
 for _ in range(max(0, args.warmup)):
  for c in cmds:
   if (rc := _run(c, sh=True, to=args.timeout)[0]) != 0: sys.stderr.write(f"Warmup ({rc})\n"); return 3
 bs, cs, runs = [], [], max(1, args.runs)
 for i in range(runs):
  pair = [("b", args.baseline_cmd)] + ([("c", args.candidate_cmd)] if args.candidate_cmd else [])
  if len(pair) == 2 and i % 2 == 1: pair.reverse()
  for tag, c in pair:
   t0 = time.perf_counter_ns(); rc, _, err = _run(c, sh=True, to=args.timeout); dt = (time.perf_counter_ns() - t0) / 1e6
   if rc != 0: sys.stderr.write(f"Run ({rc}): {err}\n"); return 4
   (bs if tag == "b" else cs).append(dt)
 w: list[str] = []; bst = _st(bs, args.elements, args.bytes_moved)
 if bst["p50_ms"] < 20.0: w.append("p50<20ms: spawn noise; use native harness")
 pay: dict[str, Any] = {"evidence_tier": args.evidence_tier, "workload_mode": args.workload_mode, "schedule": "abba" if args.candidate_cmd else "single",
  "baseline": {"name": args.baseline_name, "cmd": args.baseline_cmd, "stats": bst}, "warnings": w}
 if args.candidate_cmd:
  cst = _st(cs, args.elements, args.bytes_moved)
  if cst["p50_ms"] < 20.0 and not w: w.append("p50<20ms: spawn noise; use native harness")
  rng = random.Random(42)
  rat = sorted(statistics.median(rng.choice(bs) for _ in range(runs)) / max(1e-9, statistics.median(rng.choice(cs) for _ in range(runs))) for _ in range(1500))
  ci = [round(_pct(rat, 2.5), 4), round(_pct(rat, 97.5), 4)]; sp = round(bst["p50_ms"] / max(1e-9, cst["p50_ms"]), 4)
  verd = "WIN" if ci[0] > 1.01 else ("LOSS" if ci[1] < 0.99 else "NOISE")
  pay["candidate"] = {"name": args.candidate_name, "cmd": args.candidate_cmd, "stats": cst}
  pay["comparison"] = {"speedup_x": sp, "delta_pct": round((cst["p50_ms"] - bst["p50_ms"]) / max(1e-9, bst["p50_ms"]) * 100, 2), "speedup_ci95": ci, "verdict": verd}
 if args.json_out: Path(args.json_out).write_text(json.dumps(pay, ensure_ascii=False) + "\n", encoding="utf-8")
 lns = ["# Bench", f"- `{args.evidence_tier}`/`{args.workload_mode}`", "|Var|p50|p95|p99|IQR|CV%|", "|---|---:|---:|---:|---:|---:|"] + [
  f"|{pay[k]['name']}|{pay[k]['stats']['p50_ms']:.3f}|{pay[k]['stats']['p95_ms']:.3f}|{pay[k]['stats']['p99_ms']:.3f}|{pay[k]['stats']['iqr_ms']:.3f}|{pay[k]['stats']['cv_pct']:.2f}%|" for k in ("baseline", "candidate") if k in pay]
 if cp := pay.get("comparison"): lns.append(f"- `{cp['speedup_x']:.3f}x` (`{cp['delta_pct']:+.2f}%`) CI `{cp['speedup_ci95']}` -> **{cp['verdict']}**")
 sys.stdout.write("\n".join(lns + [f"- **WARN:** {x}" for x in w]) + "\n")
 return 0
HAZ = {"soft_double_emulation": "__aeabi_dmul __aeabi_dadd __aeabi_dsub __aeabi_ddiv __aeabi_f2d __aeabi_d2f __muldf3 __adddf3 __divdf3".split(),
 "soft_64bit_int_div": "__aeabi_uldivmod __aeabi_ldivmod __udivdi3 __divdi3".split(),
 "heap_fmt_unwind": "_malloc_r _printf_float _svfprintf_r __cxa_allocate_exception __gxx_personality_v0".split()}
def _secs(b: bytes) -> dict[str, int]:
 sec: dict[str, int] = {}
 if len(b) >= 52 and b[:4] == b"\x7fELF":
  cls, end = b[4], ("<" if b[5] == 1 else ">")
  if cls == 1: shoff, _, _, _, _, esz, num, sndx = struct.unpack_from(end + "II6H", b, 32); fmt = end + "10I"
  elif cls == 2 and len(b) >= 64: shoff = struct.unpack_from(end + "Q", b, 40)[0]; esz, num, sndx = struct.unpack_from(end + "HHH", b, 58); fmt = end + "IIQQQQIIQQ"
  else: return sec
  if shoff and num and sndx < num:
   sh = struct.unpack_from(fmt, b, shoff + sndx * esz); stab = b[sh[4] : sh[4] + sh[5]]
   for i in range(num):
    h = struct.unpack_from(fmt, b, shoff + i * esz); z = stab.find(b"\x00", h[0])
    if nm := stab[h[0] : (z if z != -1 else len(stab))].decode("utf-8", errors="replace"): sec[nm] = sec.get(nm, 0) + int(h[5])
 elif len(b) >= 0x40 and b[:2] == b"MZ":
  pe = struct.unpack_from("<I", b, 0x3C)[0]
  if pe + 24 <= len(b) and b[pe : pe + 4] == b"PE\x00\x00":
   nsec, optsz = struct.unpack_from("<H", b, pe + 6)[0], struct.unpack_from("<H", b, pe + 20)[0]; base = pe + 24 + optsz
   for i in range(nsec):
    if base + (i + 1) * 40 <= len(b):
     rn, vsz, _, rsz = struct.unpack_from("<8sIII", b, base + i * 40)
     sec[rn.split(b"\x00", 1)[0].decode("utf-8", errors="replace")] = max(vsz, rsz)
 elif len(b) >= 32 and struct.unpack_from("<I", b, 0)[0] == 0xFEEDFACF:
  ncmds = struct.unpack_from("<I", b, 16)[0]; off = 32
  for _ in range(ncmds):
   if off + 8 > len(b): break
   cmd, csz = struct.unpack_from("<II", b, off)
   if cmd == 0x19 and off + 72 <= len(b):
    for j in range(struct.unpack_from("<I", b, off + 64)[0]):
     so = off + 72 + j * 80
     if so + 48 <= len(b):
      sn, sz = struct.unpack_from("<16s24xQ", b, so)
      nm = "." + sn.split(b"\x00", 1)[0].decode("utf-8", errors="replace").lstrip("_")
      sec[nm] = sec.get(nm, 0) + int(sz)
   off += max(8, csz)
 return sec
def cmd_elf(args: argparse.Namespace) -> int:
 p = Path(args.binary)
 if not p.is_file(): sys.stderr.write(f"Not found: {p}\n"); return 2
 blob = p.read_bytes(); sec = _secs(blob)
 txt = sum(v for k, v in sec.items() if k in (".text", ".isr_vector", ".vectors", ".ramfunc", ".itcm"))
 rod = sum(v for k, v in sec.items() if k in (".rodata", ".rdata", ".const", ".cstring", ".ARM.exidx"))
 dat = sum(v for k, v in sec.items() if k in (".data", ".sdata", ".dtcm_data"))
 bss = sum(v for k, v in sec.items() if k in (".bss", ".sbss", ".common", ".noinit"))
 fl, rm = txt + rod + dat, dat + bss
 nm_e = next((shutil.which(c) for c in ("llvm-nm", "arm-none-eabi-nm", "nm") if shutil.which(c)), None)
 top, hay = [], ""
 if nm_e:
  _, o1, _ = _run([nm_e, "--print-size", "--size-sort", "--radix=d", "-C", str(p)]); _, hay, _ = _run([nm_e, str(p)])
  top = sorted([{"size": int(x[1]), "type": x[2], "symbol": x[3]} for ln in o1.splitlines() if len(x := ln.split(None, 3)) == 4 and x[1].isdigit()], key=lambda d: d["size"], reverse=True)[:10]
 haz = {c: f for c, ns in HAZ.items() if (f := [n for n in ns if (n in hay if hay else n.encode() in blob)])}
 errs = ([f"Flash {fl}>{args.flash_limit}"] if args.flash_limit and fl > args.flash_limit else []) + ([f"RAM {rm}>{args.ram_limit}"] if args.ram_limit and rm > args.ram_limit else [])
 _out(args, {"file": str(p), "flash_bytes": fl, "ram_bytes": rm, "breakdown": {"text": txt, "rodata": rod, "data": dat, "bss": bss}, "top_symbols": top, "hazards": haz, "budget_errors": errs},
  [f"# ELF `{p.name}` (`Flash={fl:,}B` `RAM={rm:,}B`)"] + [f"- HAZARD `{k}`: `{','.join(v)}`" for k, v in haz.items()] + [f"- FAIL: {e}" for e in errs])
 return 1 if errs else 0
AX = [("spills", re.compile(r"\[(?:rsp|ebp|rbp|sp)\s*(?:[+-]\s*(?:0x[\da-fA-F]+|\d+))?\]|#-?\d+\]\!", re.I), "SPILL"),
 ("simd", re.compile(r"\b(?:[xyz]mm\d+|v\d+\.(?:\d+[bhsd]|[bhsd])|z\d+\.[bhsd]|v(?:fmadd|movups|movaps|ld1|fmla|le\d+\.v))\b", re.I), ""),
 ("div", re.compile(r"^\s*(?:u?div|i?div[qlwb]?|sdiv|remu?|vdiv[ps][sd])\b", re.I), "DIV"),
 ("branches", re.compile(r"^\s*(?:j(?:e|ne|g|ge|l|le|a|ae|b|be|z|nz)|b\.(?:eq|ne|lt|le|gt|ge|hs|lo|hi|ls)|cbn?z|beq|bne|blt|bge)\b", re.I), ""),
 ("cmov", re.compile(r"^\s*(?:cmov\w+|csel|csinc|csinv|vpblend\w+|vbsl)\b", re.I), ""),
 ("calls", re.compile(r"^\s*(?:callq?|blx?|jalr?)\b", re.I), ""),
 ("ext_gather", re.compile(r"^\s*(?:movsx[dwq]?|sxtw|uxtw|vpgather\w+|vgathers\w+)\b", re.I), "EXT_GATHER"),
 ("panic", re.compile(r"panic_bounds_check|slice_index_\w+_fail|__throw_out_of_range"), "BOUNDS_PANIC"),
 ("soft_fp", re.compile(r"__aeabi_(?:d\w+|f2d|d2f|[ui]?ldivmod|idiv)|__(?:mul|add|sub|div)df3|__u?divdi3"), "SOFT_EMUL")]
def cmd_asm(args: argparse.Namespace) -> int:
 p = Path(args.input)
 if not p.is_file(): sys.stderr.write(f"Not found: {p}\n"); return 2
 if p.suffix.lower() in (".s", ".asm", ".lst"): asm = p.read_text(errors="replace")
 elif exe := next((shutil.which(t) for t in ("llvm-objdump", "arm-none-eabi-objdump", "objdump") if shutil.which(t)), None): _, asm, _ = _run([exe, "-d", "-C", str(p)], to=10.0)
 elif shutil.which("dumpbin"): _, asm, _ = _run(["dumpbin", "/disasm:nobytes", str(p)], to=10.0)
 else: sys.stderr.write("No objdump/dumpbin\n"); return 3
 fn: dict[str, list[str]] = {}; cur = "<top>"
 for raw in asm.splitlines():
  m1, m2 = re.match(r"^[0-9a-fA-F]+\s+<([^>]+)>:\s*$", raw), re.match(r"^([a-zA-Z_.$][\w.$@<>:~, ]*):\s*(?:[#;@].*)?$", raw)
  if m1: cur = m1.group(1).strip(); fn.setdefault(cur, [])
  elif m2 and not m2.group(1).startswith((".L", "LBB", ".cfi")): cur = m2.group(1).strip(); fn.setdefault(cur, [])
  elif cur != "<top>": fn.setdefault(cur, []).append(raw)
 if not fn: fn["<listing>"] = asm.splitlines()
 if not (mt := {k: v for k, v in fn.items() if (not args.symbol or args.symbol.lower() in k.lower()) and v}): sys.stderr.write("No match\n"); return 4
 res = {}
 for nm, body in list(mt.items())[:5]:
  c = dict.fromkeys(["insns"] + [x[0] for x in AX], 0); fl = []
  for ln in body:
   s = re.sub(r"^[0-9a-fA-F]+:\s*", "", ln.strip())
   if not s or s.startswith((".", "#", ";", "//")) or s.endswith(":"): continue
   c["insns"] += 1; tg = []
   for k, rx, lbl in AX:
    if rx.search(s) and (k != "spills" or not s.lower().startswith(("push", "pop", "stp", "ldp", "sub sp", "add sp", "sub rsp", "add rsp"))):
     c[k] += 1
     if lbl: tg.append(lbl)
   if tg and len(fl) < 15: fl.append(f"[{','.join(tg)}] {s}")
  res[nm] = {"counts": c, "flagged": fl, "excerpt": body[: args.max_lines]}
 _out(args, res, [f"# ASM `{p.name}`"] + [f"## `{nm}`\n- `{d['counts']}`\n" + "\n".join(f"  - `{f}`" for f in d["flagged"]) for nm, d in res.items()])
 return 0
DIRS = {**dict.fromkeys("latency_p50_ms latency_p95_ms latency_p99_ms ns_per_op cycles memory_kb bytes_per_op allocs_per_op binary_bytes flash_bytes sram_bytes dropped_samples".split(), "min"),
 "throughput_ops_s": "max", "bytes_per_s": "max", "gb_per_s": "max"}
GO_RE = re.compile(r"^(Benchmark\S+)\s+\d+\s+([\d.]+)\s+ns/op(?:\s+([\d.]+)\s+B/op)?(?:\s+([\d.]+)\s+allocs/op)?")
_TM = {"evidence_tier": "Target-Measured", "workload_mode": "Synthetic", "correct": True}
U_MS = {"ns": 1e-6, "us": 1e-3, "ms": 1.0, "s": 1000.0}
OPS = {"<=": lambda a, b: a <= b, ">=": lambda a, b: a >= b, "==": lambda a, b: a == b, "<": lambda a, b: a < b, ">": lambda a, b: a > b}
def _ingest(path: Path) -> list[dict[str, Any]]:
 txt = path.read_text(errors="replace").strip()
 if not txt.startswith(("{", "[")):
  grp: dict[str, dict[str, list[float]]] = {}
  for ln in txt.splitlines():
   if m := GO_RE.match(ln.strip()):
    g = grp.setdefault(m.group(1), {"ns": [], "b": [], "a": []}); g["ns"].append(float(m.group(2)))
    if m.group(3): g["b"].append(float(m.group(3)))
    if m.group(4): g["a"].append(float(m.group(4)))
  return [{"name": f"{path.stem}:{nm}", **_TM, "metrics": {"ns_per_op": round(statistics.median(v["ns"]), 3)} | ({f"{k}_per_op": round(statistics.median(v[s]), 2) for k, s in [("bytes", "b"), ("allocs", "a")] if v[s]})} for nm, v in grp.items()]
 raw = json.loads(txt)
 if isinstance(raw, list): return raw
 if isinstance(raw.get("benchmarks"), list):
  return [{"name": b.get("name", path.stem), **_TM, "metrics": {"latency_p50_ms": round(float(b.get("real_time", 0)) * U_MS.get(b.get("time_unit", "ns"), 1e-6), 6)} | ({k: round(float(b[s]), 2) for k, s in [("throughput_ops_s", "items_per_second"), ("bytes_per_s", "bytes_per_second")] if s in b})} for b in raw["benchmarks"] if not (b.get("run_type") == "aggregate" and b.get("aggregate_name") != "median")]
 if isinstance(raw.get("median"), dict) and "point_estimate" in raw["median"]:
  lbl = path.parent.parent.name if path.parent.name in ("new", "base") else path.stem
  return [{"name": f"{lbl}({path.parent.name})", **_TM, "metrics": {"ns_per_op": round(float(raw["median"]["point_estimate"]), 3)}}]
 if "baseline" in raw and "stats" in raw["baseline"]:
  return [{"name": raw[k]["name"], "evidence_tier": raw.get("evidence_tier", "Target-Measured"), "workload_mode": raw.get("workload_mode", "Synthetic"), "correct": True, "metrics": {"latency_p50_ms": raw[k]["stats"]["p50_ms"], "latency_p99_ms": raw[k]["stats"]["p99_ms"]}} for k in ("baseline", "candidate") if k in raw]
 return [raw]
def _eps_dom(o: dict[str, Any], c: dict[str, Any], objs: dict[str, str], eps: float, beat_eps: float) -> bool:
 mo, mc = o.get("metrics", {}), c.get("metrics", {})
 if not (sh := [m for m in objs if m in mo and m in mc]): return False
 bt = False
 for m in sh:
  vo, vc, mn = float(mo[m]), float(mc[m]), objs[m] == "min"; tol, btol = abs(vc) * eps, abs(vc) * beat_eps
  if (vo > vc + tol) if mn else (vo < vc - tol): return False
  if (vo < vc - btol) if mn else (vo > vc + btol): bt = True
 return bt
def cmd_pareto(args: argparse.Namespace) -> int:
 objs = {**DIRS, **dict(s.split(":", 1) for s in args.objective)}; gates = []; eps = max(0.0, args.epsilon)
 for g in args.gate:
  if not (m := re.match(r"^([a-zA-Z0-9_.-]+)\s*(<=|>=|==|<|>)\s*(-?\d+(?:\.\d+)?)$", g.strip())):
   sys.stderr.write(f"Bad --gate '{g}'\n"); return 2
  gates.append((m.group(1), m.group(2), float(m.group(3))))
 ev = []
 for c in [x for inp in args.inputs for x in _ingest(Path(inp))]:
  fails = ([] if c.get("correct", True) else ["correct==False"]) + [
   f"missing '{k}'" if k not in c.get("metrics", {}) else f"{k}={c['metrics'][k]}!{op}{rhs}"
   for k, op, rhs in gates if k not in c.get("metrics", {}) or not OPS[op](float(c["metrics"][k]), rhs)]
  ev.append({**c, "gate_failures": fails, "status": "REJECTED" if fails else "ELIGIBLE", "dominated_by": [], "primary_best": False, "high_risk_marginal": False})
 elig = [c for c in ev if c["status"] == "ELIGIBLE"]
 for c in elig:
  dom = [o["name"] for o in elig if o is not c and _eps_dom(o, c, objs, eps, max(eps, args.risk_margin) if o.get("risk_tier") == "high" and c.get("risk_tier", "low") == "low" else eps)]
  c["dominated_by"], c["status"] = dom, ("DOMINATED" if dom else "PARETO_OPTIMAL")
 low_ok = [c for c in elig if c["status"] == "PARETO_OPTIMAL" and c.get("risk_tier", "low") == "low"]
 for c in elig:
  if c["status"] == "PARETO_OPTIMAL" and c.get("risk_tier") == "high" and any(not _eps_dom(c, lo, objs, eps, args.risk_margin) for lo in low_ok):
   c["high_risk_marginal"] = True
 surv = [c for c in elig if c["status"] == "PARETO_OPTIMAL" and not c["high_risk_marginal"] and args.primary and args.primary in c.get("metrics", {})]
 if surv:
  (min if objs.get(args.primary, "min") == "min" else max)(surv, key=lambda x: float(x["metrics"][args.primary]))["primary_best"] = True
 cols = list(dict.fromkeys(k for c in ev for k in c.get("metrics", {})))
 _out(args, ev, [f"# Pareto (eps={eps:g})", "|Cand|Tier/Mode|Status|" + "|".join(cols) + "|Notes|", "|---|---|---|" + "|".join(["---:"] * len(cols)) + "|---|"] + [
  f"|{c.get('name','?')}|`{c.get('evidence_tier','-')}`/`{c.get('workload_mode','-')}`|**{'PRIMARY_BEST' if c['primary_best'] else c['status']}**|" + "|".join(str(c.get("metrics", {}).get(k, "-")) for k in cols) + f"|{'; '.join(c['gate_failures']) or ', '.join(c['dominated_by']) or ('HIGH_RISK_MARGINAL' if c['high_risk_marginal'] else 'Pareto Optimal')}|" for c in ev])
 return 0
def main() -> int:
 ap = argparse.ArgumentParser(prog="uopt.py"); sub = ap.add_subparsers(dest="subcmd", required=True); fm = ("markdown", "json")
 p = sub.add_parser("probe"); p.add_argument("--format", choices=fm, default="markdown"); p.add_argument("--out"); p.set_defaults(fn=cmd_probe)
 b = sub.add_parser("bench"); b.set_defaults(fn=cmd_bench); b.add_argument("--timeout", type=float)
 for k, req, d in [("--baseline-cmd", True, None), ("--baseline-name", False, "Base"), ("--candidate-cmd", False, None), ("--candidate-name", False, "Cand"), ("--check-cmd", False, None), ("--json-out", False, None)]: b.add_argument(k, required=req, default=d)
 for k, d in [("--warmup", 2), ("--runs", 10), ("--elements", None), ("--bytes-moved", None)]: b.add_argument(k, type=int, default=d)
 b.add_argument("--evidence-tier", choices=("Cross-Built", "Host-Simulated", "Target-Measured"), default="Target-Measured")
 b.add_argument("--workload-mode", choices=("Synthetic", "Replay", "Live-IO"), default="Synthetic")
 for nm, fn, arg in [("elf", cmd_elf, "binary"), ("asm", cmd_asm, "input"), ("pareto", cmd_pareto, "inputs")]:
  x = sub.add_parser(nm); x.add_argument(arg, **({"nargs": "+"} if nm == "pareto" else {})); x.add_argument("--format", choices=fm, default="markdown"); x.set_defaults(fn=fn)
  if nm == "elf": x.add_argument("--flash-limit", type=int); x.add_argument("--ram-limit", type=int)
  elif nm == "asm": x.add_argument("--symbol"); x.add_argument("--max-lines", type=int, default=60)
  else:
   for k in ("--gate", "--objective"): x.add_argument(k, action="append", default=[])
   x.add_argument("--epsilon", type=float, default=0.015); x.add_argument("--risk-margin", type=float, default=0.10); x.add_argument("--primary")
 return (args := ap.parse_args()).fn(args)
if __name__ == "__main__":
 raise SystemExit(main())
