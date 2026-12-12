# ExeFS patch verification (Brilliant Diamond 1.3.0, build F87FC6075104EC4D9642A4AA6BB22216)

RVA = offset inside the decompressed .text. **IPS32 offset = RVA + 0x100** (Ryujinx `ApplyNsoPatches` uses protectedOffset 0x100 = NSO header).
Every patch checks the original bytes first and refuses to run on any other build.

| Patch | RVA | Original | Patched |
|---|---|---|---|
| 60 FPS (Sequencer.Awake -> Application.set_targetFrameRate) | 0x1A662B8 | `mov w0,#30` | `mov w0,#60` |
| Shiny odds (CalcTool.IsRareColor) | 0x26A8DB8 | `cmp w8,#16` | `cmp w8,#64/128/256/655` (1/1024, 1/512, 1/256, 1/100) |
| Affection off (MainModule.IsFriendshipActive) | 0x239AC70 | `str x21,[sp,#-0x30]!; stp x20,x19,...` | `mov w0,#0; ret` |
| Starters (PlayerWork.get_defaultPokeNo / get_rivalPokeNo / get_supportPokeNo, Demo_Gosanke.MoveNext) | 0x1BBBC78 0x1BBC088 0x1BBC23C 0x1FF51D4 (387) / 0x1BBBD04 0x1BBBFF8 0x1BBC1F8 0x1FF51F4 (390) / 0x1BBBD08 0x1BBC084 0x1BBC238 0x1FF5228 (393) | `movz wN,#387/390/393` | same register, new species |
| True-random wilds hook (FieldEncount.EncountParamSet) | 0x1E82840 | `str x23,[sp,#-0x40]!` | `b cave+8` |
| True-random wilds hook (FieldEncount.EncountParamSetRare) | 0x1E85DB0 | `str x23,[sp,#-0x40]!` | `b cave+16` |
| Code cave (EvDataManager.EvCmdBoardMake, 1360 B, no direct callers, opcode 86 used by 0 scripts) | 0x1AFC140 | function prologue | cave (below) |

Both hooked functions take `w0=MonsNo, w1=level, w2=client, x3, x4, x5=ref EncountResult`; `w0` is only copied to w21 after the prologue, so replacing w0 before the original first instruction is safe. The cave only writes w0 and scratch x9-x15/x17 (caller-saved per AAPCS64), then executes the displaced `str x23,[sp,#-0x40]!` and branches back to entry+4.

Cave (seeded from `cntpct_el0`, readable at EL0 on Switch; emulated by Ryujinx ARMeilleure and LightningJit):

```
1afc140 mov w0, #1 ; ret                 ; harmless if opcode 86 were ever dispatched
1afc148 adr x17, #0x1afc158 ; b #0x1afc168   ; stub A (EncountParamSet)
1afc150 adr x17, #0x1afc160 ; b #0x1afc168   ; stub B (EncountParamSetRare)
1afc158 str x23, [sp, #-0x40]! ; b #0x1e82844
1afc160 str x23, [sp, #-0x40]! ; b #0x1e85db4
1afc168 mrs x9, cntpct_el0
        eor x9, x9, x9, lsr #17
        ldr x10, #0x1afc1c8              ; LCG multiplier 0x5851F42D4C957F2D
        mov w13, w0 ; mov w12, #0x40     ; keep original species, 64 tries
loop:   mul x9, x9, x10 ; add x9, x9, #1
        lsr x11, x9, #0x20
        mov w14, #N ; udiv w15, w11, w14 ; msub w11, w15, w14, w11 ; add w11, w11, #1
        adr x14, #0x1afc1d0              ; 64-byte species bitmask
        lsr w15, w11, #3 ; ldrb w15, [x14, w15, uxtw]
        ubfx w14, w11, #0, #3 ; lsr w15, w15, w14
        tbnz w15, #0, ok
        subs w12, w12, #1 ; b.ne loop
        mov w0, w13 ; br x17             ; fallback: original species
ok:     mov w0, w11 ; br x17
```

Tests: `tests/test_reference.py::test_patches_disassemble` applies the generated IPS to the decompressed main and disassembles every patched byte with Capstone; `tests/test_emulate.py` executes the hooked entry points in the Unicorn AArch64 emulator and checks the species stays in the allowed pool, the displaced store ran, and callee-saved registers are untouched.
