import pathlib,re,sys
D=pathlib.Path(__file__).parent; N=D/'new'
rd=lambda p:(N/p).read_text()
asm=rd('Silicon/Qualcomm/QcomPkg/PrePi/ModuleEntryPoint.S')
pi=rd('Silicon/Qualcomm/QcomPkg/PrePi/Pi.c')
mem=rd('Silicon/Qualcomm/QcomPkg/Library/MemoryInitPeiLib/MemoryInitPeiLib.c')
fdt=rd('Silicon/Qualcomm/QcomPkg/Include/Library/FdtParserLib.h')
diff=(D/'board-entry-20261211.diff').read_text()
added='\n'.join(l[1:] for l in diff.splitlines() if l.startswith('+') and not l.startswith('+++'))
checks=[
 ('no slot write/read in new code', 'FixedPcdGet64 (PcdDeviceTreeStore)' not in asm and 'FixedPcdGet64 (PcdDeviceTreeStore)' not in fdt),
 ('slotless save before x0 clear', asm.index('gYudiEntryArg0')<asm.index('mov x0, #0')),
 ('gate header absent', not list(N.rglob('YudiRuntimeEvidence.h'))),
 ('gate include+error', '#include "YudiRuntimeEvidence.h"' in pi and '#error yudi runtime evidence' in pi),
 ('order HobConstructor<MemoryPeim<HOB<DXE', pi.index('HobConstructor(')<pi.index('MemoryPeim(Uefi')<pi.index('BuildGuidDataHob')<pi.index('LoadDxeCoreFromFv')),
 ('explicit stop not ASSERT-only', 'if (EFI_ERROR (Status)) {\n    while (TRUE)' in pi),
 ('parse before GetFdt', mem.index('YudiParsePayloadRanges (gYudiEntryArg0, mYudiPayload)) {\n    return')<mem.index('Fdt = GetFdt()')),
 ('validate before publish loop', mem.index('YudiValidatePayloadRanges (')<mem.index('while (MemoryDescriptorEx->Length')),
 ('carved publish used', 'YudiAddHobCarved(MemoryDescriptorEx, Mem)' in mem),
 ('no new hex address >=0x10000000 in added lines', not [x for x in re.findall(r'0x[0-9A-Fa-f]{8,}',added) if x not in ('0xDAEE82E6','0xD00DFEED')]),
 ('GUID exact', '0xDAEE82E6, 0x8090, 0x4E72' in pi),
]
for n,ok in checks: print(('PASS' if ok else 'FAIL'),n)
print(f"{sum(o for _,o in checks)}/{len(checks)}")
sys.exit(0 if all(o for _,o in checks) else 1)
