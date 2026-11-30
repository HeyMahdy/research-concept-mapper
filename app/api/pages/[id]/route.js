import db, { InputError, jsonError, pageInput } from "../../../../lib/db";

export const runtime = "nodejs";

function idOf(params) {
  const raw = params.id;
  if (!/^[1-9]\d*$/.test(raw) || !Number.isSafeInteger(Number(raw))) {
    throw new InputError("page not found", 404);
  }
  return Number(raw);
}

export async function PATCH(request, { params }) {
  try {
    const id = idOf(await params);
    const name = pageInput(await request.json());
    const result = db.prepare("UPDATE pages SET name=? WHERE id=?").run(name, id);
    if (!result.changes) throw new InputError("page not found", 404);
    return Response.json(db.prepare("SELECT id, name FROM pages WHERE id=?").get(id));
  } catch (error) {
    if (error instanceof SyntaxError) error = Object.assign(new Error("malformed JSON"), { status: 400 });
    return jsonError(error);
  }
}

export async function DELETE(_request, { params }) {
  try {
    const id = idOf(await params);
    if (!db.prepare("SELECT 1 FROM pages WHERE id=?").get(id)) throw new InputError("page not found", 404);
    if (db.prepare("SELECT COUNT(*) AS count FROM pages").get().count <= 1) {
      throw new InputError("at least one page must remain", 409);
    }
    db.prepare("DELETE FROM pages WHERE id=?").run(id);
    return Response.json({ deleted: true });
  } catch (error) {
    return jsonError(error);
  }
}
