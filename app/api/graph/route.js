import db, { jsonError, pageIdFrom } from "../../../lib/db";
export const runtime = "nodejs";
function parseNode(r) { const { page_id, ...node } = r; return { ...node, highlights: JSON.parse(r.highlights || "[]") }; }
export async function GET(request) { try { const pageId=pageIdFrom(request); return Response.json({ nodes: db.prepare("SELECT * FROM nodes WHERE page_id=? ORDER BY id").all(pageId).map(parseNode), links: db.prepare("SELECT links.* FROM links JOIN nodes ON nodes.id=links.source WHERE nodes.page_id=? ORDER BY links.id").all(pageId) }); } catch (e) { return jsonError(e); } }
