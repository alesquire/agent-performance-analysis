"""Print the local architect brief using headless Chromium."""

import os
from html.parser import HTMLParser
from pathlib import Path
import re
import shutil
import subprocess
from tempfile import TemporaryDirectory
from urllib.parse import unquote, urlsplit


PUBLISH = Path(__file__).resolve().parents[4] / "brief" / "publish"
PDF_NAME = "autoinstrumentation-architect-brief.pdf"
CSS_URL = re.compile(r"""url\(\s*['"]?([^'")]+?)['"]?\s*\)""")


class BriefMarkup(HTMLParser):
    def __init__(self):
        super().__init__()
        self.pages = 0
        self.ids = set()
        self.links = set()
        self.stylesheets = set()

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "section" and "page" in attrs.get("class", "").split():
            self.pages += 1
        if element_id := attrs.get("id"):
            self.ids.add(element_id)
        for attribute in ("href", "src"):
            if reference := attrs.get(attribute):
                self.links.add(reference)
        if tag == "link" and attrs.get("rel") == "stylesheet":
            self.stylesheets.add(attrs["href"])


def check_publish_links(source, markup):
    files = {path.relative_to(PUBLISH).as_posix() for path in PUBLISH.rglob("*") if path.is_file()}
    files.add(PDF_NAME)  # This file is created by the build.

    def local_target(reference, origin):
        url = urlsplit(reference)
        if url.scheme or url.netloc:
            return None
        path = Path(unquote(url.path))
        if path.anchor:
            raise SystemExit(f"{origin.name}: publish links need a relative path: {reference}")
        target = (origin.parent / path).resolve() if url.path else origin
        if not target.is_relative_to(PUBLISH) or target.relative_to(PUBLISH).as_posix() not in files:
            raise SystemExit(f"{origin.name}: missing or out-of-folder publish link: {reference}")
        if target == source and url.fragment and unquote(url.fragment) not in markup.ids:
            raise SystemExit(f"{origin.name}: unresolved section link: {reference}")
        return target

    if PDF_NAME not in markup.links:
        raise SystemExit(f"{source.name}: missing download link to {PDF_NAME}")
    for reference in sorted(markup.links):
        local_target(reference, source)
    for reference in sorted(markup.stylesheets):
        stylesheet = local_target(reference, source)
        if stylesheet is not None:
            for asset in CSS_URL.findall(stylesheet.read_text(encoding="utf-8-sig")):
                local_target(asset, stylesheet)


def browser():
    for name in ("chrome", "google-chrome", "chromium", "msedge"):
        executable = shutil.which(name)
        if executable:
            return executable
    for variable in ("ProgramFiles", "ProgramFiles(x86)", "LOCALAPPDATA"):
        if directory := os.getenv(variable):
            for suffix in ("Google/Chrome/Application/chrome.exe", "Microsoft/Edge/Application/msedge.exe"):
                candidate = Path(directory) / suffix
                if candidate.is_file():
                    return str(candidate)
    raise SystemExit("Chrome, Chromium, or Edge is required for this renderer.")


def main():
    source = PUBLISH / "index.html"
    markup = BriefMarkup()
    markup.feed(source.read_text(encoding="utf-8-sig"))
    check_publish_links(source, markup)
    output = PUBLISH / PDF_NAME
    with TemporaryDirectory(dir=PUBLISH.parent) as scratch:
        staged = Path(scratch) / "brief.pdf"
        subprocess.run([
            browser(), "--headless", "--disable-gpu", "--disable-extensions", "--no-first-run",
            f"--user-data-dir={scratch}/profile", "--no-pdf-header-footer",
            f"--print-to-pdf={staged}", source.as_uri(),
        ], check=True, timeout=120)
        pdf = staged.read_bytes()
        # Chromium's print engine emits plain page dictionaries in its PDF output.
        pages = len(re.findall(rb"/Type\s*/Page\b", pdf))
        if not pdf.startswith(b"%PDF-") or not pages or pages != markup.pages:
            raise SystemExit(f"Print layout produced {pages} pages for {markup.pages} sections.")
        try:
            staged.replace(output)
        except PermissionError as error:
            raise SystemExit(f"Could not replace {output}. Close any viewer holding the PDF open and rebuild.") from error
    print(f"Rendered {pages} pages: {output}")


if __name__ == "__main__":
    main()
