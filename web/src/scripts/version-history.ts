function selectVersion() {
  const target = document.getElementById(location.hash.slice(1));
  if (!(target instanceof HTMLDetailsElement) || !target.closest(".history"))
    return;
  for (const row of document.querySelectorAll<HTMLDetailsElement>(
    ".history details",
  ))
    row.open = row === target;
  target.scrollIntoView({ block: "nearest" });
}
window.addEventListener("hashchange", selectVersion);
selectVersion();

for (const button of document.querySelectorAll<HTMLButtonElement>(".copy")) {
  if (!navigator.clipboard?.writeText) continue;
  button.hidden = false;
  const content = button.querySelector("span")!;
  const label = content.textContent;
  let timer: number;
  button.addEventListener("click", async () => {
    const code = button.parentElement!.querySelector("code")!;
    try {
      await navigator.clipboard.writeText(code.textContent ?? "");
      content.textContent = "Zkopírováno";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(code);
      window.getSelection()?.removeAllRanges();
      window.getSelection()?.addRange(range);
      content.textContent = "Zkopírujte ručně";
    }
    clearTimeout(timer);
    timer = window.setTimeout(() => {
      content.textContent = label;
    }, 2400);
  });
}
