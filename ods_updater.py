"""Update Release Deployment ODS files with CR, date, and purpose text."""

from __future__ import annotations

from pathlib import Path
from shutil import copyfile
from tempfile import NamedTemporaryFile

from odf import teletype
from odf.opendocument import load
from odf.table import Table, TableRow, TableCell
from odf.text import P


def _set_cell_text(cell: TableCell, text: str) -> None:
    for paragraph in cell.getElementsByType(P):
        cell.removeChild(paragraph)
    cell.addElement(P(text=text))


def _row_label(cells: list[TableCell]) -> str:
    if not cells:
        return ""
    return teletype.extractText(cells[0]).strip()


def update_release_deployment(
    template_path: str | Path,
    output_path: str | Path,
    cr_number: str,
    deployment_date: str,
    purpose_text: str,
    cr_description: str | None = None,
    files_components: str | None = None,
) -> None:
    document = load(str(template_path))
    updated = False

    for table in document.getElementsByType(Table):
        for row in table.getElementsByType(TableRow):
            cells = row.getElementsByType(TableCell)
            if not cells:
                continue

            label = _row_label(cells)

            if label == "Date:":
                _set_cell_text(cells[1], deployment_date.strip())
                updated = True
            elif label == "CR No.":
                _set_cell_text(cells[1], cr_number.strip())
                if len(cells) > 2 and cr_description:
                    _set_cell_text(cells[2], cr_description.strip())
                updated = True
            elif label.startswith("Purpose of the Deployment"):
                _set_cell_text(cells[1], purpose_text.strip())
                if len(cells) > 2:
                    _set_cell_text(cells[2], "")
                updated = True
            elif label.startswith(
                "Number of files/Components being moved as part of this CR/Project:"
            ):
                _set_cell_text(cells[1], files_components.strip())
                updated = True

    if not updated:
        raise ValueError(
            "Could not find required rows in the release deployment template."
        )

    document.save(str(output_path))


def generate_from_template(
    template_path: str | Path,
    cr_number: str,
    deployment_date: str,
    purpose_text: str,
    cr_description: str | None = None,
    files_components: str | None = None,
) -> Path:
    with NamedTemporaryFile(delete=False, suffix=".ods") as temp_file:
        output_path = Path(temp_file.name)

    copyfile(template_path, output_path)
    update_release_deployment(
        template_path=output_path,
        output_path=output_path,
        cr_number=cr_number,
        deployment_date=deployment_date,
        purpose_text=purpose_text,
        cr_description=cr_description,
        files_components=files_components,
    )
    return output_path
