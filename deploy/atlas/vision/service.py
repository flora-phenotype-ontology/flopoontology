"""Plant traits from an uploaded image, for the atlas page /vision/ (FLOPOVision and FLOPOVision-Sheet).

    uvicorn service:app --host 127.0.0.1 --port 8790

GET  /vision/              the page (page.html)
POST /vision/api/predict   form fields: kind=photo|sheet, files=1-6 JPEG/PNG images (the page shrinks them first)
GET  /vision/api/health    {"ok": true} once the models are loaded

Photographs: FLOPOVision 0.1 heads on BioCLIP 2; several photographs are one plant (probabilities averaged).
Herbarium sheets: the release head of FLOPOVision-Sheet on the whole sheet plus 3 x 4 tiles, without the label
detector. Images are processed in memory and not stored. One request at a time (CPU).
"""

from __future__ import annotations

import asyncio
import io
import json
import math
import os
import threading
from pathlib import Path

import numpy as np
import torch
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse
from huggingface_hub import snapshot_download
from PIL import Image

from flopovision import FLOPOVision

HERE = Path(__file__).parent
MAX_FILES, MAX_BYTES, MAX_SIDE = 6, 8_000_000, 2400
torch.set_num_threads(int(os.environ.get("VISION_THREADS", "4")))
PHOTO_REPO, SHEET_REPO = "bio-ontology-research-group/FLOPOVision", "bio-ontology-research-group/FLOPOVision-Sheet"

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
LOCK = threading.Lock()
MODELS: dict = {}


def _load() -> None:
    photo = FLOPOVision()
    sheet_dir = Path(snapshot_download(SHEET_REPO, allow_patterns=["heads/release.json", "heads/head-5.pt"])) / "heads"
    cfg = json.loads((sheet_dir / "release.json").read_text())
    m = cfg["arm"]
    net = torch.nn.Sequential(torch.nn.Linear(cfg["input_dim"] + (cfg["tile_dim"] or 0), m["hidden"]), torch.nn.GELU(),
                              torch.nn.Dropout(m["drop"]), torch.nn.Linear(m["hidden"], cfg["n_class_outputs"] + len(cfg["size_traits"])))
    sd = torch.load(sheet_dir / "head-5.pt", map_location="cpu")
    net.load_state_dict({k.replace("out.", "", 1): v for k, v in sd.items()})
    MODELS.update(photo=photo, sheet=net.eval(), sheet_cfg=cfg)


threading.Thread(target=_load, daemon=True).start()


def _name(trait: str) -> str:
    return (trait.removeprefix("absent_") + " (present or absent)" if trait.startswith("absent_") else trait).replace("_", " ")


def _traits(probs: dict[str, dict[str, float]]) -> list[dict]:
    rows = []
    for trait, p in probs.items():
        ranked = sorted(p.items(), key=lambda kv: -kv[1])
        rows.append({"trait": _name(trait), "key": trait, "value": ranked[0][0], "probability": round(ranked[0][1], 3),
                     "others": [[c, round(q, 3)] for c, q in ranked[1:4]]})
    return sorted(rows, key=lambda r: -r["probability"])


def _views(img: Image.Image, nx: int = 3, ny: int = 4) -> list[Image.Image]:
    w0, h0 = img.size
    paper = tuple(int(x) for x in np.median(np.asarray(img.resize((64, 64), Image.BILINEAR)).reshape(-1, 3), 0))
    side = max(w0, h0)
    sq = Image.new("RGB", (side, side), paper)
    sq.paste(img, ((side - w0) // 2, (side - h0) // 2))
    out = [sq]
    nx, ny = (nx, ny) if h0 >= w0 else (ny, nx)
    s = min(max(math.ceil(w0 / nx), math.ceil(h0 / ny)), w0, h0)
    for yy in np.linspace(0, h0 - s, ny):
        for xx in np.linspace(0, w0 - s, nx):
            out.append(img.crop((int(xx), int(yy), int(xx) + s, int(yy) + s)))
    return out


@torch.no_grad()
def predict_photos(images: list[Image.Image]) -> dict:
    model = MODELS["photo"]
    x = torch.stack([model.transform(im) for im in images]).to(model.device)
    z = torch.nn.functional.normalize(model.encoder.encode_image(x).float(), dim=-1)
    probs = {}
    for trait, net in model.heads.items():
        p = torch.softmax(net(z), -1).mean(0).cpu()
        probs[trait] = dict(zip(model.config["traits"][trait]["classes"], map(float, p)))
    return {"traits": _traits(probs), "sizes": []}


@torch.no_grad()
def predict_sheets(images: list[Image.Image]) -> dict:
    """Several sheets of one species: class probabilities and sizes averaged over the sheets."""

    model, net, cfg = MODELS["photo"], MODELS["sheet"], MODELS["sheet_cfg"]
    logits = []
    for img in images:
        if max(img.size) > 2000:  # as in training: long side about 2,000 pixels
            img.thumbnail((2000, 2000))
        x = torch.stack([model.transform(v) for v in _views(img)]).to(model.device)
        e = torch.nn.functional.normalize(model.encoder.encode_image(x).float(), dim=-1)
        logits.append(net(torch.cat([e[0], e[1:].mean(0)])[None])[0].cpu().numpy())
    L = np.stack(logits)
    k, cal, prior = cfg["n_class_outputs"], cfg.get("calibration") or {}, cfg["class_prior"]
    probs = {}
    for j, t in enumerate(cfg["categorical_traits"]):
        cols = [c for c in cfg["output_index"][j] if c < k]
        T = float(np.exp(np.mean([np.log(cal["T"][f][j]) for f in range(5)]))) if cal else 1.0
        tau = float(np.mean([cal["tau"][f][j] for f in range(5)])) if cal else 0.0
        z = L[:, cols] / T
        z = z - z.max(1, keepdims=True)
        pr = (np.exp(z) / np.exp(z).sum(1, keepdims=True)).mean(0)
        adj = np.log(np.clip(pr, 1e-9, None)) - tau * np.log(np.array(prior[j][:len(cols)]))
        pr = np.exp(adj - adj.max())
        pr /= pr.sum()
        probs[t] = dict(zip(cfg["classes"][t], map(float, pr)))
    sizes = []
    for t, v in zip(cfg["size_traits"], L[:, k:].mean(0) * np.array(cfg["size_sd"]) + np.array(cfg["size_mean"])):
        value = 10 ** float(v)
        if t.startswith("n_"):
            sizes.append({"trait": "number of " + t[2:].replace("_", " "), "value": f"{value:.0f}" if value >= 10 else f"{value:.1f}"})
        elif "area" in t:
            sizes.append({"trait": t.replace("_", " "), "value": f"{value * 1e4:.3g} cm²"})
        else:
            sizes.append({"trait": t.replace("_", " "), "value": f"{value * 100:.3g} cm" if value < 1 else f"{value:.3g} m"})
    return {"traits": _traits(probs), "sizes": sizes}


@app.get("/vision/", response_class=HTMLResponse)
def page() -> str:
    return (HERE / "page.html").read_text(encoding="utf-8")


@app.get("/vision/api/health")
def health() -> JSONResponse:
    return JSONResponse({"ok": bool(MODELS)}, status_code=200 if MODELS else 503)


@app.post("/vision/api/predict")
async def predict(kind: str = Form(...), files: list[UploadFile] = File(...)) -> JSONResponse:
    if kind not in ("photo", "sheet"):
        raise HTTPException(400, "kind must be photo or sheet")
    if not MODELS:
        raise HTTPException(503, "The models are still loading; try again in a minute.")
    if not 1 <= len(files) <= MAX_FILES:
        raise HTTPException(400, f"Give 1 to {MAX_FILES} images.")
    images = []
    for f in files:
        data = await f.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "An image is larger than 8 MB.")
        try:
            img = Image.open(io.BytesIO(data))
            img.draft("RGB", (MAX_SIDE, MAX_SIDE))
            img = img.convert("RGB")
        except Exception:
            raise HTTPException(400, f"{f.filename} is not an image this service can read.")
        img.thumbnail((MAX_SIDE, MAX_SIDE))
        images.append(img)
    def run() -> dict:
        with LOCK:
            return predict_photos(images) if kind == "photo" else predict_sheets(images)

    result = await asyncio.to_thread(run)
    result.update(kind=kind, images=len(images))
    return JSONResponse(result)
