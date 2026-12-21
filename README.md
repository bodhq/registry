# Registr komunitních modulů bodu

Pro `registry.bodhq.cz` sestavujeme statický katalog v Astru. Autor spravuje
repozitář i vydání ve vlastním registru OCI. Bod zveřejňuje posouzené údaje
a odkaz na konkrétní otisk. O případném použití rozhoduje každá škola.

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

## Zařazení do veřejného přehledu

Katalog je neměnný záznam přijatých návrhů. Označení `unreviewed` popisuje
jejich výchozí stav. Pro veřejný přehled platí samostatná historie rozhodnutí
v `decisions.json`. Výchozí seznam je prázdný. Každé rozhodnutí zvýší revizi
přehledu o jednu. Formát přehledu je nezávislý na verzi nástroje a katalogu.

1. Ověřte vydavatele, práva k distribuci, původ a obsah artefaktu, jeho
   oprávnění a kompatibilitu. Prověřte, že všechny zveřejňované názvy a popisy
   smějí na web. Záznam o posouzení uložte do soukromého návrhu změny.
2. Stáhněte pomocí ORAS přesné bajty manifestu nebo indexu OCI. Proměnná
   `ARTIFACT` obsahuje hodnotu `artifact` včetně `@sha256` ze souboru vydání.
   Nástroj porovná otisk a verzi s údaji z `bodx pack`. Z anotací
   `org.opencontainers.image.source`, `org.opencontainers.image.description`
   a `org.opencontainers.image.version` převezme adresu repozitáře, krátký
   popis a verzi. Je-li uvedena anotace `org.opencontainers.image.licenses`,
   musí odpovídat licenci vydání. Pro odvozený modul doplňte k příkazu
   `listing.py` volbu `--fork-of` s HTTPS adresou původního repozitáře.

   ```sh
   oras manifest fetch -o dist/manifest.json "$ARTIFACT"
   python3 scripts/listing.py "$RELEASE" dist/manifest.json > dist/decision.json
   ```

   `RELEASE` je cesta k původním metadatům vydání. Otisk `sha256` v rozhodnutí
   patří těmto metadatům. Otisk v adrese OCI patří manifestu. Samotná shoda
   otisků neprokazuje identitu autora ani důvěryhodnost obsahu.
3. Po posouzení přidejte navržený objekt na konec pole `decisions`.
   Rozhodnutí `listed` zveřejní na webu jen výslovně schválené údaje v
   `listing` spolu s údaji z přehledu. Adresa artefaktu musí přesně odpovídat
   vydání. Pro stažení připojte nové rozhodnutí se stejnými poli `id`,
   `sha256`, `version` a stavem `withdrawn`, bez `listing`. Historii
   neupravujte. Návrat vyžaduje novou verzi modulu.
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

Soubor `public.json` obsahuje identitu, název, vydavatele, verze, stav,
licenci, závislosti, vlastní oprávnění a přítomnost webu. Adresa OCI je
dostupná jen na stránce zařazeného vydání. Po stažení stránka uchová historii
bez adresy balíčku. Již nasazené kopie se samy nezmění. Routery, tabulky, role,
podklady posouzení a neposouzené návrhy zůstávají uvnitř registru.

## Sestavení katalogu

Použijte Python 3.12, Node.js podle `web/.nvmrc` a Corepack. Samostatný web
nepotřebuje školní API ani přístup k nástrojům pro autory. Při kontrole
a sestavení `scripts/site_data.py` znovu vypočítá přehled, ověří jeho shodu
s `public.json` a připraví data pro Astro Content Collections. Každé
zveřejněné vydání musí mít schválený popis a odkazy.

```sh
cd web
corepack pnpm install --frozen-lockfile --ignore-scripts
corepack pnpm check
corepack pnpm build
cmp ../public.json dist/public.json
corepack pnpm preview --host 127.0.0.1
```

K nasazení slouží pouze obsah `web/dist/`. Podklady registru ani složku
`web/.generated/` na hosting nekopírujte. Licenční texty jsou ve `web/public/assets/`.

Pro oddělený místní náhled připravte v adresáři `DEMO` fiktivní
`catalog.json`, `decisions.json` a odpovídající `public.json`. Používejte
domény končící na `.invalid`. Náhled je označený, nemá živé odkazy na
ukázkové repozitáře a sestavuje se mimo výstup k nasazení. Následující
příkazy spusťte z `web/`.

```sh
python3 ../scripts/site_data.py --preview "$DEMO"
corepack pnpm exec astro build --outDir ../dist/preview
corepack pnpm catalog
python3 -m http.server --bind 127.0.0.1 --directory ../dist/preview
```

## Vzhled podle dokumentace bodu

Registr používá stejné verze Astra a Starlightu jako `apps/docs` v bodu.
Starlight zajišťuje navigaci a volbu světlého, tmavého nebo automatického
motivu. Volba platí pro tuto doménu. Vyhledávání na úvodní stránce filtruje
vydání přímo v katalogu.

Zdrojové styly, chování tlačítek, loga a písmo spravujeme v repozitáři bodu.
Registr obsahuje jejich kopii, aby se dal sestavit samostatně. Z kořene
registru ověříte shodu s pracovní kopií bodu příkazem

```sh
python3 scripts/docs_theme.py --bod "$BOD"
```

Při změně předlohy nejprve sjednoťte verze závislostí ve `web/package.json`.
Pak přidejte k příkazu `--write`, projděte změny a znovu spusťte kontrolu
i sestavení katalogu. Styly pro vyhledávání, filtry a detail vydání patří
do `web/src/site.css`. Soubory ve `web/src/vendor/bod/` neupravujte ručně.

## Kontrola napříč repozitáři

Po převzetí `public.json` do bodu a synchronizaci prezentačního webu zadejte
cesty k oběma pracovním kopiím. Příkaz porovná obsah vydání a shodu obou
validátorů. Z cílových stromů pouze čte soubory.

```sh
python3 scripts/contracts.py --bod "$BOD" --site "$SITE"
```

GitHub Actions ověřuje Ruff, zámek uv, připnuté revize, zachování historie
a reprodukovatelnost veřejného přehledu. Do samostatných artefaktů uloží
`public.json` a sestavený web. Nasazení se nespouští.
Ruční běh `Check` navíc porovná zadané revize obou veřejných repozitářů
a ověří shodu podkladů s dokumentací bodu. Pro opakovatelnou kontrolu zadejte celé otisky commitů.
Běh nemá přístup do soukromého repozitáře nástrojů. Před převzetím návrhu
proveďte místně ještě mypy a `catalog.py check` s důvěryhodným základem
a odpovídajícími verzemi bodu.
