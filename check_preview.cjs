// Optional Node.js check of the actual offline script with minimal DOM controls.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const html = fs.readFileSync(__dirname + '/dashboard.html', 'utf8');
const elements = {};
const document = {
  getElementById(id) {
    if (!elements[id]) elements[id] = {value: id === 'sort' ? 'd' : '', innerHTML: ''};
    return elements[id];
  },
  addEventListener(event, handler) { this[event] = handler; }
};
const script = html.split('<script>')[1].split('</script>')[0];
const tests = `
assert.equal(rows.length, 612)
assert.ok($('cards').innerHTML.includes('200,946.5'))
assert.ok($('tops').innerHTML.includes('NY'))
let cases = 0
for (const area of ['', ...unique(rows,'r'), ...unique(rows,'s')]) {
  $('region').value = area.length > 2 ? area : ''
  $('state').value = area.length === 2 ? area : ''
  for (const q of ['', '1', '2', '3', '4']) {
    $('quarter').value = q
    render()
    const sample = rows.filter(x => (!area || x.s===area || x.r===area) && (!q || Math.ceil(x.m/3)===+q))
    const expected = sum(sample)
    assert.equal($('audit').textContent, 'Balanced to the cent · '+sample.length+' state-months')
    assert.equal(($('graph').innerHTML.match(/<rect /g)||[]).length, q ? 6 : 24)
    for(const key of ['p','v','d']) assert.ok($('cards').innerHTML.includes(money(expected[key])))
    assert.doesNotMatch($('detail').innerHTML, /NaN|Infinity|undefined/)
    cases++
  }
}
assert.equal(cases,280)
$('quarter').value=''; $('pa').onclick()
assert.ok($('cards').innerHTML.includes('754.6'))
document.click({target:{dataset:{state:'TX'}}})
assert.ok($('cards').innerHTML.includes('895.2'))
$('reset').onclick()
for (const key of ['low','p','v','g','d']) {
  $('sort').value=key; $('sort').onchange()
  assert.equal(($('detail').innerHTML.match(/data-state=/g)||[]).length,51)
}
assert.ok($('detail').innerHTML.indexOf('>NY<') < $('detail').innerHTML.indexOf('>TX<'))
`;
vm.runInNewContext(script + '\n' + tests, {document, assert}, {timeout: 30000});
console.log('280 selections, chart counts, state navigation, sorting and reset passed.');
