// SPDX-License-Identifier: Apache-2.0
// The server handles every form and link; JavaScript only enhances navigation.
document.documentElement.classList.add('js');
const toggle = document.querySelector('.menu-toggle');
const navigation = document.getElementById('main-nav');
toggle?.addEventListener('click', () => {
  const open = toggle.getAttribute('aria-expanded') !== 'true';
  toggle.setAttribute('aria-expanded', String(open));
  navigation.classList.toggle('open', open);
});
document.addEventListener('keydown', event => {
  if (event.key === 'Escape' && toggle?.getAttribute('aria-expanded') === 'true') {
    toggle.setAttribute('aria-expanded', 'false');
    navigation.classList.remove('open');
    toggle.focus();
  }
});
// On a phone the open menu covers the page. Close it when the focus moves past it.
document.addEventListener('focusin', event => {
  if (toggle?.getAttribute('aria-expanded') !== 'true') return;
  if (toggle.contains(event.target) || navigation.contains(event.target)) return;
  toggle.setAttribute('aria-expanded', 'false');
  navigation.classList.remove('open');
});
