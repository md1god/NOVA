import { MAX_RECEIPT_TEXT_BYTES, verifyReceiptText } from "./nova-verify.mjs";

const $ = (id) => document.getElementById(id);
const labels = { verified: "VERIFIED", failed: "FAILED", unsupported: "UNSUPPORTED" };

function showTooLarge() {
  const box = $("result");
  box.className = "unsupported";
  box.textContent = labels.unsupported + "\nReceipt exceeds the " +
    MAX_RECEIPT_TEXT_BYTES + "-byte verifier limit.";
}

async function run() {
  const box = $("result");
  const { status, problems } = await verifyReceiptText($("text").value);
  box.className = status;
  box.textContent = labels[status] + (problems.length ? "\n" + problems.join("\n") : ": the receipt reproduces.");
}

$("verify").addEventListener("click", run);
$("file").addEventListener("change", async (e) => {
  const f = e.target.files[0];
  if (!f) return;
  if (f.size > MAX_RECEIPT_TEXT_BYTES) {
    $("text").value = "";
    showTooLarge();
    return;
  }
  $("text").value = await f.text();
  run();
});
$("sample").addEventListener("click", async () => {
  $("text").value = await (await fetch("sample-receipt.json")).text();
  run();
});
