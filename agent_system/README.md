# AIA Zentrale – Enterprise Agent Demo

## Kanonischer Einstieg

Die isolierte AIA/Zentrale-Demo verwendet keine externen Python-Pakete:

```bash
python3 -m agent_system.server
```

Der Server läuft auf `127.0.0.1:8787`, erzeugt beim Start vier frische
Demo-Tokens und stellt die gemeinsame Oberfläche sowie die AIA-/Jobcenter-API bereit.

## Struktur

- `server.py`: Rollenmatrix, Modulgrenzen, Butler-Aufträge, SQLite und Audit.
- `public/`: gemeinsame responsive Oberfläche.
- `app.py`, `models.py`, `storage.py`, `agents.py`, `orchestrator.py`:
  optionaler FastAPI-Prototyp für separate Integrationsversuche. Dieser
  Prototyp ist nicht Teil des kanonischen isolierten Demo-Einstiegs.

## Rollen und Rechte

- Marcus: AIA und Jobcenter, Bearbeitung.
- Marcel: Jobcenter, Bearbeitung.
- AIA: AIA, Bearbeitung.
- Auditor: lesender Zugriff auf beide Module.

Externe Aktionen wie Mail, Bewerbung, Zahlung und Repository-Schreibzugriff
werden ausschließlich blockiert protokolliert.

Die Oberfläche und API-Dokumentation sind unter `http://127.0.0.1:8000/`
und `http://127.0.0.1:8000/docs` verfügbar.

## Beispiele

Prozess starten:

```bash
curl -X POST http://127.0.0.1:8000/processes \
  -H 'Content-Type: application/json' \
  -d '{"title":"Supportanfrage","description":"Eine Kundenanfrage bearbeiten","requester":"anna"}'
```

Risikoreiche Prozesse bleiben automatisch zur menschlichen Freigabe stehen.

```bash
curl -X POST http://127.0.0.1:8000/processes/PROCESS_ID/approval \
  -H 'Content-Type: application/json' \
  -d '{"approver":"manager","approved":true,"comment":"Freigegeben"}'
```
