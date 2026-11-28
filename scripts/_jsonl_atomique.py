#!/usr/bin/env python3
"""Écriture atomique et lecture tolérante de fichiers JSON/JSONL de reprise
(issue #285) — partagé par ``scripts/calibrer_echelle.py`` et
``scripts/tournoi_niveaux.py``, qui en avaient chacun une copie strictement
identique."""

from __future__ import annotations

import json
from pathlib import Path


def _ecrire_atomique(chemin: Path, texte: str) -> None:
    tmp = chemin.with_name(chemin.name + ".tmp")
    tmp.write_text(texte, encoding="utf-8")
    tmp.replace(chemin)


def _ecrire_json_atomique(chemin: Path, data: dict) -> None:
    _ecrire_atomique(chemin, json.dumps(data, ensure_ascii=False, indent=2))


def _ecrire_jsonl_atomique(chemin: Path, enregistrements: list[dict]) -> None:
    texte = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in enregistrements)
    _ecrire_atomique(chemin, texte)


def _lire_enregistrements(chemin: Path) -> list[dict]:
    """Lecture PURE (jamais de ré-écriture) — tolère une dernière ligne mal
    terminée par une coupure brutale (ignorée, comme le reste du fichier)."""
    if not chemin.is_file():
        return []
    enregistrements = []
    with chemin.open(encoding="utf-8") as f:
        for ligne in f:
            ligne = ligne.strip()
            if not ligne:
                continue
            try:
                enregistrements.append(json.loads(ligne))
            except json.JSONDecodeError:
                break  # ligne tronquée en fin de fichier : on arrête là
    return enregistrements
