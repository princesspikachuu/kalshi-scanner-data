"""Allocator diagnostics distinguish active allocations from freed arena space."""
import gc
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
from services.paper_demo.allocator_metrics import allocation_metrics,libc_allocations


class AllocationMetrics(unittest.TestCase):
    def test_python_live_object_growth_and_release_are_visible_without_forcing_collection(self):
        baseline=allocation_metrics()
        rows=[bytearray(100) for _ in range(20000)]
        live=allocation_metrics()
        del rows
        released=allocation_metrics()
        self.assertGreater(live['python_blocks']-baseline['python_blocks'],15000)
        self.assertGreater(live['python_blocks']-released['python_blocks'],15000)
        self.assertEqual(len(released['gc_counts']),3)

    @unittest.skipUnless(sys.platform.startswith('linux'),'glibc hosted runtime required')
    def test_provider_thread_allocations_are_included_and_native_buffer_is_released(self):
        if libc_allocations() is None:
            self.skipTest('GNU allocator unavailable')
        with ThreadPoolExecutor(max_workers=1) as pool:
            baseline=libc_allocations()
            allocations=pool.submit(lambda:[bytearray(4096) for _ in range(12000)]).result()
            live=libc_allocations()
            self.assertGreaterEqual(live['heaps'],baseline['heaps'])
            used=lambda row:row['system_bytes']-row['free_chunk_bytes']+row['mmap_bytes']
            self.assertGreater(used(live)-used(baseline),40*1024*1024)
            del allocations
            pool.submit(lambda:None).result()  # Release the allocator task's Future too.
            gc.collect()
            released=libc_allocations()
            self.assertGreater(used(live)-used(released),40*1024*1024)
            # Repeated snapshots release their own native XML buffer.
            for _ in range(100):
                self.assertIsNotNone(libc_allocations())
            self.assertLess(used(libc_allocations())-used(released),2*1024*1024)
