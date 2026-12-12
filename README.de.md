# CJK report starter

[English](README.md) · [简体中文](README.zh-CN.md) · Deutsch

Ich nutze ein kurzes Papierfalt-Experiment, um zu zeigen, wie ein Absatz auf der falschen Seite eines PDFs landen kann. Auch wenn beide Seiten noch auf A4 passen, will ich wissen, welche Seite sich geändert hat.

## Beispiel bauen und prüfen

Ich führe diese Befehle unter macOS im Wurzelverzeichnis des Repositorys aus. Getestet habe ich mit Python 3.9.6, ReportLab 4.5.1, PyMuPDF 1.26.5 und der Systemschrift STHeiti Light. Wenn die Pakete in einer virtuellen Umgebung liegen, setze ich `PYTHON` auf deren Python-Executable.

```sh
python_bin=${PYTHON:-/usr/bin/python3}
"$python_bin" -B build_report.py sample.md expected.pdf
"$python_bin" -B check_export.py sample.md expected.pdf
```

Der erste Befehl schreibt zwei A4-Seiten im Hochformat und ersetzt die Ausgabedatei erst, wenn der Export erfolgreich war. Der zweite prüft Seitengröße, eingebettete Schriften, den Text auf jeder Seite und den Link über seinem gedruckten Label. Eine fehlgeschlagene Prüfung beendet sich mit einem Fehler und erklärt, was sie gefunden hat.

PDF- und Schriftdateien lasse ich aus dem Repository heraus. Um eine andere lokale TrueType-Schrift zu wählen, übergebe ich ihren Pfad mit `--font`. [Schriftauswahl und Glyphenabdeckung](font-check.md)

## Tests ausführen

```sh
tests/run.sh
```

Mit `PYTHON` wähle ich einen anderen Interpreter für die Tests und mit `CJK_FONT` eine Schriftdatei. Die Quellprüfungen brauchen nur Python 3.9 oder neuer. Fehlen die PDF-Pakete oder die Schriftdatei, nennt die Testzusammenfassung, welche Prüfungen übersprungen wurden.

In `fixtures/wrong-page.md` setze ich die zweite Überschrift absichtlich vor den Seitenumbruch. Die Quellprüfung erkennt Seite 1. In einem anderen Test verschiebe ich einen Absatz über den Umbruch, baue das PDF und vergleiche es mit dem ursprünglichen Beispiel. Beide Versionen haben zwei Seiten und enthalten dieselben Sätze. Der Checker meldet, wo der Text auf Seite 1 zum ersten Mal abweicht.

Ich vergleiche den Text in Lesereihenfolge und ignoriere Leerraum. Die gerenderten Seiten sehe ich mir auf fehlende Striche, subtile Überlappungen und unschöne Zeilenenden an. Das chinesische Beispiel habe ich unter macOS getestet. [Quellformat und visuelle Prüfungen](two-page-layout.md)
