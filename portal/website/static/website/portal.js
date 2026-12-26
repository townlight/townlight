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
// Copy and print need JavaScript, so the page shows their buttons only here.
for (const button of document.querySelectorAll('[data-copy],[data-print]')) {
  button.hidden = false;
  button.addEventListener('click', async () => {
    if (button.hasAttribute('data-print')) { window.print(); return; }
    const source = document.getElementById(button.dataset.copy);
    const said = document.getElementById(button.dataset.says);
    try {
      await navigator.clipboard.writeText(source.textContent.trim());
      said.textContent = 'The link is copied.';
    } catch {
      getSelection().selectAllChildren(source);
      said.textContent = 'The link is selected. Copy it now.';
    }
  });
}
