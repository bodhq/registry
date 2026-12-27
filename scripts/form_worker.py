"""mistni spojeni jedne schvalene ulohy s API skoly."""

import json
import os
import signal
import socket
import sqlite3
from collections.abc import Callable
from pathlib import Path
from types import FrameType
from urllib.parse import urlencode

from job_form import decode, form, result
from public_index import Document, encode

LIMIT = 256 * 1024


def handle(
    packet: bytes,
    selection: str,
    binding: Document,
    execute: Callable[[Document], Document],
    schema: Document,
) -> bytes:
    request = json.loads(packet)
    binding_keys = {"school", "plan", "selection"}
    if not isinstance(request, dict) or set(request) not in (
        binding_keys | {"values"},
        binding_keys | {"record_summary"},
    ):
        raise ValueError
    if (
        request["selection"] != selection
        or request["school"] != binding["school"]
        or request["plan"] != binding["plan"]
    ):
        raise ValueError
    if "record_summary" in request:
        counts = request["record_summary"]
        if (
            not isinstance(counts, dict)
            or set(counts) != {"records", "students", "placements"}
            or any(type(value) is not int for value in counts.values())
            or not 0 <= counts["students"] <= counts["placements"] <= counts["records"]
            or (counts["students"] == 0 and counts["records"] != 0)
        ):
            raise ValueError
        # vazba instalace zustava v procesu spravce, modul dostane pouze pocty
        outcome = execute({"$bod": "record-summary.v1", **counts})
        if set(outcome) != {"status"} or outcome["status"] not in (
            "empty",
            "overlap",
            "disjoint",
        ):
            raise ValueError
        return encode(outcome)
    values = request["values"]
    if values is None:
        fresh = execute({"$bod": "form.v1"})
        if fresh != schema:
            raise ValueError
        return encode(schema)
    if not isinstance(values, dict) or not all(
        isinstance(v, str) for v in values.values()
    ):
        raise ValueError
    data = execute(decode(schema, urlencode(values).encode("ascii")))
    result(selection, schema, data)
    return encode({"outputs": schema["outputs"], "data": data})


def listen(
    directory: Path,
    selection: str,
    binding: Document,
    execute: Callable[[Document], Document],
) -> None:
    # adresar spravuje pouze vlastnik, skupina API smi pristoupit k soketu
    if (
        not directory.is_absolute()
        or directory.is_symlink()
        or not directory.is_dir()
        or directory.stat().st_uid != os.geteuid()
        or directory.stat().st_mode & 0o027
    ):
        raise ValueError("Použijte vlastní adresář s právy 0750 nebo 0700.")
    schema = execute({"$bod": "form.v1"})
    form(selection, schema)
    path = directory / (selection.split("@")[0] + ".sock")
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as server:
        server.bind(str(path))
        try:
            path.chmod(0o660)
            server.listen(1)
            print("Školní úloha je připravena.", flush=True)
            stopping = False

            def stop(signum: int, frame: FrameType | None) -> None:
                nonlocal stopping
                stopping = True

            signal.signal(signal.SIGTERM, stop)
            signal.signal(signal.SIGINT, stop)
            server.settimeout(1)
            while not stopping:
                try:
                    connection, _ = server.accept()
                except TimeoutError:
                    continue
                with connection:
                    connection.settimeout(5)
                    try:
                        with connection.makefile("rb") as stream:
                            packet = stream.readline(LIMIT + 1)
                        if len(packet) > LIMIT or not packet.endswith(b"\n"):
                            raise ValueError
                        reply = handle(packet, selection, binding, execute, schema)
                        if len(reply) > LIMIT:
                            raise ValueError
                        connection.sendall(reply)
                    except (
                        OSError,
                        ValueError,
                        TypeError,
                        KeyError,
                        RecursionError,
                        sqlite3.Error,
                    ):
                        # uzavreni bez odpovedi nezverejni vstup ani chyby modulu
                        continue
        finally:
            path.unlink(missing_ok=True)
