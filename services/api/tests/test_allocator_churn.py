"""Same provider-page workload under two startup arena policies, in isolated children."""
import json
import sys
import unittest
from services.paper_demo.allocator_metrics import libc_allocations
from tools.profile_worker_allocator import compare


@unittest.skipUnless(sys.platform.startswith('linux'),'GNU allocator subprocesses require Linux')
class AllocatorChurn(unittest.TestCase):
    def test_arena_policy_preserves_all_pages_and_reports_measured_resource_tradeoff(self):
        if libc_allocations() is None:
            self.skipTest('GNU allocator unavailable')
        default,bounded=compare()
        self.assertEqual(default['sha256'],bounded['sha256'])
        self.assertEqual(default['pages'],64)
        self.assertEqual(bounded['pages'],64)
        self.assertEqual(bounded['markets_per_page'],3000)
        self.assertLessEqual(bounded['allocations']['libc']['heaps'],2)
        # Print observations; do not turn noisy shared-runner timing into a gate.
        print(json.dumps(dict(event='allocator_churn_comparison',default=default,bounded=bounded)))
