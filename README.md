# Study-App-ETH

Desktop-App (offline, ohne Browser) als Ersatz für den Excel-Tracker «ETH_Tracker.xlsx».

- **Übersicht:** alle Semester mit Fächern, KP, Noten und Status, gesammelte ECTS, Gesamtschnitt, überfällige und bald fällige Übungen.
- **Pro Semester:**
  - **Aufgaben:** Wochenraster aller Übungen. Klick wechselt den Status, die Farben zeigen Fristen an.
  - **Fächer & ECTS:** Fächer, KP, Prüfungsnote, Bonus und Prüfungsblock bearbeiten oder hinzufügen.
  - **Übungen & Fristen:** wöchentliche Abgaben und ihre Regeln (z. B. «Woche n+1, Di 14:00»).
- **Prüfungsblöcke:** Ein Block ist bestanden, wenn alle Fächer benotet sind und der KP-gewichtete Schnitt ≥ 4.0 ist (auch über mehrere Semester hinweg).

## Starten

Voraussetzung ist Python 3 mit tkinter (`winget install --id Python.Python.3.13 -e --source winget`).
Gestartet wird über die Desktop-Verknüpfung «Study App ETH» oder so:

```powershell
pythonw StudyApp.pyw
```

Die App ist keine eigene .exe, sondern ein Python-Skript. Deshalb blockiert die Windows-Funktion «Intelligente App-Steuerung» sie nicht.

## Anonyme Nutzungszählung

Beim ersten Start fragt die App, ob sie anonym mitzählen darf. Bei Ja sendet sie alle 5 Minuten eine zufällige ID und die App-Version an einen kleinen Cloudflare Worker ([server/](server/)), beim Schliessen eine Abmeldung. Es werden keine Namen, Noten oder Aufgaben übertragen. Ausschalten kann man das jederzeit unten in der Seitenleiste.

Die Zahlen («gerade offen», «heute», «gesamt») gibt der Server nur mit einem geheimen Admin-Schlüssel heraus. Den hat nur der Ersteller, als `admin.json` im Daten-Ordner. Diese Datei ist nie im Repo. Einrichtung des Servers: siehe [server/setup.ps1](server/setup.ps1), Prüfung: `python server\check.py`.

## Daten

Deine Daten liegen in `Dokumente\StudyAppETH\daten.json`, nicht im Repo. Beim Start wird eine Sicherung `daten.backup.json` angelegt.
Über «Aus Excel importieren …» in der Seitenleiste kannst du die Daten jederzeit neu aus dem Excel übernehmen.
