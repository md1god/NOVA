#!/usr/bin/env node
/**
 * Regenerate the Explorer structural-permutation conformance fixture using
 * Explorer's own JS code from a local MDM1.org checkout.
 *
 * Usage:
 *   node tools/generate_explorer_structural_fixture.mjs /path/to/MDM1.org \
 *     > tests/fixtures/explorer_structural_permutation_v1.json
 *
 * The script does not fetch network resources. It reads:
 *   <MDM1.org>/Explorer/research/text-observatory.js
 *   <MDM1.org>/Explorer/research/text-observatory-structural-test.js
 */
import path from "node:path";
import { createRequire } from "node:module";

const require = createRequire(import.meta.url);
const root = process.argv[2];
if (!root) {
  console.error("usage: node tools/generate_explorer_structural_fixture.mjs /path/to/MDM1.org");
  process.exit(2);
}
const research = path.join(root, "Explorer", "research");
const O = require(path.join(research, "text-observatory.js"));
const ST = require(path.join(research, "text-observatory-structural-test.js"));

const corpus = {
  surahs: [
    { number: 1, name: "A", ayahs: [
      { number: 1, text: "alpha beta gamma delta" },
      { number: 2, text: "epsilon zeta eta theta" },
      { number: 3, text: "iota kappa lambda mu" },
      { number: 4, text: "alpha beta nu xi" },
      { number: 5, text: "omicron pi rho sigma" },
    ]},
    { number: 2, name: "B", ayahs: [
      { number: 1, text: "alpha beta tau upsilon" },
      { number: 2, text: "phi chi psi omega" },
      { number: 3, text: "alpha beta delta epsilon" },
      { number: 4, text: "zeta eta theta iota" },
    ]},
    { number: 3, name: "C", ayahs: [
      { number: 1, text: "kappa lambda mu alpha" },
      { number: 2, text: "beta gamma delta epsilon" },
      { number: 3, text: "zeta alpha beta eta" },
      { number: 4, text: "theta iota kappa lambda" },
      { number: 5, text: "mu nu xi omicron" },
      { number: 6, text: "pi alpha beta sigma" },
    ]}
  ]
};

const options = {
  minWords: 2,
  maxWords: 2,
  minAyahs: 2,
  minSurahs: 2,
  edgeRatio: 0.2,
  permutations: 199,
  maxTests: 20,
  limit: 20,
  seed: "20261220"
};

const result = ST.run(corpus, options);
const fixture = {
  format: "nova.explorer-structural-conformance/v1",
  source: {
    repo: "https://github.com/md1god/MDM1.org",
    files: [
      "Explorer/research/text-observatory.js",
      "Explorer/research/text-observatory-structural-test.js"
    ],
    algorithm: result.algorithm,
    observatoryAlgorithm: result.observatoryAlgorithm
  },
  input: { corpus, options },
  expected: result
};
process.stdout.write(JSON.stringify(fixture, null, 2) + "\n");