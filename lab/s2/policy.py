"""Section 2 · autoscaling policies.  YOU EDIT THIS FILE (policy_queue).

A policy is called every DECIDE_EVERY seconds with an observation and a dict it may use
as memory. It returns the number of workers it wants (the controller clamps to [MIN, MAX]).

    Obs fields:
      t            seconds since start
      waiting      tasks in the queue, not started
      running      tasks being served right now
      ready        workers that finished cold start and take work
      starting     workers still in cold start (they cost money, serve nothing)
      cpu          mean CPU utilisation of ready workers, 0..1
      cold_s       cold start of one worker, seconds (from your Section 1 result)
      capacity     tasks/s one ready worker can serve
"""
from __future__ import annotations

import math
from dataclasses import dataclass

MIN_WORKERS, MAX_WORKERS = 1, 16
DECIDE_EVERY = 5


@dataclass
class Obs:
    t: float
    waiting: int
    running: int
    ready: int
    starting: int
    cpu: float
    cold_s: float
    capacity: float


def policy_cpu(obs: Obs, mem: dict) -> int:
    """Baseline, shaped like the Kubernetes HPA: desired = ceil(current * metric / target),
    tolerance 10 %, scale-down only after the recommendation has stayed lower for 30 s."""
    target, tol, window = 0.60, 0.10, 30
    current = obs.ready + obs.starting
    ratio = obs.cpu / target
    desired = current if abs(ratio - 1) <= tol else math.ceil(current * ratio)
    hist = mem.setdefault("recs", [])
    hist.append((obs.t, desired))
    mem["recs"] = hist = [(t, d) for t, d in hist if obs.t - t <= window]
    if desired < current:
        desired = max(d for _, d in hist)
    return desired


def policy_queue(obs: Obs, mem: dict) -> int:
    """Estimate demand from queue growth; reserve startup capacity and delay scale-down.

    No knowledge of the traffic seed, future arrivals or simulation duration is used.
    Arrival estimates assume a nonempty queue keeps ready workers busy. Empty-queue
    observations use running work as a conservative demand proxy (not a CPU metric).
    """
    capacity = max(float(obs.capacity), 1e-6)
    current = obs.ready + obs.starting
    previous_t = mem.get("t", obs.t)
    previous_q = mem.get("waiting", obs.waiting)
    dt = max(1.0, obs.t - previous_t)
    if obs.waiting > 0 and previous_q > 0:
        arrivals = max(0.0, obs.ready * capacity + (obs.waiting - previous_q) / dt)
    else:
        arrivals = max(0.0, float(obs.running) + (obs.waiting - previous_q) / dt)
    # React quickly to increasing demand, but avoid interpreting a single quiet
    # observation as the end of a burst.
    old_rate = mem.get("rate", arrivals)
    rate = 0.7 * arrivals + 0.3 * old_rate
    horizon = max(float(DECIDE_EVERY), float(obs.cold_s))
    desired = math.ceil((rate + obs.waiting / horizon) / (0.85 * capacity))
    desired = max(MIN_WORKERS, min(MAX_WORKERS, desired))
    mem.update(t=obs.t, waiting=obs.waiting, rate=rate)

    if desired >= current:
        mem.pop("low_since", None)
        return desired
    # Starting workers already count towards the desired total, but not towards
    # ready service capacity. Let them finish rather than cancel/restart them.
    if obs.starting or obs.waiting:
        mem.pop("low_since", None)
        return current
    low_since = mem.setdefault("low_since", obs.t)
    if obs.t - low_since < max(15.0, float(obs.cold_s)):
        return current
    mem["low_since"] = obs.t
    return max(desired, current - 1)


POLICIES = {"cpu": policy_cpu, "queue": policy_queue}
