"""Transport for image-only requests. No redirects, proxy discovery or saved credentials."""
import base64
import http.client
import io
import json
import os
import re

HOSTS = {"openai":("api.openai.com","OPENAI_API_KEY"),
         "anthropic":("api.anthropic.com","ANTHROPIC_API_KEY"),
         "gemini":("generativelanguage.googleapis.com","GEMINI_API_KEY")}


def payload(kind, model, prompt, image, key):
    buf = io.BytesIO()
    image.save(buf, format="PNG")
    data = base64.b64encode(buf.getvalue()).decode("ascii")
    uri = "data:image/png;base64," + data
    text = {"type":"text","text":prompt}
    if kind == "anthropic":
        content = [{"type":"image","source":{"type":"base64","media_type":"image/png","data":data}},text]
        return "/v1/messages", {"x-api-key":key,"anthropic-version":"2023-06-01"}, {
            "model":model,"max_tokens":128,"messages":[{"role":"user","content":content}]}
    if kind == "gemini":
        parts = [{"inline_data":{"mime_type":"image/png","data":data}},{"text":prompt}]
        return "/v1beta/models/"+model+":generateContent", {"x-goog-api-key":key}, {
            "contents":[{"parts":parts}],"generationConfig":{"maxOutputTokens":512}}
    if kind == "openai":
        content = [{"type":"input_image","image_url":uri},{"type":"input_text","text":prompt}]
        return "/v1/responses", {"Authorization":"Bearer "+key}, {
            "model":model,"store":False,"max_output_tokens":512,"input":[{"role":"user","content":content}]}
    if kind != "local":
        raise ValueError("Unsupported provider")
    content = [{"type":"image_url","image_url":{"url":uri}},text]
    return "/v1/chat/completions", {}, {
        "model":model,"max_tokens":128,"messages":[{"role":"user","content":content}]}


def decode(kind, obj):
    if kind == "local":
        return obj["choices"][0]["message"]["content"]
    if kind == "gemini":
        return "".join(p.get("text","") for p in obj["candidates"][0]["content"]["parts"] if not p.get("thought"))
    if kind == "anthropic":
        return "".join(p["text"] for p in obj["content"] if p["type"]=="text")
    return "".join(p["text"] for m in obj["output"] for p in m.get("content",[]) if p["type"]=="output_text")


class RunError(Exception):
    pass


class Adapter:
    def __init__(self, kind, model, port, *, synthetic, offline=False):
        if not synthetic and (kind!="local" or not offline):
            raise RunError("Film data stays local.")
        self.kind,self.model,self.port = kind,model,port
        self.tokens = self.requests = 0
        self.versions = set()

    def ask(self, image, prompt, choices):
        kind = self.kind
        if kind=="local":
            conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=90)
            key = ""
        else:
            host,env = HOSTS[kind]
            key = os.environ.get(env)
            if not key:
                raise RunError("Missing "+env+" in the server environment.")
            conn = http.client.HTTPSConnection(host, timeout=90)
        path,headers,body = payload(kind,self.model,prompt,image,key)
        headers["Content-Type"]="application/json"
        try:
            self.requests += 1
            conn.request("POST",path,json.dumps(body),headers)
            response = conn.getresponse()
            if response.status!=200:
                raise RunError("Provider returned HTTP "+str(response.status))
            obj = json.loads(response.read(1000000))
            answer = decode(kind,obj).strip().rstrip(".").lower()
            usage = obj.get("usage",obj.get("usageMetadata",{}))
            self.tokens += int(usage.get("total_tokens",usage.get("totalTokenCount",
                usage.get("input_tokens",0)+usage.get("output_tokens",0))))
            version = obj.get("model") or obj.get("modelVersion")
            if isinstance(version,str) and re.fullmatch(r"[\w./:-]{1,120}",version):
                self.versions.add(version)
        except RunError:
            raise
        except Exception:
            raise RunError("No usable response. Check the endpoint, model ID and image support.") from None
        finally:
            conn.close()
        for option in choices:
            if answer==option.lower():
                return option
        raise RunError("Expected one of "+", ".join(choices)+". Run excluded.")
