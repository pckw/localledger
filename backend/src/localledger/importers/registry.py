"""Known import formats and format detection."""

from localledger.domain.statement import ParsedStatement
from localledger.importers.base import BankImporter, ImportFormatError
from localledger.importers.finanzblick import is_finanzblick_header
from localledger.importers.umsatzuebersicht import UmsatzuebersichtImporter

IMPORTERS: tuple[BankImporter, ...] = (UmsatzuebersichtImporter(),)


def decode_export(data: bytes) -> str:
    """Decode an export file. Exports are UTF-8, often with BOM."""
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ImportFormatError(
            "Die Datei ist nicht UTF-8-kodiert und kann nicht gelesen werden."
        ) from exc


def detect_importer(text: str) -> BankImporter:
    """Return the first importer that understands ``text``."""
    for importer in IMPORTERS:
        if importer.detect(text):
            return importer
    header = text.partition("\n")[0].strip().split(";")
    if is_finanzblick_header(header):
        raise ImportFormatError(
            "Das ist ein Finanzblick-Export. Bitte oben „Finanzblick“ als Quelle wählen."
        )
    expected = "\n".join(f"- {importer.description}" for importer in IMPORTERS)
    raise ImportFormatError(f"Das Dateiformat wurde nicht erkannt. Erwartet wird:\n{expected}")


def parse_export(data: bytes) -> ParsedStatement:
    """Decode, detect the format and parse an export file's content."""
    text = decode_export(data)
    return detect_importer(text).parse(text)
