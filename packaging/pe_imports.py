import struct, sys
def imports(path):
    d = open(path, "rb").read()
    e_lfanew = struct.unpack_from("<I", d, 0x3C)[0]
    assert d[e_lfanew:e_lfanew+4] == b"PE\0\0"
    coff = e_lfanew + 4
    nsec = struct.unpack_from("<H", d, coff+2)[0]
    opt_size = struct.unpack_from("<H", d, coff+16)[0]
    opt = coff + 20
    magic = struct.unpack_from("<H", d, opt)[0]
    dd = opt + (112 if magic == 0x20b else 96)
    imp_rva, imp_size = struct.unpack_from("<II", d, dd + 8)
    secs = []
    s = opt + opt_size
    for i in range(nsec):
        name = d[s:s+8].rstrip(b"\0").decode()
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", d, s+8)
        secs.append((vaddr, vsize, rawptr, rawsize, name))
        s += 40
    def off(rva):
        for vaddr, vsize, rawptr, rawsize, name in secs:
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                return rawptr + (rva - vaddr)
        raise ValueError(rva)
    out = []
    p = off(imp_rva)
    while True:
        ilt, ts, fc, name_rva, iat = struct.unpack_from("<IIIII", d, p)
        if name_rva == 0:
            break
        no = off(name_rva)
        end = d.index(b"\0", no)
        out.append(d[no:end].decode())
        p += 20
    return out
for f in [r"C:\ProgramData\anaconda3\DLLs\_ctypes.pyd", r"C:\ProgramData\anaconda3\python311.dll"]:
    print(f)
    print("  ", imports(f))
