(() => {
  const root = document.documentElement;
  const system = matchMedia("(prefers-color-scheme: dark)");
  const params = new URLSearchParams(location.search);
  root.classList.toggle(
    "dark",
    params.has("theme") ? params.get("theme") === "dark" : system.matches,
  );

  document.addEventListener("DOMContentLoaded", () => {
    const button = document.querySelector(".theme");
    function refresh() {
      const dark = root.classList.contains("dark");
      button.setAttribute("aria-pressed", String(dark));
      for (const link of document.querySelectorAll('a[href^="/"]')) {
        const url = new URL(link.href);
        if (!url.pathname.endsWith("/")) continue;
        if (dark === system.matches) url.searchParams.delete("theme");
        else url.searchParams.set("theme", dark ? "dark" : "light");
        link.setAttribute("href", url.pathname + url.search + url.hash);
      }
    }
    button.addEventListener("click", () => {
      const dark = root.classList.toggle("dark");
      const url = new URL(location.href);
      if (dark === system.matches) url.searchParams.delete("theme");
      else url.searchParams.set("theme", dark ? "dark" : "light");
      history.replaceState(null, "", url);
      refresh();
    });
    refresh();
  });
})();
