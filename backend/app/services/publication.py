"""EPUB 3 and WordprocessingML. Only title, author and visible prose are exported."""
from datetime import datetime, timezone
from io import BytesIO
from uuid import uuid4
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED

from .editorial import records, require, string

WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
EPUB = "application/epub+zip"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/"
REL = "http://schemas.openxmlformats.org/package/2006/relationships"
XML = '<?xml version="1.0" encoding="UTF-8"?>'


def xml_text(s):
    require(all(ch in "\n\r\t" or 32 <= ord(ch) <= 0xD7FF or
                0xE000 <= ord(ch) <= 0xFFFD or 0x10000 <= ord(ch) <= 0x10FFFF for ch in s))
    return escape(s)


def publish(data):
    title = xml_text(string(data["title"], 300))
    author = xml_text(string(data.get("author") or "佚名", 200))
    chapters = [(xml_text(string(c["title"], 500)), xml_text(string(c["text"], 200000)))
                for c in records(data["chapters"], 300)]
    require(chapters and data["format"] in ("docx", "epub"))
    out = BytesIO()
    is_word = data["format"] == "docx"
    with ZipFile(out, "w", ZIP_DEFLATED) as z:
        (word if is_word else epub)(z, title, author, chapters)
    return out.getvalue(), WORD if is_word else EPUB


def epub(z, title, author, chapters):
    z.writestr("mimetype", EPUB, ZIP_STORED)
    z.writestr("META-INF/container.xml", XML + """
<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="book/package.opf" media-type="application/oebps-package+xml"/></rootfiles>
</container>""")
    z.writestr("book/style.css", """body{margin:6%;font-family:serif;line-height:1.85}
h1{font-size:1.5em;margin:2em 0;color:inherit}p{text-indent:2em;margin:.45em 0;white-space:pre-wrap}
li{margin:.6em 0}a{color:inherit}""")
    items, spine, links = [], [], []

    def page(key, heading, body):
        nav = ' properties="nav"' if key == "nav" else ""
        items.append(f'<item id="{key}" href="{key}.xhtml" media-type="application/xhtml+xml"{nav}/>')
        spine.append(f'<itemref idref="{key}"/>')
        z.writestr(f"book/{key}.xhtml", XML + f"""
<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops" xml:lang="zh-Hant" lang="zh-Hant">
<head><title>{heading}</title><link rel="stylesheet" type="text/css" href="style.css"/></head>
<body>{body}</body></html>""")

    page("title", title, f'<section epub:type="titlepage"><h1>{title}</h1><p>{author}</p></section>')
    for i, (heading, _) in enumerate(chapters, 1):
        links.append(f'<li><a href="c{i}.xhtml">{heading}</a></li>')
    page("nav", "目錄", '<nav epub:type="toc" id="toc"><h1>目錄</h1><ol>' + "".join(links) + '</ol></nav>')
    for i, (heading, text) in enumerate(chapters, 1):
        body = "".join(f"<p>{line}</p>" for line in text.split("\n"))
        page(f"c{i}", heading, f'<section epub:type="chapter"><h1>{heading}</h1>{body}</section>')
    date = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    z.writestr("book/package.opf", XML + f"""
<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/">
<dc:identifier id="uid">urn:uuid:{uuid4()}</dc:identifier><dc:title>{title}</dc:title>
<dc:creator>{author}</dc:creator><dc:language>zh-Hant</dc:language>
<meta property="dcterms:modified">{date}</meta></metadata>
<manifest><item id="css" href="style.css" media-type="text/css"/>{"".join(items)}</manifest>
<spine>{"".join(spine)}</spine></package>""")


def word(z, title, author, chapters):
    z.writestr("[Content_Types].xml", XML + f"""
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="{WORD}.main+xml"/>
<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>
<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>
</Types>""")
    z.writestr("_rels/.rels", XML + f"""<Relationships xmlns="{REL}">
<Relationship Id="r1" Type="{R}officeDocument" Target="word/document.xml"/>
<Relationship Id="r2" Type="{REL}/metadata/core-properties" Target="docProps/core.xml"/>
</Relationships>""")
    z.writestr("docProps/core.xml", XML + f"""<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>{title}</dc:title><dc:creator>{author}</dc:creator></cp:coreProperties>""")
    z.writestr("word/_rels/document.xml.rels", XML + f'<Relationships xmlns="{REL}"><Relationship Id="r1" Type="{R}styles" Target="styles.xml"/></Relationships>')
    z.writestr("word/styles.xml", XML + f"""
<w:styles xmlns:w="{W}">
<w:style w:type="paragraph" w:default="1" w:styleId="Normal"><w:name w:val="Normal"/>
<w:pPr><w:spacing w:after="120" w:line="390" w:lineRule="auto"/></w:pPr>
<w:rPr><w:rFonts w:ascii="Georgia" w:eastAsia="Microsoft JhengHei"/><w:sz w:val="24"/><w:lang w:val="zh-TW" w:eastAsia="zh-TW"/></w:rPr></w:style>
<w:style w:type="paragraph" w:styleId="Heading1"><w:name w:val="heading 1"/><w:basedOn w:val="Normal"/>
<w:pPr><w:keepNext/><w:pageBreakBefore/><w:spacing w:after="400"/><w:outlineLvl w:val="0"/></w:pPr>
<w:rPr><w:b/><w:sz w:val="36"/></w:rPr></w:style></w:styles>""")
    body = [f'<w:p><w:pPr><w:spacing w:before="3600"/><w:jc w:val="center"/></w:pPr><w:r><w:rPr><w:sz w:val="56"/></w:rPr><w:t>{title}</w:t></w:r></w:p>',
            f'<w:p><w:pPr><w:jc w:val="center"/></w:pPr><w:r><w:t>{author}</w:t></w:r></w:p>']
    for heading, text in chapters:
        body.append(f'<w:p><w:pPr><w:pStyle w:val="Heading1"/></w:pPr><w:r><w:t>{heading}</w:t></w:r></w:p>')
        for line in text.split("\n"):
            body.append(f'<w:p><w:pPr><w:ind w:firstLine="480"/></w:pPr><w:r><w:t xml:space="preserve">{line}</w:t></w:r></w:p>')
    z.writestr("word/document.xml", XML + f'<w:document xmlns:w="{W}"><w:body>{"".join(body)}<w:sectPr><w:pgSz w:w="11906" w:h="16838"/><w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/></w:sectPr></w:body></w:document>')
