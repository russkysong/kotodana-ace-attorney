// The reader inside the frame reports by message, because pages opened from disk may not look into each other.
(() => {
  const LAST_SCENE = `ace-attorney.last-scene.${document.body.dataset.game}`;
  const gameTitle = document.title;
  const frame = document.querySelector('iframe');
  const links = [...document.querySelectorAll('.scene-link')];
  const cases = [...document.querySelectorAll('.case')];
  const fileOf = (link) => link.getAttribute('href');
  const linkTo = (file) => links.find((link) => fileOf(link) === file);
  const addressOf = (link) => `#${fileOf(link).replace(/\.html$/, '')}`;
  const linkInAddress = () => linkTo(`${location.hash.slice(1)}.html`);
  const currentLink = () => links.find((link) => link.hasAttribute('aria-current'));

  const setContentsOpen = (open) => {
    document.body.classList.toggle('contents-closed', !open);
    if (open) currentLink().scrollIntoView({ block: 'center' });
  };
  const setCaseOpen = (group, open) => {
    group.classList.toggle('is-collapsed', !open);
    group.querySelector('.case-toggle').setAttribute('aria-expanded', open);
  };
  const mark = (link) => {
    currentLink().removeAttribute('aria-current');
    link.setAttribute('aria-current', 'page');
    document.title = `${link.querySelector('.scene-title').textContent} · ${gameTitle}`;
    cases.forEach((group) => setCaseOpen(group, group.contains(link)));
    try { localStorage.setItem(LAST_SCENE, fileOf(link)); } catch (error) {}
  };
  // replace() keeps the frame out of the history, so Back moves one scene per press.
  const show = (link) => {
    mark(link);
    frame.contentWindow.location.replace(new URL(fileOf(link), location.href).href);
    setContentsOpen(false);
  };

  links.forEach((link) => link.addEventListener('click', (event) => {
    event.preventDefault();
    if (link !== linkInAddress()) history.pushState(null, '', addressOf(link));
    show(link);
  }));
  cases.forEach((group) => group.querySelector('.case-toggle').addEventListener('click', () => {
    setCaseOpen(group, group.classList.contains('is-collapsed'));
  }));
  document.getElementById('backdrop').addEventListener('click', () => setContentsOpen(false));
  document.addEventListener('keydown', (event) => { if (event.key === 'Escape') setContentsOpen(false); });
  window.addEventListener('popstate', () => {
    const link = linkInAddress() || links[0];
    if (link !== currentLink()) show(link);
  });
  window.addEventListener('message', ({ source, data }) => {
    if (source !== frame.contentWindow) return;
    if (data.contents) setContentsOpen(document.body.classList.contains('contents-closed'));
    if (data.theme) document.documentElement.dataset.theme = data.theme;
    const link = linkTo(data.scene);
    if (link && link !== currentLink()) {
      history.replaceState(null, '', addressOf(link));
      mark(link);
    }
  });

  let last = null;
  try { last = localStorage.getItem(LAST_SCENE); } catch (error) {}
  const start = linkInAddress() || linkTo(last) || links[0];
  history.replaceState(null, '', addressOf(start));
  if (start === links[0]) mark(start);
  else show(start);
})();
