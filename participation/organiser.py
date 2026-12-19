"""Create a private practice kit or score an entry using the organiser's references."""
import argparse
import csv
import hashlib
import io
import json
import os
from pathlib import Path
import sys
from PIL import Image, ImageDraw, ImageFilter
from filmbench import validate_entry, predict

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"lab"))
import openexam as exam


def synthetic(task, i):
    im = Image.new("RGB",(180,180),"#fcf2f2")
    draw = ImageDraw.Draw(im)
    draw.ellipse((25,25,155,155),fill="#dab4d6")
    draw.regular_polygon((90,90,45),n_sides=i+3,fill="#512866")
    if task=="cells":
        return im
    strip=Image.new("RGB",(540,180))
    for j in range(3):
        strip.paste(im if i==j else im.filter(ImageFilter.GaussianBlur(6)),(180*j,0))
    return strip


def cases(practice):
    tasks = dict(track="synthetic" if practice else "pilot-v3",prompts={},options={},items=[])
    references, images = {}, {}
    for task in ("blast","cells","focus"):
        source = "cells" if task=="blast" else task
        if task=="blast":
            labels = ["Triangle", "Not a triangle"] if practice else ["Blast", "Not a blast"]
            prompt = ("Is the polygon a triangle?" if practice else
                      exam.PROMPTS["cells"].split(" Choose")[0]+" Is the central target a blast?")
            tasks["prompts"][task]=prompt+" A "+labels[0]+". B "+labels[1]+". Reply with one letter only."
        else:
            labels = exam.LABELS[task]
            if practice and task=="cells":
                labels = [f"{n} sides" for n in range(3,11)]
            opts = dict(zip("ABCDEFGH",labels))
            tasks["prompts"][task] = exam.prompt(task) if not practice else (
                ("How many sides does the dark polygon have?" if task=="cells" else "Which view is sharpest?")
                + " " + " ".join(f"{k} {v}." for k,v in opts.items()) + " Reply with one letter only.")
        opts = dict(zip("ABCDEFGH",labels))
        tasks["options"][task]=opts
        rows = list(range(3 if task=="focus" else 8)) if practice else [v for _,v in exam.manifest(source)]
        for i, gold in enumerate(rows):
            key=f"{task}-{i+1:03d}"
            if task=="blast":
                gold=int(gold!=0)
            image=synthetic(source,i) if practice else exam.image(source,i)
            buf=io.BytesIO()
            image.save(buf,format="PNG")
            data=buf.getvalue()
            images[key]=data
            references[key]=list(opts)[gold]
            tasks["items"].append(dict(id=key,task=task,sha256=hashlib.sha256(data).hexdigest()))
    raw=json.dumps(tasks,sort_keys=True,indent=2).encode()
    return tasks,raw,references,images


def build(folder):
    tasks,raw,_,images=cases(True)
    folder.mkdir(mode=0o700, parents=True)
    for name in ("filmbench.py","README.md"):
        with (folder/name).open("xb") as out:
            out.write((HERE/name).read_bytes())
    with (folder/"LICENSE").open("xb") as out:
        out.write((HERE.parent/"LICENSE").read_bytes())
    with (folder/"tasks.json").open("xb") as out:
        out.write(raw)
    with (folder/"predictions.csv").open("x",newline="") as out:
        writer=csv.writer(out)
        writer.writerow(["id","answer"])
        for key,data in images.items():
            with (folder/(key+".png")).open("xb") as png:
                png.write(data)
            writer.writerow([key,""])


def run_local(port, model, method, output):
    if output.exists() or not 1 <= port <= 65535:
        raise ValueError("Choose an unused output path and valid loopback port")
    tasks, raw, _, images = cases(False)
    answers = {}
    for item in tasks["items"]:
        key, task = item["id"], item["task"]
        answers[key] = predict(port,model,images[key],tasks["prompts"][task],tasks["options"][task])
    entry=dict(benchmark=hashlib.sha256(raw).hexdigest(),model=model,method=method,answers=answers)
    validate_entry(tasks,entry["benchmark"],entry)
    with output.open("x") as out:
        json.dump(entry,out,indent=2)


def unique(pairs):
    obj={}
    for k,v in pairs:
        if k in obj:
            raise ValueError("Duplicate field or answer")
        obj[k]=v
    return obj


def score(path,practice):
    with path.open("rb") as f:
        raw_entry=f.read(65537)
    if len(raw_entry)>65536:
        raise ValueError("Entry exceeds 64 KiB")
    entry=json.loads(raw_entry,object_pairs_hook=unique)
    tasks,raw,gold,_=cases(practice)
    validate_entry(tasks,hashlib.sha256(raw).hexdigest(),entry)
    answers=entry["answers"]
    result=dict(track=tasks["track"],model=entry["model"],method=entry["method"],
                submission=hashlib.sha256(raw_entry).hexdigest(),status="unreviewed")
    for task in tasks["options"]:
        keys=[item["id"] for item in tasks["items"] if item["task"]==task]
        hits=sum(gold[k]==answers[k] for k in keys)
        result[task]=dict(hits=hits,total=len(keys),percent=100*hits/len(keys))
        if task=="blast":
            pos=sum(gold[k]=="A" for k in keys)
            if (pos,len(keys))!=((1,8) if practice else (25,200)):
                raise ValueError("Unexpected reference counts")
            tp=sum(gold[k]==answers[k]=="A" for k in keys)
            fp=sum(gold[k]!="A" and answers[k]=="A" for k in keys)
            neg=len(keys)-pos
            result["blast"]=dict(found=tp,missed=pos-tp,false_alarms=fp,
                                 balanced_accuracy=50*(tp/pos+(neg-fp)/neg))
    return result


if __name__=="__main__":
    os.umask(0o077)
    cli=argparse.ArgumentParser(description=__doc__)
    mode=cli.add_mutually_exclusive_group(required=True)
    mode.add_argument("--practice-kit",type=Path)
    mode.add_argument("--score",type=Path)
    mode.add_argument("--offline-port",type=int)
    cli.add_argument("--model")
    cli.add_argument("--method")
    cli.add_argument("--pilot",action="store_true",help="Score against the original local public-source selections")
    cli.add_argument("--out",type=Path)
    args=cli.parse_args()
    if args.practice_kit:
        if args.pilot or args.out:
            cli.error("Only synthetic practice kits can be exported")
        build(args.practice_kit)
    elif args.offline_port is not None:
        if not (args.pilot and args.out and args.model and args.method):
            cli.error("Supply --pilot, --out, --model and --method for an approved offline server")
        run_local(args.offline_port,args.model,args.method,args.out)
    elif args.out:
        result=score(args.score,not args.pilot)
        with args.out.open("x") as out:
            json.dump(result,out,indent=2)
        print(json.dumps(result,indent=2))
    else:
        cli.error("Provide a new --out path for the score record")
