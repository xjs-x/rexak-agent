"""Export a Docker image as a binary-safe, size-checked upload archive."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

MAX_UPLOAD_BYTES = 3_000_000_000


def export_image(image: str, output: Path) -> dict[str, str | int]:
    output = output.expanduser().absolute()
    if output.exists():
        raise FileExistsError("Upload archive already exists")
    output.parent.mkdir(parents=True, exist_ok=True)
    partial = output.with_name(output.name + ".partial")
    # Exclusive creation protects both existing archives and concurrent exports.
    raw = partial.open("xb")
    try:
        with raw:
            process = subprocess.Popen(["docker", "save", image], stdout=subprocess.PIPE)
            assert process.stdout is not None
            source = process.stdout
            try:
                with gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as archive:
                    while chunk := source.read(1024 * 1024):
                        archive.write(chunk)
                        if raw.tell() > MAX_UPLOAD_BYTES:
                            raise ValueError("Compressed image exceeds the 3 GB upload limit")
                if process.wait() != 0:
                    raise RuntimeError("Docker image export failed")
            finally:
                if process.poll() is None:
                    process.terminate()
                    process.wait(timeout=30)
                source.close()
        if partial.stat().st_size > MAX_UPLOAD_BYTES:
            raise ValueError("Compressed image exceeds the 3 GB upload limit")
        output.hardlink_to(partial)
        partial.unlink()
    except BaseException:
        partial.unlink(missing_ok=True)
        raise
    with output.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return {
        "image": image,
        "archive": str(output),
        "bytes": output.stat().st_size,
        "sha256": digest,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--image", default="rexak-tsecbench:v2")
    args = parser.parse_args()
    print(json.dumps(export_image(args.image, args.output), ensure_ascii=False, indent=2))
