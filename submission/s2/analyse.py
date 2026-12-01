"""Fit an effective Amdahl fraction from the unchanged measured scaling JSON."""
from pathlib import Path
import json
import numpy as np

ROOT = Path(__file__).resolve().parents[2]

def main():
    source = ROOT / 'results/s2/scale_w1_processes.json'
    raw = json.loads(source.read_text())
    seconds = {int(n): float(t) for n, t in raw['seconds'].items()}
    ns = np.array(sorted(seconds), dtype=float)
    measured = np.array([seconds[1] / seconds[int(n)] for n in ns])
    candidates = np.linspace(0.0, 1.0, 100001)
    fitted = 1.0 / (candidates[:, None] + (1.0-candidates[:, None])/ns)
    errors = np.mean((fitted-measured)**2, axis=1)
    best = int(np.argmin(errors)); s = float(candidates[best])
    result = {
        'source': 'results/s2/scale_w1_processes.json',
        'method': 'bounded least squares on speed-up, grid 0..1 step 0.00001',
        's_effective': s, 'rmse_speedup': float(np.sqrt(errors[best])),
        'asymptotic_speedup_model': 1/s if s else None,
        'points': [{'n': int(n), 'seconds': seconds[int(n)], 'speedup': float(y),
                    'efficiency': float(y/n), 'fitted_speedup': float(f)}
                   for n,y,f in zip(ns, measured, fitted[best])],
        'limitation': 'Effective fraction includes spawn, scheduling and IPC; one run per n, not a pure algorithmic serial fraction.'
    }
    output=ROOT/'results/s2/amdahl_fit.json'
    output.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))

if __name__ == '__main__':
    main()
