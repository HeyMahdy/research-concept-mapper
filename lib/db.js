import "server-only";
import { DatabaseSync } from "node:sqlite";
import fs from "node:fs";
import os from "node:os";
import path from "node:path";

const kinds = new Set(["concept", "question", "example", "evidence", "person", "source"]);
const dbPath = process.env.CONCEPTS_DB || path.join(os.homedir(), ".local/share/concepts/concepts.db");
fs.mkdirSync(path.dirname(dbPath), { recursive: true });

const db = new DatabaseSync(dbPath);
db.exec("PRAGMA busy_timeout=5000");
db.exec("PRAGMA foreign_keys=ON");
db.exec("BEGIN IMMEDIATE");
try {
  db.exec(`CREATE TABLE IF NOT EXISTS pages (
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  )`);
  if (!db.prepare("SELECT 1 FROM pages LIMIT 1").get()) {
    db.prepare("INSERT INTO pages(name) VALUES(?)").run("My first page");
  }
  const defaultPage = db.prepare("SELECT id FROM pages ORDER BY id LIMIT 1").get();

  db.exec(`CREATE TABLE IF NOT EXISTS nodes (
    id INTEGER PRIMARY KEY, label TEXT NOT NULL, summary TEXT DEFAULT '', notes TEXT DEFAULT '',
    kind TEXT DEFAULT 'concept', x REAL, y REAL, width REAL, height REAL);
  CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY, source INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    target INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE, label TEXT DEFAULT '',
    UNIQUE(source,target));`);

  const columns = new Set(db.prepare("PRAGMA table_info(nodes)").all().map((x) => x.name));
  for (const [name, type] of Object.entries({ summary: "TEXT DEFAULT ''", notes: "TEXT DEFAULT ''", kind: "TEXT DEFAULT 'concept'", x: "REAL", y: "REAL", width: "REAL", height: "REAL", highlights: "TEXT DEFAULT '[]'", page_id: "INTEGER REFERENCES pages(id) ON DELETE CASCADE" })) {
    if (!columns.has(name)) db.exec(`ALTER TABLE nodes ADD COLUMN ${name} ${type}`);
  }
  db.prepare("UPDATE nodes SET page_id=? WHERE page_id IS NULL").run(defaultPage.id);
  db.exec("CREATE INDEX IF NOT EXISTS nodes_page_id ON nodes(page_id)");
  const linkColumns = new Set(db.prepare("PRAGMA table_info(links)").all().map((x) => x.name));
  if (!linkColumns.has("label")) db.exec("ALTER TABLE links ADD COLUMN label TEXT DEFAULT ''");
  db.exec("COMMIT");
} catch (error) {
  db.exec("ROLLBACK");
  throw error;
}

export class InputError extends Error { constructor(message, status = 400) { super(message); this.status = status; } }
export function object(value) { if (!value || typeof value !== "object" || Array.isArray(value)) throw new InputError("JSON body must be an object"); return value; }
export function pageIdFrom(request) {
  const raw = new URL(request.url).searchParams.get("pageId");
  if (!raw || !/^[1-9]\d*$/.test(raw)) throw new InputError("pageId must be a positive integer");
  const id = Number(raw);
  if (!Number.isSafeInteger(id)) throw new InputError("pageId must be a positive integer");
  if (!db.prepare("SELECT 1 FROM pages WHERE id=?").get(id)) throw new InputError("page not found", 404);
  return id;
}
export function pageInput(data) {
  object(data);
  if (Object.keys(data).join() !== "name" || typeof data.name !== "string") throw new InputError("name must be a string");
  const name = data.name.trim();
  if (!name) throw new InputError("name cannot be empty");
  if (name.length > 80) throw new InputError("name must be 80 characters or fewer");
  return name;
}
export function nodeInput(data, creating = false) {
  object(data); const allowed = new Set(["label", "summary", "notes", "kind", "x", "y", "width", "height", "highlights"]); const out = {};
  for (const key of Object.keys(data)) if (!allowed.has(key)) throw new InputError(`unknown field: ${key}`);
  if (creating && !("label" in data)) throw new InputError("missing field: label");
  for (const key of ["label", "summary", "notes"]) if (key in data) { if (typeof data[key] !== "string") throw new InputError(`${key} must be a string`); out[key] = data[key]; }
  if ("highlights" in data) {
    if (!Array.isArray(data.highlights)) throw new InputError("highlights must be an array");
    for (const h of data.highlights) {
      if (!h || typeof h !== "object") throw new InputError("each highlight must be an object");
      if (!["label","summary","notes"].includes(h.field)) throw new InputError("highlight field must be label, summary, or notes");
      if (typeof h.start !== "number" || typeof h.end !== "number" || h.start < 0 || h.end <= h.start) throw new InputError("highlight start/end must be valid positive integers");
    }
    out.highlights = JSON.stringify(data.highlights);
  }
  if ("kind" in data) { if (!kinds.has(data.kind)) throw new InputError("invalid kind"); out.kind = data.kind; }
  for (const key of ["x", "y", "width", "height"]) if (key in data) { if (data[key] !== null && (typeof data[key] !== "number" || !Number.isFinite(data[key]))) throw new InputError(`${key} must be a number or null`); out[key] = data[key]; }
  if (out.width != null && (out.width < 180 || out.width > 900)) throw new InputError("width must be between 180 and 900");
  if (out.height != null && (out.height < 100 || out.height > 700)) throw new InputError("height must be between 100 and 700");
  if (!creating && !Object.keys(out).length) throw new InputError("no fields to update"); return out;
}
export function jsonError(error) { return Response.json({ error: error.message || "server error" }, { status: error.status || 500 }); }
export default db;
