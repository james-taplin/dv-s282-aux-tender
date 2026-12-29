# S282 Aux Tender: start here

A water-only auxiliary tender for the S282, as a Custom Car Loader car with a small
companion DLL. Published at https://github.com/james-taplin/dv-s282-aux-tender; `README.md` is the page players see.

| | |
| --- | --- |
| Build everything, check it, zip it | `bash build.sh` (about 30 s) → `build/S282_AuxTender` and `build/S282_AuxTender_<version>.zip` |
| Install | copy that folder into the game's `Mods` folder, with the game closed |
| Shapes, beam, pipes, deck | `tools/model.py` |
| Car, lamp, hatch, couplers | `UnityProject/Assets/Editor/AuxTenderBuild.cs` |
| Water feed, pipes, lamp options | `src/AuxTender.cs` (about 100 lines, one patch) |
| Pictures without the game | `tools/preview.py alone / coupled / close / lods 1` → `work/render` |
| Bundle checks | `tools/check.py build/S282_AuxTender` |

On a fresh clone: put `PY="path to a Python with UnityPy, numpy and Pillow"` in `local.env`, import the Car Creator kit 3.1.11 into `UnityProject/Assets/CarCreator`, then run
`tools/extract.py` once to copy the stock tender out of your own game into `work/stock`
(and the `SleeperNew` texture to `work/stock/SleeperNew_d.png`, for previews only).

## What it does

- Stock S282 tender size, flat plated deck, railings all round. 41,000 L of water, 22 t empty, 63 t full.
- One working hatch, one filling point. Refills at any station that serves tenders.
- Oak beam in place of front buffers. The front couples 20 cm closer than normal, and the other
  car's buffers rest on the beam about 7 cm squashed.
- Couples to anything. Coupled beam-first to the back of any tender, or the bunker end of any tank engine, it tops
  that vehicle's water up at 50 L/s. A chimney end is never fed (by design). The two pipes show only while feeding.
- Float gauge: a red and white rod, 2 m out of the deck when full, down to its black line when empty. Entirely stock
  Car Loader parts (`IndicatorSliderProxy` + `IndicatorPortReaderProxy`) on the body, so it shows at any distance.
- The lamp follows the lights of the car ahead, and lamps go out at any end whose air hose is joined, so the main
  tender's rear lights go dark. That is Car Loader's own `NoCableHeadlightsController`. A wagon hosed on behind darkens
  the aux's lamp too.
- Car Changer: the S282 tender's options are offered here too, except any that replace the body, hatch, water or
  coal. That rules out Cruzer's Euro Tender.

## Things worth knowing

- **Direction matters.** The beam end must face the engine. Turned round it is just a wagon.
- **Stock parts first.** The script holds only what has no stock part: water transfer, showing the pipes, offering the
  lamps. 0.3.0 removed three patches and the lamp and beam code the game or Car Loader already covered.
- The beam has no collider of its own for other cars: the game puts a solid buffer block behind every coupler and drops
  it once the chain is tight. The squash is stock too, set by the front anchors' reach: right when tight, a few cm out
  otherwise.
- With the game's automatic headlights on, the engine sees a hose behind its tender and leaves the rear lights off, as
  for any train. Turning the switch by hand works.
- The tank's collision block stops .35 m short of the front coupler, the stock distance. The Shay's front needs it.
  `tools/survey` measures every installed vehicle's ends against ours.
- Car Loader's `ResourceSharerController` was considered for the water: it only balances levels, and it would feed
  chimney ends too.
- Names in the prefab copy the stock `LocoS282B`; Car Changer finds parts by those paths. Do not tidy them.
- `Buffer_RL` holds the right-hand head: the rear rig faces backwards, and Car Loader pairs them by name.
- Lengths live in `tools/model.py`.
- The bundle in the release zip contains shapes derived from the game's own tender. The repository itself holds no game files.

## State, 29 December 2026 (0.3.0)

Built, checked offline (31 checks; 261 other vehicle models measured for coupling clearance), installed. 0.1.0 and 0.2.0 have loaded in the game without errors;
**0.3.0 has not been run yet.** See `docs/TESTING.md`.
