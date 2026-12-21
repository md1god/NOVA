import { verifyReceiptText } from "./nova-verify.mjs";

const $ = (id) => document.getElementById(id);
const labels = { verified: "VERIFIED", failed: "FAILED", unsupported: "UNSUPPORTED" };

async function run() {
  const box = $("result");
  const { status, problems } = await verifyReceiptText($("text").value);
  box.className = status;
  box.textContent = labels[status] + (problems.length ? "\n" + problems.join("\n") : ": the receipt reproduces.");
}

$("verify").addEventListener("click", run);
$("file").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (f) { $("text").value = await f.text(); run(); }
});
$("sample").addEventListener("click", async () => {
  $("text").value = await (await fetch("sample-receipt.json")).text();
  run();
});
