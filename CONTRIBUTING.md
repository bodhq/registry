# Spolupráce

Během zpracování maturitní práce na projektu pracují pouze Eliáš Jan Procházka
a Filip Nagy. Externí příspěvky nyní nepřijímáme. Pro ukázky používejte jen
smyšlená data. Do Gitu nepatří školní exporty, přihlašovací údaje ani archivy.

Změny oddělte podle účelu. Používejte Conventional Commits s anglickou
hlavičkou v rozkazovacím způsobu do 72 znaků. Před commitem projděte
`git diff --staged` a kontroly uvedené v README.

## Společná pravidla kódu

Používej anglické identifikátory, PascalCase pro komponenty a pohledy,
snake_case pro soubory Pythonu a stručné komentáře vysvětlující důvod.
Dodržuj .editorconfig a formátovač projektu. Uživatelské texty piš
s diakritikou a respektuj lokalizaci.

Stránky Astro skládají rozložení a komponenty. Logiku prohlížeče ukládej do web/src/scripts. Kontrakty a ověřování katalogu patří do scripts. Podklady v adresáři vendor obnovuj pomocí docs_theme.py.

Z kořene repozitáře spusť `python3 .github/standards.py`. Stejnou kontrolu
spouští CI. Pravidla v `.github/standards.json` určují kontrolované oblasti,
vyžadované soubory a otisky. Při změně otisku nejprve ověř zdroj a popiš
důvod změny v PR. Kontrola struktury doplňuje lint, kontrolu typů a revizi.
