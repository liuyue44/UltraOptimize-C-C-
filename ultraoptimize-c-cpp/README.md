# UltraOptimize C/C++ Skill

A context-adaptive Codex Skill for C and C++ performance engineering.

## Install in a project

Copy this directory to:

```text
your-project/.agents/skills/ultraoptimize-c-cpp/
```

The directory must contain `SKILL.md` and `references/`.

## Use

In Codex, invoke `$ultraoptimize-c-cpp` or ask Codex to use the UltraOptimize skill for a performance task.

## Behavior

The skill supports system-level interface integration, device/SDK pipelines, and hardware-in-the-loop testing. It does not assume that latency or throughput is always the only goal. It infers one or more objectives from task context, records hard constraints and soft preferences, measures a baseline, profiles bottlenecks, tests candidate implementations, and selects a correct candidate that satisfies constraints. When objectives conflict, it reports trade-offs rather than inventing a single score.

## Safety

The skill asks before disruptive environment changes or long benchmark sweeps, preserves existing user changes, and does not claim performance gains without reproducible measurements.
