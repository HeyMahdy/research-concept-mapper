# Research Concept Mapper

A local-first workspace for turning research into connected concept maps. Create separate pages for different topics, capture ideas as typed nodes, and connect them with labelled relationships.

## Features

- **Multiple pages:** create, rename, switch between, and delete independent concept maps.
- **Rich concept notes:** add summaries, notes, sources, and questions; classify concepts as concepts, questions, examples, evidence, people, or sources.
- **Highlights:** mark important passages in a concept's name, summary, or notes.
- **Relationships:** create directional links between concepts, add labels, and reverse their direction.
- **Canvas tools:** pan, zoom, move and resize concepts, focus on a selected concept's neighbours, and search the current page.
- **JSON backup and restore:** export the current page or import a map by replacing or merging its contents.
- **Local SQLite storage:** data stays on the machine running the application.

## Requirements

- Node.js 24 or later
- npm

The application uses Node's built-in `node:sqlite` module. Node.js 24 is recommended.

## Getting started

```bash
git clone https://github.com/HeyMahdy/research-concept-mapper.git
cd research-concept-mapper
npm ci
npm run dev
```

Open [http://127.0.0.1:8765](http://127.0.0.1:8765).

## Configuration

| Variable | Default | Description |
| --- | --- | --- |
| `CONCEPTS_PORT` | `8765` | Port used by the development and production npm scripts. |
| `CONCEPTS_DB` | `~/.local/share/concepts/concepts.db` | Path to the SQLite database file. |

For example:

```bash
CONCEPTS_PORT=9000 npm run dev
CONCEPTS_DB="$HOME/data/research.db" npm run dev
```

The server binds to `127.0.0.1` by default, so it is only reachable from the local machine. The application does not provide user authentication; do not expose it to an untrusted network without adding an appropriate access-control layer.

## Working with pages

Use the page selector in the toolbar to switch maps. **New page** creates a separate map; **Rename page** changes its name. Deleting a page also permanently deletes its concepts and relationships. The final remaining page cannot be deleted.

Use **Workspace** to export or import the current page, or clear its contents. Imports support **Replace** and **Merge** modes. Keep regular JSON exports or database backups if the content is important.

Canvas shortcuts:

- Double-click an empty area to create a concept.
- Drag a concept to move it; use its resize handle to change its size.
- Shift-drag from one concept to another to create a relationship.
- Use the mouse wheel to zoom and drag the background to pan.
- Search for a concept and press Enter to jump to the first match.

## Production

Build and run the production application with:

```bash
npm run build
npm run start
```

The repository includes a user-level systemd unit in `concepts.service`. It assumes the project is at `~/concepts` and Node.js is installed at `~/.nvm/versions/node/v24.13.0/bin/node`; adjust those paths if your setup differs. To install it:

```bash
mkdir -p ~/.config/systemd/user
cp concepts.service ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now concepts.service
```

## Data and migrations

On first start, the application creates a default page and initializes the SQLite schema. Existing concept-map data is assigned to the initial page when the database is upgraded. Deleting a page removes its associated concepts and relationships.

The database is stored outside the project directory by default, so it is not included in source-control operations. To back up all pages, copy the database while the application is stopped or use SQLite's online backup facilities.

## Implementation note

The supported web application is built with Next.js and React. `app.py` is an older standalone prototype and does not include the current multi-page experience; the supplied `concepts.service` starts the Next.js application.
