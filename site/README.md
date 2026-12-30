# Jetfield SA portfolio site

An interactive engineering case study for the Jetfield SA preview. The flight lab replays the CLEO script against a mocked game host. The hangar parses the original RenderWare models, texture dictionaries and collision volumes in the browser.

## Run locally

Run these commands from the repository root with Node.js 20 or later and Python 3.

```sh
npm --prefix site ci
npm --prefix site test
npm --prefix site run build
npm --prefix site run preview
```

Use the URL printed by Vite. For development, run `npm --prefix site run dev`. The production output is `site/dist/`. The build packages the same mod assets the inspector serves. A static host can serve the output directory at its root or a project subpath. The Pages workflow publishes the build from `main`.

## Where the evidence comes from

| Site feature | Source and check |
| --- | --- |
| Traffic replay | `prepare.mjs` runs `script/JetfieldSA.js` through the same mock host as the traffic regression suite. It captures four scenario traces with phase, position, model request and spawn or deletion data. Moving positions are sampled at roughly 96 ms and interpolated for playback. |
| Fleet inspector | `src/renderware.js` reads the exported DFF and TXD subset used by this mod. The reader checks chunk boundaries, frame parents, triangle indices and the material’s texture name. The browser renders the decoded mesh with Three.js. |
| Release evidence | The upstream workflow checks the script and its opcode bindings, rebuilds the assets through DragonFF, and opens the nine model and livery pairings with librw. |
| Artwork | The Orion cover is an offline render of the original airframe design. The inspector fetches the released DFF and TXD bytes. |

The airport diagram is a schematic with an exaggerated north/south axis. The height chart reports the vehicle origin relative to the runway reference. The replay does not verify game physics, rendering, or AI behavior. In-game validation on classic PC 1.0 remains pending.

## Regenerate the artwork

Blender 4.5 renders the original geometry defined in `tools/airframes.py`. The artwork uses studio lighting. The inspector renders the exported RenderWare files.

```sh
blender -b -t 5 --python tools/render_fleet.py -- fleet docs/fleet.png --width 1720
blender -b -t 5 --python tools/render_fleet.py -- cover site/public/art/orion-hangar.webp --width 1700
blender -b -t 5 --python tools/render_fleet.py -- mobile site/public/art/orion-mobile.webp --width 1000
```

Resize the fleet PNG to 1100 pixels wide and save it as `site/public/art/fleet.webp` for the fallback.
