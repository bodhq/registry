# Registr komunitních modulů bodu

[Kontrolovaný katalog](catalog.json) obsahuje návrhy vydání modulů.
Každá položka nese původní manifest `module.json`, identifikátor vydavatele,
verzi modulu a jádra, licenci, odkaz OCI s otiskem a stav `unreviewed`.
Výchozí katalog je prázdný.

Registr používá stejné rozhraní jako [bodx](https://github.com/bodhq/extension-kit).
Návrh neuděluje oprávnění a školní instalátor ho nenačítá. Informace o původu,
licenci a obsahu artefaktu musí správce ověřit zvlášť.

## Převzetí vydání bodx

Ověřte původ artefaktu pro vybraný commit a jeho kontrolní součty. Po změně
revize a verze v `pyproject.toml` obnovte zámek příkazem `uv lock`.
Spusťte `python3 scripts/contracts.py --kit-lock ../release/uv.lock`.
Kontrola porovná verzi bodx a zdroj i verzi sdíleného validátoru.
U staršího vydání lze zámek získat příkazem
`git -C ../extension-kit show <commit>:uv.lock > /tmp/bodx-release.lock`
a předat tuto cestu. Shoda verzí sama nepotvrzuje původ vydání.
Převzetí katalogu školou se kontroluje samostatně přes `--bod` a `--site`.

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

## Zařazení do veřejného přehledu

Katalog je neměnný záznam přijatých návrhů. Označení `unreviewed` popisuje
jejich výchozí stav. Pro veřejný přehled platí samostatná historie rozhodnutí
v `decisions.json`. Výchozí seznam je prázdný. Každé rozhodnutí zvýší revizi
přehledu o jednu. Formát přehledu je nezávislý na verzi nástroje a katalogu.

1. Ověřte vydavatele, práva k distribuci, původ a obsah artefaktu, jeho
   oprávnění a kompatibilitu. Prověřte, že všechny zveřejňované názvy a popisy
   smějí na web. Záznam o posouzení uložte do soukromého návrhu změny.
2. Spočítejte otisk přesného souboru z `bodx pack` příkazem
   `python3 scripts/public_index.py --digest cesta/k/vydani.json`.
   Tento otisk identifikuje metadata vydání včetně jeho odkazu na artefakt.
3. Na konec pole `decisions` přidejte objekt s poli `id`, `sha256`, `status`
   a `version` v tomto pořadí. První stav je `listed`. Pro stažení připojte
   nové rozhodnutí se stejnou identitou a otiskem a stavem `withdrawn`.
   Historii neupravujte. Návrat vyžaduje novou verzi modulu.
4. Sestavte návrh do nového souboru. Po kontrole rozdílu přeneste výsledek
   do `public.json` a spusťte kontrolu bez `--out`. Pro `--base` použijte
   adresář s přijatým katalogem a historií před změnou.

```sh
python3 scripts/public_index.py --base "$BASE" --out dist/public.json
diff -u public.json dist/public.json
```

```sh
python3 scripts/public_index.py --base "$BASE"
python3 scripts/contracts.py
```

Veřejný soubor obsahuje pouze identitu, název, vydavatele, verze, stav, licenci,
závislosti, vlastní oprávnění a přítomnost webu. Odkazy OCI, routery, tabulky,
role, podklady posouzení a neposouzené návrhy zůstávají uvnitř registru.
Stažení je informace v novém snímku. Již nasazené kopie se samy nezmění.

## Kontrola napříč repozitáři

Po převzetí `public.json` do bodu a synchronizaci prezentačního webu zadejte
cesty k oběma pracovním kopiím. Příkaz porovná obsah vydání a shodu obou
validátorů. Z cílových stromů pouze čte soubory.

```sh
python3 scripts/contracts.py --bod "$BOD" --site "$SITE"
```

GitHub Actions ověřuje Ruff, zámek uv, připnuté revize, zachování historie
a reprodukovatelnost veřejného přehledu. Do artefaktu běhu uloží pouze
`public.json`. Ruční běh `Check` navíc porovná zadané revize obou veřejných
repozitářů. Pro opakovatelnou kontrolu zadejte celé otisky commitů.
Běh nemá přístup do soukromého repozitáře nástrojů. Před převzetím návrhu
proveďte místně ještě mypy a `catalog.py check` s důvěryhodným základem
a odpovídajícími verzemi bodu.
