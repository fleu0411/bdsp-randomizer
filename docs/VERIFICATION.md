# ExeFS patch verification (Brilliant Diamond 1.0.0, build F87FC6075104EC4D9642A4AA6BB22216)

RVA = offset inside the decompressed .text. **IPS32 offset = RVA + 0x100** (Ryujinx `ApplyNsoPatches` uses protectedOffset 0x100 = NSO header).
Every patch checks the original bytes first and refuses to run on any other build.

| Patch | RVA | Original | Patched |
|---|---|---|---|
| 60 FPS (Sequencer.Awake -> Application.set_targetFrameRate) | 0x1A662B8 | `mov w0,#30` | `mov w0,#60` |
| 60 FPS vSync (NVN present-interval setup, reads quality vSyncCount) | 0x6033EC | `ldr w8,[x8,#0x68]` | `mov w8,#1` |
| 60 FPS vSync (NVN present-interval re-apply on quality change) | 0x5F40C8 | `ldr w9,[x8,#0x68]` | `mov w9,#1` |
| 60 FPS vSync (QualitySettings.get_vSyncCount, read by UIManager.Fps = 60/vSyncCount) | 0xDC627C | `ldr w0,[x8,#0x68]` | `mov w0,#1` |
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

## 60 FPS root cause (v0.1.1)
`Application.set_targetFrameRate` is called once (Sequencer.Awake, 30). On Switch, Unity ignores targetFrameRate while
`QualitySettings.vSyncCount` > 0 and presents every vSyncCount-th vsync. BDSP's vSyncCount is 2 (managed
`QualitySettings.set_vSyncCount` is stripped; no game code calls it), so the game stayed at 30 FPS.
The NVN graphics device reads the quality level's vSyncCount (+0x68 of the 0xA8-byte level) in two places and passes
max(count,1) to `nvnWindowSetPresentInterval`: setup at 0x6033EC (`ldr w8`) and the device update at 0x5F40C8 (`ldr w9`,
only when its dirty flag is set). Both loads are replaced by a constant 1. The community BDSP 60 FPS ExeFS patch
(StevensND, build 2D369D99...) does the same single-instruction change (`mov w8,#1`).
`QualitySettings.get_vSyncCount` (0xDC627C) is also forced to 1 so `UIManager.Fps()` returns 60 instead of 30 for the
Pokemon/character model viewers that scale by it.

## Starters
Lake Verity: `d27r0101_common_03` runs `_FIRST_POKE_SELECT_PROC` (Demo_Gosanke briefcase), then
`_FIRST_POKE_NO_GET` -> `PlayerWork.get_defaultPokeNo` -> `_ADD_POKEMON` (work value), so the received Pokemon comes from
the patched get_defaultPokeNo sites. The briefcase models are built in `Demo_Gosanke.<Enter>d__12.MoveNext` from the three
patched immediates. Player 1 confirmed in game (v0.1.0) that both the models and the received Pokemon are randomized.
The selection/confirm prompt text is NOT derived from species: `Demo_Gosanke.<SelectPoke>` draws `DemoBase.Messages[0..1]`
and `<PokeConfirm>` draws `Messages[cursor+2]`; those MsgWindowParam entries (serialized on the demo asset)
point at fixed message-file labels whose text spells out Turtwig/Chimchar/Piplup. Fixing that text needs the message
bundle (not part of the current inputs), not an ExeFS immediate.
`d27r0101_common_03` also compares the starter species to 387/390/393 to hide the two leftover balls in the bag
(`d27r0101_bagball_vanish_*`); with randomized starters none match, so the leftover balls may stay visible (cosmetic).

## Game Speed (v0.1.2)
UnityEngine.Time in BDSP 1.0.0 has only getters (set_timeScale is stripped from the managed API and the icall
UnityEngine.Time::set_timeScale -> TimeManager::SetTimeScale 0x5E3A74 is only reached from its icall wrapper), so the game
never changes m_TimeScale. The native icalls are: get_deltaTime 0xE027E0 (ldr s0,[TimeManager,#0xa8], the scaled delta),
get_timeScale 0xE029B0 (ldr s0,[TimeManager,#0xfc]). TimeManager::Reset (0x5E33E0) stores 1.0 at +0xfc.

TimeManager::Update (0x5E366C) and DoFixedUpdate (0x5E3890) read m_TimeScale at five places; each ldr sN,[xM,#0xfc] is
replaced by b stub, and the stub (in the unused EvCmdBoardMake, at 0x1AFC400 + 24*k, after the wild-encounter cave which
ends at 0x1AFC210) re-executes the load, builds the float speed in s16 (unused in these functions), multiplies, and branches
back. So scaled deltaTime and the fixed-step advance run speed times faster, from the first frame, and a 0.0 timeScale
(pause) would stay 0.0. m_TimeScale itself is left untouched.

| Site | Original | Patched |
|---|---|---|
| 0x5E36D4 TimeManager::Update | ldr s3,[x19,#0xfc] | b 0x1AFC400 |
| 0x5E37B4 TimeManager::Update | ldr s2,[x19,#0xfc] | b 0x1AFC418 |
| 0x5E37E8 TimeManager::Update | ldr s2,[x19,#0xfc] | b 0x1AFC430 |
| 0x5E3800 TimeManager::Update | ldr s4,[x19,#0xfc] | b 0x1AFC448 |
| 0x5E38D4 TimeManager::DoFixedUpdate | ldr s2,[x0,#0xfc] | b 0x1AFC460 |

Stub: ldr sN,[xM,#0xfc]; mov w16,#lo; movk w16,#hi,lsl #16; fmov s16,w16; fmul sN,sN,s16; b site+4.
Music: BDSP plays music through Wwise, which is mixed on the audio device clock and does not read Unity's deltaTime, so
BGM keeps normal speed and pitch. Not yet confirmed on hardware/emulator by the user.

## Briefcase starter names (v0.1.2)
The Lake Verity confirm prompts are message labels in english_dp_scenario1 inside
romfs/Data/StreamingAssets/AssetAssistant/Message/english:
8-EV_POKESELECT_02 "Will you choose the Tiny Leaf Pokemon, Turtwig?", _03 "... Chimp Pokemon, Chimchar?",
_04 "... Penguin Pokemon, Piplup?". When starters are randomized and the bundle is present, the species word becomes the
new starter's name and the category word becomes "Pokemon" (e.g. "Will you choose the Pokemon, Meganium?"). If the bundle
is not in the input folder, this step is skipped.

## Briefcase preview size
Demo_Gosanke.<Enter>d__12.MoveNext spawns the three models through DemoBase.LoadPokeAsset; neither it nor
Demo_Gosanke.ShowPokeView / PokeRenderViewer.ShowPokeView applies a per-species scale. The models keep their prefab
scale and the preview is a fixed camera rendered to a RenderTexture shown in the bubble, so large species overflow it.
Normalizing would need per-species scale data or the preview prefab/camera assets, which are not part of the inputs.
