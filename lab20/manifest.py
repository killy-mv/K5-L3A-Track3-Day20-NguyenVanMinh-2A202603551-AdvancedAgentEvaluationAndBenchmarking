"""Block 3.4 — build, validate and freeze baseline_manifest.yaml (Gate 4)."""
from __future__ import annotations

import hashlib
import json
import math
import re
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

import yaml

from .common import BENCH_DIR, CONFIG, HARNESS_DIR, ROOT, SLICES, load_yaml
from .preflight import check_lockfile, sha256_file, tree_sha256, verify_harness_pin

SHA1_RE = re.compile(r"^[0-9a-f]{40}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ICT = timezone(timedelta(hours=7))


def harness_commit_sha(path: Path = HARNESS_DIR) -> dict:
    """Commit SHA of the team harness.
    * inside a git work tree whose top level is this lab folder: ``git rev-parse HEAD`` + ``dirty`` =
      (``git status --porcelain -- <path>`` non-empty), source "git";
    * otherwise (e.g. a zip hand-out, or the lab unpacked inside some unrelated outer repository whose HEAD says
      nothing about this harness): sha1 of the tree_sha256 string of the harness folder, source "content-sha1",
      dirty False.
    Return {"sha": 40-hex, "source": ..., "dirty": bool}."""
    try:
        top = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        if Path(top).resolve() != ROOT.resolve():
            raise subprocess.CalledProcessError(1, "git")
        sha = subprocess.run(["git", "rev-parse", "HEAD"], cwd=path, capture_output=True, text=True,
                             check=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain", "--", "."], cwd=path, capture_output=True,
                               text=True, check=True).stdout.strip() != ""
        if SHA1_RE.match(sha):
            return {"sha": sha, "source": "git", "dirty": dirty}
    except (OSError, subprocess.CalledProcessError):
        pass
    return {"sha": hashlib.sha1(tree_sha256(path).encode()).hexdigest(), "source": "content-sha1", "dirty": False}


def compute_budget_cap(full_run_cost_usd: float, sprint_plan: dict) -> float:
    """Hard budget cap for N21-N23 = full_run_cost x (sum of sprint full_runs + regression_runs) x (1 + safety_margin),
    rounded UP to the next cent (beware float noise: round to 6 decimals before the ceiling)."""
    # TODO(Block 3.13 – budget cap N21-N23): round up to the cent without float noise
    runs = sum(s["full_runs"] for s in sprint_plan["sprints"].values()) + sprint_plan["regression_runs"]
    total = round(full_run_cost_usd * runs * (1 + sprint_plan["safety_margin"]), 6)
    return math.ceil(round(total * 100, 4)) / 100


def build_manifest(team_name: str, baseline: dict, exclusions: list[dict], k: int, n_trials: int,
                   harness: str = "team", simulator: str = "ref", model: str = "team",
                   frozen_at: str | None = None) -> dict:
    """Assemble the manifest following the template in the lab guide (same keys, same order).

    * benchmark.repo_commit_sha  <- PIN.json commit_sha (only if the tree hash still matches PIN.json, else raise)
    * benchmark.task_ids_sha256  <- sha256 of the ORIGINAL slices/retail_dev_task_ids.json (must match SHA256SUMS)
    * benchmark.total_tasks      <- number of ids in that file; also add evaluated_tasks (after exclusions)
    * harness.git_commit_sha     <- harness_commit_sha() (the team's own commit) + sha_source + dirty
    * harness.release_sha / release_tree_match <- agent_harness/PIN.json and verify_harness_pin(HARNESS_DIR)
    * harness.system_prompt_sha256 <- sha256 of the prompt file of the harness used for the baseline
    * models.*                   <- SNAPSHOT ids (never aliases) + params from config/models.yaml
    * protocol.hard_budget_cap_usd_n21_n23 <- compute_budget_cap(baseline full_run_cost_usd, sprint_plan)
    * baseline_metrics           <- rounded: rates 4 d.p., USD 4 d.p., seconds 2 d.p.
    * environment                <- python version, requirements.lock sha256 and the INSTALLED versions
                                    (check_lockfile); refuse to build if the lockfile check fails
    """
    registry = load_yaml(CONFIG / "models.yaml")
    guard = load_yaml(CONFIG / "eval_config.yaml")["guardrails"]
    pin = json.loads((BENCH_DIR / "PIN.json").read_text())
    rel = baseline["reliability"]
    econ = baseline["economics"]
    # TODO(Block 3.14 – build manifest): fill every field; refuse an unpinned benchmark or a wrong lockfile
    if tree_sha256(BENCH_DIR) != pin["tree_sha256"]:
        raise ValueError("benchmark tree does not match PIN.json")
    from .preflight import verify_checksums
    checks = verify_checksums(SLICES / "SHA256SUMS")
    if not checks.get("retail_dev_task_ids.json") or not all(checks.values()):
        raise ValueError("original slice checksum mismatch")
    lock_path = ROOT / "requirements.lock"
    lock = check_lockfile(lock_path)
    if not lock["ok"]:
        raise ValueError("requirements.lock mismatch: " + "; ".join(lock["mismatches"]))
    original = SLICES / "retail_dev_task_ids.json"
    data = json.loads(original.read_text(encoding="utf-8"))
    task_ids = data["task_ids"] if isinstance(data, dict) else data
    h = harness_commit_sha()
    release = verify_harness_pin(HARNESS_DIR)
    target = registry["targets"][model]
    sim = registry["simulators"][simulator]
    prompt = ROOT / registry["harnesses"][harness]["system_prompt"]
    return {
        "team_name": team_name,
        "frozen_at": frozen_at or datetime.now(ICT).isoformat(timespec="seconds"),
        "benchmark": {
            "name": "tau2-bench-retail",
            "repo_commit_sha": pin["commit_sha"],
            "task_ids_file": "slices/retail_dev_task_ids.json",
            "task_ids_sha256": sha256_file(original),
            "total_tasks": len(task_ids),
            "evaluated_tasks": rel["N_tasks"],
            "audit_exclusions": exclusions,
        },
        "harness": {
            "git_commit_sha": h["sha"], "sha_source": h["source"], "dirty": h["dirty"],
            "release_sha": release["release_sha"], "release_tree_match": release["ok"],
            "system_prompt_sha256": sha256_file(prompt),
        },
        "models": {
            "target_model": target["snapshot"], "target_params": target["params"],
            "user_simulator": sim["snapshot"], "simulator_params": sim["params"],
        },
        "protocol": {
            "k": k, "n_trials": n_trials,
            "max_turns": guard["max_turns"], "max_budget_usd": guard["max_budget_usd"],
            "request_timeout_sec": guard["request_timeout_sec"], "max_retries": guard["max_retries"],
            "hard_budget_cap_usd_n21_n23": compute_budget_cap(econ["full_run_cost_usd"], load_yaml(CONFIG / "sprint_plan.yaml")),
        },
        "baseline_metrics": {
            "pass_1": round(rel["pass_1"], 4), "pass_k": round(rel["pass_k"], 4),
            "ci_95_pass_k": [round(x, 4) for x in rel["pass_k_bootstrap_ci"]],
            "cost_per_solved_task_usd": round(econ["cost_per_solved_task_usd"], 4),
            "latency_per_solved_task_sec": round(econ["latency_per_solved_task_sec"], 2),
            "p95_latency_sec": round(econ["p95_latency_sec"], 2),
            "eval_overhead_usd": round(econ["eval_overhead_usd"], 4),
        },
        "environment": {
            "python": lock["python"], "requirements_lock_sha256": sha256_file(lock_path),
            "packages": lock["packages"],
        },
    }


def validate_manifest(m: dict) -> list[str]:
    """Gate 4 checks. Return problems (empty == OK):
      * team_name set and not a template placeholder (contains '<' or '>');
      * frozen_at parses as ISO-8601 WITH a timezone offset;
      * benchmark.repo_commit_sha and harness.git_commit_sha are 40 lowercase hex;
        benchmark.task_ids_sha256 and harness.system_prompt_sha256 are 64 lowercase hex;
      * models.target_model / models.user_simulator present and contain neither 'latest' nor 'preview';
      * protocol: 1 <= k <= n_trials (ints) and hard_budget_cap_usd_n21_n23 > 0;
      * baseline_metrics: pass_1, pass_k in [0, 1]; ci_95_pass_k = [lo, hi] with lo <= pass_k <= hi;
        cost/latency/overhead values >= 0;
      * every audit_exclusions entry has id and reason in {Ambiguous-Instruction, Checker-Bug}.
      * harness.dirty is not True: a manifest frozen from uncommitted harness changes is not reproducible.
    """
    # TODO(Block 3.15 – validate manifest): Gate 4 checks listed in the docstring
    problems = []
    if not isinstance(m, dict):
        return ["manifest must be a mapping"]
    def section(name):
        value = m.get(name)
        if not isinstance(value, dict):
            problems.append(f"missing or invalid {name} section")
            return {}
        return value
    def number(value):
        return type(value) in (int, float) and math.isfinite(value)
    def nonempty(value):
        return isinstance(value, str) and bool(value.strip())
    name = m.get("team_name")
    if not nonempty(name) or "<" in name or ">" in name:
        problems.append("team_name must be a non-template name")
    try:
        stamp = datetime.fromisoformat(m["frozen_at"])
        if stamp.utcoffset() is None:
            raise ValueError("timezone required")
    except (KeyError, TypeError, ValueError):
        problems.append("frozen_at must be ISO-8601 with timezone offset")
    bench, harness = section("benchmark"), section("harness")
    models, protocol, metrics = section("models"), section("protocol"), section("baseline_metrics")
    for parent, label, key, pattern in [
        (bench, "benchmark", "repo_commit_sha", SHA1_RE),
        (bench, "benchmark", "task_ids_sha256", SHA256_RE),
        (harness, "harness", "git_commit_sha", SHA1_RE),
        (harness, "harness", "system_prompt_sha256", SHA256_RE),
    ]:
        value = parent.get(key)
        if not isinstance(value, str) or not pattern.fullmatch(value):
            problems.append(f"invalid {label}.{key}")
    for key in ("target_model", "user_simulator"):
        value = models.get(key)
        if not nonempty(value) or any(s in value.lower() for s in ("latest", "preview")):
            problems.append(f"models.{key} must be a pinned snapshot")
    k, n = protocol.get("k"), protocol.get("n_trials")
    if type(k) is not int or type(n) is not int or not 1 <= k <= n:
        problems.append("protocol requires integers 1 <= k <= n_trials")
    budget = protocol.get("hard_budget_cap_usd_n21_n23")
    if not number(budget) or budget <= 0:
        problems.append("protocol.hard_budget_cap_usd_n21_n23 must be positive")
    for key in ("pass_1", "pass_k"):
        value = metrics.get(key)
        if not number(value) or not 0 <= value <= 1:
            problems.append(f"baseline_metrics.{key} must be in [0, 1]")
    ci, rate = metrics.get("ci_95_pass_k"), metrics.get("pass_k")
    if (not isinstance(ci, list) or len(ci) != 2 or not all(number(x) for x in ci)
            or not number(rate) or not 0 <= ci[0] <= rate <= ci[1] <= 1):
        problems.append("baseline_metrics.ci_95_pass_k must contain pass_k")
    for key in ("cost_per_solved_task_usd", "latency_per_solved_task_sec", "p95_latency_sec", "eval_overhead_usd"):
        value = metrics.get(key)
        if not number(value) or value < 0:
            problems.append(f"baseline_metrics.{key} must be nonnegative")
    exclusions = bench.get("audit_exclusions")
    if not isinstance(exclusions, list):
        problems.append("benchmark.audit_exclusions must be a list")
    else:
        for i, row in enumerate(exclusions):
            if (not isinstance(row, dict) or not nonempty(row.get("id"))
                    or row.get("reason") not in ("Ambiguous-Instruction", "Checker-Bug")):
                problems.append(f"invalid audit_exclusions[{i}]")
    if harness.get("dirty") is True:
        problems.append("harness has uncommitted changes")
    return problems


def write_manifest(m: dict, path: Path) -> None:
    problems = validate_manifest(m)
    if problems:
        raise ValueError("manifest invalid:\n - " + "\n - ".join(problems))
    path.write_text("# Frozen baseline contract — Milestone C-M1. Do NOT edit by hand after the freeze.\n"
                    + yaml.safe_dump(m, sort_keys=False, allow_unicode=True), encoding="utf-8")
