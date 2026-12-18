"""Download the pinned Whisper assets for the local pronunciation game."""

import shutil
import sys
import time
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import urlopen

DESTINATION = Path(__file__).resolve().parent.parent / "dist" / "whisper"
TRANSFORMERS_VERSION = "2.17.2"
MODEL = "huuquyet/PhoWhisper-tiny"
MODEL_REVISION = "6d19be0aa195a75bb9c06f7fa4cb5672e25a9164"
RUNTIME_FILES = {
    "transformers.min.js": 897938,
    "ort-wasm-simd.wasm": 10014674,
    "ort-wasm.wasm": 9223228,
}
MODEL_FILES = {
    "config.json": 2245,
    "generation_config.json": 3772,
    "preprocessor_config.json": 339,
    "tokenizer.json": 2481202,
    "tokenizer_config.json": 283277,
    "onnx/encoder_model_quantized.onnx": 10113250,
    "onnx/decoder_model_merged_quantized.onnx": 30667374,
}


def download(url: str, destination: Path, size: int) -> None:
    relative_path = destination.relative_to(DESTINATION)
    if destination.is_file() and destination.stat().st_size == size:
        print(f"Ready: {relative_path}", flush=True)
        return

    destination.parent.mkdir(parents=True, exist_ok=True)
    print(f"Download: {relative_path}", flush=True)
    for attempt in range(3):
        try:
            with NamedTemporaryFile(dir=destination.parent, delete=False) as output:
                temporary_path = Path(output.name)
                try:
                    with urlopen(url, timeout=30) as response:
                        shutil.copyfileobj(response, output)
                    output.close()
                    if temporary_path.stat().st_size != size:
                        raise OSError(f"Expected {size} bytes")
                    temporary_path.replace(destination)
                finally:
                    temporary_path.unlink(missing_ok=True)
            return
        except OSError as error:
            if attempt == 2:
                raise OSError(f"Could not download {relative_path}. {error}") from error
            time.sleep(2**attempt)


def main() -> None:
    runtime_url = f"https://cdn.jsdelivr.net/npm/@xenova/transformers@{TRANSFORMERS_VERSION}/dist"
    model_url = f"https://huggingface.co/{MODEL}/resolve/{MODEL_REVISION}"
    for name, size in RUNTIME_FILES.items():
        download(f"{runtime_url}/{name}", DESTINATION / "runtime" / name, size)
    for name, size in MODEL_FILES.items():
        download(f"{model_url}/{name}", DESTINATION / "models" / MODEL / name, size)


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        sys.exit(str(error))
