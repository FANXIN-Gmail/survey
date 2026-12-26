// A topic highlights its counterparts in the other branches and the annual index.
document.querySelectorAll('.year').forEach(year => {
  const links = [...year.querySelectorAll('[data-topic]')];
  function highlight(topic) {
    links.forEach(a => a.classList.toggle('related', a.dataset.topic === topic));
  }
  for (const a of links) {
    for (const event of ['mouseenter','focus']) a.addEventListener(event, () => highlight(a.dataset.topic));
    for (const event of ['mouseleave','blur']) a.addEventListener(event, () => highlight(null));
  }
});
const search = document.querySelector('input[type="search"]');
if (search) {
  const status = document.querySelector('#matches');
  const rows = [...document.querySelectorAll('article')].map(row => [row, row.textContent.toLowerCase()]);
  function filter() {
    const q = search.value.trim().toLowerCase();
    let matches = 0;
    for (const [row, text] of rows) {
      row.hidden = !text.includes(q);
      if (!row.hidden) matches++;
    }
    status.textContent = !q ? '' : matches ? '找到 ' + matches + ' 篇' : '没有匹配的论文';
  }
  search.addEventListener('input', filter);
  window.addEventListener('pageshow', filter);
}
