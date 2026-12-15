"""CEE-03: reproduce the VIE-02 benchmark on a standard GitHub runner."""
from pathlib import Path
from datetime import datetime, timezone
import json, sys, platform, hashlib, time, traceback
import vtracer, cairosvg, numpy as np
from PIL import Image, ImageOps
from skimage import data
from skimage.metrics import structural_similarity, peak_signal_noise_ratio
from importlib.metadata import version
RUN = Path('results')
RUN.mkdir(exist_ok=False)
SOURCE = RUN / 'source.png'
Image.fromarray(data.coffee()).save(SOURCE)
report = {'schema_version':'1.0','job':'CEE-03','status':'started','created_utc':datetime.now(timezone.utc).isoformat(),'python':sys.version,'platform':platform.platform(),'profiles':[],'source':'scikit-image data.coffee()'}
def save_report():
    (RUN/'report.json').write_text(json.dumps(report,indent=2,ensure_ascii=False,allow_nan=False),encoding='utf-8')
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
report['source_sha256']=sha(SOURCE)
report['versions']={k:version(k) for k in ['vtracer','cairosvg','scikit-image','Pillow','numpy']}
save_report()
import xml.etree.ElementTree as ET
from collections import Counter
PROFILES = {'compacto':{'color_precision':4,'filter_speckle':8},'equilibrado':{'color_precision':6,'filter_speckle':4},'detalle':{'color_precision':8,'filter_speckle':1}}
try:
    img=ImageOps.exif_transpose(Image.open(SOURCE)).convert('RGB')
    img.thumbnail((512,512), Image.Resampling.LANCZOS)
    ref=RUN/'reference.png'; img.save(ref)
    w,h=img.size; a=np.asarray(img)
    report['resolution']=[w,h]
    report['reference_sha256']=sha(ref)
    for name, cfg in PROFILES.items():
        row={'profile':name,'settings':cfg,'mode':'spline'}
        try:
            out=RUN/f'{name}.svg'; preview=RUN/f'{name}.png'
            t=time.perf_counter()
            vtracer.convert_image_to_svg_py(str(ref),str(out),colormode='color',hierarchical='stacked',mode='spline',**cfg)
            row['conversion_seconds']=round(time.perf_counter()-t,3)
            tree=ET.parse(out); tags=Counter(e.tag.rsplit('}',1)[-1] for e in tree.iter())
            prohibited={'image','foreignObject','script','feImage','use'}
            external_refs=[str(v) for e in tree.iter() for k,v in e.attrib.items() if k.rsplit('}',1)[-1]=='href' and not str(v).startswith('#')]
            row.update({'element_counts':dict(tags),'raster_images':tags['image'],'svg_bytes':out.stat().st_size,'svg_sha256':sha(out)})
            assert tree.getroot().tag.rsplit('}',1)[-1]=='svg' and tags['path']>0 and not (prohibited & set(tags)) and not external_refs, 'SVG no supera verificación estructural'
            cairosvg.svg2png(url=str(out),write_to=str(preview),output_width=w,output_height=h)
            rgba=Image.open(preview).convert('RGBA'); bg=Image.new('RGBA',rgba.size,'white'); bg.alpha_composite(rgba); rendered=bg.convert('RGB'); rendered.save(preview)
            b=np.asarray(rendered)
            row['ssim']=float(structural_similarity(a,b,channel_axis=-1,data_range=255))
            psnr=float(peak_signal_noise_ratio(a,b,data_range=255)); row['psnr_db']=psnr if np.isfinite(psnr) else None
            row['status']='pass' if row['ssim']>=0.90 else 'review'
        except Exception:
            row['status']='error'; row['error']=traceback.format_exc()
        report['profiles'].append(row); save_report(); print(name,row['status'],row.get('ssim'),row.get('svg_bytes'))
    good=[r for r in report['profiles'] if r['status'] in ('pass','review')]
    report['best_ssim_profile']=max(good,key=lambda r:r['ssim'])['profile'] if good else None
    report['status']='pass' if any(r['status']=='pass' for r in good) else ('review' if good else 'failed')
except Exception:
    report['status']='failed'; report['error']=traceback.format_exc(); raise
finally:
    report['finished_utc']=datetime.now(timezone.utc).isoformat(); save_report()
print(json.dumps(report,indent=2,ensure_ascii=False))
# A completed benchmark may require quality review; execution fails on any profile error.
if len(report["profiles"]) != 3 or any(r["status"]=="error" for r in report["profiles"]):
    sys.exit(1)
