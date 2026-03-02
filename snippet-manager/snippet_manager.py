import click
import json
import pyperclip
from pathlib import Path
from datetime import datetime
from trogon import tui

DATA_FILE = Path("snippets.json")

def load_snippets():
    if DATA_FILE.exists():
        with open(DATA_FILE) as f:
            return json.load(f)
    return []

def save_snippets(snippets):
    with open(DATA_FILE, "w") as f:
        json.dump(snippets, f, indent=2)

def next_id(snippets):
    return max((s["id"] for s in snippets), default=0) + 1

@tui()
@click.group()
def cli():
    """📎 Snippet Manager - Save and organize your code snippets"""
    pass

@cli.command()
@click.option("--title", "-t", prompt="Title", help="Snippet title")
@click.option("--language", "-l", prompt="Language (e.g. python, bash, js)", help="Programming language")
@click.option("--tags", "-g", default="", prompt="Tags (comma-separated)", help="Tags")
@click.option("--file", "-f", default=None, help="Load code from a file")
def add(title, language, tags, file):
    """Add a new snippet"""
    if file:
        with open(file) as f:
            code = f.read()
    else:
        click.echo("📝 Paste your code below. Press Ctrl+D when done:\n")
        lines = []
        try:
            while True:
                lines.append(input())
        except EOFError:
            pass
        code = "\n".join(lines)

    if not code.strip():
        click.echo("❌ No code provided", err=True)
        return

    snippets = load_snippets()
    tag_list = [t.strip() for t in tags.split(",") if t.strip()]

    snippet = {
        "id": next_id(snippets),
        "title": title,
        "language": language.lower(),
        "tags": tag_list,
        "code": code,
        "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "updated": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }

    snippets.append(snippet)
    save_snippets(snippets)
    click.echo(f"\n✅ Snippet saved: [{snippet['id']}] {title}")

@cli.command()
@click.option("--language", "-l", default="", help="Filter by language")
@click.option("--tag", "-g", default="", help="Filter by tag")
@click.option("--search", "-s", default="", help="Search by title or code")
def list(language, tag, search):
    """List all snippets"""
    snippets = load_snippets()

    if not snippets:
        click.echo("📭 No snippets yet. Add one with: snippet_manager add")
        return

    filtered = snippets

    if language:
        filtered = [s for s in filtered if s["language"] == language.lower()]
    if tag:
        filtered = [s for s in filtered if tag.lower() in [t.lower() for t in s["tags"]]]
    if search:
        filtered = [s for s in filtered if
                    search.lower() in s["title"].lower() or
                    search.lower() in s["code"].lower()]

    if not filtered:
        click.echo("🔍 No snippets found matching your criteria")
        return

    click.echo(f"\n📎 Snippets ({len(filtered)} found):")
    click.echo("=" * 60)

    for s in filtered:
        click.echo(f"\n[{s['id']}] {s['title']}")
        click.echo(f"   🔤 Language: {s['language']}")
        if s["tags"]:
            click.echo(f"   🏷️  Tags: {', '.join(s['tags'])}")
        click.echo(f"   📅 {s['created']}")
        click.echo(f"   📄 {len(s['code'].splitlines())} lines")

@cli.command()
@click.argument("snippet_id", type=int)
def show(snippet_id):
    """Show full code of a snippet"""
    snippets = load_snippets()
    snippet = next((s for s in snippets if s["id"] == snippet_id), None)

    if not snippet:
        click.echo(f"❌ Snippet #{snippet_id} not found", err=True)
        return

    click.echo(f"\n📎 [{snippet['id']}] {snippet['title']}")
    click.echo(f"🔤 Language: {snippet['language']}")
    if snippet["tags"]:
        click.echo(f"🏷️  Tags: {', '.join(snippet['tags'])}")
    click.echo(f"📅 Created: {snippet['created']}")
    click.echo("\n" + "=" * 60)
    click.echo(snippet["code"])
    click.echo("=" * 60)

@cli.command()
@click.argument("snippet_id", type=int)
def copy(snippet_id):
    """Copy a snippet to clipboard"""
    snippets = load_snippets()
    snippet = next((s for s in snippets if s["id"] == snippet_id), None)

    if not snippet:
        click.echo(f"❌ Snippet #{snippet_id} not found", err=True)
        return

    try:
        pyperclip.copy(snippet["code"])
        click.echo(f"📋 Copied to clipboard: {snippet['title']}")
    except Exception:
        click.echo("⚠️  Clipboard not available. Printing instead:\n")
        click.echo(snippet["code"])

@cli.command()
@click.argument("snippet_id", type=int)
def delete(snippet_id):
    """Delete a snippet"""
    snippets = load_snippets()
    snippet = next((s for s in snippets if s["id"] == snippet_id), None)

    if not snippet:
        click.echo(f"❌ Snippet #{snippet_id} not found", err=True)
        return

    if click.confirm(f"Delete '{snippet['title']}'?"):
        snippets = [s for s in snippets if s["id"] != snippet_id]
        save_snippets(snippets)
        click.echo(f"🗑️  Deleted: {snippet['title']}")

@cli.command()
def languages():
    """List all languages and snippet counts"""
    snippets = load_snippets()

    if not snippets:
        click.echo("📭 No snippets yet")
        return

    lang_counts = {}
    for s in snippets:
        lang_counts[s["language"]] = lang_counts.get(s["language"], 0) + 1

    click.echo("\n🔤 Languages:")
    click.echo("=" * 30)
    for lang, count in sorted(lang_counts.items(), key=lambda x: -x[1]):
        click.echo(f"  {lang}: {count} snippet(s)")

@cli.command()
@click.option("--output", "-o", default="snippets_export.json", help="Output file")
def export(output):
    """Export all snippets to a JSON file"""
    snippets = load_snippets()

    if not snippets:
        click.echo("📭 No snippets to export")
        return

    with open(output, "w") as f:
        json.dump(snippets, f, indent=2)

    click.echo(f"📤 Exported {len(snippets)} snippets to {output}")

@cli.command()
@click.argument("file", type=click.Path(exists=True))
def import_snippets(file):
    """Import snippets from a JSON file"""
    with open(file) as f:
        imported = json.load(f)

    snippets = load_snippets()
    existing_titles = {s["title"] for s in snippets}

    added = 0
    for s in imported:
        if s["title"] not in existing_titles:
            s["id"] = next_id(snippets) + added
            snippets.append(s)
            added += 1

    save_snippets(snippets)
    click.echo(f"📥 Imported {added} new snippets (skipped {len(imported) - added} duplicates)")

if __name__ == "__main__":
    cli()