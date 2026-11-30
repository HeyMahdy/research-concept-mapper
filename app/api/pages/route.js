import db, { jsonError, pageInput } from "../../../lib/db";

export const runtime = "nodejs";

export async function GET() {
  try {
    return Response.json(db.prepare("SELECT id, name FROM pages ORDER BY id").all());
  } catch (error) {
    return jsonError(error);
  }
}

export async function POST(request) {
  try {
    const name = pageInput(await request.json());
    const result = db.prepare("INSERT INTO pages(name) VALUES(?)").run(name);
    return Response.json(
      db.prepare("SELECT id, name FROM pages WHERE id=?").get(result.lastInsertRowid),
      { status: 201 },
    );
  } catch (error) {
    if (error instanceof SyntaxError) error = Object.assign(new Error("malformed JSON"), { status: 400 });
    return jsonError(error);
  }
}
