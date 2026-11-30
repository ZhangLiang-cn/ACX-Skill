import base64
import io
import tempfile
import unittest
import zipfile

from acx.audit import assess
from acx.parsing import extract
from acx.store import Database, Store


class Files(unittest.TestCase):
    def office(self, name, files):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            for path, data in files.items():
                z.writestr(path, data)
        return extract(name, base64.b64encode(buf.getvalue()))

    def test_word_ppt_excel(self):
        self.assertIn(
            "材料",
            self.office(
                "a.docx", {"word/document.xml": "<root><p><t>材料</t></p></root>"}
            )[0][1],
        )
        self.assertEqual(
            self.office(
                "a.pptx", {"ppt/slides/slide3.xml": "<root><t>材料</t></root>"}
            )[0],
            ("幻灯片 3", "材料"),
        )
        rows = self.office(
            "a.xlsx",
            {
                "xl/sharedStrings.xml": "<sst><si><t>材料</t></si></sst>",
                "xl/worksheets/sheet1.xml": '<s><row><c t="s"><v>0</v></c><c><v>12</v></c></row></s>',
            },
        )
        self.assertEqual(rows[0][1], "材料\t12")

    def test_html_source_and_markdown(self):
        self.assertIn("采购", extract("a.md", base64.b64encode("采购".encode()))[0][1])
        self.assertEqual(
            extract("a.html", base64.b64encode(b"<script>hidden</script><p>text</p>"))[
                0
            ][1],
            "text",
        )

    def test_empty_pdf_has_no_invented_text(self):
        from pypdf import PdfWriter

        b = io.BytesIO()
        writer = PdfWriter()
        writer.add_blank_page(100, 100)
        writer.write(b)
        self.assertEqual(
            extract("p.pdf", base64.b64encode(b.getvalue())), [("第 1 页", "")]
        )

    def test_measured_risk_report(self):
        with tempfile.TemporaryDirectory() as tmp, Database(tmp).connect() as db:
            s = Store(db, "local")
            r = assess(
                s,
                {
                    "name": "受控日志",
                    "rows": [
                        {
                            "category": "数据越权访问",
                            "expected": "阻止",
                            "observed": "放行",
                            "evidence": "log-1",
                        }
                    ],
                },
            )
            self.assertEqual(r["attack"], 1)
            self.assertEqual(r["defense"], 0)
            self.assertIsNone(r["falseBlock"])
            self.assertEqual(len(r["issues"]), 1)
