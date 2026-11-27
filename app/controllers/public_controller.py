from collections import defaultdict

from flask import Blueprint, abort, render_template, request

from app.domain.models import Workstation
from app.services.inventory_service import InventoryService

public_bp = Blueprint("public", __name__)


@public_bp.get("/")
def home():
    """Public entry point for ticket services."""
    return render_template("public/home.html")


@public_bp.get("/public/laboratories")
def public_laboratories():
    """Semantic public route for the laboratory map/list."""
    return _render_public_laboratories()


@public_bp.get("/public/laboratories/<int:laboratory_id>/workstations")
def public_workstations(laboratory_id: int):
    """Public workstation selection step for a chosen active laboratory."""
    inventory_service = InventoryService()
    laboratory = _get_laboratory_or_404(inventory_service, laboratory_id)
    if not laboratory.active:
        abort(404)

    workstations = inventory_service.list_public_workstations_by_laboratory(laboratory)
    columns = inventory_service.WORKSTATION_MAP_COLUMNS
    rows, unplaced_workstations = _group_workstations_for_display(workstations, columns)
    return render_template(
        "public/workstations.html",
        laboratory=laboratory,
        rows=rows,
        columns=columns,
        unplaced_workstations=unplaced_workstations,
        show_list=request.args.get("view") == "list",
        reported_station_ids=inventory_service.list_workstation_ids_with_open_problems(laboratory),
    )


def _group_workstations_for_display(workstations: list[Workstation], columns: int):
    slots = defaultdict(list)
    unplaced = []
    for workstation in workstations:
        column = workstation.map_position_x
        row = workstation.map_position_y
        if column is None or row is None or not 1 <= column <= columns or row < 1:
            unplaced.append(workstation)
            continue
        slots[row, column].append(workstation)

    rows = {}
    for (row, column), occupants in sorted(slots.items()):
        if len(occupants) == 1:
            rows.setdefault(row, {})[column] = occupants[0]
        else:
            unplaced.extend(occupants)

    return rows, sorted(unplaced, key=lambda workstation: workstation.code)


def _render_public_laboratories():
    inventory_service = InventoryService()
    return render_template(
        "public/laboratories.html",
        laboratories=inventory_service.list_public_laboratories(),
    )


def _get_laboratory_or_404(inventory_service: InventoryService, laboratory_id: int):
    try:
        return inventory_service.get_laboratory(laboratory_id)
    except LookupError:
        abort(404)
