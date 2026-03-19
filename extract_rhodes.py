"""
Extract drill data from Skool.com Rhodes Basketball Academy HTML files.
Parses __NEXT_DATA__ JSON from view-source HTML to get structured course data
with module names, lesson titles, and YouTube video links.

Usage:
    python extract_rhodes.py                    # Process all subfolders
    python extract_rhodes.py Shooting Defense   # Process specific folders
"""
import re
import html as html_mod
import json
import sys
import io
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

ROOT = Path(__file__).parent


def extract_next_data(filepath: Path) -> dict | None:
    """Extract and parse __NEXT_DATA__ JSON from a view-source Skool HTML file."""
    with open(filepath, "r", encoding="utf-8") as f:
        raw = f.read()

    idx = raw.find('__NEXT_DATA__')
    if idx < 0:
        return None

    after = raw[idx:]
    json_match = re.search(r'\{&quot;props&quot;:', after)
    if not json_match:
        json_match = re.search(r'\{"props":', after)
    if not json_match:
        return None

    json_start = idx + json_match.start()
    chunk = raw[json_start:json_start + 500000]

    chunk = re.sub(r'<span[^>]*class="html-[^"]*"[^>]*>', '', chunk)
    chunk = chunk.replace('</span>', '')
    chunk = re.sub(r'<tr><td[^>]*>.*?</td><td class="line-content">', '', chunk)
    chunk = chunk.replace('</td></tr>', '')
    chunk = html_mod.unescape(chunk)

    script_end = chunk.find('</script>')
    if script_end > 0:
        json_str = chunk[:script_end]
    else:
        json_str = chunk

    try:
        return json.loads(json_str)
    except json.JSONDecodeError:
        return None


def extract_course_data(data: dict) -> dict:
    """Extract program title, modules, and lessons from __NEXT_DATA__."""
    pp = data.get('props', {}).get('pageProps', {})

    # Program title from course metadata or page title
    course_root = pp.get('course', {})
    rd = pp.get('renderData', {}).get('course', {})

    program_title = (
        rd.get('metadata', {}).get('title')
        or course_root.get('course', {}).get('metadata', {}).get('title')
        or pp.get('settings', {}).get('pageTitle', '').split(' · ')[0]
    )

    program_desc = (
        rd.get('metadata', {}).get('desc')
        or course_root.get('course', {}).get('metadata', {}).get('desc')
        or ''
    )

    modules = []
    children = course_root.get('children', [])
    # Also check renderData
    if not children:
        children = rd.get('children', [])

    for module_data in children:
        mc = module_data.get('course', {})
        module_meta = mc.get('metadata', {})
        module_name = module_meta.get('title', mc.get('name', 'Untitled'))

        lessons = []
        for lesson_data in module_data.get('children', []):
            lc = lesson_data.get('course', {})
            lm = lc.get('metadata', {})

            title = lm.get('title', lc.get('name', 'Untitled'))
            video_link = lm.get('videoLink', '')

            # Some lessons have video in resources instead
            resources_str = lm.get('resources', '[]')
            resources = []
            if resources_str and resources_str != '[]':
                try:
                    resources = json.loads(resources_str)
                except (json.JSONDecodeError, TypeError):
                    pass

            if not video_link and resources:
                for r in resources:
                    if isinstance(r, dict) and r.get('link'):
                        video_link = r['link']
                        if not title or title == lc.get('name', ''):
                            title = r.get('title', title)
                        break

            # Also collect extra resources as additional links
            extra_resources = []
            for r in resources:
                if isinstance(r, dict) and r.get('link') and r['link'] != video_link:
                    extra_resources.append({
                        'title': r.get('title', 'Resource'),
                        'link': r['link'],
                    })

            lessons.append({
                'title': title,
                'video': video_link,
                'extra_resources': extra_resources,
            })

        modules.append({
            'name': module_name,
            'lessons': lessons,
        })

    return {
        'title': program_title,
        'description': program_desc,
        'modules': modules,
    }


def generate_markdown(course_data: dict) -> str:
    """Generate markdown for a program."""
    lines = [f"# {course_data['title']}", ""]

    if course_data['description']:
        lines.append(f"> {course_data['description']}")
        lines.append("")

    total_videos = sum(len(m['lessons']) for m in course_data['modules'])
    lines.append(f"**{len(course_data['modules'])} sections, {total_videos} drills**")
    lines.append("")

    # Quick links
    if len(course_data['modules']) > 1:
        links = []
        for m in course_data['modules']:
            anchor = re.sub(r'[^a-z0-9\s-]', '', m['name'].lower())
            anchor = re.sub(r'\s+', '-', anchor.strip())
            links.append(f"[{m['name']}](#{anchor})")
        lines.append("**Sections:** " + " | ".join(links))
        lines.append("")

    lines.append("---")

    for module in course_data['modules']:
        lines.append("")
        lines.append(f"## {module['name']}")
        lines.append("")

        if not module['lessons']:
            lines.append("*No drills in this section.*")
            lines.append("")
            continue

        lines.append("| # | Drill | Video |")
        lines.append("|---|-------|-------|")

        for i, lesson in enumerate(module['lessons'], 1):
            title = lesson['title'].replace("|", "\\|")
            if lesson['video']:
                video = f"[Watch]({lesson['video']})"
            else:
                video = ""
            lines.append(f"| {i} | {title} | {video} |")

            for er in lesson.get('extra_resources', []):
                er_title = er['title'].replace("|", "\\|")
                lines.append(f"| | {er_title} (resource) | [Link]({er['link']}) |")

        lines.append("")
        lines.append("---")

    lines.append("")
    lines.append("*Extracted from Rhodes Basketball Academy on Skool*")
    lines.append("")
    return "\n".join(lines)


def find_html_file(folder: Path) -> Path | None:
    """Find the HTML file inside a subfolder's PageSource directory."""
    for source_dir_name in ["PageSource", "Page Source"]:
        source_dir = folder / source_dir_name
        if source_dir.exists():
            htmls = list(source_dir.glob("*.html"))
            if htmls:
                return htmls[0]
    # Also check directly in the folder
    htmls = list(folder.glob("*.html"))
    if htmls:
        return htmls[0]
    return None


def process_folder(folder: Path) -> dict | None:
    """Process a single program folder."""
    html_file = find_html_file(folder)
    if not html_file:
        print(f"  SKIP {folder.name}: no HTML file found")
        return None

    data = extract_next_data(html_file)
    if not data:
        print(f"  SKIP {folder.name}: could not parse __NEXT_DATA__")
        return None

    course_data = extract_course_data(data)
    if not course_data['modules']:
        print(f"  SKIP {folder.name}: no modules found")
        return None

    return course_data


def main():
    folders_arg = sys.argv[1:] if len(sys.argv) > 1 else None

    if folders_arg:
        folders = [ROOT / f for f in folders_arg]
    else:
        folders = sorted([
            d for d in ROOT.iterdir()
            if d.is_dir() and d.name not in ('__pycache__', '.git', 'workouts')
        ])

    all_programs = {}

    for folder in folders:
        if not folder.is_dir():
            print(f"  SKIP {folder}: not a directory")
            continue

        print(f"\nProcessing: {folder.name}")
        course_data = process_folder(folder)
        if not course_data:
            continue

        total_videos = sum(len(m['lessons']) for m in course_data['modules'])
        total_with_video = sum(
            1 for m in course_data['modules']
            for l in m['lessons'] if l['video']
        )

        print(f"  Title: {course_data['title']}")
        print(f"  Modules: {len(course_data['modules'])}")
        print(f"  Drills: {total_videos} ({total_with_video} with video)")

        # Write markdown
        out_dir = folder / "workouts"
        out_dir.mkdir(exist_ok=True)

        md = generate_markdown(course_data)
        out_path = out_dir / "index.md"
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"  Written: {out_path}")

        all_programs[folder.name] = {
            'title': course_data['title'],
            'modules': len(course_data['modules']),
            'drills': total_videos,
            'with_video': total_with_video,
        }

    # Summary
    print(f"\n{'='*60}")
    print(f"  SUMMARY: {len(all_programs)} programs processed")
    print(f"{'='*60}")
    for folder_name, info in all_programs.items():
        print(f"  {folder_name}: {info['title']} ({info['modules']} sections, {info['drills']} drills)")


if __name__ == "__main__":
    main()
