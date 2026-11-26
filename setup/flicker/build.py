#!/usr/bin/env python3
"""Render the FLICKER paper markdown into the site's paper page.

usage: build.py PAPER.md TEMPLATE.html OUTPUT.html

Takes the paper's markdown (as kept in the FLICKER repo) and produces the page the
site serves at /flicker/: title block, abstract, contents list, numbered sections,
figures with captions, clickable [n] citations that show their reference on hover,
a reference list, and the collapsible appendix. TEMPLATE.html holds the page shell
(head, CSS, scripts) with a single {{CONTENT}} placeholder.

Needs the system Python-Markdown package (python3-markdown).
"""
import html
import re
import sys

import markdown

MD_EXTENSIONS = ["tables", "sane_lists"]

# Appendix lead-in paragraph ("...follows:") -> summary of the collapsible it introduces.
NESTED_TITLES = {"acronym": "Acronyms & Definitions"}


def esc(s):
    return html.escape(s, quote=True)


def slugify(text):
    text = re.sub(r"<[^>]+>", "", text).lower()
    text = re.sub(r"[^a-z0-9\s-]", "", text)
    return re.sub(r"[\s]+", "-", text.strip())


def plain(md_text):
    """Reduce a markdown fragment to plain text (for tooltips and alt text)."""
    t = md_text
    t = re.sub(r"\\([\\`*_{}\[\]()#+\-.!=~])", r"\1", t)
    t = re.sub(r"(?<!\\)\*+([^*]+)\*+", r"\1", t)
    t = re.sub(r"\\\*", "*", t)
    t = re.sub(r"\[([^\]]+)\]\(([^)]+)\)", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def protect_math(text, store):
    def keep(m):
        store.append(m.group(0))
        return "@@MATH%d@@" % (len(store) - 1)

    return re.sub(r"\$[^$\n]+\$", keep, text)


def restore_math(text, store):
    return re.sub(r"@@MATH(\d+)@@", lambda m: store[int(m.group(1))], text)


def linkify(htm):
    """Turn bare URLs in text nodes into links (leaves existing <a> and tags alone)."""
    out, in_a = [], 0
    for tok in re.split(r"(<[^>]+>)", htm):
        if tok.startswith("<"):
            if re.match(r"<a[\s>]", tok):
                in_a += 1
            elif tok.startswith("</a"):
                in_a = max(0, in_a - 1)
            out.append(tok)
            continue
        if in_a:
            out.append(tok)
            continue

        def link(m):
            url = m.group(0)
            trail = ""
            while url and url[-1] in ".,;:)":
                trail = url[-1] + trail
                url = url[:-1]
            return '<a href="%s">%s</a>%s' % (url, url, trail)

        out.append(re.sub(r"https?://[^\s<>\"]+", link, tok))
    return "".join(out)


class Builder:
    def __init__(self, md_text):
        self.math = []
        self.refs = {}
        self.figs = []
        text = md_text.replace("\r\n", "\n")
        # Backslash escapes Python-Markdown does not know about (Google Docs export style).
        text = re.sub(r"\\([=~])", r"\1", text)
        text = re.sub(r"\\\*([^*\\\n]+)\\\*", r"*\1*", text)
        # [text](example.com/path) with no scheme would be a relative link; make it https.
        text = re.sub(
            r"\]\((?!https?://|#|/|mailto:)([a-z0-9-]+(?:\.[a-z0-9-]+)+(?:/[^)\s]*)?)\)",
            r"](https://\1)",
            text,
            flags=re.I,
        )
        self.lines = text.split("\n")
        self.title = "Untitled"
        self.abstract = None
        self.sections = []  # (kind, level, heading, body_md)
        self._split()

    # ---- structure -------------------------------------------------------------------
    def _split(self):
        cur = None
        head_re = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
        for line in self.lines:
            m = head_re.match(line)
            if m:
                if cur:
                    self.sections.append(cur)
                cur = {"level": len(m.group(1)), "heading": m.group(2), "body": []}
                continue
            if cur is None:
                cur = {"level": 0, "heading": None, "body": []}
            cur["body"].append(line)
        if cur:
            self.sections.append(cur)
        for s in self.sections:
            s["body"] = "\n".join(s["body"]).strip("\n")

    # ---- inline pieces ---------------------------------------------------------------
    def cite_html(self, n):
        ref = self.refs.get(n)
        if ref is None:
            return "[%s]" % n
        return '<a href="#ref-%s" class="citation" data-cite="%s">[%s]</a>' % (n, esc(ref), n)

    def render(self, md_text):
        """Markdown -> HTML, with citations, math, figures and bare URLs handled."""
        t = protect_math(md_text, self.math)
        # Figures: an image paragraph, optionally followed by an *italic caption* paragraph.
        paras = re.split(r"\n\s*\n", t)
        kept, i = [], 0
        while i < len(paras):
            p = paras[i].strip()
            m = re.fullmatch(r"!\[(.*)\]\(([^)\s]+)\)\s*", p, re.S)
            if m:
                alt, src = m.group(1), m.group(2)
                cap = alt
                if i + 1 < len(paras):
                    c = re.fullmatch(r"\*([^*].*[^*])\*\s*", paras[i + 1].strip(), re.S)
                    if c:
                        cap = c.group(1)
                        i += 1
                self.figs.append((plain(alt), src, cap))
                kept.append("@@FIG%d@@" % (len(self.figs) - 1))
            else:
                kept.append(paras[i])
            i += 1
        t = "\n\n".join(kept)
        t = re.sub(r"\\\[(\d+)\\\]", lambda m: "@@CITE%s@@" % m.group(1), t)
        out = markdown.markdown(t, extensions=MD_EXTENSIONS)
        out = out.replace('style="text-align: left;"', 'align="left"')
        out = re.sub(
            r"<p>@@FIG(\d+)@@</p>", lambda m: self.figure(int(m.group(1))), out
        )
        out = re.sub(r"@@CITE(\d+)@@", lambda m: self.cite_html(m.group(1)), out)
        return restore_math(linkify(out), self.math)

    def render_body(self, body):
        """Like render(), but a lone numbered line ("5.2.2 Choir Baritone") that is missing
        its leading # is still treated as a sub-heading."""
        parts, buf = [], []

        def flush():
            if buf:
                parts.append(self.render("\n\n".join(buf)))
                buf.clear()

        for p in re.split(r"\n\s*\n", body):
            q = p.strip()
            if re.fullmatch(r"\d+(?:\.\d+)+ [A-Z][^\n]{0,80}", q):
                flush()
                dots = q.split(" ")[0].count(".")
                parts.append(self.heading(min(dots + 2, 6), q))
            else:
                buf.append(p)
        flush()
        return "\n".join(parts)

    def inline(self, md_text):
        out = self.render(md_text)
        m = re.fullmatch(r"\s*<p>(.*)</p>\s*", out, re.S)
        return m.group(1) if m else out

    def figure(self, i):
        alt, src, cap = self.figs[i]
        return '<figure><img src="%s" alt="%s"><figcaption>%s</figcaption></figure>' % (
            esc(src),
            esc(alt),
            self.inline(cap),
        )

    # ---- build -----------------------------------------------------------------------
    def collect_refs(self):
        for s in self.sections:
            if s["level"] == 2 and re.fullmatch(r"references", s["heading"] or "", re.I):
                for p in re.split(r"\n\s*\n", s["body"]):
                    m = re.match(r"\\\[(\d+)\\\]\s*(.*)", p.strip(), re.S)
                    if m:
                        self.refs[m.group(1)] = plain(m.group(2))

    def heading(self, level, text):
        txt = plain(text)
        m = re.match(r"^\d+((?:\.\d+)*)\s", txt)
        if m:  # numbered: 3 -> h2, 3.2 -> h3 (deeper levels keep what the markdown says)
            dots = m.group(1).count(".")
            if dots == 0:
                level = 2
            elif dots == 1:
                level = 3
        return '<h%d id="%s">%s</h%d>' % (level, slugify(txt), esc(txt), level)

    def references_html(self, body):
        out = ['<h2 id="references">References</h2>']
        for p in re.split(r"\n\s*\n", body):
            m = re.match(r"\\\[(\d+)\\\]\s*(.*)", p.strip(), re.S)
            if m:
                n = m.group(1)
                out.append(
                    '<p id="ref-%s" class="ref-item">[%s] %s</p>'
                    % (n, n, self.inline(m.group(2)))
                )
        return "\n".join(out)

    def appendix_html(self, body):
        out = [
            '<details class="collapsible appendix" id="appendix">',
            '<summary class="toc-label"># Appendix</summary>',
        ]
        paras = re.split(r"\n\s*\n(?=\S)", body)
        i = 0
        while i < len(paras):
            p = paras[i].strip()
            nxt = paras[i + 1].lstrip() if i + 1 < len(paras) else ""
            if p.endswith(":") and re.match(r"[*\-+]\s|\d+\.\s", nxt):
                key = next((k for k in NESTED_TITLES if k in p.lower()), None)
                title = NESTED_TITLES[key] if key else plain(p).rstrip(":").title()
                out.append(
                    '<details class="collapsible nested"><summary class="toc-label">%s</summary>'
                    % esc(title)
                )
                out.append(self.render(nxt))
                out.append("</details>")
                i += 2
                continue
            out.append(self.render(p))
            i += 1
        out.append("</details>")
        return "\n".join(out)

    def build(self):
        self.collect_refs()
        toc, article = [], []
        for s in self.sections:
            lvl, head = s["level"], s["heading"]
            if lvl == 1 and head and self.title == "Untitled":
                self.title = plain(head)
                continue
            if lvl == 0:
                continue
            if head and re.fullmatch(r"references", head, re.I):
                toc.append(("references", "# References"))
                article.append(self.references_html(s["body"]))
                continue
            if head and re.fullmatch(r"appendix", head, re.I):
                toc.append(("appendix", "# Appendix"))
                article.append(self.appendix_html(s["body"]))
                continue
            h = self.heading(lvl, head)
            article.append(h)
            if h.startswith("<h2"):
                toc.append((slugify(plain(head)), plain(head)))
            if s["body"]:
                article.append(self.render_body(s["body"]))

        # Abstract: a "**Abstract**" paragraph (before the first section) and the paragraph after it.
        pre = next((s for s in self.sections if s["level"] == 1), None)
        pre_body = pre["body"] if pre else ""
        paras = [p.strip() for p in re.split(r"\n\s*\n", pre_body) if p.strip()]
        abstract = ""
        for k, p in enumerate(paras):
            if re.fullmatch(r"\*\*abstract\*\*", p, re.I) and k + 1 < len(paras):
                abstract = (
                    '<div class="abstract">\n<span class="abstract-label">Abstract</span>\n%s\n</div>\n\n'
                    % self.render(paras[k + 1])
                )
                break

        toc_html = (
            '<details class="collapsible toc">\n<summary class="toc-label">CONTENTS</summary>\n<ul>\n%s</ul>\n</details>\n\n'
            % "".join('<li><a href="#%s">%s</a></li>\n' % (a, esc(t)) for a, t in toc)
        )
        return (
            '<div class="titleblock">\n<h1>%s</h1>\n</div>\n\n%s%s<article>\n%s\n</article>\n'
            % (esc(self.title), abstract, toc_html, "\n".join(article))
        )


def main():
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    md_path, tpl_path, out_path = sys.argv[1:]
    with open(md_path, encoding="utf-8") as f:
        md_text = f.read()
    with open(tpl_path, encoding="utf-8") as f:
        tpl = f.read()
    if "{{CONTENT}}" not in tpl:
        sys.exit("template has no {{CONTENT}} placeholder")
    content = Builder(md_text).build()
    if "<h2" not in content or "<article>" not in content:
        sys.exit("refusing to write: no sections found in markdown")
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(tpl.replace("{{CONTENT}}", content))


if __name__ == "__main__":
    main()
