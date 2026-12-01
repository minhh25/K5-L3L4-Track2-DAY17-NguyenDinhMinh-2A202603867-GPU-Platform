"""Additional checks on stable sharding and policies on independent synthetic seeds."""
from pathlib import Path
import json
import os
import subprocess
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from lab.s2.distdata import parcels
from lab.s2.shard import shard_key, shard_of
from lab.s2.policy import policy_cpu, policy_queue, MIN_WORKERS, MAX_WORKERS
from lab.s2.sim import replay

ROOT=Path(__file__).resolve().parents[2]

def main():
    shard_checks=[]
    for seed in [101,202,303]:
        ids=parcels(seed)
        for n in [1,2,4,8]:
            counts=[0]*n
            for p in ids:
                counts[shard_of(shard_key(p),n)]+=1
            imbalance=max(counts)/(len(ids)/n)
            assert sum(counts)==len(ids) and imbalance<=1.25
            shard_checks.append({'seed':seed,'workers':n,'counts':counts,'imbalance':imbalance})
    probe='from lab.s2.shard import shard_key,shard_of; print(shard_of(shard_key("HCM-0042-0000137"),4))'
    probes=[subprocess.check_output([sys.executable,'-c',probe],cwd=ROOT,
                env=os.environ|{'PYTHONHASHSEED':str(s)},text=True).strip() for s in [1,2,99]]
    assert len(set(probes))==1
    policies=[]
    for seed in [101,202,303]:
        for cold in [10,25,40]:
            a=replay(policy_cpu,seed,cold); b=replay(policy_queue,seed,cold)
            assert a['served']==b['served']
            assert all(MIN_WORKERS<=r['ready']+r['starting']<=MAX_WORKERS for r in b['timeline'])
            assert b['cost']<a['cost']
            policies.append({'seed':seed,'cold_s':cold,'cpu_cost':a['cost'],'queue_cost':b['cost'],
                             'cpu_p95_wait_s':a['p95_wait_s'],'queue_p95_wait_s':b['p95_wait_s'],
                             'served':b['served']})
    result={'shard_checks':shard_checks,'hash_seed_outputs':probes,'policy_checks':policies,
            'note':'Additional synthetic seeds, not official hidden tests; cold-start sweeps do not guarantee SLO.'}
    (ROOT/'results/s2/validation.json').write_text(json.dumps(result,indent=2)+'\n')
    print(f'PASS: {len(shard_checks)} shard distributions, cross-process hash stability, {len(policies)} policy replays')

if __name__=='__main__':
    main()
