const form = document.querySelector("#checker");
const input = document.querySelector("#refs");
const status = document.querySelector("#status");
const output = document.querySelector("#results");
let database;
let generation = 0;

function normalize(text) {
  return text.normalize("NFKD").replace(/\p{M}/gu, "").toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ").trim();
}

function append(map, key, value) {
  if (!map.has(key)) map.set(key, []);
  map.get(key).push(value);
}

async function loadDatabase() {
  const response = await fetch(new URL("notices.json", import.meta.url));
  if (!response.ok) throw new Error("Notice index unavailable");
  const {source, records} = await response.json();
  if (!records?.length || !/^[a-f0-9]{40}$/.test(source.revision)) {
    throw new Error("Incomplete notice index");
  }
  const dois = new Map();
  const titles = new Map();
  for (const [id, title, doi, nature, date, notice, pmid] of records) {
    const row = {id, title, doi, nature, date, notice, pmid};
    if (doi) append(dois, doi, row);
    const words = normalize(title);
    const prefix = words.split(" ", 4);
    if (prefix.length === 4) append(titles, prefix.join(" "), {words, row});
  }
  const link = document.createElement("a");
  link.href = "https://gitlab.com/crossref/retraction-watch-data/-/commit/" + source.revision;
  link.textContent = source.date;
  document.querySelector("#source").replaceChildren("Snapshot ", link,
    " · " + records.length.toLocaleString("en-US") + " notices.");
  return {dois, titles};
}

function doiRows(token, dois) {
  let key = token.toLowerCase();
  // A final period or parenthesis can belong to the DOI. Try the literal key first.
  while (key) {
    if (dois.has(key)) return dois.get(key);
    if (!/[.,;:)\]}>'"”’]$/u.test(key)) break;
    key = key.slice(0, -1);
  }
  return [];
}

function match(reference, index) {
  let decoded = reference;
  try { decoded = decodeURIComponent(reference); } catch { /* Keep literal percent signs. */ }
  const ids = [...decoded.matchAll(/\b10\.\d{4,9}\/[^\s]+/gi)];
  if (ids.length > 1) return ["Multiple DOIs on this line. Put each on its own line.", []];
  if (ids.length) {
    const rows = doiRows(ids[0][0], index.dois);
    return [rows.length ? "Exact article DOI" : "No notice found for this DOI", rows];
  }
  const words = normalize(reference).split(" ");
  if (words.length < 4) return ["Too little information. Add a DOI or a longer title.", []];
  const text = " " + words.join(" ") + " ";
  const found = new Set();
  for (let i = 0; i <= words.length - 4; i++) {
    const key = words.slice(i, i + 4).join(" ");
    for (const {words: title, row} of index.titles.get(key) ?? []) {
      if (text.includes(" " + title + " ")) {
        for (const related of index.dois.get(row.doi) ?? [row]) found.add(related);
      }
    }
  }
  return [found.size ? "Possible title match · compare the article details"
    : "No complete title matched. Check the DOI if available.", [...found]];
}

function element(tag, content) {
  const node = document.createElement(tag);
  node.textContent = content;
  return node;
}

function linkTo(url, label) {
  const link = element("a", label);
  link.href = url;
  return link;
}

function doiUrl(doi) {
  return "https://doi.org/" + doi.split("/").map(encodeURIComponent).join("/");
}

function result(reference, index, number) {
  const [label, matches] = match(reference, index);
  const section = document.createElement("section");
  section.append(element("h2", number + ". " + label), element("p", reference));
  const list = document.createElement("ul");
  for (const row of [...matches].sort((a, b) => a.date.localeCompare(b.date))) {
    const item = document.createElement("li");
    item.append(element("strong", row.nature + " · " + row.date), " — ",
      row.doi ? linkTo(doiUrl(row.doi), row.title) : row.title, ". ");
    if (row.notice) item.append(linkTo(doiUrl(row.notice), "Publisher notice"), ". ");
    else if (row.pmid) item.append(linkTo("https://pubmed.ncbi.nlm.nih.gov/" + row.pmid + "/", "Notice in PubMed"), ". ");
    item.append("Retraction Watch record " + row.id + ".");
    list.append(item);
  }
  if (matches.length) section.append(list);
  return section;
}

function clear() {
  generation++;
  status.textContent = "";
  output.replaceChildren();
}

input.addEventListener("input", clear);
document.querySelector("#example").addEventListener("click", () => {
  clear();
  input.value = "10.1016/S0140-6736(97)11096-0\nStimulus-triggered fate conversion of somatic cells into pluripotency";
  form.requestSubmit();
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  clear();
  const request = generation;
  const lines = input.value.split(/\r?\n/).map(s => s.trim()).filter(Boolean);
  if (!lines.length) {
    status.textContent = "Enter a reference or DOI.";
    return;
  }
  if (lines.length > 100 || input.value.length > 50000) {
    status.textContent = "Use up to 100 references and 50,000 characters per check.";
    return;
  }
  status.textContent = "Opening the Retraction Watch index…";
  let index;
  try {
    database ??= loadDatabase();
    index = await database;
  } catch {
    database = undefined;
    if (request === generation) status.textContent = "Could not load the notice index. Try checking again.";
    return;
  }
  if (request !== generation) return;
  output.replaceChildren(...lines.map((line, i) => result(line, index, i + 1)));
  status.textContent = lines.length + (lines.length === 1 ? " reference processed. " : " references processed. ") +
    "An absent notice does not establish that a paper is unretracted.";
});

