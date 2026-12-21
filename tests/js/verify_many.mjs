// Usage: node tests/js/verify_many.mjs DIR -> {"file.json": {"status":...}, ...} for every *.json in DIR
import { readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { verifyReceiptText } from "../../web/nova-verify.mjs";
const dir = process.argv[2];
const out = {};
for (const f of readdirSync(dir).filter((n) => n.endsWith(".json")).sort())
  out[f] = (await verifyReceiptText(readFileSync(join(dir, f), "utf8"))).status;
console.log(JSON.stringify(out));
