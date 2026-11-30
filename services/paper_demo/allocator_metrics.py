"""Read-only allocation totals; no heap traversal, collection, trimming or tuning."""
import ctypes
from functools import lru_cache
import gc
import sys
import time
from xml.etree import ElementTree


@lru_cache(maxsize=1)
def _libc():
    if not sys.platform.startswith('linux'):
        return None
    try:
        lib=ctypes.CDLL(None)
        # GNU malloc_info includes all arenas; mallinfo2 omits secondary arenas.
        lib.gnu_get_libc_version
        lib.open_memstream.argtypes=[ctypes.POINTER(ctypes.c_void_p),ctypes.POINTER(ctypes.c_size_t)]
        lib.open_memstream.restype=ctypes.c_void_p
        lib.malloc_info.argtypes=[ctypes.c_int,ctypes.c_void_p]
        lib.malloc_info.restype=ctypes.c_int
        lib.fclose.argtypes=[ctypes.c_void_p]
        lib.fclose.restype=ctypes.c_int
        lib.free.argtypes=[ctypes.c_void_p]
        lib.free.restype=None
        return lib
    except (AttributeError,OSError):
        return None


def libc_allocations():
    lib=_libc()
    if lib is None:
        return None
    buffer=ctypes.c_void_p();size=ctypes.c_size_t();stream=None
    try:
        stream=lib.open_memstream(ctypes.byref(buffer),ctypes.byref(size))
        if not stream:
            return None
        result=lib.malloc_info(0,stream)
        closed=lib.fclose(stream);stream=None
        if result or closed or not buffer.value or not 0<size.value<=1048576:
            return None
        root=ElementTree.fromstring(ctypes.string_at(buffer,size.value))
        if root.tag!='malloc' or root.get('version')!='1':
            return None
        # Root totals already include every heap. Never sum their nested copies.
        totals={row.get('type'):int(row.get('size')) for row in root.findall('total')}
        system={row.get('type'):int(row.get('size')) for row in root.findall('system')}
        return dict(heaps=len(root.findall('heap')),system_bytes=system['current'],
            free_chunk_bytes=totals.get('fast',0)+totals.get('rest',0),
            mmap_bytes=totals.get('mmap',0))
    except (OSError,ValueError,TypeError,KeyError,ElementTree.ParseError):
        return None
    finally:
        if stream:
            lib.fclose(stream)
        if buffer.value:
            lib.free(buffer)


def allocation_metrics():
    started=time.monotonic()
    libc=libc_allocations()
    return dict(python_blocks=sys.getallocatedblocks(),gc_counts=list(gc.get_count()),
        libc=libc,sample_ms=(time.monotonic()-started)*1000)
