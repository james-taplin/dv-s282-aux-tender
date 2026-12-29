# S282 Aux Tender: start here

A water-only auxiliary tender for the S282, as a Custom Car Loader car with a small
companion DLL. Local repository only: nothing here has been pushed or published.

| | |
| --- | --- |
| Build everything and check it | `bash build.sh` (about 20 s) → `build/S282_AuxTender` |
| Install | copy that folder into the game's `Mods` folder, with the game closed |
| Shapes, beam, pipes, deck | `tools/model.py` |
| Car, lamp, hatch, couplers | `UnityProject/Assets/Editor/AuxTenderBuild.cs` |
| Water feed, lights, buffers | `src/AuxTender.cs` |
| Pictures without the game | `tools/preview.py alone / coupled / close / lods 1` → `work/render` |
| Bundle checks | `tools/check.py build/S282_AuxTender` |

On a fresh clone: import the Car Creator kit 3.1.11 into `UnityProject/Assets/CarCreator`, then run
`tools/extract.py` once to copy the stock tender out of your own game into `work/stock`
(and the `SleeperNew` texture to `work/stock/SleeperNew_d.png`, for previews only).

## What it does

- Stock S282 tender size, flat plated deck, railings all round. 41,000 L of water, 22 t empty, 63 t full.
- One working hatch, one filling point. Refills at any station that serves tenders.
- Oak beam in place of front buffers. The front couples 20 cm closer than normal, and the other
  car's buffers rest on the beam about 7 cm squashed.
- Couples to anything. Coupled beam-first to the back of any tender, or the bunker end of any tank engine, it tops
  that vehicle's water up at 50 L/s. A chimney end is never fed (James's decision). The two pipes show only while feeding.
- Float gauge: a red and white rod, 2 m out of the deck when full, down to its black line when empty. Entirely stock
  Car Loader parts (`IndicatorSliderProxy` + `IndicatorPortReaderProxy`) on the body, so it shows at any distance.
- The lamp follows the rear light switch of the car ahead, and that car's own rear lights go out.
  Several aux tenders in a row work: only the last one is lit.
- Car Changer: the S282 tender's options are offered here too, except any that replace the body, hatch, water or
  coal. That rules out Cruzer's Euro Tender.

## Things worth knowing

- **Direction matters.** The beam end must face the engine. Turned round it is just a wagon.
- The beam is solid until the chain is tight, then its collision goes off, as the game does with its own buffers.
- The tank's collision block stops .35 m short of the front coupler, the stock distance. The Shay's front needs it.
  `tools/survey` measures every installed vehicle's ends against ours.
- Car Loader's `ResourceSharerController` was considered for the water: it only balances levels, and it would feed
  chimney ends too.
- Names in the prefab copy the stock `LocoS282B`; Car Changer finds parts by those paths. Do not tidy them.
- The beam collider has a gap in the middle on purpose. The game finds the next car with a ray from the
  coupler; a solid beam would make the tender find itself.
- `Buffer_RL` holds the right-hand head: the rear rig faces backwards, and Car Loader pairs them by name.
- Lengths live in `tools/model.py`; `BeamFace` in `src/AuxTender.cs` must match the build log's "beam … ahead".
- The bundle contains shapes derived from the game's own tender. Settle that before any public release.

## State, 29 December 2026 (0.2.0)

Built, checked offline (32 checks; 261 other vehicle models measured for coupling clearance), installed. 0.1.0 has been loaded in the game;
**0.2.0 has not been run yet.** See `docs/TESTING.md`.
