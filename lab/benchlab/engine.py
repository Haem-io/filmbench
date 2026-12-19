"""Synthetic quadrant selection and zoom scoring."""
from hashlib import sha256
from pathlib import Path
import re
from PIL import Image, ImageDraw
from benchlab.providers import RunError

FIND = ("Blood film. Which quadrant is most likely to contain a blast cell? "
        "A top left, B top right, C bottom left, D bottom right. Answer one letter.")
CALL = "Does this blood film region contain a blast cell? Answer Yes or No."


def quadrant(box):
    x,y,r,b = box
    return int(x+r >= 640) + 2*int(y+b >= 640)


def zoom(im, q):
    x,y = 320*(q%2), 320*(q//2)
    return im.crop((x,y,x+320,y+320))



def config(raw, port=1234):
    model = raw.get("model")
    if raw.get("kind")!="local" or raw.get("track")!="demo" or raw.get("budget") not in (1,2):
        raise RunError("Only the synthetic local task is available.")
    if not isinstance(model,str) or not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_./:-]{0,119}",model) or ".." in model:
        raise RunError("Enter a model ID.")
    return dict(raw, port=port, protocol="quadrant-v2", pin=sha256(Path(__file__).read_bytes()).hexdigest())

def cases(track):
    if track!="demo":
        raise RunError("Expected demo track")
    return [("demo",i) for i in range(4)]

def field(panels,k,i):
    if k=="demo":
        im = Image.new("RGB",(640,640),"#f7e8e8")
        draw = ImageDraw.Draw(im)
        for y in range(28,640,58):
            for x in range(28,640,58):
                draw.ellipse((x-18,y-18,x+18,y+18),outline="#de9d9f",width=9)
        boxes = []
        if i!=2:
            x,y = [(115,105),(470,469),(0,0),(407,140)][i]
            boxes = [[x-40,y-40,x+40,y+40]]
            draw.ellipse(boxes[0],fill="#482182")
        return im,boxes
    raise RunError("Unknown field")

def examine(ask,im,budget,demo):
    remaining = list("ABCD")
    steps = []
    for _ in range(budget):
        prompt = FIND.replace("a blast cell","a solid purple disk") if demo else FIND
        if steps:
            prompt += " Already inspected "+steps[0][0]+". Choose only from "+", ".join(remaining)+"."
        letter = ask(im,prompt,remaining)
        remaining.remove(letter)
        crop = zoom(im,"ABCD".index(letter))
        question = "Is there a solid purple disk? Answer Yes or No." if demo else CALL
        flag = ask(crop,question,["Yes","No"])=="Yes"
        steps.append([letter,flag])
        if flag:
            break
    return steps


def evaluate(boxes,steps,budget):
    targets = {"ABCD"[quadrant(b)] for b in boxes}
    if not 1<=len(steps)<=budget or len({s[0] for s in steps})!=len(steps):
        raise RunError("Invalid zoom sequence.")
    for j,(letter,flag) in enumerate(steps):
        if letter not in list("ABCD") or type(flag)!=bool or (flag and j<len(steps)-1):
            raise RunError("Invalid decision.")
    if len(steps)<budget and not steps[-1][1]:
        raise RunError("Incomplete field.")
    chosen,flag = steps[-1]
    return dict(positive=int(bool(targets)),reached=int(any(q in targets for q,_ in steps)),
                hit=int(flag and chosen in targets),other=int(flag and chosen not in targets),
                zooms=len(steps))


def summary(events):
    out = {}
    for k in dict.fromkeys(e["camera"] for e in events):
        rows = [e for e in events if e["camera"]==k]
        out[k] = {key:sum(r["score"][key] for r in rows) for key in
                  ("positive","reached","hit","other","zooms")}
        out[k]["n"] = len(rows)
    return out
