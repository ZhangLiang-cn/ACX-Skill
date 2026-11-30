"""Extract text with locations and bounded expansion for local uploads."""

import base64
import io
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET


class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hidden = 0
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style"}:
            self.hidden += 1

    def handle_endtag(self, tag):
        if tag in {"script", "style"}:
            self.hidden = max(0, self.hidden - 1)

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def extract(name, encoded):
    data = base64.b64decode(encoded, validate=True)
    ext = Path(name).suffix.lower()
    if len(data) > 5_000_000:
        raise ValueError("单个文件限 5 MB")
    if ext in {".txt", ".md", ".html", ".htm"}:
        text = data.decode("utf-8-sig")
        if ext in {".html", ".htm"}:
            html = VisibleText()
            html.feed(text)
            text = "\n".join(html.parts)
        return [("正文", text)]
    if ext == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError:
            raise ValueError(
                "PDF 解析需要安装 pypdf，请运行 pip install -r requirements.txt"
            ) from None
        reader = PdfReader(io.BytesIO(data))
        if len(reader.pages) > 250:
            raise ValueError("单个 PDF 限 250 页")
        return [
            (f"第 {i} 页", p.extract_text() or "")
            for i, p in enumerate(reader.pages, 1)
        ]
    if ext not in {".docx", ".pptx", ".xlsx"}:
        raise ValueError("请选择 PDF、现代 Office、TXT、Markdown 或 HTML 文件")
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        if sum(x.file_size for x in archive.infolist()) > 25_000_000:
            raise ValueError("文件解压后超过 25 MB")

        def xml(path):
            raw = archive.read(path)
            if b"<!DOCTYPE" in raw.upper():
                raise ValueError("不支持包含外部实体的文档")
            return ET.fromstring(raw)

        def texts(node):
            return " ".join(
                n.text
                for n in node.iter()
                if n.tag.rsplit("}", 1)[-1] == "t" and n.text
            )

        if ext == ".docx":
            return [
                (
                    "正文",
                    "\n".join(
                        texts(p) for p in xml("word/document.xml").iterfind(".//{*}p")
                    ),
                )
            ]
        if ext == ".pptx":
            paths = [
                p
                for p in archive.namelist()
                if re.fullmatch(r"ppt/slides/slide\d+\.xml", p)
            ]
            return [
                (f"幻灯片 {re.search(r'[0-9]+', p)[0]}", texts(xml(p))) for p in paths
            ]
        names = archive.namelist()
        shared = (
            [texts(s) for s in xml("xl/sharedStrings.xml")]
            if "xl/sharedStrings.xml" in names
            else []
        )
        out = []
        for path in sorted(
            p for p in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", p)
        ):
            lines = []
            for row in xml(path).iterfind(".//{*}row"):
                cells = []
                for cell in row.iterfind("{*}c"):
                    val = cell.findtext("{*}v", "")
                    cells.append(
                        shared[int(val)] if cell.get("t") == "s" else val or texts(cell)
                    )
                lines.append("\t".join(cells))
            out.append((Path(path).stem, "\n".join(lines)))
        return out
