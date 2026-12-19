// Live sources for rbf-field. Pure parsers plus bank builders; the caller supplies the two
// I/O functions (getText for public URLs, embed for Workers AI), so the same code runs in
// Node (plain fetch + API token) and in the Cloudflare API sandbox (Browser Rendering +
// the session's own account). Nothing is cached or written: every run refetches and re-embeds.

export const URLS = {
  // PR #340's frozen 96-definition Schema.org manifest (labels kept separate from the text).
  pr340: "https://raw.githubusercontent.com/yubi-OS/yubiOS/e7953eb2be84782a64acd1bd7c8faeeb16afc83b/papers/data/ontology-field/definitions.jsonl",
  // The Schema.org 30.1 release CSV at the commit PR #340 froze; its SHA-256 is checked.
  schemaCsv: "https://raw.githubusercontent.com/schemaorg/schemaorg/b997b3eafe57ecf1ffafee06ab64287732668dcf/data/releases/30.1/schemaorg-current-https-types.csv",
  onto: "https://onto-explorer.codesupreme.ai/",
};
export const PR340_MANIFEST_SHA256 = "df4f2ff6b35395912f7bc70a59f695850b259bce8db281bafd97508ed85b284d";
export const SCHEMA_CSV_SHA256 = "27c98363f5a79c269f936f15d2d02eaaf1808750d96e9ed2f3e583f6845760d0";
export const MODEL = "@cf/baai/bge-m3";

export async function sha256(text) {
  const b = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(text));
  return Array.from(new Uint8Array(b), (x) => x.toString(16).padStart(2, "0")).join("");
}

// Browser Rendering wraps plain-text responses in <pre> and escapes HTML entities.
export function unwrapPre(html) {
  const m = html.match(/^<html><head>[\s\S]*?<\/head><body><pre[^>]*>([\s\S]*)<\/pre><\/body><\/html>\s*$/);
  if (!m) return html;
  return m[1].replace(/&lt;/g, "<").replace(/&gt;/g, ">").replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&nbsp;/g, String.fromCharCode(160)).replace(/&amp;/g, "&");
}

export function parseCsv(text) {
  const rows = [];
  let row = [], field = "", q = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (q) {
      if (c === '"') { if (text[i + 1] === '"') { field += '"'; i++; } else q = false; } else field += c;
    } else if (c === '"') q = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = "";
    } else field += c;
  }
  if (field || row.length) { row.push(field); rows.push(row); }
  const head = rows[0];
  return rows.slice(1).filter((r) => r.length === head.length).map((r) => Object.fromEntries(head.map((h, k) => [h, r[k]])));
}

// Primary-parent path from Thing to the term: follow the first listed subTypeOf parent.
// Schema.org allows several parents; the first-listed one fixes a tree, which is stated.
export function schemaPaths(csvRows) {
  const byId = new Map(csvRows.map((r) => [r.id.split("/").pop(), r]));
  return (term) => {
    const path = [term], seen = new Set([term]);
    let cur = term;
    for (;;) {
      const row = byId.get(cur);
      const parents = row ? row.subTypeOf.split(", ").filter(Boolean).map((x) => x.split("/").pop()) : [];
      if (!parents.length) break;
      cur = parents[0];
      if (seen.has(cur)) throw new Error("cycle at " + cur);
      seen.add(cur); path.unshift(cur);
    }
    return path;
  };
}

// A small JavaScript-literal reader for the Onto-Explorer page's curated content
// (strings, template strings without substitutions, numbers, arrays, objects, true/false/null).
// It never evaluates code: anything else is a parse error.
export function readLiteral(src, name) {
  const at = src.indexOf("const " + name);
  if (at < 0) throw new Error("missing " + name);
  let i = src.indexOf("=", at) + 1;
  if (!i) throw new Error("missing assignment for " + name);
  const ws = () => { while (/\s/.test(src[i]) || src.startsWith("//", i)) { if (src.startsWith("//", i)) { const end = src.indexOf("\n", i); i = end < 0 ? src.length : end + 1; } else i++; } };
  const str = () => {
    const qch = src[i++];
    let s = "";
    while (src[i] !== qch) {
      if (i >= src.length) throw new Error("unterminated string in " + name);
      if (qch === "`" && src[i] === "$" && src[i + 1] === "{") throw new Error("template substitution");
      if (src[i] === "\\") {
        const e = src[i + 1]; i += 2;
        s += e === "n" ? "\n" : e === "t" ? "\t" : e === "u" ? String.fromCharCode(parseInt(src.slice(i, (i += 4)), 16)) : e;
      } else s += src[i++];
    }
    i++;
    return s;
  };
  const val = () => {
    ws();
    const c = src[i];
    if (c === '"' || c === "'" || c === "`") return str();
    if (c === "[") {
      i++; const a = [];
      for (;;) { ws(); if (src[i] === "]") { i++; return a; } a.push(val()); ws(); if (src[i] === ",") i++; }
    }
    if (c === "{") {
      i++; const o = {};
      for (;;) {
        ws(); if (src[i] === "}") { i++; return o; }
        let key;
        if (src[i] === '"' || src[i] === "'") key = str();
        else { const m = src.slice(i).match(/^[A-Za-z_$][\w$]*/); key = m[0]; i += key.length; }
        ws(); if (src[i++] !== ":") throw new Error("expected : after " + key);
        o[key] = val(); ws(); if (src[i] === ",") i++;
      }
    }
    const m = src.slice(i).match(/^(-?\d+(\.\d+)?([eE][+-]?\d+)?|true|false|null)/);
    if (!m) throw new Error("unexpected token at " + i + ": " + src.slice(i, i + 20));
    i += m[0].length;
    return JSON.parse(m[0]);
  };
  return val();
}

// Bank 1: PR #340's 96 Schema.org definitions, re-embedded live, with their published
// primary-parent paths (hierarchy) and the six root families (PR #340's labels).
export async function schemaBank(getText) {
  const manifest = unwrapPre(await getText(URLS.pr340));
  const manifestHash = await sha256(manifest);
  if (manifestHash !== PR340_MANIFEST_SHA256) throw new Error("PR #340 manifest differs from the frozen split: " + manifestHash);
  const rows = manifest.trim().split("\n").map((l) => JSON.parse(l));
  for (const r of rows) if ((await sha256(r.text)) !== r.input_sha256) throw new Error("manifest text hash mismatch: " + r.term);
  const csv = unwrapPre(await getText(URLS.schemaCsv));
  const csvHash = await sha256(csv);
  if (csvHash !== SCHEMA_CSV_SHA256) throw new Error("Schema.org CSV differs from the frozen release: " + csvHash);
  const pathOf = schemaPaths(parseCsv(csv));
  const paths = rows.map((r) => pathOf(r.term));
  return {
    name: "schema.org (PR #340 manifest)",
    provenance: { manifest_sha256: manifestHash, csv_sha256: csvHash, urls: [URLS.pr340, URLS.schemaCsv] },
    texts: rows.map((r) => r.text),
    terms: rows.map((r) => r.term),
    family: rows.map((r) => r.family),
    split: rows.map((r) => r.split),
    paths,
  };
}

// Bank 2: every curated Onto-Explorer term; the text is the definition alone. Labels
// (vocabulary, class/property kind, cross-vocabulary concept group) never enter the text.
export async function ontoBank(getText) {
  const html = await getText(URLS.onto);
  const vocabs = readLiteral(html, "VOCABS"), concepts = readLiteral(html, "CONCEPTS");
  const conceptOf = new Map();
  // Each concept row is [name, question, [[prefixed term, note], ...]].
  for (const [name, , members] of concepts) for (const [m] of members) conceptOf.set(m, name);
  const items = [];
  for (const v of vocabs) for (const t of v.terms) items.push({ id: v.p + ":" + t[0], vocab: v.p, kind: t[1], text: t[2] });
  // Balanced split: within each vocabulary, order by SHA-256 of a salted id, alternate ref/field.
  const keyed = await Promise.all(items.map(async (it) => ({ it, h: await sha256("rbf-field-v1/" + it.id) })));
  const split = new Map();
  for (const v of vocabs) {
    keyed.filter((k) => k.it.vocab === v.p).sort((a, b) => (a.h < b.h ? -1 : 1))
      .forEach((k, r) => split.set(k.it.id, r % 2 === 0 ? "reference" : "field"));
  }
  return {
    name: "Onto-Explorer curated terms",
    provenance: {
      url: URLS.onto,
      content_sha256: await sha256(JSON.stringify({ vocabs, concepts })),
      vocabularies: vocabs.length, terms: items.length, concept_groups: concepts.length,
      vocab_relations: vocabs.flatMap((v) => (v.also || []).map((a) => [v.p, a[0], a[1]])),
    },
    texts: items.map((it) => it.text),
    terms: items.map((it) => it.id),
    vocab: items.map((it) => it.vocab),
    kind: items.map((it) => it.kind),
    concept: items.map((it) => conceptOf.get(it.id) || null),
    split: items.map((it) => split.get(it.id)),
  };
}

export async function embedAll(texts, embedBatch, size = 24) {
  if (!Number.isSafeInteger(size) || size < 1) throw new RangeError("invalid embedding batch size");
  const X = [], meta = [];
  let width = null;
  for (let s = 0; s < texts.length; s += size) {
    const r = await embedBatch(texts.slice(s, s + size));
    if (!r || !Array.isArray(r.data) || r.data.length !== Math.min(size, texts.length - s)) throw new Error("bad embedding batch at " + s);
    for (const row of r.data) {
      if (!Array.isArray(row) || row.length === 0 || (width !== null && row.length !== width) ||
          !row.every(Number.isFinite) || !row.some((v) => v !== 0)) throw new Error("invalid embedding vector at " + X.length);
      width = row.length;
      X.push(row);
    }
    if (r.shape && (r.shape.length !== 2 || r.shape[0] !== r.data.length || r.shape[1] !== width)) throw new Error("invalid embedding shape at " + s);
    meta.push({ start: s, shape: r.shape, pooling: r.pooling ?? null });
  }
  return { X, meta };
}

// Turn a fetched bank into the analyze() specification.
export function schemaSpec(b, X) {
  const n = X.length, all = [...Array(n).keys()];
  const ref = all.filter((i) => b.split[i] === "reference"), field = all.filter((i) => b.split[i] === "field");
  const depth = Math.max(...b.paths.map((p) => p.length - 1));
  const partitions = [{ name: "root family (PR #340 endpoint, field items)", labels: b.family, idx: field }];
  for (let L = 2; L <= depth; L++) {
    const labels = b.paths.map((p) => (p.length > L ? p[L] : null));
    const strata = b.paths.map((p) => (p.length > L ? p[L - 1] : null));
    partitions.push({ name: "depth " + L + " within depth " + (L - 1) + " (all items)", labels, strata, idx: all.filter((i) => labels[i] !== null) });
  }
  const lca = (p, q) => { let k = 0; while (k < p.length && k < q.length && p[k] === q[k]) k++; return k - 1; };
  const T = b.paths.map((p) => b.paths.map((q) => lca(p, q)));
  return { X, ref, field, partitions, tree: { T, idx: all } };
}

export function ontoSpec(b, X) {
  const n = X.length, all = [...Array(n).keys()];
  const ref = all.filter((i) => b.split[i] === "reference"), field = all.filter((i) => b.split[i] === "field");
  const inConcept = all.filter((i) => b.concept[i] !== null);
  const vk = b.vocab.map((v, i) => v + "/" + b.kind[i]);
  const T = all.map((i) => all.map((j) => (b.vocab[i] === b.vocab[j] ? 1 : 0) + (vk[i] === vk[j] ? 1 : 0)));
  return {
    X, ref, field,
    partitions: [
      { name: "vocabulary (all items)", labels: b.vocab, idx: all },
      { name: "class vs property within vocabulary (all items)", labels: b.kind, strata: b.vocab, idx: all },
      { name: "concept group (concept members)", labels: b.concept, idx: inConcept },
      { name: "vocabulary (concept members)", labels: b.vocab, idx: inConcept },
    ],
    tree: { T, idx: all },
    nearest: { idx: inConcept, labels: { concept: b.concept, vocabulary: b.vocab } },
  };
}

// Schema.org definition text as PR #340's prepare.py builds it: strip tags, decode entities,
// fold whitespace. The decoder covers the entities that occur in the pinned release.
export function cleanComment(c) {
  const named = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: String.fromCharCode(160) };
  return c.replace(/<[^>]+>/g, " ")
    .replace(/&(#x[0-9a-fA-F]+|#[0-9]+|[a-z]+);/g, (m, e) => (e[0] === "#" ? String.fromCodePoint(e[1] === "x" ? parseInt(e.slice(2), 16) : parseInt(e.slice(1), 10)) : named[e] ?? m))
    .split(/\s+/).filter(Boolean).join(" ");
}

// Bank 3: every eligible Schema.org 30.1 type below the six root families, for the hierarchy
// study. Eligible as in PR #340 (not a root, not superseded, not an enumeration, 24-1500
// characters, unique text), but at any depth >= 2 and with the root read from the primary path.
// leak marks definitions that name an ancestor (root through parent) in either spelling.
export async function schemaTreeBank(getText) {
  const csv = unwrapPre(await getText(URLS.schemaCsv));
  const csvHash = await sha256(csv);
  if (csvHash !== SCHEMA_CSV_SHA256) throw new Error("Schema.org CSV differs from the frozen release: " + csvHash);
  const rows = parseCsv(csv), pathOf = schemaPaths(rows);
  const roots = new Set(["Action", "CreativeWork", "Event", "Intangible", "Organization", "Place"]);
  const seen = new Set(), items = [];
  for (const r of rows) {
    const term = r.id.split("/").pop();
    if (roots.has(term) || term === "Thing" || r.supersededBy || r.enumerationtype) continue;
    const text = cleanComment(r.comment);
    if (text.length < 24 || text.length > 1500) continue;
    const path = pathOf(term);
    if (path.length < 3 || !roots.has(path[1])) continue;
    const h = await sha256(text);
    if (seen.has(h)) continue;
    seen.add(h);
    const low = text.toLowerCase();
    const leak = path.slice(1, -1).some((a) => low.includes(a.toLowerCase()) || low.includes(a.replace(/(?<!^)(?=[A-Z])/g, " ").toLowerCase()));
    items.push({ term, path, text, leak, key: await sha256("rbf-field-tree-v1/" + term) });
  }
  items.sort((a, b) => (a.key < b.key ? -1 : 1));
  const count = new Map();
  for (const it of items) { const k = it.path[2]; const c = count.get(k) || 0; it.split = c % 2 === 0 ? "reference" : "field"; count.set(k, c + 1); }
  return {
    name: "schema.org 30.1 type hierarchy (all eligible types below the six roots)",
    provenance: { csv_sha256: csvHash, url: URLS.schemaCsv, items: items.length, input_sha256: await sha256(JSON.stringify(items.map((it) => [it.term, it.text]))) },
    texts: items.map((it) => it.text),
    names: items.map((it) => it.term),
    paths: items.map((it) => it.path),
    leak: items.map((it) => it.leak),
    split: items.map((it) => it.split),
  };
}

export function treeSpec(b, X) {
  const ref = b.split.map((s, i) => (s === "reference" ? i : -1)).filter((i) => i >= 0);
  return { X, ref, paths: b.paths, leak: b.leak, names: b.names };
}
