import json
import sys


def flatten(nodes, parent=None, output=None):
    output = output if output is not None else []
    for node in nodes:
        output.append(
            {
                "name": node["name"],
                "parent": parent,
                "local_matrix": node["transform"],
            }
        )
        flatten(node.get("children", []), node["name"], output)
    return output


source_path, output_path = sys.argv[1:3]
with open(source_path, "r", encoding="utf-8") as handle:
    source = json.load(handle)

result = {
    "metadata": {
        "name": "Epic Fight BIPED runtime rest pose",
        "epic_fight_version": "20.14.16",
        "minecraft_version": "1.20.1",
        "source_asset": "assets/epicfight/animmodels/entity/biped.json",
        "matrix_layout": "row-major",
    },
    "bones": flatten(source["armature"]["hierarchy"]),
}

with open(output_path, "w", encoding="utf-8") as handle:
    json.dump(result, handle, ensure_ascii=False, indent=2)
