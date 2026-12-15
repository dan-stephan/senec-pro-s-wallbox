# Integration lokal prüfen

Die Tests verwenden simulierte Modbus-Antworten und temporäre Konfigurationsverzeichnisse. Im Stammverzeichnis des Repositorys mit einer eigenen Python-Umgebung ausführen.

## Protokoll, Ladeentscheidungen und Dateierstellung

```sh
python -m pip install -r tests/requirements.txt
python -m unittest discover -s tests -v
```

Die Tests prüfen den RTU-Rahmen einschließlich Prüfsumme, Geräteadresse, Registergrenzen und Rücklesen eines Schreibbefehls. Hinzu kommen die tatsächlichen Jinja-Templates für Steckerstatus, Tarife, Solarbilanz, Sollstrom und Freigabe. Der Installer wird mit vorhandenen Dateien, wiederholter Ausführung und einem simulierten Schreibfehler geprüft.

## Home Assistant Core mit simuliertem Adapter

Mit Python 3.14 und Home Assistant Core 2026.12.2 geprüft. Das Skript nutzt interne Startfunktionen genau dieser Core-Version.

```sh
python -m pip install "homeassistant==2026.12.2" "pyserial==3.5"
python tests/ha_smoke.py
```

Der Test durchläuft den Einrichtungsdialog, prüft 21 Entitäten an einem Gerät und betätigt Stromlimit und Fernfreigabe am simulierten Ladepunkt. Anschließend installiert er die optionale Automation und das Standard-Dashboard in einem temporären Verzeichnis, prüft die zusammengeführte Lovelace-Konfiguration und lädt die Automation ausgeschaltet. Ein zweiter Durchlauf prüft den Bestandsmodus mit vorregistrierten Entitäten. Die übliche Meldung zu einer benutzerdefinierten Integration ist zu erwarten.
