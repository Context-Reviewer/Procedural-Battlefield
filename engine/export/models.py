"""Portable indexed triangle meshes, in metres."""

import io
import json
import math
import struct
import sys
import zipfile
from array import array
from itertools import chain
from .. import __version__


def metadata(layout, scene):
    return dict(
        engine=__version__,
        seed=layout["seed"],
        attempt=layout["attempt"],
        config=layout["config"],
        cell_m=layout["cell_m"],
        layout_checks=layout["checks"],
        coordinates="Right handed, metres, Y up. Cell (x,row) centred at (2x,0,2row) before elevation.",
        **{k: v for k, v in scene.items() if k != "meshes"},
    )


def rgb(color):
    def linear(c):
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    return [linear(channel / 255) for channel in bytes.fromhex(color.lstrip("#"))]


def normals(mesh):
    """Area weighted vertex normals. Box corners are split by the builder."""
    vertices = mesh["vertices"]
    sums = [[0.0, 0.0, 0.0] for _ in vertices]
    for a, b, c in mesh["faces"]:
        if min(a, b, c) < 0 or max(a, b, c) >= len(vertices):
            raise ValueError("Invalid triangle index")
        x, y, z = vertices[a]
        u, v, w = vertices[b]
        p, q, r = vertices[c]
        u -= x
        v -= y
        w -= z
        p -= x
        q -= y
        r -= z
        nx, ny, nz = v * r - w * q, w * p - u * r, u * q - v * p
        if nx == ny == nz == 0:
            raise ValueError("Zero area triangle")
        for i in (a, b, c):
            s = sums[i]
            s[0] += nx
            s[1] += ny
            s[2] += nz
    for x, y, z in sums:
        n = math.hypot(x, y, z)
        if not n or not math.isfinite(n):
            raise ValueError("Invalid mesh normal")
        yield x / n, y / n, z / n


def glb(scene):
    """Write glTF 2.0 binary with aligned, indexed primitives."""
    data = bytearray()
    views, accessors, materials, nodes, meshes = [], [], [], [], []

    def accessor(values, kind="f", bounds=False):
        buf = array(kind, values)
        if sys.byteorder != "little":
            buf.byteswap()
        views.append(
            dict(
                buffer=0,
                byteOffset=len(data),
                byteLength=len(buf) * buf.itemsize,
                target=34962 if kind == "f" else 34963,
            )
        )
        data.extend(buf.tobytes())
        data.extend(b"\0" * (-len(data) % 4))
        info = dict(
            bufferView=len(views) - 1,
            componentType={"f": 5126, "I": 5125, "H": 5123}[kind],
            count=len(buf) // 3 if kind == "f" else len(buf),
            type="VEC3" if kind == "f" else "SCALAR",
        )
        if bounds:
            info.update(
                min=[min(buf[i::3]) for i in range(3)],
                max=[max(buf[i::3]) for i in range(3)],
            )
        accessors.append(info)
        return len(accessors) - 1

    for mesh in scene["meshes"]:
        if not mesh["faces"]:
            continue
        name = mesh["name"]
        vertices = mesh["vertices"]
        attributes = dict(
            POSITION=accessor(chain.from_iterable(vertices), bounds=True),
            NORMAL=accessor(chain.from_iterable(normals(mesh))),
        )
        indices = accessor(
            chain.from_iterable(mesh["faces"]), "H" if len(vertices) <= 65535 else "I"
        )
        pbr = dict(
            baseColorFactor=rgb(mesh["color"]) + [1.0],
            metallicFactor=0.0,
            roughnessFactor=0.88,
        )
        materials.append(dict(name=name, pbrMetallicRoughness=pbr))
        nodes.append(dict(mesh=len(meshes), name=name))
        meshes.append(
            dict(
                name=name,
                primitives=[
                    dict(
                        attributes=attributes,
                        indices=indices,
                        material=len(materials) - 1,
                    )
                ],
            )
        )
    if not meshes:
        raise ValueError("No triangles to export")
    doc = dict(
        asset=dict(version="2.0", generator="Procedural Battlefield " + __version__),
        scene=0,
        scenes=[dict(nodes=list(range(len(nodes))))],
        nodes=nodes,
        meshes=meshes,
        materials=materials,
        accessors=accessors,
        bufferViews=views,
        buffers=[dict(byteLength=len(data))],
    )
    header = json.dumps(doc, allow_nan=False, separators=(",", ":")).encode()
    header += b" " * (-len(header) % 4)
    return (
        struct.pack(
            "<4sIIII", b"glTF", 2, 28 + len(header) + len(data), len(header), 0x4E4F534A
        )
        + header
        + struct.pack("<I4s", len(data), b"BIN\0")
        + data
    )


def obj(scene, stem):
    """Return OBJ and MTL text, sharing the GLB coordinate frame."""
    lines = ["# metres, Y up", f"mtllib {stem}.mtl"]
    materials = []
    offset = 1
    for mesh in scene["meshes"]:
        if not mesh["faces"]:
            continue
        name = mesh["name"]
        materials.extend(
            [
                "newmtl " + name,
                "Kd %.7g %.7g %.7g" % tuple(rgb(mesh["color"])),
                "illum 1",
                "",
            ]
        )
        lines.extend(["o " + name, "usemtl " + name])
        lines.extend("v %.9g %.9g %.9g" % tuple(v) for v in mesh["vertices"])
        lines.extend("vn %.9g %.9g %.9g" % n for n in normals(mesh))
        for a, b, c in mesh["faces"]:
            i, j, k = a + offset, b + offset, c + offset
            lines.append(f"f {i}//{i} {j}//{j} {k}//{k}")
        offset += len(mesh["vertices"])
    if not materials:
        raise ValueError("No triangles to export")
    return "\n".join(lines) + "\n", "\n".join(materials)


def bundle(layout, scene):
    stem = f"{layout['profile']}-{layout['seed']}"
    model, material = obj(scene, stem)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for ext, content in (
            (".obj", model),
            (".mtl", material),
            (".metadata.json", json.dumps(metadata(layout, scene), allow_nan=False)),
        ):
            archive.writestr(
                zipfile.ZipInfo(stem + ext), content, compress_type=zipfile.ZIP_DEFLATED
            )
    return buffer.getvalue()


def write_models(stem, layout, scene, formats):
    stem.with_suffix(".metadata.json").write_text(
        json.dumps(metadata(layout, scene), allow_nan=False), encoding="utf8"
    )
    if "glb" in formats:
        stem.with_suffix(".glb").write_bytes(glb(scene))
    if "obj" in formats:
        model, material = obj(scene, stem.name)
        stem.with_suffix(".obj").write_bytes(model.encode())
        stem.with_suffix(".mtl").write_bytes(material.encode())
