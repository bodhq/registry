"""overeni vydavatele nad kanonickymi metadaty vcetne otisku OCI."""

import re
import subprocess
import tempfile
from pathlib import Path


def verify_signature(
    payload: bytes, signature: Path | bytes, key: Path, namespace: str
) -> None:
    for source in (signature, key):
        if isinstance(source, bytes):
            if len(source) > 16384:
                raise ValueError("Příliš velký podpis.")
            continue
        if source.is_symlink() or not source.is_file() or source.stat().st_size > 16384:
            raise ValueError("Chybí podpis nebo důvěryhodný veřejný klíč.")
    line = key.read_text().strip()
    if not re.fullmatch(r"ssh-ed25519 [A-Za-z0-9+/=]+(?: [^\r\n]*)?", line):
        raise ValueError("Očekávám jediný veřejný klíč Ed25519.")
    with tempfile.TemporaryDirectory() as work:
        if isinstance(signature, bytes):
            raw = signature
            signature = Path(work) / "release.sig"
            signature.write_bytes(raw)
        allowed = Path(work) / "allowed"
        allowed.write_text("publisher " + " ".join(line.split()[:2]) + "\n")
        try:
            subprocess.run(
                [
                    "ssh-keygen",
                    "-Y",
                    "verify",
                    "-f",
                    str(allowed),
                    "-I",
                    "publisher",
                    "-n",
                    namespace,
                    "-s",
                    str(signature.resolve()),
                ],
                input=payload,
                capture_output=True,
                timeout=15,
                check=True,
            )
        except subprocess.SubprocessError:
            raise ValueError("Podpis neodpovídá vydání a klíči.") from None
