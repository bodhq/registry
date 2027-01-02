<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/assets/banner-light.svg">
  <img src="docs/assets/banner.svg" alt="registry · Moduly" width="100%">
</picture>

<p align="center">Katalog komunitních modulů bodu. Balíčky vydávají autoři a jejich použití schvaluje škola.</p>

<p align="center">
  <a href="#prostředí">Spuštění</a> &nbsp;
  <a href="#návrh-vydání">Návrh</a> &nbsp;
  <a href="#sestavení-katalogu">Katalog</a> &nbsp;
  <a href="#místní-převzetí-školou">Převzetí</a>
</p>

Pro `registry.bodhq.cz` sestavujeme statický katalog v Astru. Autor spravuje
repozitář i vydání ve vlastním registru OCI. Bod zveřejňuje posouzené údaje
a odkaz na konkrétní otisk. O případném použití rozhoduje každá škola.

[Kontrolovaný katalog](catalog.json) obsahuje návrhy vydání modulů.
Každá položka nese původní manifest `module.json`, identifikátor vydavatele,
verzi modulu a jádra, licenci, odkaz OCI s otiskem a stav `unreviewed`.
Výchozí katalog je prázdný.

Registr používá stejné rozhraní jako [bodx](https://github.com/bodhq/bodx).
Návrh neuděluje oprávnění a školní instalátor ho nenačítá. Informace o původu,
licenci a obsahu artefaktu musí správce ověřit zvlášť.

## Prostředí

Použijte Python 3.12, Git a uv. Zdroj nástroje je veřejný v [bodhq/bodx](https://github.com/bodhq/bodx). Příkaz `uv sync` načte přesnou revizi nástroje
určenou v [pyproject.toml](pyproject.toml) i jeho závislosti z [uv.lock](uv.lock).

```sh
uv sync --locked
uv pip check
.venv/bin/python scripts/catalog.py check
```

Katalog používá referenční manifesty v `targets/`. Správce je přebírá jednou
pro každou podporovanou verzi jádra. Zvolte prověřený commit bodu a zkontrolujte
změnu referenčních dat odděleně od návrhů autorů.

```sh
uv run --locked python scripts/targets.py --bod "$BOD" --revision "$REVISION"
```

Příkaz čte manifesty přímo z úplného otisku commitu. Nezahrnuje místní změny
a odmítne přepsat již uloženou verzi jiným obsahem. Parametr `--against`
u `catalog.py` umožňuje samostatnou kontrolu nad jinou sestavou.
Veřejný index, web a podklady pro školy vždy používají reference správce.
Každá aktivní závislost musí být součástí jádra nebo mít zařazené vydání
pro danou verzi jádra. Při stažení poslední použitelné závislosti současně
stáhněte dotčená vydání. Škola ověřuje konkrétní výběr znovu proti vlastní
sestavě. Kontrola manifestů nespouští kód autora a nedokládá funkčnost API.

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
   popis a verzi. Povinná anotace `org.opencontainers.image.licenses`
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
uv run --locked python scripts/public_index.py --base "$BASE" --out dist/public.json
diff -u public.json dist/public.json
```

```sh
uv run --locked python scripts/public_index.py --base "$BASE"
python3 scripts/contracts.py
```

Soubor `public.json` obsahuje identitu, název, vydavatele, verze, stav,
licenci, závislosti, vlastní oprávnění a přítomnost webu. Adresa OCI je
dostupná jen na stránce zařazeného vydání. Po stažení stránka uchová historii
bez adresy balíčku. Již nasazené kopie se samy nezmění. Routery, tabulky, role,
podklady posouzení a neposouzené návrhy zůstávají uvnitř registru.

## Sestavení katalogu

Použijte Python 3.12, uv, Node.js podle `web/.nvmrc` a Corepack. Sestavení používá
uzamčenou verzi bodx. Statický web nepotřebuje školní API. Při kontrole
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

Příkaz `uv run --locked python tests/check_site.py` sestaví v dočasné složce
dvě ukázkové stránky modulů včetně stažené verze. Kontrolu provádí i CI.
Ukázkový index obsahuje pouze příznak náhledu a nelze ho převzít do školy.

Pro oddělený místní náhled připravte v adresáři `DEMO` fiktivní
`catalog.json`, `decisions.json` a odpovídající `public.json`, doklady v `proofs/` a veřejné klíče ukázkových vydavatelů v `trust/`. Používejte
domény končící na `.invalid`. Náhled je označený, nemá živé odkazy na
ukázkové repozitáře a sestavuje se mimo výstup k nasazení. Následující
příkazy spusťte z `web/`.

```sh
uv run --project .. --locked python ../scripts/site_data.py --preview "$DEMO"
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

Po převzetí `public.json` do školní aplikace porovnejte přehled s registrem.
Z pracovní kopie bodu se čtou pouze data. Prezentační web bodhq.cz má
vlastní přehled školních agend a plánů, vydání modulů nepřebírá.

```sh
python3 scripts/contracts.py --bod "$BOD"
```

GitHub Actions ověřuje Ruff, zámek uv, připnuté revize, zachování historie
a reprodukovatelnost veřejného přehledu. Do samostatných artefaktů uloží
`public.json` a sestavený web. Nasazení se nespouští.
Ruční běh `Check` navíc porovná přehled se zadanou revizí bodu
a ověří shodu podkladů s dokumentací bodu. Pro opakovatelnou kontrolu zadejte celý otisk commitu.
CI instaluje připnuté bodx a ověřuje dostupnost izolované kontroly. Před převzetím návrhu
proveďte místně ještě mypy a `catalog.py check` s důvěryhodným základem
a odpovídajícími verzemi bodu.

## Podpis vydání a ověření školou

Registr kontroluje podpis vydavatele nad kanonickým JSON z bodx. Před prvním
přijetím ověřte otisk veřejného klíče jiným kanálem a uložte samostatně
schválený klíč Ed25519 do `trust/<publisher>.pub`. Změnu tohoto souboru
posuzujte odděleně od návrhu vydání. Podpis autora sám o sobě nedokládá
bezpečnost balíčku. Při výměně klíče vyžaduje současný formát nové podpisy
všech aktivních vydání daného vydavatele.

Do `proofs/<sha256>/` patří `release.sig` a původní bajty `manifest.json`.
Hodnota `sha256` je otisk metadat v rozhodnutí registru. Před zařazením
zkontrolujte i anotace manifestu kvůli možným neveřejným údajům. Příkazy
`public_index.py` a `site_data.py` odmítnou aktivní vydání bez dokladů.
Stažení nevyžaduje dostupnost artefaktu. Web nepřebírá soubory z proofs.

Správce registru připraví předání v novém souboru mimo web. Obsahuje
veřejný index včetně stažení a metadata s podpisy pouze u aktivních vydání.
Před podpisem prověřte všechna zveřejňovaná pole včetně údajů z manifestů.

```sh
uv run --locked python scripts/school_bundle.py --source . --trust trust --out "$PRIVATE/bundle.json"
ssh-keygen -Y sign -f "$CATALOG_KEY" -n bod-catalog-v1 "$PRIVATE/bundle.json"
```

Z katalogu škole předejte pouze `bundle.json` a `bundle.json.sig` vedle sebe.
Proměnná `CATALOG` označuje cestu k souboru `bundle.json`. Do samostatné
složky `TRUST` uložte nezávisle ověřený klíč registru `catalog.pub`
a klíče vybraných vydavatelů, například `authors/demo.pub`.
Nástroj pro školu sestavte zvlášť příkazem
`python3 scripts/build_reviewer.py --out "$PRIVATE/reviewer.pyz"`.
Škola musí před spuštěním ověřit původ nástroje nezávisle na katalogu.
Proměnná `REVIEWER` označuje ověřený soubor pyz, `PYTHON` interpret
s instalovaným bodx a `BOD` místní zdroje cílové verze bodu.
Je nutné mít také OpenSSH. Plán, soukromé klíče
i soubory OCI uchovejte mimo tento repozitář a web. Příklad pro dva
fiktivní moduly

```sh
review_pair() {
  "$PYTHON" -I "$REVIEWER" --source "$CATALOG" \
    --against "$BOD" --trust "$TRUST" \
    --select library@0.1.0 book_sync@0.1.0 "$@"
}
review_pair --out "$PRIVATE/plan.json"
# po kontrole puvodu, opravneni, roli a zavislosti spravcem skoly
ssh-keygen -Y sign -f "$SCHOOL_KEY" -n bod-school-review-v1 "$PRIVATE/plan.json"
```

Před ověřením stáhněte každé schválené vydání do vlastní složky.
Do proměnných `LIBRARY_ARTIFACT` a `SYNC_ARTIFACT` vložte celé adresy
z ověřených metadat ve tvaru `registry.example.org/demo/library@sha256:…`.
Použijte konkrétní otisk z rozhodnutí školy i při návratu ke starší verzi.
Následující příklad používá ORAS 1.5. Značka za cestou k místnímu
adresáři slouží pouze k pojmenování stažené verze.

```sh
LAYOUTS="$PRIVATE/layouts"
mkdir -p "$LAYOUTS"
oras cp --to-oci-layout "$LIBRARY_ARTIFACT" "$LAYOUTS/library:0.1.0"
oras cp --to-oci-layout "$SYNC_ARTIFACT" "$LAYOUTS/book_sync:0.1.0"
review_pair --verify "$PRIVATE/plan.json" --school-key "$SCHOOL_KEY.pub" \
  --packages "$LAYOUTS"
```

Každý modul musí mít vlastní OCI layout v `$LAYOUTS/<id>`. Ověřuje se
manifest, konfigurace, velikost a otisk každé vrstvy, názvy a shoda
module.json. Podporovaný je jeden OCI manifest do 32 vrstev a celkem
256 MiB včetně konfigurace. Kontrola nerozbaluje archivy a neinstaluje kód.

Při další změně uveďte u obou příkazů poslední přijatý plán přes
`--previous` a veřejný klíč školy přes `--school-key`. Ponechte jen
požadovaná vydání, případně nahraďte celý výběr za `--empty`. Schvaluje
se i odebrání nebo návrat ke starší verzi. Bez aktuálního katalogu
nový plán neschvalujte. Škola musí nezávisle určit důvěryhodnou revizi
katalogu a uchovat poslední přijatý plán. Nástroj neumí sám zjistit,
zda mezitím vzniklo novější odvolání. Souhlas nezakládá oprávnění
k údajům školy ani přístup do běžící instalace.

## Místní převzetí školou

Výchozí `--verify` kontroluje podklady bez spuštění balíčku. Volba `--install`
navíc spouští registraci wheelu v dočasném kontejneru. Používejte pouze
prověřená vlastní vydání. Tato fáze je určená pro místní přejímku.
Nespouští trvalou službu a nedává modulu přístup k datům školy.

Příkaz `uv sync --locked` připraví prostředí s `bodx.sandbox.probe_release`. Potřebujete místní Docker a předem stažený obraz uvedený
v návodu bodx. Úložiště STORE je samostatný soukromý adresář jedné školy
s právy 0700. Pro každou školu použijte vlastní klíč. Uchovejte také
originální podklady OCI, poslední podepsaný plán a plán obnovy.

Po kontrole a podpisu z předchozího příkladu proveďte první převzetí.

```sh
review_pair --verify "$PRIVATE/plan.json" --school-key "$SCHOOL_KEY.pub" \
  --packages "$LAYOUTS" --install "$STORE"
"$PYTHON" -I "$REVIEWER" --against "$BOD" --source "$CATALOG" \
  --trust "$TRUST" --school-key "$SCHOOL_KEY.pub" --sync "$STORE"
```

- Instalátor zkontroluje návaznost na právě uložený souhlas a ověří vrstvy
  OCI. Kontejner dostane pouze konkrétní wheel do 8 MiB, očekávaná metadata
  a kontrolní nástroj. Obsah webové vrstvy se nenačítá do aplikace.
  Samotný návratový kód registrace nedokládá bezpečnost modulu.
- Všechny moduly se uloží v jedné transakci. Při chybě zůstane předchozí
  sestava. Další změna i návrat vyžadují nový podepsaný plán s vazbou
  na poslední plán a původní OCI pro každé vybrané vydání. Při odebrání
  celé sestavy použijte `--empty`, vynechte `--packages` a zachovejte
  `--previous`. Historie souhlasů a převzaté wheely zůstanou v soukromé
  databázi. Zálohujte ji spolu s rozhodnutími školy.
- Po každé změně a při převzetí nového podepsaného katalogu spusťte
  `--sync`. Znovu se ověří souhlas, katalog, podpisy vydavatelů a otisky
  uložených balíčků. Při stažení jediné závislosti se pozastaví celá
  sestava. Obnovení vyžaduje nové schválení. Zastaralá revize se odmítne.
  Nástroj sám nezískává novou revizi ze sítě.
- Pro hostitele je určen pouze podadresář `view` připojený pro čtení.
  Přehled se aktualizuje atomickou výměnou souboru `current.json`.
  Nesdílejte s hostitelem databázi, klíče, OCI ani Docker. Čas poslední
  kontroly není potvrzením, že zdrojový katalog byl nejnovější.

### Opakovaná kontrola instalace

Pro ověření po restartu přidejte k příkazu s `--sync` volby
`--probe --packages "$LAYOUTS"`. Nástroj znovu porovná verzi jádra, závislosti,
schválení školy, katalog a uložený balíček s ověřenými vrstvami OCI.
Každý modul projde registrací v novém kontejneru bez sítě a svazků.
Pozastavená sestava při této kontrole vrátí chybu. Běžné `--sync` žádný
kód autora nespouští. Do školního procesu se dynamicky neimportuje Python
ani web třetí strany. Přístup k živým údajům a provoz samostatných úloh
vyžadují zvláštní rozhraní.

Pro zkoušku v dočasné škole použijte po přípravě obrazu bodx
`uv run --locked python tests/check_install.py --against "$BOD"`.
Výchozí zkouška připraví Knihovnu bez webu, vytvoří metadata přes
`bodx pack`, podepíše dvě vydání a ověří instalaci, běh úlohy, aktualizaci,
schválený návrat a stažení vydání. Pracuje s místními vrstvami OCI.
Volby `--build ADRESÁŘ --version VERZE` umožní použít vlastní místní
sestavení místo generované knihovny. Podpisy, ukázková licence MIT a místní
adresy slouží pouze pro tento test. Nic se nezveřejňuje.

### Jednorázová úloha schválené verze

Správce školy může spustit úlohu modulu s oprávněním `<id>.jobs.run`.
Nejdřív si opatřete aktuální podepsaný katalog. Odpojená instalace se
o stažení vydání dozví až po doručení nového katalogu. Zadejte přesné
ID a verzi ze schválené sestavy, například `library@0.1.0`.

```sh
"$PYTHON" -I "$REVIEWER" --against "$BOD" --source "$CATALOG" \
  --trust "$TRUST" --school-key "$SCHOOL_KEY.pub" --sync "$STORE" \
  --packages "$LAYOUTS" --job "$SELECTION" --input request.json --result result.json
```

Nástroj před spuštěním zkontroluje celou sestavu. Spustí pouze zvolený
modul v jednorázovém kontejneru bez sítě a svazků. Předá mu obsah vstupního
objektu JSON. Používejte výhradně nesenzitivní data bez osobních údajů
a přístupových klíčů. Každý směr má limit 256 KiB. Výsledek se uloží do
nového souboru přístupného jen vlastníkovi. Jeho obsah považujte za
nedůvěryhodný a před použitím jej ověřte proti schématu úlohy.

### Jednorázový formulář správce

U schválených úloh s podporou `form.v1` lze místo souborů otevřít místní
formulář. Příkaz spusťte na svém počítači s Dockerem a důvěryhodným
prohlížečem. Nepřesměrovávejte port, nesdílejte odkaz ani výstup terminálu.

```sh
"$PYTHON" -I "$REVIEWER" --against "$BOD" --source "$CATALOG" \
  --trust "$TRUST" --school-key "$SCHOOL_KEY.pub" --sync "$STORE" \
  --packages "$LAYOUTS" --form "$SELECTION"
```

Odkaz platí na 127.0.0.1 nejvýše pět minut a přijme jedno platné odeslání.
Při odeslání nástroj znovu prověří souhlas, místní katalog a balíčky.
Podpisy aktualizujte spolu s katalogem. Výsledek se zobrazí jako text.
Obsah i popisky pocházejí od vydavatele. Nevkládejte osobní údaje ani hesla.
Nástroj neotevírá webový balíček autora a nepřipojuje se ke školnímu API.

#### Rozhraní pro autory

Nástroj pošle úloze v samostatném kontejneru `{"$bod":"form.v1"}`.
Odpovědí je popis nejvýše 12 vstupů a 12 výstupů, například

```json
{
  "format": "form.v1",
  "inputs": {
    "group": {"label": "Skupina", "choices": ["A", "B"]},
    "fields": {"label": "Názvy", "type": "identifiers"}
  },
  "outputs": {"count": "Počet názvů"}
}
```

Volby obsahují 1 až 64 identifikátorů. Seznam přijme 1 až 512 identifikátorů
oddělených mezerami nebo čárkami. Platí výraz `[A-Za-z0-9_][A-Za-z0-9_.-]{0,63}`.
Po odeslání přijde do nového kontejneru například
`{"group":"A","fields":["a","b"]}`. Úloha vrátí přesně deklarované klíče,
zde `{"count":2}`. Hodnotou může být celé číslo, krátký text do 80 znaků
nebo seznam až 512 takových hodnot. Platí i celkový limit zprávy 256 KiB.

### Spojení s knihovnou bodu

Pro jednu schválenou verzi s podporou `form.v1` můžete místo jednorázové
místní stránky spustit službu pro školní API. Jeden proces obsluhuje jednu
verzi a jeden požadavek současně. Volte pouze úlohy bez vedlejších účinků.
Pro každou školu oddělte prostředí, klíče, úložiště i adresář soketů.

```sh
"$PYTHON" -I "$REVIEWER" --against "$BOD" --source "$CATALOG" \
  --trust "$TRUST" --school-key "$SCHOOL_KEY.pub" --sync "$STORE" \
  --packages "$LAYOUTS" --form "$SELECTION" --worker "$SOCKET_DIR"
```

Použijte krátkou absolutní cestu v soukromém adresáři běhového prostředí
Linuxu. Vlastníkem musí být účet služby. Pro společnou skupinu služby a API
nastavte adresář na 0750 a zajistěte dědění této skupiny pro nové soubory.
Služba vytvoří `<id>.sock` s právy 0660. Přístup k soketu umožňuje
spustit úlohu, vyhraďte jej výlučně školnímu API. Účet API nesmí mít práva
Dockeru. Do BODu připojte pro čtení pouze přehled a adresář soketů,
nastavte `COMMUNITY_WORKER_DIRECTORY` a povolte `run_form` v konkrétním
pravidle viditelnosti školy.

Služba při startu ověří sestavu a popis úlohy. Při každém volání znovu
kontroluje vazbu na školu, schválený plán, podpisy a obsah balíčků. Změna
plánu vyžaduje nový souhlas a restart služby. Doručujte aktuální podepsaný
katalog i při dlouhém běhu. Ukončení přes SIGTERM počká na rozpracovanou
úlohu. Po pádu nejprve ověřte, že původní proces skončil. Služba sama
nepřepisuje cizí ani zbylý soket.

### Volitelný souhrn zařazení

Služba `--worker` podporuje vedle formuláře samostatnou zprávu pro
`record-summary.v1`. Správce schvaluje rozsah v BODu pro konkrétní verzi,
účet, roli, IZO, profil a období. Zapnutí formuláře souhrn nepovolí.
Adresář soketů vyhraďte pouze API, které provádí kontrolu identity a rozsahu.

Vazba na školu, plán a vydání zůstává u služby. Izolovaná úloha dostane
pouze označení protokolu a tři nezáporné celočíselné počty. Platí
`students <= placements <= records`. Při nulovém počtu žáků musí být
nulové i zbývající počty. Odpověď obsahuje jediný klíč `status` s hodnotou
`empty`, `disjoint` nebo `overlap`. Služba odmítne další pole i kombinaci
s formulářovými hodnotami. Před nasazením ověřte podporu protokolu v balíčku.

### Původ ve školním přehledu

Po ověření školní sestavy a podpisu vydání předává služba do místního
přehledu také `publisher` a `official`. Nejprve aktualizujte školní API
a web na verzi přijímající tato pole. Přehled se tvoří při synchronizaci.
Starší API s přísnou kontrolou formátu ho nemusí načíst.

Pro označení oficiálního vydání musí mít vydavatel ID `bodhq` a podpis
konkrétního vydání musí uspět proti `authors/bodhq.pub` i proti souboru
`bodhq.pub` přímo v adresáři důvěry školy. Druhý soubor je nezávisle
získaná důvěryhodná kopie veřejného klíče organizace. Nekopírujte ho
automaticky z podkladů vydavatele. Nejde o druhý podpis.

Bez ověřené kopie klíče ponechte soubor mimo adresář. Vydání pak nemá
oficiální označení. Nesouhlas podpisu s přítomným klíčem zastaví kontrolu.
Název, logo ani popis balíčku nerozhodují. Toto označení platí pro místní
přehled školy a nemění veřejný katalog ani schválená oprávnění.
