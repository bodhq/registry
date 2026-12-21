function normalize(value: string) {
  return value.toLocaleLowerCase("cs").normalize("NFD").replace(/\p{M}/gu, "");
}

function mount(form: HTMLFormElement) {
  const search = document.querySelector<HTMLElement>("#catalog-search")!;
  const query = search.querySelector("input")!;
  const shortcut = search.querySelector("kbd")!;
  if (/Mac|iPad|iPhone/.test(navigator.platform)) shortcut.textContent = "⌘ K";
  document.addEventListener("keydown", (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
      event.preventDefault();
      query.focus();
      query.select();
    }
  });
  const core = form.querySelector<HTMLSelectElement>('[name="core"]')!;
  const type = form.querySelector<HTMLSelectElement>('[name="type"]')!;
  const reset = document.querySelector<HTMLButtonElement>("#clear-filters")!;
  const count = document.querySelector<HTMLElement>(".count")!;
  const empty = document.querySelector<HTMLElement>("#no-results")!;
  const rows = Array.from(
    document.querySelectorAll<HTMLLIElement>(".results li"),
    (row) => ({
      row,
      versions: Array.from(row.querySelectorAll("a"), (link) => ({
        link,
        text: normalize(link.querySelector(".summary")?.textContent ?? ""),
      })),
    }),
  );

  const filters = [query, core, type];
  const initial = new URLSearchParams(location.search);
  for (const input of filters) input.value = initial.get(input.name) ?? "";

  function update() {
    const words = normalize(query.value.trim()).split(/\s+/);
    const filterVersion = Boolean(core.value || type.value);
    let visible = 0;
    for (const { row, versions } of rows) {
      // vsechny podminky musi splnit stejne vydani
      const match = versions.find(
        ({ link: { dataset }, text }) =>
          (!filterVersion || dataset.status === "listed") &&
          (!core.value || dataset.core === core.value) &&
          (!type.value || dataset.type === type.value) &&
          words.every((word) => text.includes(word)),
      );
      row.hidden = !match;
      for (const version of versions) version.link.hidden = version !== match;
      if (match) visible++;
    }
    const url = new URL(location.href);
    for (const input of filters) {
      if (input.value) url.searchParams.set(input.name, input.value);
      else url.searchParams.delete(input.name);
    }
    if (location.href !== url.href) history.replaceState(null, "", url);
    reset.hidden = !query.value && !filterVersion;
    count.textContent = String(visible);
    empty.hidden = visible > 0;
  }

  search.hidden = false;
  form.hidden = false;
  query.addEventListener("input", update);
  form.addEventListener("input", update);
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    update();
    document
      .querySelector<HTMLAnchorElement>(".results .module:not([hidden])")
      ?.focus();
  });
  reset.addEventListener("click", () => {
    form.reset();
    update();
    query.focus();
  });
  update();
}

const form = document.querySelector<HTMLFormElement>("form.filters");
if (form) mount(form);
