"""deklarativni formular bez HTML, skriptu nebo adres od autora modulu."""

import re
from html import escape
from urllib.parse import parse_qsl

from public_index import Document

KEY = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,47}")
IDENTIFIER = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}")
INVALID = "Modul neposkytuje platný formulář."


def label(value: object) -> str:
    if not isinstance(value, str) or not 1 <= len(value.strip()) <= len(value) <= 80:
        raise ValueError(INVALID)
    if not value.isprintable():
        raise ValueError(INVALID)
    return escape(value)


def page(selection: str, content: str) -> bytes:
    return f"""<!doctype html><html lang="cs"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Školní úloha</title>
<style>
:root{{color-scheme:light dark;font:100%/1.5 system-ui,sans-serif}}
body{{margin:0;background:light-dark(#f5f6f7,#151617);color:light-dark(#202124,#fafafa)}}
main{{max-width:34rem;margin:6vh auto;padding:clamp(16px,5vw,36px);
overflow-wrap:anywhere}}
small{{font-weight:650}} h1{{font-size:1.75rem;margin:.5rem 0}}
form,dl{{background:light-dark(white,#222426);border-radius:24px;
padding:clamp(16px,4vw,28px);margin:1.5rem 0}}
label,dt{{display:block;font-weight:600}}dd{{margin:.25rem 0 1.25rem}}
select,textarea,button{{box-sizing:border-box;font:inherit;width:100%;padding:.75rem;
border-radius:14px;border:1px solid GrayText;margin:.5rem 0 1rem}}
textarea{{resize:vertical}}button{{background:#c2f456;color:#162304;
border:0;font-weight:650;margin-bottom:0;cursor:pointer}}
:focus-visible{{outline:3px solid Highlight;outline-offset:3px}}
</style><main><small>bod / {escape(selection)}</small>{content}</main></html>
""".encode()


def form(selection: str, schema: Document) -> bytes:
    inputs, outputs = schema.get("inputs"), schema.get("outputs")
    if schema.get("format") != "form.v1" or set(schema) != {
        "format",
        "inputs",
        "outputs",
    }:
        raise ValueError(INVALID)
    for group in (inputs, outputs):
        if (
            not isinstance(group, dict)
            or not 1 <= len(group) <= 12
            or not all(KEY.fullmatch(key) for key in group)
        ):
            raise ValueError(INVALID)
    for title in schema["outputs"].values():
        label(title)
    parts = [
        "<h1>Spustit úlohu</h1><p>Popisky dodává autor modulu. "
        "Nevkládejte osobní údaje, hesla ani klíče.</p>"
        '<form method="post" autocomplete="off">'
    ]
    for key, spec in sorted(
        schema["inputs"].items(),
        key=lambda item: (
            "choices" not in item[1] if isinstance(item[1], dict) else True
        ),
    ):
        if not isinstance(spec, dict):
            raise ValueError(INVALID)
        parts.append(f'<label for="f-{key}">{label(spec.get("label"))}</label>')
        attrs = f'id="f-{key}" name="{key}" required'
        if set(spec) == {"label", "type"} and spec["type"] == "identifiers":
            parts.append(
                f'<small id="h-{key}">Oddělte názvy čárkou nebo mezerou.</small>'
                f'<textarea {attrs} aria-describedby="h-{key}" rows="4" '
                'maxlength="8192" spellcheck="false"></textarea>'
            )
        elif set(spec) == {"label", "choices"}:
            values = spec["choices"]
            if not isinstance(values, list) or not 1 <= len(values) <= 64:
                raise ValueError(INVALID)
            parts.append(f"<select {attrs}>")
            for item in values:
                if not isinstance(item, str) or not IDENTIFIER.fullmatch(item):
                    raise ValueError(INVALID)
                parts.append(f"<option>{item}</option>")
            parts.append("</select>")
        else:
            raise ValueError(INVALID)
    return page(selection, "".join(parts) + "<button>Spustit jednou</button></form>")


def decode(schema: Document, body: bytes) -> Document:
    pairs = parse_qsl(
        body.decode("ascii"),
        keep_blank_values=True,
        strict_parsing=True,
        errors="strict",
        max_num_fields=12,
    )
    values = dict(pairs)
    inputs = schema["inputs"]
    if len(pairs) != len(values) or values.keys() != inputs.keys():
        raise ValueError(INVALID)
    request: Document = {}
    for key, spec in inputs.items():
        value = values[key]
        if "choices" in spec:
            if value not in spec["choices"]:
                raise ValueError(INVALID)
            request[key] = value
        else:
            items = value.replace(",", " ").split()
            if (
                not 1 <= len(items) <= 512
                or len(value) > 8192
                or not all(IDENTIFIER.fullmatch(item) for item in items)
            ):
                raise ValueError(INVALID)
            request[key] = items
    return request


def result(selection: str, schema: Document, data: Document) -> bytes:
    outputs = schema["outputs"]
    if data.keys() != outputs.keys():
        raise ValueError(INVALID)
    parts = [
        "<h1>Výsledek úlohy</h1><p>Údaje poskytl modul. "
        "Před použitím je ověřte.</p><dl>"
    ]
    for key, title in outputs.items():
        raw = data[key]
        values = raw if isinstance(raw, list) else [raw]
        if len(values) > 512:
            raise ValueError(INVALID)
        text = ", ".join(
            str(item) if type(item) is int else label(item) for item in values
        )
        parts.append(f"<dt>{label(title)}</dt><dd>{text or 'Žádné'}</dd>")
    return page(selection, "".join(parts) + "</dl><p>Okno můžete zavřít.</p>")
