"""Projection of the five RAM comparators and the confirmed inventory summary."""

from collections.abc import Mapping


RAM_FIELDS = {
    "slot": "text",
    "capacidade_bytes": "quantity",
    "fabricante": "text",
    "modelo": "text",
    "frequencia_hz": "quantity",
}
# Campos que o SPD do pente pode não informar: chegam como null e são comparados como "não informado".
RAM_NULLABLE_FIELDS = frozenset({"fabricante", "modelo"})
MAX_BIGINT = 2**63 - 1


def project_memory_modules(raw):
    """Keep occurrence order and multiplicity; let comparison flag invalid values."""
    if not isinstance(raw, list):
        return raw
    return [
        {field: module.get(field) for field in RAM_FIELDS if field in module or field in RAM_NULLABLE_FIELDS}
        if isinstance(module, Mapping) else module
        for module in raw
    ]


def summarize_memory(modules):
    """Summarize validated comparators without picking from mixed values."""
    total = sum(module["capacidade_bytes"] for module in modules)
    if not 0 < total <= MAX_BIGINT:
        raise ValueError("Confirmed RAM capacity exceeds the supported total.")
    manufacturers = {module["fabricante"] for module in modules}
    frequencies = {module["frequencia_hz"] for module in modules}
    return {
        "ram_manufacturer": next(iter(manufacturers)) if len(manufacturers) == 1 else None,
        "ram_total_capacity_bytes": total,
        "ram_frequency_hz": next(iter(frequencies)) if len(frequencies) == 1 else None,
    }


def has_mixed_memory_values(modules, field):
    if not isinstance(modules, list):
        return False
    values = {module[field] for module in modules if isinstance(module, Mapping)
              and type(module.get(field)) in (str, int)}
    return len(values) > 1
