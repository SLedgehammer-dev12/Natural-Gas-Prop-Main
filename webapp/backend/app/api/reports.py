"""Report export endpoint (PDF, Excel, CSV) using ReportGenerator."""

from __future__ import annotations

import os
import tempfile
from typing import Literal

from fastapi import APIRouter
from fastapi.responses import FileResponse
from starlette.background import BackgroundTask

from natural_gas_main.utils.report_generator import ReportGenerator

from ..schemas import STANDARD_CONDITIONS, CalculateRequest
from .calculations import execute_calculation

router = APIRouter(tags=["reports"])

_MEDIA_TYPES = {
    "pdf": ("application/pdf", "natural_gas_report.pdf"),
    "xlsx": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "natural_gas_report.xlsx",
    ),
    "csv": ("text/csv; charset=utf-8", "natural_gas_report.csv"),
}


class ExportRequest(CalculateRequest):
    format: Literal["pdf", "xlsx", "csv"] = "pdf"


def _cleanup_file(path: str) -> None:
    if os.path.exists(path):
        os.unlink(path)


@router.post("/reports/export")
def export_report(req: ExportRequest) -> FileResponse:
    mixture, result, backend_used = execute_calculation(req)
    results_list = result.to_display_list(req.unit_system)
    gas_comp = [(c.name, c.fraction) for c in mixture.components]
    input_params = {
        "temperature": f"{req.temperature} {req.temperature_unit}",
        "pressure": f"{req.pressure} {req.pressure_unit}",
        "backend": backend_used,
        "fraction_type": mixture.fraction_type,
        "volume": f"{req.volume} {req.volume_unit}" if req.volume is not None else None,
        "standard_condition": STANDARD_CONDITIONS[req.standard_condition][2],
    }

    fd, tmp_path = tempfile.mkstemp(prefix="ngprop_", suffix=f".{req.format}")
    os.close(fd)

    try:
        if req.format == "pdf":
            ReportGenerator.generate_pdf_report(input_params, results_list, gas_comp, tmp_path)
        elif req.format == "xlsx":
            ReportGenerator.export_excel(input_params, results_list, gas_comp, tmp_path)
        else:
            ReportGenerator.export_csv(results_list, gas_comp, tmp_path)
    except Exception:
        if os.path.exists(tmp_path):
            os.unlink(tmp_path)
        raise

    media_type, filename = _MEDIA_TYPES[req.format]
    return FileResponse(
        path=tmp_path,
        media_type=media_type,
        filename=filename,
        background=BackgroundTask(_cleanup_file, tmp_path),
    )
