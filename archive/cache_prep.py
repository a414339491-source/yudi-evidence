"""Best-effort per-file page-cache eviction + residency evidence.

Read-only: posix_fadvise(POSIX_FADV_DONTNEED) on one file, mincore()
residency counts before/after via a libc mmap of the file. Does not
read file content, does not touch the frozen verifier.
"""
import ctypes, os, sys

libc = ctypes.CDLL('libc.so.6', use_errno=True)
POSIX_FADV_DONTNEED = 4
PAGE = 4096
PROT_READ = 1
MAP_PRIVATE = 2
MAP_FAILED = ctypes.c_void_p(-1).value

libc.mmap.restype = ctypes.c_void_p
libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_int,
                      ctypes.c_int, ctypes.c_int, ctypes.c_int64]
libc.mincore.argtypes = [ctypes.c_void_p, ctypes.c_size_t, ctypes.c_void_p]
libc.posix_fadvise.argtypes = [ctypes.c_int, ctypes.c_int64, ctypes.c_int64, ctypes.c_int]

def residency(addr, size, npages):
    vec = (ctypes.c_ubyte * npages)()
    if libc.mincore(ctypes.c_void_p(addr), ctypes.c_size_t(size),
                    ctypes.addressof(vec)) != 0:
        raise OSError(ctypes.get_errno(), 'mincore failed')
    return sum(b & 1 for b in vec)

def main(path):
    fd = os.open(path, os.O_RDONLY)
    try:
        size = os.fstat(fd).st_size
        npages = (size + PAGE - 1) // PAGE
        addr = libc.mmap(None, size, PROT_READ, MAP_PRIVATE, fd, 0)
        if addr == MAP_FAILED or addr is None:
            raise OSError(ctypes.get_errno(), 'mmap failed')
        try:
            before = residency(addr, size, npages)
            ret = libc.posix_fadvise(fd, 0, 0, POSIX_FADV_DONTNEED)
            after = residency(addr, size, npages)
        finally:
            libc.munmap(ctypes.c_void_p(addr), ctypes.c_size_t(size))
    finally:
        os.close(fd)
    print(f'pages_total={npages} resident_before={before} resident_after={after} fadvise_ret={ret}')

if __name__ == '__main__':
    main(sys.argv[1])
