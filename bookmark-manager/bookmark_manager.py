import click
import json
import webbrowser
import requests
from pathlib import Path
from datetime import datetime
from trogon import tui

DATA_FILE = Path("bookmarks.json")

def load_bookmarks():
    if DATA_FILE.exists():
        with open(DATA_FILE) as f:
            return json.load(f)
    return []

def save_bookmarks(bookmarks):
    with open(DATA_FILE, "w") as f:
        json.dump(bookmarks, f, indent=2)

@tui()
@click.group()
def cli():
    """🔖 Bookmark Manager - Save and organize your URLs"""
    pass

@cli.command()
@click.option("--url", "-u", prompt="URL", help="URL to bookmark")
@click.option("--title", "-t", prompt="Title", help="Bookmark title")
@click.option("--tags", "-g", prompt="Tags (comma-separated)", default="", help="Tags for the bookmark")
def add(url, title, tags):
    """Add a new bookmark"""
    bookmarks = load_bookmarks()

    tag_list = [tag.strip() for tag in tags.split(",") if tag.strip()]

    bookmark = {
        "id": len(bookmarks) + 1,
        "url": url,
        "title": title,
        "tags": tag_list,
        "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "dead": False
    }

    bookmarks.append(bookmark)
    save_bookmarks(bookmarks)

    click.echo(f"✅ Bookmark added: {title}")
    if tag_list:
        click.echo(f"🏷️  Tags: {', '.join(tag_list)}")

@cli.command()
@click.option("--tag", "-g", default="", help="Filter by tag")
@click.option("--search", "-s", default="", help="Search by title or URL")
def list(tag, search):
    """List all bookmarks"""
    bookmarks = load_bookmarks()

    if not bookmarks:
        click.echo("📭 No bookmarks yet. Add some with: bookmark_manager add")
        return

    filtered = bookmarks

    if tag:
        filtered = [b for b in filtered if tag.lower() in [t.lower() for t in b["tags"]]]

    if search:
        filtered = [b for b in filtered if
                    search.lower() in b["title"].lower() or
                    search.lower() in b["url"].lower()]

    if not filtered:
        click.echo("🔍 No bookmarks found matching your criteria")
        return

    click.echo(f"\n📚 Bookmarks ({len(filtered)} found):")
    click.echo("=" * 60)

    for b in filtered:
        status = "💀" if b.get("dead") else "✅"
        click.echo(f"\n{status} [{b['id']}] {b['title']}")
        click.echo(f"   🔗 {b['url']}")
        if b["tags"]:
            click.echo(f"   🏷️  {', '.join(b['tags'])}")
        click.echo(f"   📅 {b['created']}")

@cli.command()
@click.argument("bookmark_id", type=int)
def open(bookmark_id):
    """Open a bookmark in the browser"""
    bookmarks = load_bookmarks()
    bookmark = next((b for b in bookmarks if b["id"] == bookmark_id), None)

    if not bookmark:
        click.echo(f"❌ Bookmark #{bookmark_id} not found", err=True)
        return

    click.echo(f"🌐 Opening: {bookmark['title']}")
    webbrowser.open(bookmark["url"])

@cli.command()
@click.argument("bookmark_id", type=int)
def delete(bookmark_id):
    """Delete a bookmark"""
    bookmarks = load_bookmarks()
    bookmark = next((b for b in bookmarks if b["id"] == bookmark_id), None)

    if not bookmark:
        click.echo(f"❌ Bookmark #{bookmark_id} not found", err=True)
        return

    if click.confirm(f"Delete '{bookmark['title']}'?"):
        bookmarks = [b for b in bookmarks if b["id"] != bookmark_id]
        save_bookmarks(bookmarks)
        click.echo(f"🗑️  Deleted: {bookmark['title']}")

@cli.command()
def tags():
    """List all tags and their bookmark counts"""
    bookmarks = load_bookmarks()

    if not bookmarks:
        click.echo("📭 No bookmarks yet")
        return

    tag_counts = {}
    for b in bookmarks:
        for tag in b["tags"]:
            tag_counts[tag] = tag_counts.get(tag, 0) + 1

    if not tag_counts:
        click.echo("🏷️  No tags found")
        return

    click.echo("\n🏷️  Tags:")
    click.echo("=" * 30)
    for tag, count in sorted(tag_counts.items()):
        click.echo(f"  {tag}: {count} bookmark(s)")

@cli.command()
@click.option("--output", "-o", default="bookmarks_export.json", help="Output file")
def export(output):
    """Export all bookmarks to a JSON file"""
    bookmarks = load_bookmarks()

    if not bookmarks:
        click.echo("📭 No bookmarks to export")
        return

    with open(output, "w") as f:
        json.dump(bookmarks, f, indent=2)

    click.echo(f"📤 Exported {len(bookmarks)} bookmarks to {output}")

@cli.command()
@click.argument("file", type=click.Path(exists=True))
def import_bookmarks(file):
    """Import bookmarks from a JSON file"""
    with open(file) as f:
        imported = json.load(f)

    bookmarks = load_bookmarks()
    existing_urls = {b["url"] for b in bookmarks}

    added = 0
    for b in imported:
        if b["url"] not in existing_urls:
            b["id"] = len(bookmarks) + added + 1
            bookmarks.append(b)
            added += 1

    save_bookmarks(bookmarks)
    click.echo(f"📥 Imported {added} new bookmarks (skipped {len(imported) - added} duplicates)")

@cli.command()
def check():
    """Check for dead links"""
    bookmarks = load_bookmarks()

    if not bookmarks:
        click.echo("📭 No bookmarks to check")
        return

    click.echo(f"🔍 Checking {len(bookmarks)} bookmarks...")

    for b in bookmarks:
        try:
            response = requests.head(b["url"], timeout=5, allow_redirects=True)
            if response.status_code >= 400:
                b["dead"] = True
                click.echo(f"💀 Dead [{response.status_code}]: {b['title']}")
            else:
                b["dead"] = False
                click.echo(f"✅ OK [{response.status_code}]: {b['title']}")
        except requests.exceptions.RequestException:
            b["dead"] = True
            click.echo(f"💀 Unreachable: {b['title']}")

    save_bookmarks(bookmarks)
    click.echo("\n✅ Check complete")

if __name__ == "__main__":
    cli()