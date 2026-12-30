# S282 Aux Tender for Derail Valley

A water-only auxiliary tender for the S282, as a rolling stock mod for Derail Valley. Couple it behind the main tender, or any other steam engine that carries water, and it keeps that engine's tank topped up.

![The aux tender behind a stock S282 tender, offline render](images/aux-tender.jpg)

- 41,000 litres of water, spawns full. 22 t empty, 63 t full
- Same size as the stock S282 tender, with a flat railed deck and one working hatch
- Red and white float gauge that sinks from 2 m to its black line as the water goes down
- Worn oak beam at the front instead of buffers, coupled 20 cm closer than normal
- Can be bought as a work train in career
- Feed pipes that show only while it is feeding
- Working rear lamp, which takes over from the main tender's

## Install

1. Install these first:
   - [Unity Mod Manager](https://www.nexusmods.com/site/mods/21) 0.27.3 or newer
   - [Custom Car Loader](https://www.nexusmods.com/derailvalley/mods/324) 3.1.12 or newer
2. Download `S282_AuxTender_0.5.0.zip` from [Releases](https://github.com/james-taplin/dv-s282-aux-tender/releases/latest).
3. Close the game. Open Unity Mod Manager, choose Derail Valley, and drop the ZIP on the **Mods** tab.

By hand: copy the `S282_AuxTender` folder from the ZIP into `Derail Valley\Mods`.

Two optional mods add to it:

- **DV Car Changer**: a No Railings option, and S282 tender lamp options such as triple lamps. Options that replace the tender's body, hatch, water or coal are not offered.
- **Skin Manager**: every skin made for the S282 tender can be used on the aux tender.

## Using it

1. In career, buy it once for $15,000 in the comms radio's **CCL Work Trains** mode, then summon it free like the game's other work trains. In the sandbox you can also just spawn it.
2. Couple it with the **oak beam towards the engine**. Turned round, it is just a wagon.
3. Join the air hose. The main tender's rear lights go out and the aux tender's lamp follows the engine's rear light switch.
4. It tops up the vehicle in front at 50 litres a second. The front must be coupled to the back of a tender or the bunker end of a tank engine. Nothing passes through a chimney end.
5. Refill it through the hatch at a water tower, or at a service station.

Good to know:

- The lamp also goes out when a wagon's air hose is joined behind it.
- With the game's automatic headlights on, the rear lamp does not come on by itself in reverse. The light switch still works.
- Two aux tenders work in a row, but as a work train you own one: summoning it again moves it to you, with the water it has left.

## Status

0.4.0 fixed a fault that broke every earlier version: the game gave up on the tender half way through spawning it, so it had no walkable colliders, no hatch lid and no working water. If you have 0.3.0, please update. Tenders spawned with an older version should be deleted and spawned again.

0.5.0 passes its offline checks but has not been tested in the game yet. Reports are welcome in [Issues](https://github.com/james-taplin/dv-s282-aux-tender/issues).

## Building from source

See [START HERE.md](START%20HERE.md). You need Unity 2019.4.40f1, the .NET SDK, Git Bash, Python and your own copy of the game with Custom Car Loader, DV Car Changer and Skin Manager. No game files are in this repository: the build takes the stock tender from your installation.

## Credits

The body is reshaped from Derail Valley's own S282 tender by Altfuture, and its materials come from the installed game. Built with [Custom Car Loader](https://github.com/derail-valley-modding/custom-car-loader).
