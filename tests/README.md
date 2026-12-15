# Integration lokal prüfen

Die Tests verwenden simulierte Modbus-Antworten und temporäre Konfigurationsverzeichnisse. Im Stammverzeichnis des Repositorys mit einer eigenen Python-Umgebung ausführen.

## Modbus RTU

Für diese Tests genügt die Python-Standardbibliothek.

```sh
python -m unittest discover -s tests -v
```

Die Tests prüfen die Modbus-Adresse, die Prüfsumme und die Umrechnung von Registerwerten. Sie simulieren ungültige Antworten, testen die Stromgrenzen und prüfen, ob die Wallbox geschriebene Werte beim erneuten Auslesen bestätigt.

## Home Assistant Core mit simuliertem Adapter

Mit Python 3.14 und Home Assistant Core 2026.12.2 geprüft. Das Skript nutzt interne Startfunktionen genau dieser Core-Version.

```sh
python -m pip install "homeassistant==2026.12.2" "pyserial==3.5"
python tests/ha_smoke.py
```

Der erste Durchlauf prüft den Einrichtungsdialog, die 21 Entitäten an einem Gerät sowie Stromlimit und Fernfreigabe am simulierten Ladepunkt. Beim Neuladen müssen die Entitäts- und Geräte-IDs erhalten bleiben und weitere Schreibzugriffe ausbleiben.

Der zweite Durchlauf prüft den Bestandsmodus mit bereits registrierten Entitäten. Dabei muss der serielle Anschluss für das bestehende Modbus-Package frei bleiben. Die übliche Meldung zu einer benutzerdefinierten Integration ist zu erwarten.
