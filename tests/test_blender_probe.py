import json
import struct
import unittest
from cee.blender_smoke import glb_meshes, png_size, PNG

def glb(names):
    data=json.dumps({"nodes":[{"mesh":i,"name":n} for i,n in enumerate(names)],
                     "meshes":[{} for _ in names]}).encode()
    data+=b" "*((-len(data))%4)
    return struct.pack("<4sIII4s",b"glTF",2,20+len(data),len(data),b"JSON")+data

class BlenderProbeTests(unittest.TestCase):
    def test_png_dimensions(self):
        image=PNG+b"\x00\x00\x00\x0dIHDR"+struct.pack(">II",160,120)+b"\x00"*9
        self.assertEqual(png_size(image),(160,120))
        with self.assertRaises(ValueError):png_size(image[:-1])

    def test_expected_and_wrong_export_objects(self):
        self.assertEqual(glb_meshes(glb(["Pedestal","Marker"])),["Marker","Pedestal"])
        with self.assertRaisesRegex(ValueError,"unexpected_export_meshes"):
            glb_meshes(glb(["Pedestal","Other"]))

    def test_truncated_glb(self):
        with self.assertRaisesRegex(ValueError,"invalid_glb_header"):
            glb_meshes(glb(["Pedestal","Marker"])[:-5])
