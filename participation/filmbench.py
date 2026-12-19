"""FilmBench participant CLI. Standard library only, Python 3.11+."""
import argparse
import base64
import csv
import hashlib
import http.client
import json
from pathlib import Path


def load(folder):
    manifest = (folder / "tasks.json").read_bytes()
    return json.loads(manifest), hashlib.sha256(manifest).hexdigest()


def predict(port, model, image, prompt, options):
    """Replace this function for a custom local model. Return one option letter."""
    content = [{"type":"image_url","image_url":{"url":"data:image/png;base64," +
                base64.b64encode(image).decode("ascii")}}, {"type":"text","text":prompt}]
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=90)
    try:
        conn.request("POST", "/v1/chat/completions", json.dumps({
            "model":model, "messages":[{"role":"user","content":content}],
            "max_tokens":512}), {"Content-Type":"application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Local endpoint returned HTTP {response.status}")
        answer = json.loads(response.read(1000000))["choices"][0]["message"]["content"]
        if not isinstance(answer, str) or answer.strip().upper() not in options:
            raise ValueError("Expected exactly one option letter")
        return answer.strip().upper()
    finally:
        conn.close()


def validate(tasks, answers):
    expected = {item["id"]:tasks["options"][item["task"]] for item in tasks["items"]}
    if len(expected) != len(tasks["items"]) or set(answers) != set(expected):
        raise ValueError("Include each case exactly once, with no extra IDs")
    for key, choices in expected.items():
        if answers[key] not in choices:
            raise ValueError(f"Invalid answer for {key}. Choose one of {list(choices)}")


def read_csv(path):
    answers = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        rows = csv.reader(f)
        if next(rows, []) != ["id","answer"]:
            raise ValueError("Expected id,answer columns")
        for key, value in rows:
            if key in answers:
                raise ValueError("Duplicate case ID")
            answers[key] = value.strip().upper()
    return answers


def validate_entry(tasks, digest, entry):
    if set(entry) != {"benchmark","model","method","answers"} or entry["benchmark"] != digest:
        raise ValueError("Incorrect benchmark version or unexpected fields")
    for field, limit in (("model", 100), ("method", 800)):
        v = entry[field]
        if not isinstance(v, str) or not v.strip() or len(v)>limit or not v.isprintable():
            raise ValueError(f"Provide {field} as one line of up to {limit} characters")
    validate(tasks, entry["answers"])


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--model", required=True, help="Model name and version")
    cli.add_argument("--method", required=True, help="How the model produced the answer")
    cli.add_argument("--output", type=Path, default=Path("submission.json"))
    source = cli.add_mutually_exclusive_group(required=True)
    source.add_argument("--csv", type=Path, help="Completed predictions template")
    source.add_argument("--port", type=int, help="Local OpenAI-compatible vision server")
    source.add_argument("--practice", action="store_true", help="Practice format with constant A")
    args = cli.parse_args()
    folder = Path(__file__).resolve().parent
    tasks, digest = load(folder)
    if args.output.exists():
        cli.error("Choose a new output filename")
    if args.practice and tasks["track"] != "synthetic":
        cli.error("Practice is only available for the synthetic kit")
    answers = read_csv(args.csv) if args.csv else {}
    if not args.csv:
        for item in tasks["items"]:
            key, task = item["id"], item["task"]
            image = (folder / (key+".png")).read_bytes()
            if hashlib.sha256(image).hexdigest() != item["sha256"]:
                raise ValueError("Image checksum mismatch")
            answers[key] = "A" if args.practice else predict(
                args.port, args.model, image, tasks["prompts"][task], tasks["options"][task])
    entry = dict(benchmark=digest,model=args.model,method=args.method,answers=answers)
    validate_entry(tasks,digest,entry)
    with args.output.open("x",encoding="utf8") as out:
        json.dump(entry,out,indent=2)
    print(f"Validated {len(answers)} answers. Saved {args.output} locally. Nothing uploaded.")


if __name__=="__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, TypeError, IndexError, http.client.HTTPException) as exc:
        raise SystemExit(f"Submission stopped. {exc}") from None
