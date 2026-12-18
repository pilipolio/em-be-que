"""Download the pinned SwiftF0 pitch tracker and its browser runtime for the local melody page (dist/melodie.html).

The page runs SwiftF0 (MIT, https://github.com/lars76/swift-f0) in a worker with ONNX Runtime Web (MIT,
https://github.com/microsoft/onnxruntime), from local files only. This script takes the runtime from the npm
package tarball and the model from the PyPI wheel, checks the hash of each download and the size of each file,
and puts them in dist/pitch/. Without them the page still draws ông ngoại's melody from anki/pitch.json,
but cannot follow a voice from the microphone.

Run from the repository root, then open http://127.0.0.1:8137/melodie.html:

    python3 scripts/build.py --standalone --practice
    python3 scripts/prepare_pitch.py
    python3 -m http.server 8137 --bind 127.0.0.1 --directory dist

Usage: python3 scripts/prepare_pitch.py
"""

import base64
import hashlib
import io
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

DESTINATION = Path(__file__).resolve().parent.parent / "dist" / "pitch"
RUNTIME_VERSION = "1.31.1"
RUNTIME_URL = f"https://registry.npmjs.org/onnxruntime-web/-/onnxruntime-web-{RUNTIME_VERSION}.tgz"
RUNTIME_SHA512 = "5GeH+bWQ+HxM10z7erGlsWqryrwMbSvm/1tkIsKTT48g0fI19VXVVC435t4t7VsPdSQeS7NmuZPXrQ73k82URw=="
# The single-thread WebAssembly build: no WebGPU, no cross-origin isolation needed.
RUNTIME_FILES = {
    "ort.wasm.min.mjs": 53725,
    "ort-wasm-simd-threaded.mjs": 24738,
    "ort-wasm-simd-threaded.wasm": 14848852,
}
MODEL_VERSION = "0.3.0"
MODEL_URL = (
    "https://files.pythonhosted.org/packages/07/21/ac6c76119a776e4281da61e22828f992bb2e34b74edfcd3987dca97a6180/"
    f"swift_f0-{MODEL_VERSION}-py3-none-any.whl"
)
MODEL_SHA256 = "d7240c7c94b1d3e8f0e0cd2701b79be89a0f23a19cd5f944895a6518ecad72f3"
MODEL_SIZE = 135090
NOTICE = f"""SwiftF0 {MODEL_VERSION} model.onnx: MIT licence, https://github.com/lars76/swift-f0
ONNX Runtime Web {RUNTIME_VERSION}: MIT licence, https://github.com/microsoft/onnxruntime
"""


def fetch(url: str) -> bytes:
    for attempt in range(3):
        try:
            with urlopen(url, timeout=60) as response:
                return response.read()
        except OSError as error:
            if attempt == 2:
                raise OSError(f"Could not download {url}. {error}") from error
            time.sleep(2**attempt)
    raise AssertionError


def ready(sizes: dict[str, int]) -> bool:
    paths = {DESTINATION / name: size for name, size in sizes.items()}
    return all(path.is_file() and path.stat().st_size == size for path, size in paths.items())


def save(name: str, data: bytes, size: int) -> None:
    if len(data) != size:
        raise OSError(f"{name}: expected {size} bytes, got {len(data)}")
    (DESTINATION / name).write_bytes(data)
    print(f"Wrote: dist/pitch/{name} ({size} bytes)", flush=True)


def main() -> None:
    DESTINATION.mkdir(parents=True, exist_ok=True)
    if ready(RUNTIME_FILES):
        print(f"Ready: ONNX Runtime Web {RUNTIME_VERSION}")
    else:
        print(f"Download: ONNX Runtime Web {RUNTIME_VERSION} (about 35 MB)", flush=True)
        archive = fetch(RUNTIME_URL)
        if base64.b64encode(hashlib.sha512(archive).digest()).decode() != RUNTIME_SHA512:
            raise OSError("The ONNX Runtime Web package does not match its pinned hash")
        with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
            for name, size in RUNTIME_FILES.items():
                member = package.extractfile(f"package/dist/{name}")
                if member is None:
                    raise OSError(f"{name} is missing from the package")
                save(name, member.read(), size)

    if ready({"model.onnx": MODEL_SIZE}):
        print(f"Ready: SwiftF0 {MODEL_VERSION}")
    else:
        print(f"Download: SwiftF0 {MODEL_VERSION}", flush=True)
        wheel = fetch(MODEL_URL)
        if hashlib.sha256(wheel).hexdigest() != MODEL_SHA256:
            raise OSError("The SwiftF0 wheel does not match its pinned hash")
        with zipfile.ZipFile(io.BytesIO(wheel)) as package:
            save("model.onnx", package.read("swift_f0/model.onnx"), MODEL_SIZE)
    (DESTINATION / "NOTICE.txt").write_text(NOTICE)


if __name__ == "__main__":
    try:
        main()
    except OSError as error:
        sys.exit(str(error))
