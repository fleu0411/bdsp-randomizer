# New Pokemon in Brilliant Diamond 1.0.0 (proof of concept: Zekrom)

Status: experimental branch `feature/new-species`, not released.

## What the community has done
- **Luminescent Platinum 2.0** (BDSP 1.3.0 only) added a few post-493 lines (Chandelure, Tinkaton, Pikipek).
  Its team describes the order they got there in: new *forms* with new textures first, then new meshes on
  existing rigs, and finally whole new rigs. For the rigs, one modder rebuilt the model in Unity so it had the
  same asset type as BDSP's, then swapped it into an emptied BDSP model bundle, keeping every pathID. One
  wrong file crashes the game. The rest is their own engine code (ExLaunch / C++ hooks) on 1.3.0.
- **Re:Illuminated / "3.0"** (same team) is the full National Dex (through Gen 8, Gen 9 later). It is a
  multi-year team project with a rewritten backend, and its saves are not compatible with 2.0. It needs
  dedicated 3D modellers/riggers, and it is not released as a drop-in for vanilla 1.0.0.

## Why slot replacement here
True species-ID expansion needs: new PersonalTable/learnset/evolution/egg rows, every hard-coded 493
limit in `main` (save validation, Pokedex, box, HOME/trade checks, PokemonInfo lookups) patched, plus a model,
icon, cry and animation set per species. On 1.0.0 that means re-doing Lumi-scale engine work against a
different binary. Slot replacement changes RomFS data only, works with the existing randomizer and co-op
mods, and keeps saves safe. Removing the mod just turns the Pokemon back into the host species.

What the app changes (built from the player's own dump, nothing shipped):
| Data | Change |
|---|---|
| PersonalTable row of the host (default #384 Rayquaza) | Zekrom base stats 100/150/120/120/100/90, Dragon/Electric, Teravolt (TokuseiNo 164), catch rate 3, slow growth, genderless, Undiscovered, 2.9 m / 345 kg, black |
| WazaOboeTable | Zekrom's Sword/Shield level-up set; Fusion Bolt (559) and Bolt Strike (550) are in WazaTable but `isValid=0` on BDSP (no animation), so they become Wild Charge (528) and Volt Tackle (344) |
| Message `*_ss_monsname` (MONSNAME_384) | "Zekrom" (the game loads `ss_monsname` through `common_msbt`; the app looks in the English bundle and the other bundles in the same Message folder) |

## The 3D model (the real blocker)
BDSP has no Zekrom model, icon, cry or animations. Until one exists, Zekrom uses the host's model and cry.
Ripped models are copyrighted game assets: they can never be downloaded, bundled or committed. A model can
only come from the player's own dump of a game that has Zekrom (Sword/Shield with *The Crown Tundra* DLC,
or Scarlet/Violet with *The Indigo Disk*). Converting it means:
1. extracting the model and textures (Switch-format GFBMDL / TRMDL) with community tools;
2. in Blender, re-rigging and re-weighting it to BDSP's Pokemon skeleton/locator conventions, and remaking or
   retargeting the battle/field animations (BDSP uses its own animation clips);
3. building it in Unity 2019.4.27f1 into an AssetBundle that replaces the host's model bundle with identical
   pathIDs, then fixing the locator/script references, Lumi-style;
4. making the box/party icon and a cry.
Steps 2-3 are manual 3D work (days per species for an experienced rigger). They can't be automated reliably
or tested without the game running, so this proof of concept does not do them.

## Scope toward ~1,000 species
- Data-only slot swaps: any number of species, but each one costs an existing 1-493 species slot and
  looks like its host. Realistically a handful of "favourites" in legendary or unused slots.
- Real new species with models: needs the 1.0.0 engine expansion above plus manual model work per species.
  That is Re:Illuminated territory (a team, years). Not achievable as a one-click tool.
