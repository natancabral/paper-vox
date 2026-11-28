"""Runs inside .venv-chatterbox (its own Python packages). One JSON request per line on stdin:
{"text", "lang", "ref": reference voice .wav, "out": file for raw 16-bit samples}  ->  {"sr"} or {"error"} on stdout."""
import json
import os
import sys

# the protocol keeps the real stdout; everything the libraries print goes to stderr (the terminal)
proto = os.fdopen(os.dup(1), "w", encoding="utf-8", buffering=1)
os.dup2(2, 1)
sys.stdout = sys.stderr


def send(obj):
    proto.write(json.dumps(obj) + "\n")
    proto.flush()


try:
    import numpy as np
    import torch
    from chatterbox.mtl_tts import ChatterboxMultilingualTTS

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = ChatterboxMultilingualTTS.from_pretrained(device=device)
    print(f"Chatterbox running on {device}", file=sys.stderr)
except Exception as e:  # reported to the main program, which stops with the message
    send({"error": f"{e.__class__.__name__}: {e}"})
    sys.exit(1)
send({"ready": True})

EXAGGERATION, CFG = 0.6, 0.4  # a bit more expressive than the defaults (0.5, 0.5), still steady for long reading
current_ref = None
for line in sys.stdin:
    try:
        req = json.loads(line)
        if req["ref"] != current_ref:
            model.prepare_conditionals(req["ref"], exaggeration=EXAGGERATION)
            current_ref = req["ref"]
        with torch.inference_mode():
            wav = model.generate(req["text"], language_id=req["lang"], exaggeration=EXAGGERATION, cfg_weight=CFG)
        a = wav.squeeze(0).cpu().numpy()
        (np.clip(a, -1, 1) * 32767).astype(np.int16).tofile(req["out"])
        send({"sr": model.sr})
    except Exception as e:
        send({"error": f"{e.__class__.__name__}: {e}"})
