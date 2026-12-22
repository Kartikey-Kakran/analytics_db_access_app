const textarea = document.getElementById("sql");
const highlight = document.getElementById("highlight");
const editor = document.getElementById("editor");

const KEYWORDS = new Set((
  "select from where join inner left right full outer cross on using as with recursive " +
  "distinct all union intersect except case when then else end and or not null is in exists " +
  "between like ilike escape group by having order asc desc nulls first last limit offset " +
  "qualify window partition rows range unbounded preceding following current row filter " +
  "over values create replace view table temporary temp drop alter insert into update delete " +
  "returning copy to cast try_cast true false date interval at time zone lateral pivot unpivot"
).split(/\s+/));

let currentArgs = {};
let lastSentValue = null;
let sendTimer = null;
let hasUnacknowledgedEdits = false;

const autocomplete = document.getElementById("autocomplete");
let suggestions = [];
let selectedIndex = 0;
let currentWord = "";

const SQL_FUNCTIONS = [
  "COUNT()", "SUM()", "AVG()", "MIN()", "MAX()",
  "COALESCE()", "ROUND()", "CAST()", "TRY_CAST()",
  "ROW_NUMBER()", "RANK()", "DENSE_RANK()",
  "STRING_AGG()", "CONCAT()", "UPPER()", "LOWER()",
  "TRIM()", "LENGTH()", "SUBSTRING()",
  "DATE_TRUNC()", "EXTRACT()", "NULLIF()"
];

const SQL_PHRASES = [
  "GROUP BY", "ORDER BY", "LEFT JOIN",
  "RIGHT JOIN", "INNER JOIN", "FULL OUTER JOIN",
  "UNION ALL", "PARTITION BY", "IS NULL",
  "IS NOT NULL", "SELECT DISTINCT"
];

function escapeHtml(text) {
  return text.replace(/[&<>"']/g, (char) => ({
    "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"
  })[char]);
}

function renderHighlightedSql(sql) {
  const tables = new Set((currentArgs.tables || []).map((name) => name.toLowerCase()));
  const columns = new Set();
  const columnsByTable = currentArgs.columns || {};
  Object.values(columnsByTable).forEach((items) => {
    items.forEach((column) => columns.add(String(column).toLowerCase()));
  });

  const tokenPattern = /(--[^\n]*|\/\*[\s\S]*?\*\/|'(?:''|[^'])*'|"(?:""|[^"])*"|`[^`]*`|\b[A-Za-z_][A-Za-z0-9_$]*\b|\b\d+(?:\.\d+)?\b|\s+|.)/g;
  const tokens = sql.match(tokenPattern) || [];
  let expectTable = false;

  const html = tokens.map((token) => {
    if (token.startsWith("--") || token.startsWith("/*")) {
      return `<span class="comment">${escapeHtml(token)}</span>`;
    }
    if (token.startsWith("'")) {
      return `<span class="string">${escapeHtml(token)}</span>`;
    }
    if (/^\s+$/.test(token)) return escapeHtml(token);

    const quotedIdentifier = token.startsWith('"') || token.startsWith("`");
    const bareName = quotedIdentifier
      ? token.slice(1, -1).replace(/""/g, '"')
      : token;
    if (/^[A-Za-z_][A-Za-z0-9_$]*$/.test(bareName)) {
      const lower = bareName.toLowerCase();
      let style = "";
      if (!quotedIdentifier && KEYWORDS.has(lower)) {
        style = "keyword";
        expectTable = lower === "from" || lower === "join";
      } else if (expectTable && tables.has(lower)) {
        style = "table-name";
        expectTable = false;
      } else if (tables.has(lower)) {
        style = "table-name";
      } else if (columns.has(lower)) {
        style = "column-name";
        expectTable = false;
      } else {
        expectTable = false;
      }
      const escaped = escapeHtml(token);
      return style ? `<span class="${style}">${escaped}</span>` : escaped;
    }
    if (/^\d/.test(token)) return `<span class="number">${escapeHtml(token)}</span>`;
    if (/^[=<>!+*/%|-]+$/.test(token)) return `<span class="operator">${escapeHtml(token)}</span>`;
    return escapeHtml(token);
  }).join("");

  highlight.innerHTML = `${html}\n`;
  highlight.scrollTop = textarea.scrollTop;
  highlight.scrollLeft = textarea.scrollLeft;
}

function sendMessage(type, data = {}) {
  window.parent.postMessage({ isStreamlitMessage: true, type, ...data }, "*");
}

function handleRender(event) {
  const message = event.data;
  if (!message || message.type !== "streamlit:render") return;
  currentArgs = message.args || {};

  const incoming = String(currentArgs.value ?? currentArgs.default ?? "");
  if (lastSentValue !== null && incoming === lastSentValue) {
    hasUnacknowledgedEdits = false;
  }
  const editorIsFocused = document.activeElement === textarea;
  if (
    textarea.value !== incoming &&
    !hasUnacknowledgedEdits &&
    !editorIsFocused
  ) {
    textarea.value = incoming;
  }
  editor.style.height = `${Number(currentArgs.height) || 300}px`;
  renderHighlightedSql(textarea.value);
}

textarea.addEventListener("input", () => {
  hasUnacknowledgedEdits = true;
  renderHighlightedSql(textarea.value);
  showAutocomplete();
  window.clearTimeout(sendTimer);
  sendTimer = window.setTimeout(sendValueToStreamlit, 300);
});

function sendValueToStreamlit() {
  window.clearTimeout(sendTimer);
  if (textarea.value !== lastSentValue) {
    lastSentValue = textarea.value;
    sendMessage("streamlit:setComponentValue", {
      value: textarea.value,
      dataType: "json"
    });
  }
}


function getTableAliases(sql) {
  const aliases = new Map();
  const tables = currentArgs.tables || [];

  const regex =
    /\b(?:FROM|JOIN)\s+(\w+)(?:\s+(?:AS\s+)?(\w+))?/gi;

  let match;

  while ((match = regex.exec(sql)) !== null) {
    const table = tables.find(
      t => t.toLowerCase() === match[1].toLowerCase()
    );

    const alias = match[2];

    if (table) {
      aliases.set(table.toLowerCase(), table);

      if (alias && !KEYWORDS.has(alias.toLowerCase())) {
        aliases.set(alias.toLowerCase(), table);
      }
    }

    if (alias && KEYWORDS.has(alias.toLowerCase())) {
      regex.lastIndex -= alias.length;
    }
  }

  return aliases;
}

function getAutocompleteSuggestions(force = false) {
  const cursor = textarea.selectionStart;
  const sql = textarea.value;

  // Mask literals and comments without shifting offsets or splitting on embedded semicolons.
  const tokens = /--[^\n]*|\/\*[\s\S]*?(?:\*\/|$)|'(?:''|[^'])*(?:'|$)|"(?:""|[^"])*(?:"|$)/g;
  let inToken = false;
  const masked = sql.replace(tokens, (token, offset) => {
    const end = offset + token.length;
    if (offset < cursor && (cursor < end || (cursor === end &&
        (token.startsWith("--") || (token.startsWith("/*") ? !token.endsWith("*/")
          : token.length === 1 || !token.endsWith(token[0])))))) inToken = true;
    return " ".repeat(token.length);
  });
  if (inToken || cursor !== textarea.selectionEnd) return [];
  const start = masked.slice(0, cursor).lastIndexOf(";") + 1;
  const end = masked.indexOf(";", cursor);

  const statement = masked.slice(
    start,
    end === -1 ? sql.length : end
  );

  const before = masked.slice(start, cursor);

  const tables = currentArgs.tables || [];
  const columns = currentArgs.columns || {};
  const aliases = getTableAliases(statement);

  const wordMatch = before.match(/[\w$]*$/);

  currentWord = wordMatch ? wordMatch[0] : "";

  const prefix = currentWord.toLowerCase();

  let results = [];

  // Alias-based column suggestions
  const aliasMatch = before.match(/(\w+)\.[\w$]*$/);

  if (aliasMatch) {
    const alias = aliasMatch[1].toLowerCase();
    const table = aliases.get(alias) || tables.find(t => t.toLowerCase() === alias);

    if (table && columns[table]) {
      results = columns[table].map(name => ({
        name,
        type: "column"
      }));
    }
  }

  // Table suggestions
  else if (/\b(?:FROM|JOIN)\s+[\w$]*$/i.test(before)) {
    results = [...tables].sort((a, b) => a.localeCompare(b)).map(name => ({
      name,
      type: "table"
    }));
  }

  // General suggestions
  else {
    if (!currentWord && !force) return [];

    results.push(
      ...[...KEYWORDS].map(name => ({
        name: name.toUpperCase(),
        type: "keyword"
      }))
    );

    results.push(
      ...SQL_PHRASES.map(name => ({
        name,
        type: "keyword"
      }))
    );

    results.push(
      ...SQL_FUNCTIONS.map(name => ({
        name,
        type: "function"
      }))
    );

    const activeTables = [...new Set(aliases.values())];

    const sourceTables = activeTables.length
      ? activeTables
      : tables;

    const availableColumns = new Set(
      sourceTables.flatMap(table => columns[table] || [])
    );

    results.push(
      ...[...availableColumns].map(name => ({
        name,
        type: "column"
      }))
    );
  }

  return results
    .filter(item =>
      item.name.toLowerCase().startsWith(prefix) &&
      (force || item.name.toLowerCase() !== prefix)
    )
    .slice(0, 100);
}


// Commit the current SQL as soon as the user leaves the editor.
textarea.addEventListener("blur", sendValueToStreamlit);

textarea.addEventListener("scroll", () => {
  highlight.scrollTop = textarea.scrollTop;
  highlight.scrollLeft = textarea.scrollLeft;
});

window.addEventListener("message", handleRender);
sendMessage("streamlit:componentReady", { apiVersion: 1 });
sendMessage("streamlit:setFrameHeight", { height: 300 });

function positionAutocomplete() {
  // Measure the caret using the same font, whitespace and tab stops as the editor.
  const mirror = document.createElement("pre");
  const style = getComputedStyle(textarea);
  Object.assign(mirror.style, {
    position: "absolute", visibility: "hidden", margin: "0",
    font: style.font, lineHeight: style.lineHeight, tabSize: style.tabSize,
    padding: style.padding, whiteSpace: "pre"
  });
  mirror.textContent = textarea.value.slice(0, textarea.selectionStart);
  const marker = document.createElement("span");
  marker.textContent = "\u200b";
  mirror.append(marker);
  editor.append(mirror);
  const x = marker.offsetLeft - textarea.scrollLeft;
  const y = marker.offsetTop - textarea.scrollTop;
  mirror.remove();

  const bottom = y + parseFloat(style.lineHeight);
  const below = editor.clientHeight - bottom;
  const above = below < 150 && y > below;
  autocomplete.style.maxHeight = Math.min(180, above ? y : below) + "px";
  autocomplete.style.left = Math.max(0, Math.min(x, editor.clientWidth - autocomplete.offsetWidth)) + "px";
  autocomplete.style.top = (above ? y - autocomplete.offsetHeight : bottom) + "px";
}

function hideAutocomplete() {
  suggestions = [];
  autocomplete.style.display = "none";
  textarea.removeAttribute("aria-activedescendant");
}

function selectSuggestion(index) {
  selectedIndex = (index + suggestions.length) % suggestions.length;
  const rows = autocomplete.children;
  for (const row of rows) {
    const active = row === rows[selectedIndex];
    row.classList.toggle("active", active);
    row.setAttribute("aria-selected", String(active));
  }
  textarea.setAttribute("aria-activedescendant", rows[selectedIndex].id);
  rows[selectedIndex].scrollIntoView({ block: "nearest" });
}

function showAutocomplete(force = false) {
  suggestions = getAutocompleteSuggestions(force);
  if (!suggestions.length) return hideAutocomplete();
  autocomplete.replaceChildren();
  suggestions.forEach((item, index) => {
    const row = document.createElement("div");
    row.id = "option-" + index;
    row.setAttribute("role", "option");
    row.className = "suggestion-item suggestion-" + item.type;
    const label = document.createElement("span");
    label.className = "suggestion-type";
    label.textContent = item.type.toUpperCase();
    row.append(label, item.name);
    row.addEventListener("mousedown", event => {
      event.preventDefault();
      insertSuggestion(index);
    });
    autocomplete.append(row);
  });
  autocomplete.style.display = "block";
  autocomplete.scrollTop = 0;
  positionAutocomplete();
  selectSuggestion(0);
}

function insertSuggestion(index) {
  const { name, type } = suggestions[index];
  const cursor = textarea.selectionStart;
  const suffix = textarea.value.slice(cursor).match(/^[\w$]*/)[0];
  const end = cursor + suffix.length;
  let value = name;
  if (["column", "table"].includes(type) &&
      (!/^[a-z_][\w$]*$/i.test(name) || KEYWORDS.has(name.toLowerCase()))) {
    value = '"' + name.replace(/"/g, '""') + '"';
  }
  const hasParen = type === "function" && textarea.value[end] === "(";
  if (hasParen) value = name.slice(0, -2);
  textarea.setRangeText(value, cursor - currentWord.length, end, "end");
  if (type === "function") {
    const pos = textarea.selectionStart + (hasParen ? 1 : -1);
    textarea.setSelectionRange(pos, pos);
  }
  hideAutocomplete();
  hasUnacknowledgedEdits = true;
  renderHighlightedSql(textarea.value);
  sendValueToStreamlit();
}

textarea.addEventListener("keydown", event => {
  if (event.isComposing) return;
  if (event.ctrlKey && event.code === "Space") {
    event.preventDefault();
    showAutocomplete(true);
    return;
  }
  if (!suggestions.length) return;
  switch (event.key) {
    case "ArrowDown": selectSuggestion(selectedIndex + 1); break;
    case "ArrowUp": selectSuggestion(selectedIndex - 1); break;
    case "Tab":
    case "Enter": insertSuggestion(selectedIndex); break;
    case "Escape": hideAutocomplete(); break;
    default:
      if (event.metaKey || event.ctrlKey || /^(Arrow|Home|End|Page)/.test(event.key)) {
        hideAutocomplete();
      }
      return;
  }
  event.preventDefault();
});

textarea.addEventListener("blur", hideAutocomplete);
textarea.addEventListener("mousedown", hideAutocomplete);
textarea.addEventListener("scroll", hideAutocomplete);
