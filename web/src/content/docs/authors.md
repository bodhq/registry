---
title: Vlastní modul
description: Jak připravit repozitář a vydání komunitního modulu pro bod.
---

Zdrojový kód i balíčky máte pod svým účtem. V registru bodu se zobrazují informace o vydání a odkazy k vám.

**Na maturitním projektu zatím pracují jen Eliáš Jan Procházka a Filip Nagy. Externí příspěvky ani žádosti o zařazení teď nepřijímáme.**

## Nový projekt, nebo fork?

Pro novou agendu založte vlastní repozitář ze šablony vytvořené pomocí `bodx init`. Nástroj je zatím dostupný autorům bodu.

Pokud upravujete existující modul, zkontrolujte licenci původního projektu. Vytvořte fork jeho repozitáře, uveďte původ a zvolte nové ID modulu i vlastní názvy oprávnění a tabulek. Vydání publikujte pod svým účtem.

## Vydání u autora

Ověřte manifest vůči konkrétní verzi bodu. Vlastní sestavení publikujte do svého registru OCI. Pro každou verzi uchovejte adresu s otiskem `@sha256`. Pohyblivá značka sama nestačí.

Do anotací manifestu OCI přidejte adresu repozitáře `org.opencontainers.image.source`, popis modulu `org.opencontainers.image.description` a verzi `org.opencontainers.image.version`. Verze musí souhlasit s metadaty vydání z `bodx pack`.

## Zařazení do katalogu

Správce posuzuje údaje o vydání, licenci, zdrojový kód a původ balíčku. Po zařazení bude mít modul stránku s historií verzí. Stažené vydání zůstane dohledatelné bez adresy balíčku.

[Vývojářská dokumentace](https://docs.bodhq.cz/development/setup/)
