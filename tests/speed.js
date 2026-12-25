/* How long the page takes to draw, and to take a change. Paste into the console of a running copy (tests/big.py makes a library of
   any size), then: await speed().  ms = script and layout, the middle of five; nodes = elements in the page. */
window.speed = async () => {
  const wait = ms => new Promise(r => setTimeout(r, ms)), mid = a => +a.sort((x, y) => x - y)[a.length >> 1].toFixed(1);
  const time = f => { const t = performance.now(); f(); document.body.offsetHeight; return performance.now() - t };
  const out = {};
  for (const [name, patch] of [['Carousel', { view: 'shelves' }], ['Shelves', { view: 'stack' }], ['Grid', { view: 'grid' }], ['Grid by author', { view: 'grid', group: 'author' }], ['Table', { view: 'table' }]]) {
    go({ sec: 'all', q: '', tagf: null, group: 'none', ...patch }); await wait(600);
    const draw = [], change = [];
    for (let i = 0; i < 5; i++) { draw.push(time(render)); await wait(80) }
    const d = current()[2];
    for (let i = 0; i < 5; i++) { change.push(time(() => i % 2 ? setTags(d, d.tags.filter(t => t !== 'fave'), 'x') : setTags(d, [...d.tags, 'fave'], 'x'))); await wait(80) }
    out[name] = { draw: mid(draw), change: mid(change), nodes: document.querySelectorAll('*').length };
  }
  go({ view: 'grid', group: 'none' }); return out;
};
