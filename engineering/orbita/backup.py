"""Synthetic vault backup only. Verification never extracts or replaces a file."""

import hashlib, io, json, re, subprocess, sys, zipfile
from pathlib import Path

ROOT = Path.home() / "Library/Application Support/OrbitaFactory"
TARGET = ".local/share/orbita-factory-backups"
MANIFEST = "8a96049b0cb8be0db2ada2ae3e5eb9481845ea783f4d44cccabc95b93b6271a4"


def validate(data):
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        manifest = z.read("manifest.json")
        if hashlib.sha256(manifest).hexdigest() != MANIFEST:
            raise ValueError("Reference manifest mismatch")
        hashes = json.loads(manifest)
        if len(z.namelist()) != len(hashes) + 1:
            raise ValueError("Unexpected archive members")
        for k, h in hashes.items():
            if hashlib.sha256(z.read(k)).hexdigest() != h:
                raise ValueError("Archive member mismatch")
    return len(hashes)


def cipher(action, data):
    return subprocess.run(
        [ROOT / "orbita-vault", action],
        input=data,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    ).stdout


def remote(command, data=b""):
    return subprocess.run(
        ["ssh", "-o", "BatchMode=yes", "myserver", command],
        input=data,
        stdout=subprocess.PIPE,
        check=True,
        timeout=90,
    ).stdout


def verify(digest):
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid digest")
    blob = remote(f"cat {TARGET}/{digest}.gcm")
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError("Remote copy mismatch")
    clear = cipher("open", blob)
    print("Authenticated archive, files verified:", validate(clear))
    return clear


def backup():
    data = (ROOT / "archive-v1.zip").read_bytes()
    validate(data)
    blob = cipher("seal", data)
    if cipher("open", blob) != data:
        raise ValueError("Local round trip failed")
    digest = hashlib.sha256(blob).hexdigest()
    remote(
        f"""set -eu
umask 077
install -d -m 700 {TARGET}
cd {TARGET}
set -C
cat > {digest}.partial
test "$(sha256sum {digest}.partial | cut -d ' ' -f1)" = {digest}
chmod 400 {digest}.partial
ln {digest}.partial {digest}.gcm
unlink {digest}.partial""",
        blob,
    )
    print("Remote receipt", digest)
    if verify(digest) != data:
        raise ValueError("Restore rehearsal failed")
    with (ROOT / "backup-receipts.txt").open("a") as f:
        f.write(digest + "\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["backup"]:
        backup()
    elif len(sys.argv) == 3 and sys.argv[1] == "verify":
        verify(sys.argv[2])
    else:
        raise SystemExit("Use backup or verify DIGEST")
