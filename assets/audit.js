(() => {
  const cards = [...document.querySelectorAll('.audit-card')];
  const links = [...document.querySelectorAll('.source-link')];
  const filters = [...document.querySelectorAll('.filter')];
  const search = document.getElementById('auditSearch');
  const reportScroll = document.getElementById('reportScroll');
  const emptyState = document.getElementById('emptyState');
  let activeFilter = 'all';

  function selectFinding(id, shouldScroll = true) {
    cards.forEach(card => card.classList.toggle('is-active', card.dataset.target === id));
    links.forEach(link => link.classList.toggle('is-active', link.dataset.audit === id));
    const target = links.find(link => link.dataset.audit === id);
    if (target && shouldScroll) {
      const paneBox = reportScroll.getBoundingClientRect();
      const linkBox = target.getBoundingClientRect();
      const nextTop = reportScroll.scrollTop + linkBox.top - paneBox.top - paneBox.height * .34;
      reportScroll.scrollTo({top: Math.max(0, nextTop), behavior: 'smooth'});
    }
  }

  function applyFilters() {
    const query = search.value.trim().toLowerCase();
    let visible = 0;
    cards.forEach(card => {
      const statusMatch = activeFilter === 'all' || card.dataset.status === activeFilter;
      const textMatch = !query || card.textContent.toLowerCase().includes(query);
      card.hidden = !(statusMatch && textMatch);
      if (!card.hidden) visible += 1;
    });
    emptyState.classList.toggle('is-visible', visible === 0);
  }

  cards.forEach(card => {
    card.addEventListener('click', event => {
      if (event.target.closest('a')) return;
      selectFinding(card.dataset.target);
    });
    card.addEventListener('keydown', event => {
      if (event.key === 'Enter' || event.key === ' ') {
        event.preventDefault();
        selectFinding(card.dataset.target);
      }
    });
  });
  links.forEach(link => link.addEventListener('click', () => selectFinding(link.dataset.audit, false)));
  filters.forEach(button => button.addEventListener('click', () => {
    activeFilter = button.dataset.filter;
    filters.forEach(item => item.setAttribute('aria-pressed', String(item === button)));
    applyFilters();
  }));
  search.addEventListener('input', applyFilters);
})();

