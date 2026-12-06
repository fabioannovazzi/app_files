(() => {
  const switcher = document.querySelector("[data-benchmark-language]");
  const english = new URLSearchParams(location.search).get("lang") === "en";

  function updateLanguageLink() {
    const url = new URL(location.href);
    if (english) url.searchParams.delete("lang");
    else url.searchParams.set("lang", "en");
    switcher.href = url.href;
  }

  updateLanguageLink();
  window.addEventListener("hashchange", updateLanguageLink);
  window.addEventListener("popstate", updateLanguageLink);
  window.addEventListener("benchmark-url-change", updateLanguageLink);

  if (!english) return;
  document.documentElement.lang = "en";
  switcher.textContent = "Italiano";
  switcher.lang = "it";
  switcher.hreflang = "it";

  for (const element of document.querySelectorAll("[data-en]")) {
    element.textContent = element.dataset.en;
  }
  for (const attribute of ["aria-label", "content", "href", "placeholder", "title"]) {
    for (const element of document.querySelectorAll(`[data-en-${attribute}]`)) {
      element.setAttribute(attribute, element.getAttribute(`data-en-${attribute}`));
    }
  }
  for (const element of document.querySelectorAll("[data-english-only]")) {
    element.hidden = false;
  }
  for (const cell of document.querySelectorAll("[data-localize-counts] td")) {
    for (const child of cell.childNodes) {
      if (child.nodeType === Node.TEXT_NODE) {
        child.data = child.data.replace(/(?<=\d)\.(?=\d{3}\b)/g, ",");
      }
    }
  }
})();
