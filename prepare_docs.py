"""Copy workout markdown files into docs/ for MkDocs build."""
import shutil
from pathlib import Path

ROOT = Path(__file__).parent
DOCS = ROOT / "docs"

PROGRAMS = {
    "ball-handling": ROOT / "BallHandling" / "workouts",
    "ball-handling-2": ROOT / "BallHandling2" / "workouts",
    "shooting": ROOT / "Shooting" / "workouts",
    "finishes": ROOT / "Finishes" / "workouts",
    "footwork": ROOT / "Footwork" / "workouts",
    "driving": ROOT / "DrivingTechnique" / "workouts",
    "triple-threat": ROOT / "TrippleThreat" / "workouts",
    "screens": ROOT / "Screens" / "workouts",
    "playing-low": ROOT / "PlayingLowShifty" / "workouts",
    "rhythm": ROOT / "Rhytm" / "workouts",
    "defense": ROOT / "Defense" / "workouts",
    "iq": ROOT / "IQ" / "workouts",
    "elite-moves": ROOT / "EliteMovesBreakdown" / "workouts",
    "heavy-ball": ROOT / "HeavyBall" / "workouts",
    "mentality": ROOT / "Mentality" / "workouts",
    "challenges": ROOT / "Challanges" / "workouts",
    "for-coaches": ROOT / "ForCoaches" / "workouts",
    "kids": ROOT / "DrillsForKids" / "workouts",
    "stretching": ROOT / "Streching" / "workouts",
}

def main():
    if DOCS.exists():
        for sub in DOCS.iterdir():
            if sub.name == "index.md":
                continue
            if sub.is_dir():
                shutil.rmtree(sub)

    DOCS.mkdir(exist_ok=True)

    for slug, src in PROGRAMS.items():
        dest = DOCS / slug
        dest.mkdir(exist_ok=True)
        if not src.exists():
            print(f"  SKIP {src} (not found)")
            continue
        for md in sorted(src.glob("*.md")):
            shutil.copy2(md, dest / md.name)
            print(f"  {md.name} -> docs/{slug}/{md.name}")

    extra_css = ROOT / "extra.css"
    if extra_css.exists():
        shutil.copy2(extra_css, DOCS / "extra.css")

    print("Done. Run: mkdocs build")

if __name__ == "__main__":
    main()
