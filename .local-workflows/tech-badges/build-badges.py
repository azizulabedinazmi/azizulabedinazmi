"""Build the animated Tech Stack badges and the README tables that show them.

Run from the repository root:  python .local-workflows/tech-badges/build-badges.py

For every badge below it downloads the matching shields.io "for-the-badge" SVG,
adds three animations to it, and saves it to assets/badges/<name>.svg:
  * glow  - a soft halo in the badge's brand colour that breathes in and out
  * shine - a streak of light that sweeps across the badge
  * pop   - the logo jumps and tilts while the shine passes over it
Each badge in a row starts a little later than the one before, so the motion ripples.
It then rewrites everything between the tech-stack markers in README.md:
the MAIN table, then the MORE table folded inside a <details> block.

Logo column: a simple-icons slug (https://simpleicons.org), "icon:<name>" for a file in
the icons folder next to this script, or "asset:<path>" for a file in the repository.
"""
import base64
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
BADGE_DIR = os.path.join(ROOT, "assets", "badges")
README = os.path.join(ROOT, "README.md")
START, END = "<!-- tech-stack:start -->", "<!-- tech-stack:end -->"
MORE_TITLE = "🧩 More tech I use day to day"

# (row label, [(badge text, background colour, logo, logo colour), ...])
# MAIN is what a recruiter or admissions reviewer sees first: skills you work with.
MAIN = [
    ("💻<br>Languages", [
        ("Python", "3776AB", "python", "FFD43B"),
        ("C++", "00599C", "cplusplus", "white"),
        ("C", "A8B9CC", "c", "black"),
        ("Java", "ED8B00", "openjdk", "white"),
        ("Go", "00ADD8", "go", "white"),
        ("TypeScript", "3178C6", "typescript", "white"),
        ("JavaScript", "F7DF1E", "javascript", "black"),
        ("PHP", "777BB4", "php", "white"),
        ("Bash", "4EAA25", "gnubash", "white"),
    ]),
    ("🧠<br>Deep Learning<br>&amp; Vision", [
        ("PyTorch", "EE4C2C", "pytorch", "white"),
        ("TensorFlow", "FF6F00", "tensorflow", "white"),
        ("Keras", "D00000", "keras", "white"),
        ("Lightning", "792EE5", "lightning", "white"),
        ("Hugging Face", "FFD21E", "huggingface", "black"),
        ("OpenCV", "5C3EE8", "opencv", "white"),
        ("Ultralytics YOLO", "111F68", "ultralytics", "white"),
        ("ONNX", "005CED", "onnx", "white"),
        ("CUDA", "76B900", "nvidia", "white"),
    ]),
    ("📊<br>Data Science", [
        ("NumPy", "013243", "numpy", "white"),
        ("Pandas", "150458", "pandas", "white"),
        ("scikit-learn", "F7931E", "scikitlearn", "white"),
        ("SciPy", "0C55A5", "scipy", "white"),
        ("Matplotlib", "11557C", "python", "white"),
        ("Seaborn", "4C72B0", "python", "white"),
        ("Plotly", "3F4F75", "plotly", "white"),
        ("Jupyter", "F37626", "jupyter", "white"),
        ("Google Colab", "F9AB00", "googlecolab", "black"),
        ("Kaggle", "20BEFF", "kaggle", "white"),
        ("Weights & Biases", "FFBE00", "weightsandbiases", "black"),
        ("Anaconda", "44A833", "anaconda", "white"),
        ("Google Analytics", "E37400", "googleanalytics", "white"),
    ]),
    ("🌐<br>Web &amp;<br>Deployment", [
        ("HTML5", "E34F26", "html5", "white"),
        ("CSS", "663399", "css", "white"),
        ("React", "20232A", "react", "61DAFB"),
        ("Tailwind CSS", "06B6D4", "tailwindcss", "white"),
        ("Docker", "2496ED", "docker", "white"),
        ("FastAPI", "009688", "fastapi", "white"),
        ("Streamlit", "FF4B4B", "streamlit", "white"),
        ("Gradio", "F97316", "gradio", "white"),
    ]),
    ("🗄️<br>Databases", [
        ("PostgreSQL", "4169E1", "postgresql", "white"),
        ("MySQL", "4479A1", "mysql", "white"),
        ("SQLite", "003B57", "sqlite", "white"),
        ("Oracle", "C74634", "icon:oracle", "white"),
        ("MongoDB", "47A248", "mongodb", "white"),
        ("Supabase", "3FCF8E", "supabase", "white"),
    ]),
    ("📚<br>Research<br>&amp; Writing", [
        ("LaTeX", "008080", "latex", "white"),
        ("Overleaf", "47A141", "overleaf", "white"),
        ("arXiv", "B31B1B", "arxiv", "white"),
        ("DOI", "0085CA", "doi", "white"),
        ("Google Scholar", "4285F4", "googlescholar", "white"),
        ("ORCID", "A6CE39", "orcid", "white"),
        ("ResearchGate", "00CCBB", "researchgate", "white"),
    ]),
    ("🧰<br>Dev Tools", [
        ("Git", "F05032", "git", "white"),
        ("GitHub", "181717", "github", "white"),
        ("GitHub Actions", "2088FF", "githubactions", "white"),
        ("VS Code", "007ACC", "icon:code", "white"),
        ("Prettier", "1A2C34", "prettier", "F7BA3E"),
        ("Linux", "FCC624", "linux", "black"),
    ]),
    ("🤖<br>AI Assistants", [
        ("Claude", "D97757", "claude", "white"),
        ("GitHub Copilot", "000000", "githubcopilot", "white"),
        ("Gemini", "8E75B2", "googlegemini", "white"),
        ("NotebookLM", "000000", "notebooklm", "white"),
        ("Ollama", "000000", "ollama", "white"),
    ]),
    ("🎨<br>Design &amp; 3D", [
        ("Photoshop", "31A8FF", "asset:assets/photoshop.svg", "white"),
        ("Canva", "00C4CC", "icon:canva", "white"),
        ("Tinkercad", "1477D1", "tinkercad", "white"),
    ]),
    # Framed as defensive / authorised testing work, next to OWASP and bug bounty.
    ("🛡️<br>Security,<br>Privacy &amp;<br>Bug Bounty", [
        ("Kali Linux", "557C94", "kalilinux", "white"),
        ("Burp Suite", "FF6633", "burpsuite", "white"),
        ("Wireshark", "1679A7", "wireshark", "white"),
        ("Nmap", "4682B4", "icon:radar", "white"),
        ("Metasploit", "2596CD", "metasploit", "white"),
        ("John the Ripper", "5A2D82", "icon:key", "white"),
        ("OWASP", "000000", "owasp", "white"),
        ("Tor Browser", "7D4698", "torbrowser", "white"),
        ("Tails", "56347C", "tails", "white"),
    ]),
]

# MORE is folded away: everyday tools that are true but say little about your skills.
MORE = [
    ("🖥️<br>Operating<br>Systems", [
        ("Windows 11", "0078D4", "icon:windows", "white"),
        ("Ubuntu", "E95420", "ubuntu", "white"),
        ("Android", "3DDC84", "android", "white"),
        ("iOS", "000000", "ios", "white"),
    ]),
    ("🌍<br>Browsers", [
        ("Brave", "FB542B", "brave", "white"),
        ("Chrome", "4285F4", "googlechrome", "white"),
        ("Firefox", "FF7139", "firefoxbrowser", "white"),
    ]),
    ("💬<br>Community", [
        ("Stack Overflow", "F58025", "stackoverflow", "white"),
        ("Discord", "5865F2", "discord", "white"),
        ("Dev.to", "0A0A0A", "devdotto", "white"),
        ("Reddit", "FF4500", "reddit", "white"),
    ]),
    ("🏠<br>HomeLab", [
        ("Raspberry Pi", "A22846", "raspberrypi", "white"),
        ("Home Assistant", "18BCF2", "homeassistant", "white"),
    ]),
    # The technology only. Exchange and stablecoin badges read as trading, not skills.
    ("⛓️<br>Blockchain", [
        ("Bitcoin", "F7931A", "bitcoin", "white"),
        ("Ethereum", "3C3C3D", "ethereum", "white"),
    ]),
]

PAD = 7          # room around the badge for the glow
CYCLE = 5        # seconds for one shine + pop cycle
STAGGER = 0.35   # delay between neighbouring badges in a row


def file_name(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("++", "pp")).strip("-")


def logo_param(logo):
    if logo.startswith(("icon:", "asset:")):
        kind, name = logo.split(":", 1)
        path = os.path.join(HERE, "icons", name + ".svg") if kind == "icon" else os.path.join(ROOT, name)
        with open(path, "rb") as f:
            logo = "data:image/svg+xml;base64," + base64.b64encode(f.read()).decode()
    return urllib.parse.quote(logo, safe="")


def shields_url(text, color, logo, logo_color):
    label = text.replace("-", "--").replace("_", "__").replace(" ", "_")
    return (f"https://img.shields.io/badge/{urllib.parse.quote(label, safe='_')}-{color}"
            f"?style=for-the-badge&logo={logo_param(logo)}&logoColor={logo_color}")


def fetch(badge):
    request = urllib.request.Request(shields_url(*badge), headers={"User-Agent": "profile-readme-badges"})
    svg = urllib.request.urlopen(request, timeout=30).read().decode()
    if "<image" not in svg:
        sys.exit(f"shields.io returned no logo for {badge[0]!r}: check the logo {badge[2]!r}")
    return svg


def glow_colour(hex_colour):
    """Very dark brands (black badges) would glow invisibly, so lift them to grey."""
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (0, 2, 4))
    return "8B949E" if max(r, g, b) < 60 else hex_colour


def animate(svg, colour, position):
    width = float(re.search(r'width="([\d.]+)"', svg).group(1))
    title = re.search(r"<title>(.*?)</title>", svg).group(1)
    body = re.search(r"</title>(.*)</svg>", svg, re.S).group(1)
    logo = re.search(r"<image [^>]*/>", body).group(0)
    body = body.replace(logo, "")
    delay = round(position * STAGGER, 2)
    sweep_end = width + 20
    style = (
        f".glow{{opacity:.15;animation:glow 3s ease-in-out {delay}s infinite}}"
        f"@keyframes glow{{0%,100%{{opacity:.15}}50%{{opacity:1}}}}"
        f".shine{{transform:translateX(-50px) skewX(-20deg);animation:shine {CYCLE}s ease-in-out {delay}s infinite}}"
        f"@keyframes shine{{0%{{transform:translateX(-50px) skewX(-20deg)}}22%,100%{{transform:translateX({sweep_end}px) skewX(-20deg)}}}}"
        f".logo{{transform-box:fill-box;transform-origin:center;animation:pop {CYCLE}s cubic-bezier(.3,1.6,.5,1) {delay}s infinite}}"
        f"@keyframes pop{{0%,18%,100%{{transform:none}}5%{{transform:scale(1.45) rotate(-14deg)}}10%{{transform:scale(.9) rotate(6deg)}}}}"
    )
    full_w, full_h = width + 2 * PAD, 28 + 2 * PAD
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{full_w}" height="{full_h}" '
        f'viewBox="{-PAD} {-PAD} {full_w} {full_h}" role="img" aria-label="{title}"><title>{title}</title>'
        f'<defs><filter id="blur" x="-30%" y="-80%" width="160%" height="260%"><feGaussianBlur stdDeviation="3.5"/></filter>'
        f'<linearGradient id="streak" x1="0" x2="1"><stop offset="0" stop-color="#fff" stop-opacity="0"/>'
        f'<stop offset=".5" stop-color="#fff" stop-opacity=".55"/><stop offset="1" stop-color="#fff" stop-opacity="0"/></linearGradient>'
        f'<clipPath id="badge"><rect width="{width}" height="28"/></clipPath></defs>'
        f'<style>{style}</style>'
        f'<rect class="glow" x="-2" y="-2" width="{width + 4}" height="32" rx="3" fill="#{glow_colour(colour)}" filter="url(#blur)"/>'
        f'{body}<g class="logo">{logo}</g>'
        f'<g clip-path="url(#badge)"><rect class="shine" y="-4" width="36" height="36" fill="url(#streak)"/></g></svg>\n'
    )


def build_table(rows, svgs, keep):
    html_rows = []
    for label, row in rows:
        images = []
        for position, (text, colour, _, _) in enumerate(row):
            name = file_name(text) + ".svg"
            keep.add(name)
            with open(os.path.join(BADGE_DIR, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(animate(svgs[text], colour, position))
            images.append(f'      <img src="assets/badges/{name}" alt="{text.replace("&", "&amp;")}">')
        html_rows.append(f'  <tr>\n    <td align="center"><b>{label}</b></td>\n    <td align="center">\n'
                         + "\n".join(images) + "\n    </td>\n  </tr>")
    return "<table>\n" + "\n".join(html_rows) + "\n</table>"


def main():
    badges = [badge for _, row in MAIN + MORE for badge in row]
    names = [file_name(b[0]) for b in badges]
    clashes = {n for n in names if names.count(n) > 1}
    if clashes:
        sys.exit(f"Two badges would share a file name: {sorted(clashes)}")
    with ThreadPoolExecutor(16) as pool:
        svgs = dict(zip((b[0] for b in badges), pool.map(fetch, badges)))

    os.makedirs(BADGE_DIR, exist_ok=True)
    keep = set()
    main_table = build_table(MAIN, svgs, keep)
    more_table = build_table(MORE, svgs, keep)
    for old in os.listdir(BADGE_DIR):
        if old.endswith(".svg") and old not in keep:
            os.remove(os.path.join(BADGE_DIR, old))

    section = (f"{START}\n{main_table}\n\n<details>\n<summary><b>{MORE_TITLE}</b></summary>\n<br>\n\n"
               f"{more_table}\n\n</details>\n{END}")
    with open(README, encoding="utf-8", newline="") as f:
        readme = f.read()
    if START not in readme or END not in readme:
        sys.exit(f"README.md needs the markers {START} and {END} around the Tech Stack table")
    eol = "\r\n" if "\r\n" in readme else "\n"
    section = section.replace("\n", eol)
    readme = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: section, readme, flags=re.S)
    with open(README, "w", encoding="utf-8", newline="") as f:
        f.write(readme)
    print(f"Built {len(badges)} badges in assets/badges and updated README.md")


if __name__ == "__main__":
    main()
