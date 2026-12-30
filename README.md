# Jetfield for GTA San Andreas

[![Tests](https://github.com/ChihebBENCHEIKH1/jetfield-sa/actions/workflows/tests.yml/badge.svg)](https://github.com/ChihebBENCHEIKH1/jetfield-sa/actions/workflows/tests.yml)

Five original aircraft and a scripted traffic loop at Los Santos International Airport. This package targets the classic 32-bit PC game, version 1.0, in single-player.

[Open the flight lab and 3D hangar](https://chihebbencheikh1.github.io/jetfield-sa/)

[![The five Jetfield aircraft on an apron in an original 3D render](docs/fleet.png)](https://chihebbencheikh1.github.io/jetfield-sa/)

| Aircraft | Default paint | Model slot |
| --- | --- | --- |
| Aster, compact | Onyx black with gold trim | Shamal (519) |
| Vela, midsize T-tail | Champagne gold | AT-400 (577) |
| Orion, long-range jet | Glacier pearl | Andromada (592) |
| Rook, single-engine bush plane | Glacier pearl | Dodo (593) |
| Brant, twin-engine cargo transport | Champagne | Nevada (553) |

## Install

1. Install CLEO 4.4 or CLEO 5, 32-bit CLEO Redux, and Mod Loader for classic PC 1.0. [CLEO 5](https://github.com/cleolibrary/CLEO5/releases) · [CLEO Redux](https://re.cleo.li/docs/en/installation.html) · [Mod Loader](https://github.com/thelink2012/modloader/releases)
2. Extract the mod ZIP and copy its `modloader` and `cleo` folders into the folder containing `gta_sa.exe`. [Download the v0.4.1 preview](https://chihebbencheikh1.github.io/jetfield-sa/data/jetfield-sa.zip)
3. Load single-player free roam and head to Los Santos International Airport. Press **F7** to toggle traffic and **F9** to call the next aircraft.

One aircraft lands eastbound on the north runway, taxis through the paved connector, holds short, then takes off westbound on the south runway. Rook and Brant fly slower profiles with their gear kept down. Two jets are parked on the terminal apron. The script removes its aircraft when you leave the airport or start a mission.

Each DFF and TXD pair replaces its listed slot through Mod Loader, including ordinary spawns. To use just the compact jet, keep only `shamal.dff` and `shamal.txd` in the Jetfield Mod Loader folder. The other slots then use their stock aircraft.

To change a paint scheme, choose a folder under `optional-liveries` and copy the corresponding `.txd` into `modloader/Jetfield SA`. Keep the original filename. Remove the Jetfield Mod Loader folder and `cleo/JetfieldSA.js` to uninstall.

## Verification

All 15 aircraft and livery combinations reopened in DragonFF and librw. The traffic script was tested offline for opcode bindings, flight phases, runway separation, the paved crossing, the apron display, and cleanup. The included route diagram comes from that simulation. An in-game pass still needs a classic PC installation.

The fleet render uses the same airframe geometry as the exporter. The browser hangar reads the packaged DFF and TXD files directly. The flight lab replays traces captured from the CLEO script under normal, interrupted, and model-timeout conditions. Select Rook or Brant to inspect a complete replay for either propeller aircraft.

![Offline simulation of the north-runway arrival, taxi connector and south-runway departure](docs/lsia-route.png)

## Rebuild

The aircraft geometry and livery colors are defined in `tools/airframes.py`. The exporter uses DragonFF to generate the RenderWare models and textures.

```sh
git clone https://github.com/Parik27/DragonFF.git .deps/dragonff
git -C .deps/dragonff checkout d17450e7b694044b3c23232f3d5300f9d5e2732a
python -m pip install Pillow==11.0.0
python tools/export_aircraft.py --dragonff .deps/dragonff
python tests/assets.py .deps/dragonff
node tests/traffic.test.cjs
python tools/package.py
```

Run the browser case study locally with the commands in [site/README.md](site/README.md).

## References

The north runway position was cross-checked against published coordinates. The second runway, connector and parking positions were mapped from Ian Albert's satellite imagery and the interactive map's projection. [Runway coordinates](https://github.com/fagerli93/FoCoTDM/blob/da9c69aa59d59a76ca894494ada33e3c04437dd0/backups/events_old/subfiles/backup/plane.pwn#L63) · [Interactive map](https://interactive-game-maps.github.io/grand_theft_auto_san_andreas/) · [Map projection](https://github.com/interactive-game-maps/grand_theft_auto_san_andreas/blob/master/map_utils.js#L57)

Existing CLEO mods informed the takeoff and landing sequence. [Air Traffic Pro](https://libertycity.net/files/gta-san-andreas/25527-air-traffic-pro-v.6-final.html) · [Air Traffic — bustling skies and airports](https://libertycity.net/files/gta-san-andreas/74406-air-traffic-bustling-skies-and-airports.html)

## License

The original models, textures, and source are under the MIT license. [License](LICENSE)
