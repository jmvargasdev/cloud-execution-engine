"""CEE-05.8: bounded synthetic IFC4 round trip; no external or real plans."""
import argparse
import hashlib
import json
import math
import uuid
from pathlib import Path

IFC_VERSION="0.9.0.post1"
EXPECTED=(10.0,15.0,0.25)
TOL=1e-6

def make(path: Path, dimensions=EXPECTED, prefix=None):
    import ifcopenshell as ifc
    from ifcopenshell.guid import compress
    g=lambda label: compress(uuid.uuid5(uuid.NAMESPACE_URL,"https://example.org/cee-ifc-fixture/"+label).hex)
    m=ifc.file(schema="IFC4")
    point=lambda *xyz:m.createIfcCartesianPoint(tuple(float(x) for x in xyz))
    a2=m.createIfcAxis2Placement2D(point(0,0),None)
    a3=m.createIfcAxis2Placement3D(point(0,0,0),None,None)
    world=m.createIfcGeometricRepresentationContext(None,"Model",3,1e-8,a3,None)
    body=m.createIfcGeometricRepresentationSubContext("Body","Model",None,None,None,None,
                                                       world,None,"MODEL_VIEW",None)
    units=m.createIfcUnitAssignment([m.createIfcSIUnit(None,"LENGTHUNIT",prefix,"METRE")])
    project=m.createIfcProject(g("project"),Name="CEE synthetic fixture",RepresentationContexts=[world],UnitsInContext=units)
    site=m.createIfcSite(g("site"),Name="Synthetic site",ObjectPlacement=m.createIfcLocalPlacement(None,a3),CompositionType="ELEMENT")
    building=m.createIfcBuilding(g("building"),Name="Synthetic building",ObjectPlacement=m.createIfcLocalPlacement(site.ObjectPlacement,a3),CompositionType="ELEMENT")
    storey=m.createIfcBuildingStorey(g("storey"),Name="Synthetic level",ObjectPlacement=m.createIfcLocalPlacement(building.ObjectPlacement,a3),CompositionType="ELEMENT",Elevation=0.)
    for k,parent,child in (("site",project,site),("building",site,building),("storey",building,storey)):
        m.createIfcRelAggregates(g("aggregate-"+k),RelatingObject=parent,RelatedObjects=[child])
    x,y,z=dimensions
    profile=m.createIfcRectangleProfileDef("AREA",None,a2,float(x),float(y))
    extr=m.createIfcExtrudedAreaSolid(profile,a3,m.createIfcDirection((0.,0.,1.)),float(z))
    shape=m.createIfcShapeRepresentation(body,"Body","SweptSolid",[extr])
    rep=m.createIfcProductDefinitionShape(None,None,[shape])
    slab=m.createIfcSlab(g("slab"),Name="Synthetic test solid",
                        ObjectPlacement=m.createIfcLocalPlacement(storey.ObjectPlacement,a3),
                        Representation=rep,PredefinedType="FLOOR")
    m.createIfcRelContainedInSpatialStructure(g("containment"),RelatedElements=[slab],RelatingStructure=storey)
    m.write(str(path))

def inspect_model(path: Path):
    import ifcopenshell as ifc
    import ifcopenshell.geom
    from ifcopenshell import validate
    from ifcopenshell.util.unit import calculate_unit_scale
    m=ifc.open(str(path))
    if m.schema!="IFC4":
        raise ValueError("unexpected_schema")
    log=validate.json_logger()
    validate.validate(m,log,express_rules=True)
    if log.statements:
        raise ValueError("schema_validation_failed")
    units=[u for u in m.by_type("IfcProject")[0].UnitsInContext.Units if u.UnitType=="LENGTHUNIT"]
    if len(units)!=1 or units[0].Name!="METRE" or units[0].Prefix is not None or calculate_unit_scale(m)!=1.:
        raise ValueError("unexpected_length_unit")
    (solid,)=m.by_type("IfcSlab")
    (level,)=m.by_type("IfcBuildingStorey")
    (containment,)=solid.ContainedInStructure
    if containment.RelatingStructure!=level:
        raise ValueError("unexpected_containment")
    settings=ifcopenshell.geom.settings()
    settings.set("use-world-coords",True)
    mesh=ifcopenshell.geom.create_shape(settings,solid)
    v=list(zip(*[iter(mesh.geometry.verts)]*3))
    axes=list(zip(*v))
    sizes=[max(a)-min(a) for a in axes]
    # Independent numeric reference and projected mesh area from bottom triangles;
    # no reuse of profile dimensions to measure the mesh.
    bottom=min(axes[2])
    tris=zip(*[iter(mesh.geometry.faces)]*3)
    area=0
    for a,b,c in tris:
        p,q,r=v[a],v[b],v[c]
        if all(math.isclose(t[2],bottom,rel_tol=0,abs_tol=TOL) for t in (p,q,r)):
            area+=abs((q[0]-p[0])*(r[1]-p[1])-(q[1]-p[1])*(r[0]-p[0]))/2
    if not all(math.isclose(a,b,rel_tol=0,abs_tol=TOL) for a,b in zip(sizes,EXPECTED)):
        raise ValueError("dimension_outside_fixture")
    if not math.isclose(area,150.0,rel_tol=0,abs_tol=TOL):
        raise ValueError("area_outside_fixture")
    return {"schema":m.schema,"schema_diagnostics":0,"length_unit":"metre",
            "entity_guid":solid.GlobalId,"storeys":1,"slabs":1,
            "mesh_dimensions_m":sizes,"mesh_footprint_m2":area,
            "artifact_sha256":hashlib.sha256(path.read_bytes()).hexdigest()}

def benchmark(out: Path):
    from importlib.metadata import version
    if version("ifcopenshell")!=IFC_VERSION:
        raise RuntimeError("unexpected_ifcopenshell_version")
    out.mkdir(exist_ok=False)
    good=out/"slab.ifc"
    make(good)
    summary=inspect_model(good)
    failures={}
    for name,args,expected in [
        ("wrong_size",((10.,14.,.25),None),"dimension_outside_fixture"),
        ("wrong_units",(EXPECTED,"MILLI"),"unexpected_length_unit"),
    ]:
        path=out/(name+".ifc")
        make(path,*args)
        try:
            inspect_model(path)
        except ValueError as e:
            if str(e)!=expected:
                raise
            failures[name]=str(e)
        else:
            raise AssertionError("negative fixture accepted")
    return {"version":IFC_VERSION,"synthetic_only":True,"positive":summary,"negative":failures}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",required=True,type=Path,help="new directory in the temporary workspace")
    print(json.dumps(benchmark(p.parse_args().out),indent=2))

if __name__=="__main__":
    main()
