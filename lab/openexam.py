"""Public-source examination tracks. No path, upload or prompt supplied by the client."""
from pathlib import Path
import hashlib,io,json
from PIL import Image
from benchlab.providers import RunError

ROOT=Path("cache/openexam-v1")

PINS={"cells":"57f9fae542aa8ef7b991aeb313c3e59f63be42af6aace1cb8527fe905fefaa86",
      "focus":"65e9745a9502e763b615153abf20c7ba90f57f59310ec6041a8d34c8171c6c98"}
LABELS={"cells":["Blast","Lymphocyte","Reactive lymphocyte","Segmented neutrophil","Giant platelet","Monocyte","Eosinophil","Basophil"],
        "focus":["Left","Middle","Right"]}
PROMPTS={"cells":"Research image from KU-Optofil (Yarıkan et al., CC BY 4.0, doi:10.5281/zenodo.17333317), re-encoded. Choose the supplied cell type that best describes the central target.",
         "focus":"Three views of the same blood cell (Park et al., CC0, doi:10.6084/m9.figshare.26781052.v1), in random order. Which panel shows the sharpest cell detail?"}
def digest(b):return hashlib.sha256(b).hexdigest()

def manifest(task):
    raw=(ROOT/(task+"-v2.json")).read_bytes()
    if digest(raw)!=PINS[task]:raise RunError("Image list changed")
    return json.loads(raw)

def image(task,i):
    h,_=manifest(task)[i]
    b=(ROOT/(h+".png")).read_bytes()
    if digest(b)!=h:raise RunError("Image changed")
    with Image.open(io.BytesIO(b)) as im:
        if im.mode!="RGB" or im.format!="PNG" or im.info or im.size!=((368,368) if task=="cells" else (600,200)):
            raise RunError("Unexpected image format")
        return Image.frombytes("RGB",im.size,im.tobytes())

def prompt(task):
    return PROMPTS[task]+" "+" ".join(chr(65+i)+" "+s+"." for i,s in enumerate(LABELS[task]))+" Reply with one letter only."
