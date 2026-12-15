# Anschluss, Betrieb und Wiederherstellung

Zur [Installation über HACS und Einrichtung in Home Assistant](README.md) zurückkehren.

## Anschluss

Der USB-RS485-Adapter muss in dem System sichtbar sein, in dem **Home Assistant Core** läuft. Bei einer VM oder einem Container das serielle Gerät an den Gast durchreichen. In Home Assistant OS steht der stabile Pfad unter **Einstellungen → System → Hardware → Gesamte Hardware**. Einen Pfad unter `/dev/serial/by-id/` bevorzugen.

Die Wallbox für externes Energiemanagement als Follower einrichten lassen. Der Adapter verwendet Modbus RTU mit **19 200 Baud, 8 Datenbits, gerader Parität, 1 Stoppbit** und standardmäßig Geräteadresse **1**. Leitung, Busabschluss, Follower-Adresse und Anschluss im Gerät anhand des pro-s-Handbuchs prüfen lassen. Den seriellen Bus jeweils mit genau einem Modbus-Master betreiben. [SENEC-Betriebsanleitung, Kapitel F](https://wallboxcenter.de/wp-content/uploads/2025/11/SENEC-Heidelberg-Energy-Control-Wallbox-PRO-S_Handbuch.pdf#page=57)

Die native Integration legt die 21 Entitäten direkt an und liest die Wallbox alle 15 Sekunden aus. Die seriellen Einstellungen für ein bereits eingerichtetes Gerät lassen sich über **Neu konfigurieren** ändern. Unbekannte oder nicht erreichbare Geräte erhalten beim Einrichten keine Ladebefehle.

## Bestandsmodus

Für die ältere Installation mit den Home-Assistant-Plattformen Modbus und Template dient [wallbox_modbus.yaml](packages/wallbox_modbus.yaml) als Wiederherstellungsvorlage. Bestehende leere Konfigurationseinträge der Geräteintegration werden als Bestandsmodus geladen. Wird die Integration neu hinzugefügt und erkennt sie die bereits registrierten YAML-Entitäten, bietet sie deren Zuordnung an. So bleiben die bisherigen IDs und die Zuordnung zur Gerätehistorie erhalten.

1. Vor dem Update eine Sicherung erstellen. Bestehende Dateien am bisherigen Ort behalten. Nur bei einer Wiederherstellung die YAML-Vorlage übernehmen und einmal in die Packages der Anlage einbinden.
2. Die Wiederherstellungsvorlage erwartet in `/config/secrets.yaml` einen Eintrag wie `wallbox_rs485_port: "/dev/serial/by-id/DEIN-RS485-ADAPTER"`. Den tatsächlichen Gerätepfad eintragen. Bei abweichender Adresse alle `slave:`-Werte der Vorlage anpassen.
3. Der Eintrag `wallbox_rs485: {}` auf oberster Ebene der `configuration.yaml` aktiviert den Import für die bisherige Gerätezuordnung. Eine bereits über die Oberfläche eingerichtete native Verbindung betreibt den Adapter selbst. Das Modbus-Package ist ausschließlich für den Bestandsmodus vorgesehen.
4. Bei einer bestehenden Installation die bisherige Automation und das bisherige Dashboard weiterverwenden. Vor einer erneuten Einrichtung die Belegung der Entitäts-IDs und der Dashboard-URL prüfen.

## Packages einzeln einbinden

Wenn das Verzeichnis bereits über `!include_dir_named packages` eingebunden ist, erkennt Home Assistant die erzeugten Dateien beim nächsten Start. Bei einer Einzelkonfiguration die passenden Zeilen für die im Dialog gewählten Erweiterungen unter `homeassistant.packages` ergänzen. Das folgende Beispiel setzt die Installation aller drei optionalen Packages voraus.

```yaml
homeassistant:
  packages:
    auto_rs485: !include packages/auto_rs485.yaml
    auto_rs485_dashboard: !include packages/auto_rs485_dashboard.yaml
    auto_rs485_pv_prognose: !include packages/auto_rs485_pv_prognose.yaml
```

Die erzeugten Dateien sind für benannte Packages aufgebaut. Bei `!include_dir_merge_named` erwartet Home Assistant eine zusätzliche äußere Ebene. In diesem Fall die Dateien vor dem Neustart in die vorhandene Struktur übertragen. Danach über die Entwicklerwerkzeuge oder unter Home Assistant OS mit `ha core check` prüfen und neu starten. [Home Assistant Packages](https://www.home-assistant.io/docs/configuration/packages/)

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

## Ladeautomation bedienen

Der Dialog ersetzt die folgenden Platzhalter in der [Auto-Vorlage](custom_components/wallbox_rs485/bundle/auto_rs485.yaml) und im Dashboard. Bei einer manuellen Installation die IDs in den gewählten Dateien entsprechend anpassen.

| Beispieleingänge | Erwarteter Wert |
| --- | --- |
| `sensor.vehicle_soc`, `sensor.vehicle_charge_target` | Aktueller Ladestand und Fahrzeug-Ladeziel in Prozent |
| `sensor.grid_export_power`, `sensor.grid_import_power` | Einspeisung und Bezug, je ein positiver Wert in W |
| `sensor.battery_charge_power`, `sensor.battery_discharge_power` | Hausakku-Ladung und -Entladung, je ein positiver Wert in W. Bei Anlagen ohne Speicher im Dialog **Anlage ohne Hausakku** wählen |
| `sensor.electricity_price`, `sensor.electricity_price_level` | Optional für Preisladung. Numerischer Arbeitspreis und Stufe `very_cheap`, `cheap`, `normal`, `expensive` oder `very_expensive` |
| `binary_sensor.electricity_best_price_period`, `binary_sensor.electricity_peak_price_period` | Optional für Preisfenster. `on` kennzeichnet ein laufendes Best- bzw. Spitzenpreisfenster |

Der Binärsensor `binary_sensor.auto_rs485_steuerung_erlaubt` prüft die im Dialog ausgewählte bisherige Ladeautomation. Sie muss den Zustand `off` melden, damit RS485 schreiben darf. Bei unbekannter oder fehlender ID bleiben die automatischen Ladebefehle gesperrt. Bei Anlagen ohne anderen Regler im Dialog **Es gibt keine andere Ladesteuerung** bestätigen. Im erzeugten Template steht dann `previous = ''`. Ladeentscheidung und Sollstrom lassen sich vor der Aktivierung an `sensor.auto_rs485_ladeentscheidung` und `sensor.auto_rs485_zielstrom` ablesen.

| Modus | Verhalten bei aktiver Automation |
| --- | --- |
| Aus | Fernfreigabe ausschalten und Stromlimit auf 0 setzen |
| Schnell | Bis zum eingestellten Ziel mit zulässigem Maximalstrom laden. Das im Auto eingestellte Ziel begrenzt das erreichbare Ziel |
| Smart | Mindestladung, Abfahrtsziel, PV oder günstigen Strompreis berücksichtigen. Bei ausreichendem Solarüberschuss den Strom auf die verfügbare Leistung regeln |

Die PV-Rechnung setzt **drei genutzte Phasen bei 230 V** voraus. Bei 6 A Mindeststrom entsprechen 100 % Solarvorgabe rund 4,14 kW verfügbarer Leistung, 50 % rund 2,07 kW. 0 % erlaubt Laden ohne Solarüberschuss. Die Bilanz bildet Einspeisung minus Bezug plus Speicherladung minus Speicherentladung plus geschätzte laufende Wallboxleistung. Dadurch zählt die bereits dem Auto zugeteilte Leistung beim Nachregeln mit. Die Abfahrtsrechnung verwendet 77 kWh Akkukapazität, 90 % Ladewirkungsgrad und 20 Minuten Reserve. Für eine andere Phasenzahl oder Fahrzeugbatterie die PV- und Abfahrtsrechnung sowie die zugehörigen Angaben im Dashboard anpassen.

Zum Wechsel auf RS485 die bisherige Ladeautomation bzw. andere aktive Laderegler pausieren, die im Auto-Package konfigurierte Sperrbedingung prüfen und den gewünschten RS485-Modus setzen. Erst danach **Auto Ladesteuerung RS485** aktivieren. Bei bereits eingestecktem Fahrzeug den Modus ausdrücklich wählen. Der automatische Wechsel zu Smart reagiert auf den neuen Übergang von abgezogen zu eingesteckt. Der Regler prüft Änderungen und spätestens minütlich erneut. Vor dem Erteilen einer neuen Fernfreigabe gleicht er den Sollstrom mit dem zurückgelesenen Registerwert ab.

Das Package startet die Automation nach einem HA-Neustart deaktiviert und den Lademodus auf **Aus**. Die Bedienelemente für Fernfreigabe und Stromlimit auf Dashboard und Geräteseite schreiben direkt an die Wallbox. Bei laufender Automation kann der nächste Regeldurchlauf manuelle Werte überschreiben.

## Dashboard

Der Assistent richtet das Dashboard als YAML-Ansicht im Paketordner ein. Die [Dashboard-Anleitung](dashboard/README.md) beschreibt beide Ansichten, die optionale manuelle Einrichtung und die Datenquellen für Prognosen.

## Funktionsprobe und Rückkehr zur bisherigen Steuerung

1. Bei aktiver RS485-Automation **Aus** wählen. An der Geräteseite Fernfreigabe aus und Stromvorgabe 0 A kontrollieren.
2. Für einen gewollten Ladeversuch ein ladewilliges Fahrzeug mit Ladestand unter dem Ziel anschließen. **Schnell** und ein passendes Ziel wählen. Den ermittelten Zielstrom, das zurückgelesene Stromlimit und die Fernfreigabe vergleichen. Anhand der Phasenströme prüfen, was das Fahrzeug tatsächlich abnimmt.
3. **Smart** wählen, Solarvorgabe und Preisgrenze berücksichtigen. Am Sensor für die Ladeentscheidung ist erkennbar, ob PV, Preis, Mindestladung oder der Abfahrtstermin den Start auslöst.
4. Zur Rückkehr zur bisherigen Steuerung zuerst **Aus** wählen und die Rückmeldung der Wallbox abwarten. Dann die RS485-Automation deaktivieren und den bisherigen Regler wieder aktivieren. Allein das Deaktivieren einer HA-Automation lässt die zuletzt an die Wallbox gesendeten Werte stehen.

## Fehlersuche

| Beobachtung | Prüfen |
| --- | --- |
| Sämtliche Modbus-Sensoren sind nicht verfügbar | USB-Durchreichung und seriellen Port, abweichende Busadresse, Modbus-Parameter und einen zweiten Master auf demselben Bus prüfen. Im HA-Protokoll nach `modbus` suchen |
| Messwerte sind da, die Geräteseite fehlt oder zeigt weniger Entitäten | Installationspfad, HA-Neustart und doppelte Entitätsnamen prüfen. Im Bestandsmodus zusätzlich die Einbindung des Modbus-Packages und der Geräteintegration kontrollieren |
| Fernfreigabe ist ein, das Auto lädt nicht | Externe Freigabe, Stromlimit über der Mindestgrenze oder genau auf dieser Grenze, Fahrzeugziel und Zeitplan im Auto prüfen. B2 kann auch ein wartendes Fahrzeug bedeuten |
| Freigabe erfolgt trotz positiver Ladeentscheidung nicht | Trace der Automation öffnen. Bisherige Ladeautomation, externe Freigabe und Rücklesewert des Stromlimits prüfen. Die Automation wartet bis zu acht Sekunden auf die bestätigte Stromvorgabe |
| Stromvorgabe fällt nach einem Neustart auf 0 A zurück | Register 261 kann bei Layout 1.0.8 nach Power-on oder Standby seinen Vorgabewert verlieren. Die Automation muss für eine erneute Regelung aktiv sein |
