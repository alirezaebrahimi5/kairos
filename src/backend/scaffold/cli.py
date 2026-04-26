"""CLI: scaffold API routers, Next.js pages, MCP snippets, and feature docs."""

from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

_TEMPLATES = Path(__file__).resolve().parent / "templates"
_BACKEND_ROOT = Path(__file__).resolve().parent.parent


def _infer_repo_root(backend_root: Path) -> Path:
    """Infer the logical repo root for supported layouts.

    - Main repo: ``<project>/src/backend`` → project root ``<project>``
    - Boilerplate sample: ``<project>/boilerplate/src/backend`` → sample root ``<project>/boilerplate/src``
    """

    parent = backend_root.parent  # e.g. <project>/src or <project>/boilerplate/src
    if parent.name == "src" and parent.parent.name == "boilerplate":
        return parent
    if parent.name == "src":
        return parent.parent
    return parent.parent


_REPO_ROOT = _infer_repo_root(_BACKEND_ROOT)


def _resolve_roots(repo_root: Path) -> tuple[Path, Path, Path]:
    """Resolve (frontend_root, docs_root, boilerplate_root) for both layouts.

    Layout A (main repo):
      - src/frontend
      - docs/
      - boilerplate/

    Layout B (boilerplate sample):
      - frontend/ (next to backend/)
      - docs live at ../docs (the boilerplate pack) or repo_root/docs if present
      - boilerplate pack is repo_root.parent when running inside boilerplate/src
    """

    if (repo_root / "src" / "frontend").is_dir():
        frontend_root = repo_root / "src" / "frontend"
    elif (repo_root / "frontend").is_dir():
        frontend_root = repo_root / "frontend"
    else:
        frontend_root = repo_root / "src" / "frontend"

    if (repo_root / "boilerplate" / "DEVELOPER_GUIDE.md").is_file():
        boilerplate_root = repo_root / "boilerplate"
    elif (repo_root.parent / "DEVELOPER_GUIDE.md").is_file() and (repo_root.parent / "README.md").is_file():
        boilerplate_root = repo_root.parent
    else:
        boilerplate_root = repo_root / "boilerplate"

    if (repo_root / "docs").is_dir():
        docs_root = repo_root / "docs"
    elif (boilerplate_root / "docs").is_dir():
        docs_root = boilerplate_root / "docs"
    else:
        docs_root = repo_root / "docs"

    return frontend_root, docs_root, boilerplate_root


_FRONTEND_ROOT, _DOCS_ROOT, _BOILERPLATE_ROOT = _resolve_roots(_REPO_ROOT)


_RESERVED_SLUGS = frozenset({"app", "main", "api", "router"})


def normalize_slug(raw: str) -> str | None:
    """Return canonical slug or None if invalid."""
    s = raw.strip().lower().replace("-", "_")
    if not re.match(r"^[a-z][a-z0-9_]*$", s):
        return None
    if s in _RESERVED_SLUGS:
        return None
    return s


def _slug(raw: str) -> str:
    s = normalize_slug(raw)
    if s is None:
        sys.exit(
            f"Invalid or reserved slug {raw!r}. Use lowercase letters, digits, underscores; "
            "must start with a letter (e.g. billing, org_settings).",
        )
    return s


def _slug_to_pascal(slug: str) -> str:
    return "".join(part.capitalize() for part in slug.split("_"))


def _load_tpl(name: str) -> str:
    p = _TEMPLATES / name
    if not p.is_file():
        sys.exit(f"Missing template: {p}")
    return p.read_text(encoding="utf-8")


def _router_path() -> Path:
    return _BACKEND_ROOT / "app" / "interfaces" / "api" / "router.py"


def _patch_api_router(slug: str) -> None:
    router_file = _router_path()
    text = router_file.read_text(encoding="utf-8")
    imp = f"from app.interfaces.api.v1.{slug} import router as {slug}_router\n"
    inc = f"api_router.include_router({slug}_router)\n\n"
    if f"{slug}_router" in text:
        print(f"  (router.py already references {slug}_router — skipped)")
        return
    lines = text.splitlines(keepends=True)
    api_def = None
    for i, line in enumerate(lines):
        if line.startswith("api_router = APIRouter"):
            api_def = i
            break
    if api_def is None:
        sys.exit("Could not find api_router = in router.py")
    j = api_def
    while j > 0 and lines[j - 1].strip() == "":
        j -= 1
    lines.insert(j, imp)
    if j > 0 and lines[j - 1].strip() != "" and imp.startswith("from app."):
        lines.insert(j, "\n")
    include_indices = [i for i, line in enumerate(lines) if line.startswith("api_router.include_router(")]
    if include_indices:
        j = include_indices[-1]
        lines.insert(j + 1, inc)
    else:
        insert_k = None
        for k, line in enumerate(lines):
            if line.startswith("@api_router."):
                insert_k = k
                break
        if insert_k is None:
            sys.exit(
                "Could not patch router.py: add at least one `@api_router.*` route (e.g. /health) "
                "or an `api_router.include_router(...)` line, then re-run.",
            )
        lines.insert(insert_k, inc)
    router_file.write_text("".join(lines), encoding="utf-8")
    print(f"  Patched {router_file.relative_to(_REPO_ROOT)}")


def cmd_api(args: argparse.Namespace) -> None:
    slug = _slug(args.name)
    title = args.title or slug.replace("_", " ").title()
    url_segment = slug.replace("_", "-") if args.kebab_path else slug
    handler = slug
    tag = args.tag or slug
    out = _BACKEND_ROOT / "app" / "interfaces" / "api" / "v1" / f"{slug}.py"
    if out.exists():
        sys.exit(f"Refusing to overwrite existing file: {out}")
    body = _load_tpl("api_router.py.tpl").format(
        title=title,
        url_segment=url_segment,
        tag=tag,
        handler=handler,
    )
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out.relative_to(_REPO_ROOT)}")
    if not args.no_router:
        _patch_api_router(slug)
    print("\nNext: add OpenAPI tag description in app/main.py if you want a rich summary in /docs.")


def cmd_frontend(args: argparse.Namespace) -> None:
    slug = _slug(args.name)
    title = args.title or slug.replace("_", " ").title()
    pascal = _slug_to_pascal(slug)
    url_segment = slug.replace("_", "-") if args.kebab_path else slug
    front_dir = _FRONTEND_ROOT / "app" / slug
    out = front_dir / "page.tsx"
    if out.exists():
        sys.exit(f"Refusing to overwrite: {out}")
    front_dir.mkdir(parents=True, exist_ok=True)
    tpl = _load_tpl("frontend_page.tsx.tpl")
    body = tpl.replace("__PASCAL__", pascal).replace("__URL_SEGMENT__", url_segment).replace("__TITLE__", title)
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out.relative_to(_REPO_ROOT)}")
    print(f"  Open http://localhost:3000/{slug} (ensure API route matches /api/v1/{url_segment}/)")


def cmd_mcp(args: argparse.Namespace) -> None:
    tool = _slug(args.name)
    desc = args.description or f"Scaffolded tool {tool}."
    class_prefix = _slug_to_pascal(tool)
    fn = tool
    tpl = _load_tpl("mcp_tool_snippet.py.tpl")
    body = (
        tpl.replace("__TOOL_NAME__", tool)
        .replace("__CLASS_PREFIX__", class_prefix)
        .replace("__FN_NAME__", fn)
        .replace("__DESCRIPTION__", desc.replace('"', "'"))
    )
    gen_dir = _BOILERPLATE_ROOT / "generated" / tool
    gen_dir.mkdir(parents=True, exist_ok=True)
    out = gen_dir / f"mcp_{tool}_snippet.py"
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out.relative_to(_REPO_ROOT)}")
    print("  Merge the snippet into app/interfaces/mcp/slack_mcp.py inside build_slack_mcp() before return mcp.")


def cmd_doc(args: argparse.Namespace) -> None:
    slug = _slug(args.name)
    title = args.title or slug.replace("_", " ").title()
    url_segment = slug.replace("_", "-") if args.kebab_path else slug
    tag = args.tag or slug
    tpl = _load_tpl("feature_doc.md.tpl")
    body = (
        tpl.replace("__TITLE__", title)
        .replace("__SLUG__", slug)
        .replace("__URL_SEGMENT__", url_segment)
        .replace("__TAG__", tag)
        .replace("__FRONT_ROUTE__", slug)
        .replace("__MCP_SNIP__", f"mcp_{slug}_snippet.py")
    )
    _DOCS_ROOT.mkdir(parents=True, exist_ok=True)
    out = _DOCS_ROOT / f"feature-{slug}.md"
    if out.exists() and not args.force:
        sys.exit(f"Exists: {out} (use --force)")
    out.write_text(body, encoding="utf-8")
    print(f"Wrote {out.relative_to(_REPO_ROOT)}")


def cmd_feature(args: argparse.Namespace) -> None:
    print("=== API ===\n")
    cmd_api(args)
    print("\n=== Frontend ===\n")
    cmd_frontend(args)
    print("\n=== Doc ===\n")
    doc_ns = argparse.Namespace(
        name=args.name,
        title=getattr(args, "title", None),
        kebab_path=getattr(args, "kebab_path", False),
        tag=getattr(args, "tag", None),
        force=getattr(args, "force", False),
    )
    cmd_doc(doc_ns)
    print("\n=== MCP (snippet file) ===\n")
    cmd_mcp(argparse.Namespace(name=args.name, description=getattr(args, "mcp_description", None)))


def _canonical_repo_for_sync() -> Path:
    """When running inside ``boilerplate/src``, copy docs from the parent project root."""
    if _REPO_ROOT.name == "src" and _REPO_ROOT.parent.name == "boilerplate":
        candidate = _REPO_ROOT.parent.parent
        if (candidate / "docs").is_dir() and (candidate / ".ai" / "agent.md").is_file():
            return candidate
    return _REPO_ROOT


def cmd_sync_reference(args: argparse.Namespace) -> None:
    src_root = _canonical_repo_for_sync()
    _BOILERPLATE_ROOT.mkdir(parents=True, exist_ok=True)
    (_BOILERPLATE_ROOT / "docs").mkdir(parents=True, exist_ok=True)
    (_BOILERPLATE_ROOT / "reference" / "skills").mkdir(parents=True, exist_ok=True)
    docs_src = src_root / "docs"
    if docs_src.is_dir():
        for f in docs_src.glob("*.md"):
            shutil.copy2(f, _BOILERPLATE_ROOT / "docs" / f.name)
            print(f"Copied docs/{f.name}")
    agent = src_root / ".ai" / "agent.md"
    if agent.is_file():
        shutil.copy2(agent, _BOILERPLATE_ROOT / "reference" / "agent.md")
        print("Copied .ai/agent.md -> boilerplate/reference/agent.md")
    root_readme = src_root / "README.md"
    if root_readme.is_file():
        shutil.copy2(root_readme, _BOILERPLATE_ROOT / "reference" / "README-root.md")
        print("Copied README.md -> boilerplate/reference/README-root.md")
    skills = src_root / ".ai" / "skills"
    if skills.is_dir():
        for f in skills.glob("*.md"):
            shutil.copy2(f, _BOILERPLATE_ROOT / "reference" / "skills" / f.name)
            print(f"Copied .ai/skills/{f.name}")
    for src_name, dest_name in (
        ("src/README.md", "reference/src-README.md"),
        ("src/backend/README.md", "reference/backend-README.md"),
        ("src/backend/seeds/README.md", "reference/seeds-README.md"),
    ):
        p = src_root / src_name
        if p.is_file():
            dest = _BOILERPLATE_ROOT / dest_name
            dest.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, dest)
            print(f"Copied {src_name} -> boilerplate/{dest_name}")


def cmd_help_full(_: argparse.Namespace) -> None:
    print("Developer guide:", _BOILERPLATE_ROOT / "DEVELOPER_GUIDE.md")
    print("Boilerplate pack README:", _BOILERPLATE_ROOT / "README.md")


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scaffold",
        description=(
            "Generate FastAPI v1 routers, Next.js pages, MCP paste-snips, and feature docs. "
            "See boilerplate/DEVELOPER_GUIDE.md."
        ),
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    def add_slug_arguments(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("name", help="Slug (e.g. billing, org_settings)")
        sp.add_argument("--title", help="Human-readable title for docs/UI")
        sp.add_argument(
            "--kebab-path",
            action="store_true",
            help="Use kebab-case in URL path segment (default: underscore matches slug)",
        )

    sp_api = sub.add_parser("api", help="Create app/interfaces/api/v1/<slug>.py and register router")
    add_slug_arguments(sp_api)
    sp_api.add_argument("--tag", help="OpenAPI tag (default: slug)")
    sp_api.add_argument(
        "--no-router",
        action="store_true",
        help="Do not patch app/interfaces/api/router.py",
    )
    sp_api.set_defaults(func=cmd_api)

    sp_fe = sub.add_parser("frontend", help="Create src/frontend/app/<slug>/page.tsx")
    add_slug_arguments(sp_fe)
    sp_fe.set_defaults(func=cmd_frontend)

    sp_mcp = sub.add_parser("mcp", help="Write MCP tool snippet under boilerplate/generated/<name>/")
    sp_mcp.add_argument("name", help="Tool name slug (e.g. acme_status)")
    sp_mcp.add_argument("--description", help="Docstring for the tool")
    sp_mcp.set_defaults(func=cmd_mcp)

    sp_doc = sub.add_parser("doc", help="Create docs/feature-<slug>.md")
    add_slug_arguments(sp_doc)
    sp_doc.add_argument("--tag", help="OpenAPI tag label in doc (default: slug)")
    sp_doc.add_argument("--force", action="store_true", help="Overwrite existing doc")
    sp_doc.set_defaults(func=cmd_doc)

    sp_feat = sub.add_parser("feature", help="Run api + frontend + doc + mcp snippet")
    sp_feat.add_argument("name")
    sp_feat.add_argument("--title")
    sp_feat.add_argument("--kebab-path", action="store_true")
    sp_feat.add_argument("--tag")
    sp_feat.add_argument("--mcp-description")
    sp_feat.add_argument("--force", action="store_true", help="Overwrite docs/feature-<slug>.md if present")
    sp_feat.set_defaults(func=cmd_feature)

    sp_sync = sub.add_parser(
        "sync-reference",
        help="Refresh boilerplate/docs and boilerplate/reference from repo sources",
    )
    sp_sync.set_defaults(func=cmd_sync_reference)

    sp_help = sub.add_parser("help-full", help="Print paths to DEVELOPER_GUIDE and boilerplate/README")
    sp_help.set_defaults(func=cmd_help_full)

    return p


def main() -> None:
    parser = _build_parser()
    args = parser.parse_args()
    func = getattr(args, "func", None)
    if func is None:
        parser.print_help()
        sys.exit(1)
    func(args)


if __name__ == "__main__":
    main()
