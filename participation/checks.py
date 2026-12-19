"""Run inside a disposable directory with no internet or research inputs."""
import csv
import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from PIL import Image
import organiser as o
import filmbench as f


def reject(fn):
    try:
        fn()
    except ValueError:
        return
    raise AssertionError("Expected rejection")


with tempfile.TemporaryDirectory() as tmp:
    folder = Path(tmp)/"kit"
    o.build(folder)
    cli = [sys.executable,"-B","filmbench.py","--model","Demo","--method","Constant A"]
    subprocess.run(cli+["--practice"],cwd=folder,check=True)
    path = folder/"submission.json"
    first = o.score(path,True)
    assert first["cells"]["hits"]==first["focus"]["hits"]==1
    assert first["blast"]==dict(found=1,missed=0,false_alarms=7,balanced_accuracy=50)
    tasks, digest = f.load(folder)
    data = json.loads(path.read_bytes())
    assert set(data)=={"model","method","answers","benchmark"}
    reject(lambda:f.validate_entry(tasks,digest,dict(data,benchmark="wrong")))
    reject(lambda:f.validate_entry(tasks,digest,dict(data,score=100)))
    reject(lambda:f.validate(tasks,{}))
    reject(lambda:f.validate(tasks,{**data["answers"],"focus-001":"D"}))
    reject(lambda:o.unique([("k",1),("k",2)]))
    answers=o.cases(True)[2]
    with (folder/"perfect.csv").open("x",newline="") as out:
        writer=csv.writer(out)
        writer.writerow(["id","answer"])
        writer.writerows(answers.items())
    subprocess.run(cli+["--csv","perfect.csv","--output","perfect.json"],cwd=folder,check=True)
    perfect=o.score(folder/"perfect.json",True)
    assert perfect["cells"]["percent"]==perfect["focus"]["percent"]==100
    with patch.object(f.http.client,"HTTPConnection") as http:
        response=http.return_value.getresponse.return_value
        response.status=200
        response.read.return_value=b'{"choices":[{"message":{"content":"B"}}]}'
        assert f.predict(1234,"demo",b"fixture","query",{"A":1,"B":2})=="B"
        http.assert_called_once_with("127.0.0.1",1234,timeout=90)
    def manifest(t):
        return [("fixture",i%8 if t=="cells" else i%3) for i in range(200 if t=="cells" else 50)]
    with patch.object(o.exam,"manifest",manifest),patch.object(o.exam,"image",return_value=Image.new("RGB",(10,10))):
        tasks,raw,refs,_=o.cases(False)
        entry=dict(data,benchmark=o.hashlib.sha256(raw).hexdigest(),answers={k:"A" for k in refs})
        target=folder/"trial.json"
        with patch.object(o,"predict",return_value="A") as fake:
            o.run_local(1234,"Demo","Constant A",target)
            assert fake.call_count==450
        assert json.loads(target.read_bytes())==entry
        output=o.score(target,False)
        assert output["blast"]==dict(found=25,missed=0,false_alarms=175,balanced_accuracy=50)
        reject(lambda:o.score(target,True))
        assert "Is the central target a blast?" in tasks["prompts"]["blast"]
        separate=folder/"binary.json"
        entry["answers"].update({k:v for k,v in refs.items() if k.startswith("blast-")})
        separate.write_text(json.dumps(entry))
        checked=o.score(separate,False)
        assert checked["blast"]["balanced_accuracy"]==100 and checked["cells"]["hits"]==25
print("Practice, CSV, endpoint, invalid submissions and synthetic full scoring passed")
