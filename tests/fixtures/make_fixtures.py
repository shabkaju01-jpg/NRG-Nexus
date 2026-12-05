"""Generate small, deterministic documents without parser dependencies."""

from pathlib import Path
from zipfile import ZipFile, ZipInfo


def generate(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    stream = b"BT /F1 12 Tf 30 100 Td (Example energy report.) Tj ET"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 240 200]"
        b" /Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length %d >>\nstream\n" % len(stream) + stream + b"\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, obj in enumerate(objects, 1):
        offsets.append(len(pdf))
        pdf.extend(b"%d 0 obj\n" % number + obj + b"\nendobj\n")
    start = len(pdf)
    pdf.extend(b"xref\n0 6\n0000000000 65535 f \n")
    for offset in offsets:
        pdf.extend(b"%010d 00000 n \n" % offset)
    pdf.extend(b"trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % start)
    (root / "minimal.pdf").write_bytes(pdf)

    word = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
    package = "http://schemas.openxmlformats.org/package/2006"
    office = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    with ZipFile(root / "minimal.docx", "w") as archive:
        archive.writestr(
            ZipInfo("[Content_Types].xml"),
            f'<Types xmlns="{package}/content-types">'
            '<Default Extension="rels" '
            'ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
            '<Override PartName="/word/document.xml" ContentType='
            '"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
            "</Types>",
        )
        archive.writestr(
            ZipInfo("_rels/.rels"),
            f'<Relationships xmlns="{package}/relationships">'
            f'<Relationship Id="rId1" Type="{office}/officeDocument" '
            'Target="word/document.xml"/>'
            "</Relationships>",
        )
        archive.writestr(
            ZipInfo("word/document.xml"),
            f'<w:document xmlns:w="{word}"><w:body><w:p><w:r>'
            "<w:t>Example energy report.</w:t></w:r></w:p></w:body></w:document>",
        )
    (root / "minimal.md").write_bytes(b"# Energy\n\nExample energy report.\n")
    (root / "minimal.txt").write_bytes(b"Example energy report.\n")


if __name__ == "__main__":
    generate(Path(__file__).resolve().parent)
