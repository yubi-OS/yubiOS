import {createHash} from "node:crypto";
import {MODEL} from "./sources.mjs";
const digest = value => createHash("sha256").update(value).digest("hex");
export function widthReceipt(arm, predictions, bank, rows, returned) {
  const ordered = predictions.map(({term,text})=>{
    if (typeof term!=="string" || typeof text!=="string") throw Error("expected term and text");
    return [term,text];
  });
  return {format:"q13-return-v1", model:MODEL, arm, count:ordered.length, dimension:1024,
    rows_sha256:digest(rows), bank_sha256:digest(bank),
    ordered_term_text_sha256:digest(JSON.stringify(ordered)), returned_sha256:digest(returned)};
}
