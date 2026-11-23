"""Apoio de teste: gera JSON de coleta válido no contrato (app/domain/collection_contract.py)."""
import copy, json, random
from datetime import datetime, timedelta, timezone

CPUS = [("GenuineIntel", "Intel Core i5-8400"), ("GenuineIntel", "Intel Core i3-9100"), ("AuthenticAMD", "AMD Ryzen 5 3400G")]
RAMS = [8, 16, 32]
OSS = ["22.04", "24.04", "20.04"]


def base_state(rng, n):  # rng não é usado; mantido por compatibilidade
    cpu = CPUS[n % len(CPUS)]
    return dict(cpu=cpu, ram=RAMS[n % 3], os=OSS[n % 3], board=f"PRO-{n%7}", disk=256 * (1 + n % 3))


def report(tag, cid, when, st, perfil="PASSIVO", origem="LIVE_USB"):
    gib = 1024 ** 3
    mods = [{"slot": f"DIMM{i}", "capacidade_bytes": st["ram"] // 2 * gib, "fabricante": "Kingston",
             "modelo": "KVR26N19S8", "frequencia_hz": 2666000000, "descricao": "DDR4"} for i in (0, 1)]
    return {
        "versao_formato": 1, "id_coleta": cid, "patrimonio": tag,
        "coletado_em": when.strftime("%Y-%m-%dT%H:%M:%SZ"), "origem": origem, "perfil": perfil,
        "metadados": {"versao_coletor": "1.0"},
        "dados": {
            "configuracao": {
                "processador": {"fabricante_id": st["cpu"][0], "modelo": st["cpu"][1], "arquitetura": "x86_64",
                    "nucleos_por_soquete": 4, "processadores_logicos": 8, "soquetes": 1, "threads_por_nucleo": 2},
                "placa_mae": {"fabricante": "ASUSTeK", "modelo": st["board"], "total_slots_memoria": 2,
                    "bios": {"fabricante": "AMI", "versao": "2.1", "data": "2020-05-12"}},
                "memoria": {"modulos": mods},
                "armazenamento": {"dispositivos": [{"id": "sda", "modelo": "Samsung SSD", "fabricante": "Samsung",
                    "capacidade_bytes": st["disk"] * gib, "tipo": "SSD", "firmware": "1B6Q"}]},
                "sistema": {"kernel": "6.8.0", "sistema_operacional": {"id": "ubuntu", "version_id": st["os"],
                    "pretty_name": "Ubuntu " + st["os"]}, "firmware": {"modo": "UEFI",
                    "secure_boot": {"estado": "ATIVADO", "disponivel": True}}},
            },
            "telemetria": {"memoria": {"total_bytes": st["ram"] * gib, "disponivel_bytes": st["ram"] * gib // 2}},
            "diagnostico": {"processador": {"coletado": True}, "armazenamento": {"coletado": True}},
        },
    }


def dumps(r):
    return json.dumps(r, ensure_ascii=False)
