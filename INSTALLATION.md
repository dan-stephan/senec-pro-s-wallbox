# Anschluss, Betrieb und Wiederherstellung

[Zur Installation und Einrichtung in Home Assistant](README.md)

## Anschluss

Der USB-RS485-Adapter muss in dem System sichtbar sein, in dem **Home Assistant Core** läuft. Bei einer VM oder einem Container das serielle Gerät an den Gast durchreichen. In Home Assistant OS steht der stabile Pfad unter **Einstellungen → System → Hardware → Gesamte Hardware**. Einen Pfad unter `/dev/serial/by-id/` bevorzugen.

Die Wallbox für externes Energiemanagement als Follower einrichten lassen. Der Adapter verwendet Modbus RTU mit **19 200 Baud, 8 Datenbits, gerader Parität, 1 Stoppbit** und standardmäßig Geräteadresse **1**. Leitung, Busabschluss, Follower-Adresse und Anschluss im Gerät anhand des pro-s-Handbuchs prüfen lassen. Den seriellen Bus jeweils mit genau einem Modbus-Master betreiben. [SENEC-Betriebsanleitung, Kapitel F](https://wallboxcenter.de/wp-content/uploads/2025/11/SENEC-Heidelberg-Energy-Control-Wallbox-PRO-S_Handbuch.pdf#page=57)

Die native Integration legt die 21 Entitäten direkt an und liest die Wallbox alle 15 Sekunden aus. Die seriellen Einstellungen für ein bereits eingerichtetes Gerät lassen sich über **Neu konfigurieren** ändern. Unbekannte oder nicht erreichbare Geräte erhalten beim Einrichten keine Ladebefehle.

## Bestandsmodus

Wer bereits das Modbus-Package und `wallbox_rs485: {}` nutzt, behält die vorhandenen Dateien und den Eintrag. Beim Update greift die Geräteintegration auf die bisherigen Modbus- und Template-Entitäten zu. Nur das Package öffnet den seriellen Anschluss. Wenn du die Geräteintegration erstmals zu einem vorhandenen Package hinzufügst, erkennt sie die registrierten Entitäten und bietet deren Zuordnung an.

### YAML-Konfiguration wiederherstellen

Für eine native Neuinstallation genügt der Einrichtungsdialog. **Betreibe das Modbus-Package und die native Verbindung nie gleichzeitig am selben Adapter.**

1. Sichere die vorhandene Konfiguration. Kopiere bei einer Wiederherstellung die Vorlage [wallbox_modbus.yaml](packages/wallbox_modbus.yaml) nach `/config/packages/wallbox_modbus.yaml`.
2. Trage in `/config/secrets.yaml` unter `wallbox_rs485_port` den Gerätepfad ein, zum Beispiel `wallbox_rs485_port: "/dev/serial/by-id/DEIN-RS485-ADAPTER"`. Bei einer anderen Modbus-Adresse als 1 passe alle `slave:`-Werte der Vorlage an.
3. Binde das Package einmal in die `configuration.yaml` ein. Bei vorhandenem `!include_dir_named packages` genügt die letzte Zeile des folgenden Beispiels auf oberster Ebene. Ergänze einen vorhandenen `homeassistant:`-Block, falls du das Package einzeln einbindest.

   ```yaml
   homeassistant:
     packages:
       wallbox_modbus: !include packages/wallbox_modbus.yaml

   wallbox_rs485: {}
   ```

4. Prüfe die Konfiguration über die Entwicklerwerkzeuge oder unter Home Assistant OS mit `ha core check`. Starte Home Assistant anschließend neu und kontrolliere die Geräteseite.

Weitere Varianten der Einbindung beschreibt die [Dokumentation zu Home Assistant Packages](https://www.home-assistant.io/docs/configuration/packages/).

## Erste Prüfung ohne Ladebefehl

Unter **Entwicklerwerkzeuge → Template** den folgenden Ausdruck einsetzen. Er liest ausschließlich Zustände. Nach dem Start ein bis zwei Abfrageintervalle abwarten.

```jinja
{% set d = device_id('sensor.wallbox_ladestatus_rs485') %}
Geräteentitäten: {{ device_entities(d) | count if d else 0 }}
Layout: {{ states('sensor.wallbox_rs485_layout') }}
Ladestatus: {{ states('sensor.wallbox_rs485_status') }}
Stecker: {{ states('binary_sensor.wallbox_rs485_ev_verbunden') }}
Extern freigegeben: {{ states('sensor.wallbox_rs485_externe_freigabe') }}
Fernfreigabe: {{ states('switch.wallbox_rs485_fernfreigabe') }}
Stromvorgabe: {{ states('sensor.wallbox_rs485_stromvorgabe') }} A
Hardwarebereich: {{ states('sensor.wallbox_rs485_minimum') }} bis {{ states('sensor.wallbox_rs485_maximum') }} A
```

Für Layout 1.0.8 ist der dezimale Wert **264** zu erwarten. Status A1/A2 steht für abgezogen, B1/B2 für verbunden, C1/C2 für eine Ladeanforderung. Die Endziffer 1 bezeichnet dabei die Sperre, 2 die Freigabe. Status C2 zusammen mit Strom auf mindestens einer Phase zeigt einen laufenden Ladevorgang an. Bei unbekanntem Status oder Fehlern kann der Steckerstatus `unavailable` sein.

## Register und Rückmeldungen

| Modbus-Register | Bedeutung | Verwendung in Home Assistant |
| --- | --- | --- |
| Input 4, 5 | Registerlayout und Ladezustand | Versionsprüfung und Statusübersetzung |
| Input 6–8 | Strom auf L1, L2, L3 in Zehntelampere | Phasenströme und Anzeige „in Verwendung“ |
| Input 13 | Externe Freigabe | 0 = extern gesperrt, 1 = extern freigegeben |
| Input 14 | Gesamte Scheinleistung in VA | Die Anzeige „Ladeleistung (geschätzt)“ übernimmt diesen Wert näherungsweise in W |
| Input 100, 101 | Konfigurierter Maximal- bzw. Minimalstrom | Grenzen für die Stromvorgabe |
| Holding 259 | Fernsperre | 0 = sperren, 1 = Fernfreigabe erteilen |
| Holding 261 | Stromvorgabe in Zehntelampere | 60 entspricht 6 A, 100 entspricht 10 A. 0 pausiert die Ladung |

Die YAML-Vorlage liest jeweils zwei Register und wählt mit `structure` das passende 16-Bit-Wort. Deshalb kann die Startadresse eines Leseblocks um eins unter der fachlichen Registernummer liegen. Die native Integration fasst die Messwerte zu sieben Registerpaaren zusammen. Beide Varianten schreiben direkt auf 259 und 261. Die native Integration liest die Werte nach dem Schreiben erneut und prüft die Bestätigung. Die externe Sperre hat Vorrang. Für positive Stromvorgaben gilt mindestens 6 A bzw. die höhere konfigurierte Hardwareuntergrenze, höchstens das konfigurierte Maximum bis 16 A. [SENEC-Registertabelle, PDF-S. 67](https://wallboxcenter.de/wp-content/uploads/2025/11/SENEC-Heidelberg-Energy-Control-Wallbox-PRO-S_Handbuch.pdf#page=67)

## Fernfreigabe und Stromlimit

**Beide Bedienelemente schreiben direkt an die Wallbox.** Die Fernfreigabe kann bei angeschlossenem Fahrzeug und positiver Stromvorgabe einen Ladevorgang auslösen. Eine externe Sperre hat weiterhin Vorrang.

- `switch.wallbox_rs485_fernfreigabe` erteilt oder entzieht die Fernfreigabe.
- `number.wallbox_rs485_stromlimit` begrenzt den Ladestrom pro Phase in Schritten von 0,1 A. Mit 0 A pausiert die Ladung. Das Fahrzeug kann weniger Strom abnehmen als vorgegeben.
- `sensor.wallbox_rs485_stromvorgabe` zeigt den zurückgelesenen Sollwert. Die Sensoren für L1, L2 und L3 zeigen den tatsächlichen Strom.

Wenn du den Betrieb über RS485 beendest, prüfe vorher den gewünschten Zustand von Fernfreigabe und Stromlimit an der Wallbox. Das Entfernen der Integration sendet keinen Stoppbefehl.

## Fehlersuche

| Beobachtung | Prüfen |
| --- | --- |
| Sämtliche Modbus-Sensoren sind nicht verfügbar | USB-Durchreichung und seriellen Port, abweichende Busadresse, Modbus-Parameter und einen zweiten Master auf demselben Bus prüfen. Im HA-Protokoll nach `wallbox_rs485` oder `modbus` suchen |
| Messwerte sind da, die Geräteseite fehlt oder zeigt weniger Entitäten | Installationspfad, HA-Neustart und doppelte Entitätsnamen prüfen. Im Bestandsmodus zusätzlich die Einbindung des Modbus-Packages und der Geräteintegration kontrollieren |
| Fernfreigabe ist ein, das Auto lädt nicht | Externe Freigabe, Stromlimit mindestens in Höhe des Mindeststroms, Fahrzeugziel und Zeitplan im Auto prüfen. B2 kann auch ein wartendes Fahrzeug bedeuten |
| Stromvorgabe fällt nach einem Neustart auf 0 A zurück | Register 261 kann bei Layout 1.0.8 nach dem Einschalten oder nach Standby seinen Wert verlieren. Lies die aktuelle Vorgabe aus und prüfe vor einer neuen Freigabe die Stromgrenzen |
