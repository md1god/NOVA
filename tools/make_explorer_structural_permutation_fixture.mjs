#!/usr/bin/env node
// Regenerates tests/fixtures/explorer_structural_permutation_v1.json from a local
// MDM1.org checkout. Does not commit the checkout.
import fs from 'node:fs';
import path from 'node:path';
import { pathToFileURL } from 'node:url';

const checkout = process.argv[2];
if (!checkout) {
  console.error('Usage: node tools/make_explorer_structural_permutation_fixture.mjs /path/to/MDM1.org');
  process.exit(2);
}
const modPath = path.join(checkout, 'Explorer/research/text-observatory-structural-test.js');
const mod = await import(pathToFileURL(modPath).href);
const api = mod.default || mod;
const corpus = {
  surahs: [
    {number:1,name:'A',ayahs:[
      {number:1,text:'alpha beta gamma delta'},
      {number:2,text:'alpha beta gamma'},
      {number:3,text:'gamma delta epsilon'},
      {number:4,text:'alpha delta epsilon zeta'},
      {number:5,text:'beta gamma delta epsilon'},
    ]},
    {number:2,name:'B',ayahs:[
      {number:1,text:'alpha beta alpha beta'},
      {number:2,text:'gamma delta gamma delta'},
      {number:3,text:'alpha gamma epsilon'},
      {number:4,text:'beta delta zeta'},
      {number:5,text:'alpha beta gamma delta epsilon zeta'},
    ]},
    {number:3,name:'C',ayahs:[
      {number:1,text:'one two three four'},
      {number:2,text:'one two three'},
      {number:3,text:'two three four'},
      {number:4,text:'one three four five'},
    ]},
  ]
};
const options = {seed:'20261220', permutations:99, minWords:1, maxWords:2, minAyahs:3, minSurahs:2, maxTests:20, limit:10};
const expected = api.run(corpus, options);
const fixture = {
  algorithm: 'text-observatory-structural-permutation-v1',
  source: 'MDM1.org Explorer/research/text-observatory-structural-test.js (run() output)',
  corpus,
  options,
  expected,
};
const out = path.join(process.cwd(), 'tests/fixtures/explorer_structural_permutation_v1.json');
fs.mkdirSync(path.dirname(out), {recursive:true});
fs.writeFileSync(out, JSON.stringify(fixture) + '\n');
console.log('wrote', out);
