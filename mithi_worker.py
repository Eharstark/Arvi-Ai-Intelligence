import sys
import json
import contextlib
from pathlib import Path

MITHI_DIR = Path.home() / "Ezhar/VoiceModels/mithi-tiny"
sys.path.insert(0, str(MITHI_DIR))

def send(data):
    sys.stdout.write(json.dumps(data, ensure_ascii=False) + "\n")
    sys.stdout.flush()

try:
    import torch
    torch.set_num_threads(4)

    with contextlib.redirect_stdout(sys.stderr):
        from run import Mithi
        tts = Mithi(device="cpu")

    send({"status": "ready"})

except Exception as error:
    send({"status": "startup_error", "error": str(error)})
    raise SystemExit(1)

for line in sys.stdin:
    try:
        request = json.loads(line)

        if request.get("command") == "shutdown":
            break

        text = request["text"]
        output_path = request["out"]

        with contextlib.redirect_stdout(sys.stderr):
            audio = tts.synthesize(
                text,
                lang="hi",
                voice="charvi"
            )
            tts.save(audio, output_path)

        send({"status": "success", "out": output_path})

    except Exception as error:
        send({"status": "error", "error": str(error)})
