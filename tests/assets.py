"""Round-trip the standalone aircraft data through DragonFF."""

import argparse
from pathlib import Path
import re
import sys


parser = argparse.ArgumentParser()
parser.add_argument("dragonff", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.dragonff.resolve()))
from gtaLib import col, dff, txd

root = Path(__file__).resolve().parents[1]
source = (root / "script/JetfieldSA.js").read_text()
clearances = {int(model): float(clearance) for model, clearance in re.findall(
    r'model: (\d+), name: "[^"]+", clearance: ([\d.]+)', source
)}
for name, model_id, propellers in (
    ("shamal", 519, 0), ("at400", 577, 0), ("androm", 592, 0),
    ("dodo", 593, 1), ("nevada", 553, 2),
):
    model = dff.dff()
    model.load_file(str(root / "models" / (name + ".dff")))
    assert model.rw_version == 0x36003
    clump, = model.clumps
    assert len(clump.atomic_list) == 4 + 2*propellers
    frame_flags = {clump.frame_list[atomic.frame].name: atomic.flags for atomic in clump.atomic_list}
    for index in range(propellers):
        suffix = "2" if index else ""
        assert frame_flags["static_prop"+suffix] & 4
        assert not frame_flags["moving_prop"+suffix] & 4
    assert {"chassis_dummy", "chassis", "gear_l", "gear_r"} <= {frame.name for frame in clump.frame_list}
    assert all(0 <= atomic.frame < len(clump.frame_list) for atomic in clump.atomic_list)
    assert all(0 <= atomic.geometry < len(clump.geometry_list) for atomic in clump.atomic_list)
    sections = clump.geometry_list
    used = {material.textures[0].name for section in sections for material in section.materials}
    assert used == {"jf_" + name}
    assert sum(len(part.triangles) for part in sections) > 1900
    for part in sections:
        assert len(part.normals) == len(part.vertices) == len(part.uv_layers[0])
        assert all(0 <= uv.u <= 1 and 0 <= uv.v <= 1 for uv in part.uv_layers[0])
        for face in part.triangles:
            assert max(face.a, face.b, face.c) < len(part.vertices)

    embedded, = clump.collisions
    collision = col.coll()
    collision.load_memory(embedded.data)
    shell, = collision.models
    assert shell.model_id == model_id and shell.model_name == name
    assert len(shell.boxes) == 3

    def frame_height(index):
        height = 0
        while index >= 0:
            frame = clump.frame_list[index]
            height += frame.position.z
            index = frame.parent
        return height

    contact = min(
        frame_height(atomic.frame) + min(vertex.z for vertex in sections[atomic.geometry].vertices)
        for atomic in clump.atomic_list
        if clump.frame_list[atomic.frame].name in {"misc_a", "gear_l", "gear_r"}
    )
    assert abs(contact + clearances[model_id]) < .001, "landing gear and script clearance differ"
    assert abs(shell.bounds.min[2] - contact) < .001, "collision ground and gear contact differ"

    textures = [root / "models" / (name + ".txd"), *sorted((root / "liveries").glob("*/" + name + ".txd"))]
    paint = set()
    for texture in textures:
        dictionary = txd.txd()
        dictionary.load_file(str(texture))
        atlas, = dictionary.native_textures
        assert atlas.name in used and (atlas.width, atlas.height) == (64, 512)
        assert atlas.depth == 32 and atlas.num_levels == 1
        paint.add(atlas.to_rgba()[16384:16388])
    assert len(paint) == 3, "the three paint jobs must produce different pixel colors"
    print(f"{name}: RenderWare model, gear frames, collision and three liveries verified.")
