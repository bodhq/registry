# Místní registr datových profilů bodu

[Výchozí katalog](catalog.json) obsahuje jen metadata. Začíná prázdný.
Příkaz `propose` sestaví ze zadaných archivů nový soubor k posouzení.
Příkaz `check` zopakuje sestavení a porovná výsledek po bajtech.
Žádný z příkazů nic nepublikuje ani neinstaluje do školy.

## Příprava prostředí

Použijte Python 3.12, uv a důvěryhodný instalační balíček `.whl` projektu
`extension-kit`. Požadovanou verzi určuje `kit_version` v katalogu.
V následujícím příkladu je v adresáři `../extension-kit/dist/` právě jeden
takový soubor. Při instalaci z jiného místa zadejte cestu k němu.

```sh
uv venv --python 3.12
uv pip install ../extension-kit/dist/*.whl
uv pip check
.venv/bin/python scripts/catalog.py check
```

Poslední příkaz platí pro prázdný katalog. Pro každé zapsané vydání předejte
také odpovídající archiv. K běhu stačí nainstalovaný nástroj a tento repozitář.

## Návrh změny

Pro první průchod lze vytvořit smyšlený profil. Příkazy spouštějte z kořene
registru. Použijte nové výstupní cesty. Další vydání vyžaduje novou verzi.

```sh
.venv/bin/bodx init demo/osoby dist/osoby --license LICENSE
.venv/bin/bodx pack dist/osoby --out dist/archives
.venv/bin/python scripts/catalog.py propose dist/archives/*.zip --out dist/candidate.json
.venv/bin/python scripts/catalog.py check dist/archives/*.zip --catalog dist/candidate.json
```

Vždy zadejte všechny archivy včetně původních. Nástroj čte pouze cesty
z příkazové řádky. Ověří verzi nástroje a SHA-256 pravidel importu, zopakuje
vzorový převod a sestaví každý archiv znovu. Dvojice identifikátoru a verze
musí být jedinečná. Dřívější vydání musí zůstat beze změny. Katalog má limit
4 MiB a zaznamenává deklaraci, název archivu, jeho SHA-256, název souboru
s licencí a stav `unreviewed`. Všechna vydání v jednom katalogu používají
stejná pravidla importu.

Při kontrole změny už zapsané do `catalog.json` použijte jako základ
důvěryhodnou předchozí verzi. V následujícím příkladu je na místní větvi
`main` a návrh je v pracovní větvi.

```sh
mkdir -p dist
git show main:catalog.json > dist/base.json
.venv/bin/python scripts/catalog.py check dist/archives/*.zip --base dist/base.json
```

Bez `--base` se starší vydání porovnávají s aktuálním `catalog.json`.
Kontrola samotné pracovní kopie proto nedoloží zachování historie.
Změnu verze nástroje nebo pravidel posuďte zvlášť. Před převzetím ověřte
původ balíčku, licenci, názvy sloupců a celý obsah ukázky. Stav
`unreviewed` neposkytuje souhlas k instalaci. Ukázky ponechte v `dist/`.

## Kontroly před commitem

```sh
uvx ruff check scripts
uvx ruff format --check scripts
uvx mypy --python-executable .venv/bin/python scripts
```

Spusťte také `check` nad příslušnými archivy podle postupu výše.
