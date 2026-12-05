const menuTrigger = document.querySelector('[data-open-menu]');
const menuDrawer = document.getElementById('menu-interno');
const fallback = document.querySelector('[data-menu-fallback]');
const navigation = document.querySelector('[data-menu-content]');

if (menuTrigger && menuDrawer?.showModal && fallback && navigation) {
  menuDrawer.append(navigation);
  fallback.hidden = true;
  menuTrigger.hidden = false;

  menuTrigger.addEventListener('click', () => {
    menuDrawer.showModal();
    menuTrigger.setAttribute('aria-expanded', 'true');
  });

  menuDrawer.addEventListener('close', () => {
    menuTrigger.setAttribute('aria-expanded', 'false');
    menuTrigger.focus();
  });

  menuDrawer.addEventListener('click', (event) => {
    if (event.target !== menuDrawer) return;
    const bounds = menuDrawer.getBoundingClientRect();
    if (event.clientX < bounds.left || event.clientX > bounds.right ||
        event.clientY < bounds.top || event.clientY > bounds.bottom) {
      menuDrawer.close();
    }
  });
}
