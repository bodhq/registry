# Registr komunitních modulů bodu

[Kontrolovaný katalog](catalog.json) obsahuje návrhy vydání modulů.
Každá položka nese původní manifest `module.json`, identifikátor vydavatele,
verzi modulu a jádra, licenci, odkaz OCI s otiskem a stav `unreviewed`.
Výchozí katalog je prázdný.

Registr používá stejné rozhraní jako [bodx](https://github.com/bodhq/extension-kit).
Návrh neuděluje oprávnění a školní instalátor ho nenačítá. Informace o původu,
licenci a obsahu artefaktu musí správce ověřit zvlášť.

## Prostředí

Použijte Python 3.12, Git a uv. Potřebujete právo číst soukromý repozitář
`bodhq/extension-kit`. Příkaz `uv sync` načte přesnou revizi nástroje
určenou v [pyproject.toml](pyproject.toml) i jeho závislosti z [uv.lock](uv.lock).

```sh
uv sync --locked
uv pip check
.venv/bin/python scripts/catalog.py check
```

Poslední příkaz stačí pro prázdný katalog. Jinak zadejte přes `--against`
zdrojový strom bodu nebo jeho důvěryhodný `release.json` pro každou verzi
jádra v katalogu. Tyto cesty určuje správce. Registr nestahuje artefakty
a nespouští kód modulů.

## Návrh vydání

Nastavte `BOD` na cestu k cílové sestavě. Do `dist/incoming/` vložte pouze
nové soubory JSON vytvořené příkazem `bodx pack`. Související moduly můžete
předat společně. Původní položky zůstanou v návrhu. Výstupní soubor musí být nový.

```sh
.venv/bin/python scripts/catalog.py propose dist/incoming/*.json \
  --against "$BOD" --out dist/candidate.json
.venv/bin/python scripts/catalog.py check --catalog dist/candidate.json --against "$BOD"
```

Příkaz kontroluje jedinečnost dvojice ID a verze i stálost vydavatele pro dané
ID. Pro každou verzi jádra prověří společně nejnovější vydání všech modulů.
Poté dosadí starší verze po jedné. Kontrola zahrnuje závislosti, cykly a kolize
tabulek a oprávnění. Některé kombinace starších verzí tím zůstávají neověřené.
Katalog má limit 8 MiB.

## Kontrola změny v Gitu

Výchozí základ je pracovní `catalog.json`. Při kontrole už upraveného souboru
předejte samostatný důvěryhodný základ. Následující příklad předpokládá,
že poslední přijatý katalog je v místní větvi `main`.

```sh
mkdir -p dist
git show main:catalog.json > dist/base.json
.venv/bin/python scripts/catalog.py check --against "$BOD" --base dist/base.json
uvx ruff check scripts
uvx ruff format --check scripts
uvx mypy --python-executable .venv/bin/python scripts
```

Při porovnání s předchozím katalogem musí zůstat každé vydání beze změny.
Formát 2 nahrazuje prázdný prototyp formátu 1 pro ukázky CSV. Původní ZIPy
a zkušební indexy nejsou vydání modulů. Přes `--base` lze při přechodu přijmout
pouze prázdný katalog starého formátu.

## Rozsah automatické kontroly

GitHub Actions ověřuje formát a lint skriptů a syntaxi JSON. Běh nemá
přístup do soukromého repozitáře nástrojů. Před převzetím návrhu proveďte
místně kontrolu typů a příkaz `check` s důvěryhodným základem a odpovídajícími
verzemi bodu. Úspěšný běh CI sám o sobě nepotvrzuje kompatibilitu vydání.
