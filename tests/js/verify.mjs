// Usage: node tests/js/verify.mjs RECEIPT.json -> prints {"status":..., "problems":[...]}
import { readFileSync } from "node:fs";
import { verifyReceiptText } from "../../web/nova-verify.mjs";
const out = await verifyReceiptText(readFileSync(process.argv[2], "utf8"));
console.log(JSON.stringify(out));
