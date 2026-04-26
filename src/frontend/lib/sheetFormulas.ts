// Minimal spreadsheet formula engine for the Sheets app.
//
// Scope (intentionally small, zero dependencies):
//   - Literals: numbers, strings ("hello"), booleans (TRUE/FALSE)
//   - Operators: + - * / ^  and unary -
//   - Parentheses
//   - Cell refs (A1, B12) and ranges (A1:B3)
//   - Functions: SUM, AVG/AVERAGE, MIN, MAX, COUNT, PRODUCT, IF, CONCAT, LEN, UPPER, LOWER, ROUND, ABS
//   - Comparisons: = <> < <= > >=  (returning booleans)
//
// Anything that isn't a formula (doesn't start with "=") is treated as a plain
// text cell. Empty cells evaluate to 0 in numeric contexts and "" in string
// contexts — the usual spreadsheet convention.
//
// Circular references, unknown functions, bad refs, and division by zero all
// surface as sentinel error strings ("#CIRC!", "#NAME?", "#REF!", "#DIV/0!",
// "#ERROR!") — matching what users expect from Google Sheets / Excel.

export type CellKey = `${number},${number}`;
export type CellMap = Record<string, string>;

const ERR = {
  CIRC: "#CIRC!",
  NAME: "#NAME?",
  REF: "#REF!",
  DIV0: "#DIV/0!",
  VALUE: "#VALUE!",
  PARSE: "#ERROR!",
} as const;

export function isErrorValue(v: unknown): boolean {
  return typeof v === "string" && v.startsWith("#") && v.endsWith("!") ||
    v === "#NAME?";
}

// Convert "A" -> 0, "Z" -> 25, "AA" -> 26, ...
function colFromLetters(letters: string): number {
  let n = 0;
  for (const ch of letters.toUpperCase()) {
    n = n * 26 + (ch.charCodeAt(0) - 64);
  }
  return n - 1;
}

export function parseRef(ref: string): { r: number; c: number } | null {
  const m = /^([A-Za-z]+)(\d+)$/.exec(ref.trim());
  if (!m) return null;
  const c = colFromLetters(m[1]);
  const r = parseInt(m[2], 10) - 1;
  if (r < 0 || c < 0) return null;
  return { r, c };
}

function cellKey(r: number, c: number): CellKey {
  return `${r},${c}` as CellKey;
}

// ---------- Tokenizer ----------

type Token =
  | { t: "num"; v: number }
  | { t: "str"; v: string }
  | { t: "ident"; v: string }
  | { t: "ref"; r: number; c: number }
  | { t: "range"; r1: number; c1: number; r2: number; c2: number }
  | { t: "op"; v: string }
  | { t: "lparen" }
  | { t: "rparen" }
  | { t: "comma" };

function tokenize(src: string): Token[] {
  const toks: Token[] = [];
  let i = 0;
  const n = src.length;
  while (i < n) {
    const ch = src[i];
    if (ch === " " || ch === "\t" || ch === "\n") {
      i++;
      continue;
    }
    if (ch === "(") {
      toks.push({ t: "lparen" });
      i++;
      continue;
    }
    if (ch === ")") {
      toks.push({ t: "rparen" });
      i++;
      continue;
    }
    if (ch === ",") {
      toks.push({ t: "comma" });
      i++;
      continue;
    }
    if (ch === '"') {
      let j = i + 1;
      let out = "";
      while (j < n && src[j] !== '"') {
        if (src[j] === "\\" && j + 1 < n) {
          out += src[j + 1];
          j += 2;
        } else {
          out += src[j];
          j++;
        }
      }
      if (j >= n) throw new Error("unterminated string");
      toks.push({ t: "str", v: out });
      i = j + 1;
      continue;
    }
    if (ch >= "0" && ch <= "9") {
      let j = i;
      while (j < n && /[0-9]/.test(src[j])) j++;
      if (src[j] === ".") {
        j++;
        while (j < n && /[0-9]/.test(src[j])) j++;
      }
      if (src[j] === "e" || src[j] === "E") {
        j++;
        if (src[j] === "+" || src[j] === "-") j++;
        while (j < n && /[0-9]/.test(src[j])) j++;
      }
      toks.push({ t: "num", v: parseFloat(src.slice(i, j)) });
      i = j;
      continue;
    }
    if (/[A-Za-z_]/.test(ch)) {
      let j = i + 1;
      while (j < n && /[A-Za-z0-9_]/.test(src[j])) j++;
      const word = src.slice(i, j);
      const asRef = parseRef(word);
      if (asRef) {
        if (src[j] === ":") {
          let k = j + 1;
          while (k < n && /[A-Za-z0-9_]/.test(src[k])) k++;
          const second = parseRef(src.slice(j + 1, k));
          if (second) {
            toks.push({
              t: "range",
              r1: Math.min(asRef.r, second.r),
              c1: Math.min(asRef.c, second.c),
              r2: Math.max(asRef.r, second.r),
              c2: Math.max(asRef.c, second.c),
            });
            i = k;
            continue;
          }
        }
        toks.push({ t: "ref", r: asRef.r, c: asRef.c });
        i = j;
        continue;
      }
      const up = word.toUpperCase();
      if (up === "TRUE" || up === "FALSE") {
        toks.push({ t: "num", v: up === "TRUE" ? 1 : 0 });
      } else {
        toks.push({ t: "ident", v: up });
      }
      i = j;
      continue;
    }
    if (ch === "<" || ch === ">" || ch === "=") {
      const two = src.slice(i, i + 2);
      if (two === "<=" || two === ">=" || two === "<>") {
        toks.push({ t: "op", v: two });
        i += 2;
        continue;
      }
      toks.push({ t: "op", v: ch });
      i++;
      continue;
    }
    if ("+-*/^".includes(ch)) {
      toks.push({ t: "op", v: ch });
      i++;
      continue;
    }
    throw new Error(`unexpected char: ${ch}`);
  }
  return toks;
}

// ---------- Parser (Pratt-style precedence climbing) ----------

type Node =
  | { k: "num"; v: number }
  | { k: "str"; v: string }
  | { k: "ref"; r: number; c: number }
  | { k: "range"; r1: number; c1: number; r2: number; c2: number }
  | { k: "unary"; op: string; x: Node }
  | { k: "bin"; op: string; a: Node; b: Node }
  | { k: "call"; name: string; args: Node[] };

const PREC: Record<string, number> = {
  "<": 2,
  "<=": 2,
  ">": 2,
  ">=": 2,
  "=": 2,
  "<>": 2,
  "+": 3,
  "-": 3,
  "*": 4,
  "/": 4,
  "^": 5,
};

function parse(tokens: Token[]): Node {
  let i = 0;

  function peek(): Token | undefined {
    return tokens[i];
  }
  function eat(): Token {
    return tokens[i++];
  }

  function parseAtom(): Node {
    const tk = eat();
    if (!tk) throw new Error("unexpected end");
    if (tk.t === "num") return { k: "num", v: tk.v };
    if (tk.t === "str") return { k: "str", v: tk.v };
    if (tk.t === "ref") return { k: "ref", r: tk.r, c: tk.c };
    if (tk.t === "range") return { k: "range", r1: tk.r1, c1: tk.c1, r2: tk.r2, c2: tk.c2 };
    if (tk.t === "op" && (tk.v === "-" || tk.v === "+")) {
      const x = parseAtom();
      return tk.v === "-" ? { k: "unary", op: "-", x } : x;
    }
    if (tk.t === "lparen") {
      const x = parseExpr(0);
      const close = eat();
      if (!close || close.t !== "rparen") throw new Error("missing )");
      return x;
    }
    if (tk.t === "ident") {
      const next = peek();
      if (next && next.t === "lparen") {
        eat();
        const args: Node[] = [];
        if (peek()?.t !== "rparen") {
          args.push(parseExpr(0));
          while (peek()?.t === "comma") {
            eat();
            args.push(parseExpr(0));
          }
        }
        const close = eat();
        if (!close || close.t !== "rparen") throw new Error("missing )");
        return { k: "call", name: tk.v, args };
      }
      throw new Error(`unknown identifier ${tk.v}`);
    }
    throw new Error("unexpected token");
  }

  function parseExpr(minPrec: number): Node {
    let left = parseAtom();
    while (true) {
      const tk = peek();
      if (!tk || tk.t !== "op") break;
      const p = PREC[tk.v];
      if (p === undefined || p < minPrec) break;
      eat();
      const right = parseExpr(p + 1);
      left = { k: "bin", op: tk.v, a: left, b: right };
    }
    return left;
  }

  const root = parseExpr(0);
  if (i !== tokens.length) throw new Error("trailing input");
  return root;
}

// ---------- Evaluator ----------

type EvalContext = {
  cells: CellMap;
  cache: Map<string, number | string | boolean>;
  visiting: Set<string>;
};

function toNum(v: number | string | boolean): number {
  if (typeof v === "number") return v;
  if (typeof v === "boolean") return v ? 1 : 0;
  if (v === "") return 0;
  const n = Number(v);
  if (Number.isFinite(n)) return n;
  throw new Error(ERR.VALUE);
}

function toStr(v: number | string | boolean): string {
  if (typeof v === "string") return v;
  if (typeof v === "boolean") return v ? "TRUE" : "FALSE";
  return String(v);
}

function evalCell(key: string, ctx: EvalContext): number | string | boolean {
  if (ctx.cache.has(key)) return ctx.cache.get(key)!;
  if (ctx.visiting.has(key)) {
    ctx.cache.set(key, ERR.CIRC);
    return ERR.CIRC;
  }
  const raw = ctx.cells[key] ?? "";
  if (raw === "") {
    ctx.cache.set(key, 0);
    return 0;
  }
  if (!raw.startsWith("=")) {
    const n = Number(raw);
    const value: number | string = Number.isFinite(n) && raw.trim() !== "" ? n : raw;
    ctx.cache.set(key, value);
    return value;
  }
  ctx.visiting.add(key);
  let result: number | string | boolean;
  try {
    const tokens = tokenize(raw.slice(1));
    const ast = parse(tokens);
    result = evalNode(ast, ctx);
  } catch (err) {
    const msg = err instanceof Error ? err.message : String(err);
    result = msg.startsWith("#") ? msg : ERR.PARSE;
  } finally {
    ctx.visiting.delete(key);
  }
  ctx.cache.set(key, result);
  return result;
}

function collectRange(
  r1: number,
  c1: number,
  r2: number,
  c2: number,
  ctx: EvalContext,
): (number | string | boolean)[] {
  const out: (number | string | boolean)[] = [];
  for (let r = r1; r <= r2; r++) {
    for (let c = c1; c <= c2; c++) {
      out.push(evalCell(cellKey(r, c), ctx));
    }
  }
  return out;
}

function numericValues(values: (number | string | boolean)[]): number[] {
  const out: number[] = [];
  for (const v of values) {
    if (typeof v === "string") {
      if (v === "") continue;
      if (isErrorValue(v)) throw new Error(v);
      const n = Number(v);
      if (Number.isFinite(n)) out.push(n);
      continue;
    }
    if (typeof v === "boolean") {
      out.push(v ? 1 : 0);
      continue;
    }
    out.push(v);
  }
  return out;
}

function evalArgs(args: Node[], ctx: EvalContext): (number | string | boolean)[] {
  const out: (number | string | boolean)[] = [];
  for (const a of args) {
    if (a.k === "range") {
      out.push(...collectRange(a.r1, a.c1, a.r2, a.c2, ctx));
    } else {
      out.push(evalNode(a, ctx));
    }
  }
  return out;
}

function evalNode(node: Node, ctx: EvalContext): number | string | boolean {
  switch (node.k) {
    case "num":
      return node.v;
    case "str":
      return node.v;
    case "ref":
      return evalCell(cellKey(node.r, node.c), ctx);
    case "range":
      // Ranges only meaningful inside function args; otherwise collapse to
      // first cell (matches Excel behaviour).
      return evalCell(cellKey(node.r1, node.c1), ctx);
    case "unary": {
      const x = evalNode(node.x, ctx);
      if (node.op === "-") return -toNum(x);
      return x;
    }
    case "bin": {
      const a = evalNode(node.a, ctx);
      const b = evalNode(node.b, ctx);
      switch (node.op) {
        case "+": {
          if (typeof a === "string" || typeof b === "string") {
            return toStr(a) + toStr(b);
          }
          return toNum(a) + toNum(b);
        }
        case "-":
          return toNum(a) - toNum(b);
        case "*":
          return toNum(a) * toNum(b);
        case "/": {
          const d = toNum(b);
          if (d === 0) throw new Error(ERR.DIV0);
          return toNum(a) / d;
        }
        case "^":
          return Math.pow(toNum(a), toNum(b));
        case "=":
          return looseEq(a, b);
        case "<>":
          return !looseEq(a, b);
        case "<":
          return toNum(a) < toNum(b);
        case "<=":
          return toNum(a) <= toNum(b);
        case ">":
          return toNum(a) > toNum(b);
        case ">=":
          return toNum(a) >= toNum(b);
      }
      throw new Error(ERR.PARSE);
    }
    case "call":
      return callFn(node.name, node.args, ctx);
  }
}

function looseEq(a: number | string | boolean, b: number | string | boolean): boolean {
  if (typeof a === "number" && typeof b === "number") return a === b;
  if (typeof a === "string" || typeof b === "string") {
    return toStr(a).toLowerCase() === toStr(b).toLowerCase();
  }
  return a === b;
}

function callFn(
  name: string,
  args: Node[],
  ctx: EvalContext,
): number | string | boolean {
  switch (name) {
    case "SUM": {
      const nums = numericValues(evalArgs(args, ctx));
      return nums.reduce((s, n) => s + n, 0);
    }
    case "AVG":
    case "AVERAGE": {
      const nums = numericValues(evalArgs(args, ctx));
      if (nums.length === 0) throw new Error(ERR.DIV0);
      return nums.reduce((s, n) => s + n, 0) / nums.length;
    }
    case "MIN": {
      const nums = numericValues(evalArgs(args, ctx));
      if (nums.length === 0) return 0;
      return Math.min(...nums);
    }
    case "MAX": {
      const nums = numericValues(evalArgs(args, ctx));
      if (nums.length === 0) return 0;
      return Math.max(...nums);
    }
    case "COUNT": {
      const vals = evalArgs(args, ctx);
      let n = 0;
      for (const v of vals) {
        if (typeof v === "number") n++;
        else if (typeof v === "string" && v !== "" && Number.isFinite(Number(v))) n++;
      }
      return n;
    }
    case "COUNTA": {
      const vals = evalArgs(args, ctx);
      return vals.filter((v) => !(typeof v === "string" && v === "")).length;
    }
    case "PRODUCT": {
      const nums = numericValues(evalArgs(args, ctx));
      return nums.reduce((p, n) => p * n, 1);
    }
    case "IF": {
      if (args.length < 2) throw new Error(ERR.VALUE);
      const cond = evalNode(args[0], ctx);
      const truthy =
        typeof cond === "boolean"
          ? cond
          : typeof cond === "number"
            ? cond !== 0
            : cond !== "";
      if (truthy) return evalNode(args[1], ctx);
      if (args.length >= 3) return evalNode(args[2], ctx);
      return 0;
    }
    case "CONCAT":
    case "CONCATENATE": {
      return evalArgs(args, ctx).map(toStr).join("");
    }
    case "LEN":
      return toStr(evalNode(args[0], ctx)).length;
    case "UPPER":
      return toStr(evalNode(args[0], ctx)).toUpperCase();
    case "LOWER":
      return toStr(evalNode(args[0], ctx)).toLowerCase();
    case "ROUND": {
      const x = toNum(evalNode(args[0], ctx));
      const d = args[1] ? toNum(evalNode(args[1], ctx)) : 0;
      const m = Math.pow(10, d);
      return Math.round(x * m) / m;
    }
    case "ABS":
      return Math.abs(toNum(evalNode(args[0], ctx)));
    case "NOT": {
      const x = evalNode(args[0], ctx);
      return !(typeof x === "number" ? x !== 0 : typeof x === "boolean" ? x : x !== "");
    }
    case "AND": {
      for (const v of evalArgs(args, ctx)) {
        const ok = typeof v === "number" ? v !== 0 : typeof v === "boolean" ? v : v !== "";
        if (!ok) return false;
      }
      return true;
    }
    case "OR": {
      for (const v of evalArgs(args, ctx)) {
        const ok = typeof v === "number" ? v !== 0 : typeof v === "boolean" ? v : v !== "";
        if (ok) return true;
      }
      return false;
    }
  }
  throw new Error(ERR.NAME);
}

// ---------- Public API ----------

/**
 * Evaluate every formula cell in the provided sheet and return a map of
 * displayable cell values. Plain-text cells pass through unchanged; formula
 * cells (starting with "=") are evaluated with shared memoisation, so a
 * single sheet is always O(N) even when many cells reference the same range.
 */
export function evaluateSheet(cells: CellMap): Record<string, string> {
  const ctx: EvalContext = {
    cells,
    cache: new Map(),
    visiting: new Set(),
  };
  const out: Record<string, string> = {};
  for (const key of Object.keys(cells)) {
    const raw = cells[key];
    if (raw === "" || raw == null) continue;
    if (!raw.startsWith("=")) {
      out[key] = raw;
      continue;
    }
    try {
      const v = evalCell(key, ctx);
      out[key] = formatValue(v);
    } catch (err) {
      const msg = err instanceof Error ? err.message : String(err);
      out[key] = msg.startsWith("#") ? msg : ERR.PARSE;
    }
  }
  return out;
}

function formatValue(v: number | string | boolean): string {
  if (typeof v === "boolean") return v ? "TRUE" : "FALSE";
  if (typeof v === "number") {
    if (!Number.isFinite(v)) return ERR.DIV0;
    const rounded = Math.round(v * 1e10) / 1e10;
    return String(rounded);
  }
  return v;
}
