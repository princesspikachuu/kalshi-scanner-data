"""Offline provider-page allocation churn; no network, database or trading I/O."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import gc
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import threading
import time
import zlib

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))


def child(workers,rounds):
    from services.paper_demo.allocator_metrics import allocation_metrics
    import resource
    payload=json.dumps({'markets':[dict(ticker=f'SERIES-EVENT-{i}',event_ticker=f'EVENT-{i//10}',
        status='active',yes_bid_dollars='0.8000',no_bid_dollars='0.1800',
        close_time='2026-12-01T00:00:00Z',description='synthetic public market metadata '*4)
        for i in range(3000)]},separators=(',',':')).encode()
    expected=hashlib.sha256(payload).hexdigest()
    barrier=threading.Barrier(workers)
    def work(_):
        try:
            for _ in range(rounds):
                data=json.loads(payload)
                barrier.wait(timeout=30)
                encoded=json.dumps(data,separators=(',',':')).encode()
                packed=zlib.compress(encoded,3)
                if hashlib.sha256(zlib.decompress(packed)).hexdigest()!=expected:
                    raise AssertionError('source data changed')
                del data,encoded,packed
                barrier.wait(timeout=30)
            return rounds
        except BaseException:
            barrier.abort()
            raise
    wall=time.monotonic();cpu=time.process_time()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        completed=sum(pool.map(work,range(workers)))
        gc.collect()  # Only the offline experiment; production never forces GC.
        sample=allocation_metrics()
        rss=int(Path('/proc/self/statm').read_text().split()[1])*os.sysconf('SC_PAGE_SIZE')
    return dict(arena_max=os.environ.get('MALLOC_ARENA_MAX','default'),workers=workers,
        rounds=rounds,pages=completed,markets_per_page=3000,payload_bytes=len(payload),
        sha256=expected,wall_seconds=time.monotonic()-wall,cpu_seconds=time.process_time()-cpu,
        rss_bytes=rss,peak_rss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*1024,
        allocations=sample)


def compare(workers=16,rounds=4):
    results=[]
    for limit in (None,'2'):
        env=dict(os.environ)
        env.pop('MALLOC_ARENA_MAX',None)
        if limit:env['MALLOC_ARENA_MAX']=limit
        result=subprocess.run([sys.executable,str(Path(__file__).resolve()),'--child',
            '--workers',str(workers),'--rounds',str(rounds)],cwd=ROOT,env=env,
            capture_output=True,text=True,timeout=120,check=True)
        results.append(json.loads(result.stdout))
    return results


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--child',action='store_true')
    parser.add_argument('--workers',type=int,default=16)
    parser.add_argument('--rounds',type=int,default=4)
    args=parser.parse_args()
    if not 1<=args.workers<=32 or not 1<=args.rounds<=20:
        parser.error('workers must be 1–32 and rounds 1–20')
    print(json.dumps(child(args.workers,args.rounds) if args.child else compare(args.workers,args.rounds)))
