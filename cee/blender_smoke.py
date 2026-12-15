"""CEE-05.9: launch the bounded synthetic Blender workload and verify artifacts."""
import argparse
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

PNG=b"\x89PNG\r\n\x1a\n"
EXPECTED=(160,120)

def png_size(raw):
    if len(raw)<33 or raw[:8]!=PNG or raw[8:16]!=b"\x00\x00\x00\x0dIHDR":
        raise ValueError("invalid_png")
    return struct.unpack(">II",raw[16:24])

def glb_meshes(raw):
    if len(raw)<20 or struct.unpack("<4sII",raw[:12])!=(b"glTF",2,len(raw)):
        raise ValueError("invalid_glb_header")
    n,tag=struct.unpack("<I4s",raw[12:20])
    if tag!=b"JSON" or n%4 or not 0<n<=len(raw)-20:
        raise ValueError("invalid_glb_json")
    d=json.loads(raw[20:20+n])
    meshes={x["name"] for x in d["nodes"] if "mesh" in x}
    if meshes!={"Pedestal","Marker"} or len(d["meshes"])!=2:
        raise ValueError("unexpected_export_meshes")
    return sorted(meshes)

def run(binary,out):
    binary=Path(binary).resolve(strict=True)
    ver=subprocess.run([str(binary),"--version"],capture_output=True,text=True,timeout=10,check=True)
    version=ver.stdout.splitlines()[0]
    if not re.fullmatch(r"Blender 4\.3\.2",version):
        raise ValueError("unexpected_blender_version")
    out=out.resolve()
    out.mkdir(exist_ok=False)
    script=Path(__file__).with_name("blender_scene.py")
    for mode in ("build","verify"):
        cmd=[str(binary),"-b","--factory-startup","--disable-autoexec","--python-exit-code","4",
             "--python",str(script),"--",mode,str(out)]
        with (out/(mode+".log")).open("wb") as log:
            subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,timeout=45,check=True)
    size=png_size((out/"preview.png").read_bytes())
    if size!=EXPECTED:
        raise ValueError("unexpected_png_size")
    meshes=glb_meshes((out/"scene.glb").read_bytes())
    evidence=json.loads((out/"blender-readback.json").read_text())
    return {"version":version,"binary_sha256":hashlib.sha256(binary.read_bytes()).hexdigest(),
            "png_size":list(size),"glb_mesh_names":meshes,
            "artifacts_sha256":{n:hashlib.sha256((out/n).read_bytes()).hexdigest()
                                for n in ["scene.blend","preview.png","scene.glb"]},**evidence}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--binary",required=True)
    p.add_argument("--out",required=True,type=Path)
    print(json.dumps(run(p.parse_args().binary,p.parse_args().out),indent=2))

if __name__=="__main__":
    main()
