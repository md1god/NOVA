// Usage: node tests/js/verify_many.mjs DIR [--details] -> status strings, or full verifier results.
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { verifyReceiptText } from "../../web/nova-verify.mjs";
const dir = process.argv[2];
const details = process.argv[3] === "--details";
const out = {};
for (const f of readdirSync(dir).filter((n) => n.endsWith(".json")).sort()) {
  const result = await verifyReceiptText(readFileSync(join(dir, f), "utf8"));
  out[f] = details ? result : result.status;
}
console.log(JSON.stringify(out));
