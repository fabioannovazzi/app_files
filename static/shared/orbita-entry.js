(() => {
  const directory = document.querySelector('#area-accounting .module-directory');
  const hero = document.querySelector('[data-function-page="browser-automation"] .pf-hero');
  if (!directory && !hero) return;
  let version = 0;
  async function refresh() {
    const current = ++version;
    document.getElementById('vera-accounting-access')?.remove();
    try {
      const response = await fetch('/orbita/access', {cache:'no-store',credentials:'same-origin'});
      if (!response.ok) return;
      const access = await response.json();
      if (current !== version || (!access.allowed && access.signedIn)) return;
      const lang = document.documentElement.lang.slice(0,2);
      const labels = {
        it:['Automazione contabile','Accedi alle funzioni riservate'],
        en:['Accounting Automation','Sign in to private functions'],
        fr:['Automatisation comptable','Accéder aux fonctions privées'],
        es:['Automatización contable','Acceder a funciones privadas'],
        de:['Buchhaltungsautomatisierung','Für private Funktionen anmelden']
      };
      const link = document.createElement('a');
      link.id = 'vera-accounting-access';
      link.href = access.allowed ? '/vera/automazione-contabile' : '/auth/page?redirect=' + encodeURIComponent(location.pathname+location.search);
      const label = (labels[lang] || labels.en)[access.allowed ? 0 : 1] + (access.allowed ? ' · Orbita' : '');
      if (directory) {
        link.className = 'module-row';
        const heading = document.createElement('h4');
        heading.textContent = label;
        link.append(heading,'↗');
        directory.prepend(link);
      } else {
        link.textContent = label + ' ↗';
        hero.querySelector('.pf-hero__aside')?.append(link);
      }
    } catch { /* Keep public functions usable when the membership check is unavailable. */ }
  }
  refresh();
  window.addEventListener('pageshow',event=>{ if (event.persisted) refresh(); });
  window.addEventListener('pagehide',()=>{version++;document.getElementById('vera-accounting-access')?.remove()});
  document.addEventListener('visibilitychange',()=>{if(!document.hidden) refresh()});
  new MutationObserver(refresh).observe(document.documentElement,{attributes:true,attributeFilter:['lang']});
})();
