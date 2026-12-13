<img src="assets/polytracker-128.png" width="72" align="right" alt="Polytracker-Logo">

# Polytracker

Desktop-App für das Studium an der ETH (offline, ohne Browser), als Ersatz für den Excel-Tracker «ETH_Tracker.xlsx».

- **Übersicht:** alle Semester mit Fächern, KP, Noten und Status, gesammelte ECTS, Gesamtschnitt, überfällige und bald fällige Übungen.
- **Pro Semester:**
  - **Aufgaben:** Wochenraster aller Übungen. Ein Klick öffnet die Status-Auswahl, die Farben zeigen Fristen an.
  - **Fächer & ECTS:** Fächer, KP, Prüfungsnote, Bonus und Prüfungsblock bearbeiten oder hinzufügen.
  - **Übungen & Fristen:** wöchentliche Abgaben und ihre Regeln (z. B. «Woche n+1, Di 14:00»).
- **Prüfungsblöcke:** Ein Block ist bestanden, wenn alle Fächer benotet sind und der KP-gewichtete Schnitt ≥ 4.0 ist (auch über mehrere Semester hinweg).
- **Semester abschliessen:** Sind alle Noten eingetragen, wandert das Semester ins Archiv.

Die Farben folgen dem ETH-Erscheinungsbild (ETH-Blau, Petrol, Grün, Bronze, Rot, Purpur). Polytracker ist ein privates Projekt und kein offizielles Angebot der ETH Zürich.

## Starten

Voraussetzung ist Python 3 mit tkinter (`winget install --id Python.Python.3.13 -e --source winget`).
Gestartet wird über die Desktop-Verknüpfung «Polytracker» oder so:

```powershell
pythonw Polytracker.pyw
```

Die App ist keine eigene .exe, sondern ein Python-Skript. Deshalb blockiert die Windows-Funktion «Intelligente App-Steuerung» sie nicht.

Das Logo wird mit `python tools\make_icon.py` erzeugt und liegt in [assets/](assets/).

## Studiengang-Vorlage (BSc Maschinenbau)

Unten in der Seitenleiste kann man über «Studiengang-Vorlage …» die Vorlage für BSc Maschinenbau abonnieren. Sie enthält Semester, Fächer mit KP und die wöchentlichen Übungen mit Abgabe-Regeln. Ändert der Ersteller etwas, zum Beispiel eine neue Hausübung oder ein Kolloquium, erscheint das beim nächsten Start bzw. innerhalb einer Stunde bei allen Abonnenten.

- **Privat bleiben**: Noten, Bonus, Bemerkungen und der Aufgaben-Status. Sie werden nie übertragen.
- **Startdatum**: Lässt sich pro Semester anpassen (für spätere Jahrgänge).
- **Vorlage-Einträge (◆)**: Man kann sie nicht löschen, nur ausblenden. Eigene Fächer und Übungen kann man dazu anlegen.
- **Veröffentlichen**: Nur wer `admin.json` hat, kann veröffentlichen (Seitenleiste: «Als Vorlage teilen …»). Danach wird jede Änderung an Fächern und Übungen automatisch hochgeladen.

## Anonyme Nutzungszählung

Beim ersten Start fragt die App, ob sie anonym mitzählen darf. Bei Ja sendet sie alle 5 Minuten eine zufällige ID und die App-Version an einen kleinen Cloudflare Worker ([server/](server/)), beim Schliessen eine Abmeldung. Es werden keine Namen, Noten oder Aufgaben übertragen. Ausschalten kann man das jederzeit unten in der Seitenleiste.

Die Zahlen («gerade offen», «heute», «gesamt») gibt der Server nur mit einem geheimen Admin-Schlüssel heraus. Den hat nur der Ersteller, als `admin.json` im Daten-Ordner. Diese Datei ist nie im Repo. Einrichtung des Servers: siehe [server/setup.ps1](server/setup.ps1), Prüfung: `python server\check.py`.

## Daten

Die Daten liegen in `Dokumente\StudyAppETH\daten.json`, nicht im Repo. Der Ordnername bleibt aus Kompatibilitätsgründen gleich. Beim Start wird eine Sicherung `daten.backup.json` angelegt.
Über «Aus Excel importieren …» in der Seitenleiste lassen sich die Daten jederzeit neu aus dem Excel übernehmen.
