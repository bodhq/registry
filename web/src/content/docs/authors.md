---
title: Vlastní modul
description: Jak připravit repozitář a vydání komunitního modulu pro bod.
---

Zdrojový kód i balíčky máte pod svým účtem. V registru bodu se zobrazují informace o vydání a odkazy k vám.

**Na maturitním projektu zatím pracují jen Eliáš Jan Procházka a Filip Nagy. Externí příspěvky ani žádosti o zařazení teď nepřijímáme.**

## Nový projekt, nebo fork?

Pro novou agendu založte vlastní repozitář ze šablony vytvořené pomocí `bodx init`. Zdrojový kód a návod najdete v [bodx](https://github.com/bodhq/bodx).

Pokud upravujete existující modul, zkontrolujte licenci původního projektu. Vytvořte fork jeho repozitáře, uveďte původ a zvolte nové ID modulu i vlastní názvy oprávnění a tabulek. Vydání publikujte pod svým účtem.

## Vydání u autora

Ověřte manifest vůči konkrétní verzi bodu. Vlastní sestavení publikujte do svého registru OCI. Pro každou verzi uchovejte adresu s otiskem `@sha256`. Pohyblivá značka sama nestačí.

Do anotací manifestu OCI přidejte adresu repozitáře `org.opencontainers.image.source`, popis modulu `org.opencontainers.image.description`, licenci `org.opencontainers.image.licenses` a verzi `org.opencontainers.image.version`. Verze i licence musí souhlasit s metadaty vydání z `bodx pack`.

## Kontrola před předáním

1. Pomocí `bodx check` ověřte identitu, oprávnění a závislosti vůči cílové sestavě. Pak spusťte `bodx test`.
2. Připravte metadata přes `bodx pack` a podepište je pomocí `bodx sign`. Uchovejte původní manifest OCI včetně přesného zápisu.
3. Připravte veřejný klíč k nezávislému ověření identity vydavatele a doložte podmínky distribuce kódu i přibalených dat. Soukromý klíč zůstává u vás.

[Postup správce registru](https://github.com/bodhq/registry#návrh-vydání) popisuje kontrolu a samostatné rozhodnutí o zveřejnění.

## Zařazení do katalogu

Správce posuzuje údaje o vydání, licenci, zdrojový kód a původ balíčku. Po zařazení bude mít modul stránku s historií verzí. Stažené vydání zůstane dohledatelné bez adresy balíčku.

[Vývojářská dokumentace](https://docs.bodhq.cz/development/setup/)
