import numpy as np  # works with long lists of numbers
import torch  # PyTorch. It must come before Whisper, so Whisper can find the NVIDIA files
from faster_whisper import WhisperModel  # the speech-to-text tool

if not torch.cuda.is_available():  # PyTorch cannot see the graphics card
    raise SystemExit("The graphics card was not found.")  # stop with a clear message
print("Graphics card:", torch.cuda.get_device_name(0))  # we want to see RTX 4050

silence = np.zeros(16000 * 5, dtype=np.float32)  # 5 seconds of silence, enough for a quick test
model = WhisperModel("small", device="cuda", compute_type="float16")  # load Whisper on the graphics card
list(model.transcribe(silence, language="en")[0])  # run it once
print("Whisper works on the graphics card!")  # everything is fine