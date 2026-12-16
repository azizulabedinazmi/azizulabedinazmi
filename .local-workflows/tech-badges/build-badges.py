"""Build the animated Tech Stack badges and the README table that shows them.

Run from the repository root:  python .local-workflows/tech-badges/build-badges.py

For every badge in STACK it downloads the matching shields.io "for-the-badge" SVG,
adds three animations to it, and saves it to assets/badges/<name>.svg:
  * glow  - a soft halo in the badge's brand colour that breathes in and out
  * shine - a streak of light that sweeps across the badge
  * pop   - the logo jumps and tilts while the shine passes over it
Each badge in a row starts a little later than the one before, so the motion ripples.
It then rewrites the table between the tech-stack markers in README.md.
"""
import os
import re
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
BADGE_DIR = os.path.join(ROOT, "assets", "badges")
README = os.path.join(ROOT, "README.md")
START, END = "<!-- tech-stack:start -->", "<!-- tech-stack:end -->"

# (row label, [(badge text, background colour, simple-icons logo slug, logo colour), ...])
STACK = [
    ("💻<br>Languages", [
        ("Python", "3776AB", "python", "FFD43B"),
        ("C++", "00599C", "cplusplus", "white"),
        ("C", "A8B9CC", "c", "black"),
        ("Java", "ED8B00", "openjdk", "white"),
        ("Go", "00ADD8", "go", "white"),
        ("TypeScript", "3178C6", "typescript", "white"),
        ("JavaScript", "F7DF1E", "javascript", "black"),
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
        ("Plotly", "3F4F75", "plotly", "white"),
        ("Jupyter", "F37626", "jupyter", "white"),
        ("Google Colab", "F9AB00", "googlecolab", "black"),
        ("Kaggle", "20BEFF", "kaggle", "white"),
        ("Weights & Biases", "FFBE00", "weightsandbiases", "black"),
        ("Anaconda", "44A833", "anaconda", "white"),
    ]),
    ("🚀<br>Deployment<br>&amp; Web", [
        ("Docker", "2496ED", "docker", "white"),
        ("FastAPI", "009688", "fastapi", "white"),
        ("Streamlit", "FF4B4B", "streamlit", "white"),
        ("Gradio", "F97316", "gradio", "white"),
        ("React", "20232A", "react", "61DAFB"),
        ("Tailwind CSS", "06B6D4", "tailwindcss", "white"),
        ("PostgreSQL", "4169E1", "postgresql", "white"),
        ("MongoDB", "47A248", "mongodb", "white"),
        ("Supabase", "3FCF8E", "supabase", "white"),
    ]),
    ("📚<br>Research<br>&amp; Writing", [
        ("LaTeX", "008080", "latex", "white"),
        ("Overleaf", "47A141", "overleaf", "white"),
        ("arXiv", "B31B1B", "arxiv", "white"),
        ("Google Scholar", "4285F4", "googlescholar", "white"),
        ("ORCID", "A6CE39", "orcid", "white"),
        ("ResearchGate", "00CCBB", "researchgate", "white"),
    ]),
    ("🧰<br>Tools &amp;<br>AI Assistants", [
        ("Git", "F05032", "git", "white"),
        ("GitHub Actions", "2088FF", "githubactions", "white"),
        ("Linux", "FCC624", "linux", "black"),
        ("Claude", "D97757", "claude", "white"),
        ("GitHub Copilot", "000000", "githubcopilot", "white"),
        ("Gemini", "8E75B2", "googlegemini", "white"),
        ("Ollama", "000000", "ollama", "white"),
    ]),
    ("🛡️<br>Security &amp;<br>Bug Bounty", [
        ("Kali Linux", "557C94", "kalilinux", "white"),
        ("Burp Suite", "FF6633", "burpsuite", "white"),
        ("Wireshark", "1679A7", "wireshark", "white"),
        ("Metasploit", "2596CD", "metasploit", "white"),
        ("OWASP", "000000", "owasp", "white"),
    ]),
]

PAD = 7          # room around the badge for the glow
CYCLE = 5        # seconds for one shine + pop cycle
STAGGER = 0.35   # delay between neighbouring badges in a row


def file_name(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower().replace("++", "pp")).strip("-")


def shields_url(text, color, logo, logo_color):
    label = text.replace("-", "--").replace("_", "__").replace(" ", "_")
    return (f"https://img.shields.io/badge/{urllib.parse.quote(label, safe='_')}-{color}"
            f"?style=for-the-badge&logo={logo}&logoColor={logo_color}")


def fetch(badge):
    request = urllib.request.Request(shields_url(*badge), headers={"User-Agent": "profile-readme-badges"})
    svg = urllib.request.urlopen(request, timeout=30).read().decode()
    if "<image" not in svg:
        sys.exit(f"shields.io returned no logo for {badge[0]!r}: check the slug {badge[2]!r}")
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


def main():
    badges = [badge for _, row in STACK for badge in row]
    with ThreadPoolExecutor(16) as pool:
        svgs = dict(zip((b[0] for b in badges), pool.map(fetch, badges)))

    os.makedirs(BADGE_DIR, exist_ok=True)
    keep = set()
    rows = []
    for label, row in STACK:
        images = []
        for position, (text, colour, _, _) in enumerate(row):
            name = file_name(text) + ".svg"
            keep.add(name)
            with open(os.path.join(BADGE_DIR, name), "w", encoding="utf-8", newline="\n") as f:
                f.write(animate(svgs[text], colour, position))
            alt = text.replace("&", "&amp;")
            images.append(f'      <img src="assets/badges/{name}" alt="{alt}">')
        rows.append(f'  <tr>\n    <td align="center"><b>{label}</b></td>\n    <td align="center">\n'
                    + "\n".join(images) + "\n    </td>\n  </tr>")
    for old in os.listdir(BADGE_DIR):
        if old.endswith(".svg") and old not in keep:
            os.remove(os.path.join(BADGE_DIR, old))

    table = f"{START}\n<table>\n" + "\n".join(rows) + f"\n</table>\n{END}"
    with open(README, encoding="utf-8", newline="") as f:
        readme = f.read()
    eol = "\r\n" if "\r\n" in readme else "\n"
    table = table.replace("\n", eol)
    if START not in readme or END not in readme:
        sys.exit(f"README.md needs the markers {START} and {END} around the Tech Stack table")
    readme = re.sub(re.escape(START) + r".*?" + re.escape(END), lambda _: table, readme, flags=re.S)
    with open(README, "w", encoding="utf-8", newline="") as f:
        f.write(readme)
    print(f"Built {len(badges)} badges in assets/badges and updated README.md")


if __name__ == "__main__":
    main()
