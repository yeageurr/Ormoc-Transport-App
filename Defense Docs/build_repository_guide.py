from pathlib import Path
import markdown
from weasyprint import HTML

HERE = Path(__file__).resolve().parent
SOURCE = HERE / "Repository Guide.md"
OUTPUT = HERE / "Repository Guide.pdf"

CSS = r"""
@page {
  size: A4 portrait;
  margin: 19mm 13mm 13mm;
  @top-center {
    content: "Smart Public Transport Tracking and Commuter Information System" "\A" "with GPS-Based Predictive Arrival Estimation for Multicabs in Ormoc City";
    white-space: pre;
    font: 8pt/1.16 Arial, sans-serif;
    font-weight: 400;
    color: #26374a;
    border-bottom: .6pt solid #7890a5;
    padding-bottom: 4pt;
    width: 100%;
  }
  @bottom-right {
    content: "Page " counter(page);
    font: 7pt Arial, sans-serif;
    color: #596579;
  }
}
body { font: 7.5pt/1.18 Arial, sans-serif; color: #202a35; }
h1 { text-align: center; font-size: 17pt; line-height: 1.1; margin: 0 0 7pt; color: #153d5c; }
h2 { font-size: 9.5pt; margin: 7pt 0 3pt; color: #153d5c; border-bottom: .5pt solid #b7c8d6; padding-bottom: 2pt; break-after: avoid; }
p { margin: 2pt 0 5pt; }
table { border-collapse: collapse; width: 100%; table-layout: fixed; margin: 3pt 0 5pt; font-size: 6.9pt; line-height: 1.12; }
thead { display: table-header-group; }
tr { break-inside: avoid; }
th, td { border: .45pt solid #9baebe; padding: 2.2pt 3pt; vertical-align: top; overflow-wrap: break-word; }
th { background: #1f5b7a; color: white; font-weight: bold; text-align: left; }
tbody tr:nth-child(even) { background: #eef3f7; }
table:first-of-type th:first-child, table:first-of-type td:first-child { width: 27%; }
table:nth-of-type(2) th:first-child, table:nth-of-type(2) td:first-child { width: 43%; }
code { font: 6.6pt "DejaVu Sans Mono", monospace; }
li { margin: 1.5pt 0; }
ol { margin: 2pt 0 0; padding-left: 14pt; }
a { color: #145b91; text-decoration: underline; }
.url { font-size: 7.2pt; }
"""

body = markdown.markdown(SOURCE.read_text(encoding="utf-8"), extensions=["tables"])
html = f"<!doctype html><html><head><meta charset='utf-8'><style>{CSS}</style></head><body>{body}</body></html>"
HTML(string=html, base_url=str(HERE)).write_pdf(OUTPUT)
print(f"Created {OUTPUT}")
