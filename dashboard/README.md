# Auto-RS485 in Lovelace

[auto-rs485.yaml](../custom_components/wallbox_rs485/bundle/auto-rs485.yaml) bietet Ladezustand, Fernfreigabe, Stromlimit, Moduswahl und Abfahrtsplanung mit Home-Assistant-Standardkarten. [auto-rs485-erweitert.yaml](../custom_components/wallbox_rs485/bundle/auto-rs485-erweitert.yaml) übernimmt die zweispaltige Ansicht für breite Bildschirme, die Modustasten, den aufklappbaren Expertenbereich und die Prognosediagramme der Ausgangsinstallation. Beide Varianten verwenden dieselben Wallbox-Entitäten und Helfer.

## Dashboard über die Integration einrichten

Wähle unter **Konfigurieren** das Standard-Dashboard oder die erweiterte Variante. Der Dialog erstellt ein YAML-Dashboard mit der URL `auto-rs485`. Es setzt die Ladeautomation voraus. Bei einer frischen Einrichtung beides zusammen auswählen. Die im Dialog angegebenen Entitäten werden beim Kopieren eingesetzt. Nach der [Einbindung der Packages](../INSTALLATION.md#packages-einzeln-einbinden) Home Assistant neu starten. Der erweiterte Funktionsumfang benötigt die nachfolgend beschriebenen Ressourcen.

## Optional direkt im Raw-Editor einrichten

1. Installiere die Wallbox- und Automations-Packages nach der [Installationsanleitung](../README.md). Übertrage deine Zuordnungen für Fahrzeug-Ladestand, Ladegrenze und gegebenenfalls Strompreis auch in die gewählte Dashboard-Datei.
2. Für die erweiterte Variante richte die Ressourcen aus dem nächsten Abschnitt ein.
3. Lege unter **Einstellungen → Dashboards** ein eigenes Dashboard mit Titel **Auto-RS485** und URL-Pfad `auto-rs485` an. Öffne dieses Dashboard und wähle **Dashboard bearbeiten → Menü → Raw-Konfigurationseditor**. Ersetze den Editorinhalt durch den vollständigen Inhalt der gewählten Datei und speichere.
4. Öffne **Wallbox über RS485**. Vergleiche Ladestatus, Stromlimit und Fernfreigabe mit der Geräteseite. Im Modus **Smart** zeigt der Expertenbereich Preis- und PV-Einstellungen.

## Ressourcen für die erweiterte Variante

Installiere **Button Card** über HACS. Die Ausgangsinstallation verwendet Version **7.1.1**. Prüfe, dass HACS die JavaScript-Modulressource für `button-card.js` hinzugefügt hat. [Button Card und Installationshinweise](https://github.com/custom-cards/button-card)

Der Assistent kopiert beide JavaScript-Dateien aus dem [Vorlagenordner](../custom_components/wallbox_rs485/bundle/) nach `/config/www/`. Bei manueller Installation die beiden Dateien selbst dorthin kopieren. Aktiviere bei Bedarf den erweiterten Modus in deinem Benutzerprofil. Öffne **Einstellungen → Dashboards → Menü → Ressourcen** und trage beide URLs mit Typ **JavaScript-Modul** ein.

| Datei-URL | Kartenfunktion |
| --- | --- |
| `/local/tuerstation-collapsible.js` | Aufklappbarer Steuerungs- und Expertenbereich |
| `/local/tuerstation-price-slider.js` | Auswahl der Preisgrenze |

Die Dateinamen gehören zu den ursprünglichen Frontend-Komponenten. Ein separates Türstations-Dashboard ist dafür nicht erforderlich. Falls das Verzeichnis `www` erstmals angelegt wurde, starte Home Assistant neu. Lade den Browser anschließend neu.

## Solarprognose

Die Steuerung nutzt den aktuellen Solarüberschuss. Die erweiterte Ansicht kann zusätzlich die Ertragsprognose der nächsten Stunden anzeigen. Für die Berechnung eines möglichen Ladefensters verwendet sie den aktuellen Hausverbrauch als Schätzwert für die kommenden Stunden.

| Entität in der Vorlage | Erwartete Daten |
| --- | --- |
| `sensor.house_consumption_power` | Aktueller Hausverbrauch in Watt. Für die Prognose den Verbrauch ohne Wallbox verwenden, damit während des Ladens die Fahrzeugleistung nicht zweimal einfließt. |
| `sensor.auto_rs485_pv_stundenprognose` | Verfügbarer Sensor mit Attribut `stunden_wh`. Die Schlüssel sind ISO-Zeitstempel **mit Zeitzone** zum Stundenanfang. Die Zahlen sind prognostizierte **Wh pro Stunde** für die gesamte PV-Anlage. |

Für Forecast.Solar liegt das optionale Package [auto_rs485_pv_prognose.yaml](../custom_components/wallbox_rs485/bundle/auto_rs485_pv_prognose.yaml) bei. Wähle beim Nachinstallieren die Stundenprognose. Passe danach in `packages/auto_rs485_pv_prognose.yaml` unter `sources` die Liste der Sensoren an. Pro Forecast.Solar-Konfiguration genügt genau eine ihrer Entitäten. Mehrere Dachflächen innerhalb **desselben** Konfigurationseintrags werden bereits gemeinsam prognostiziert. Separate Einträge für unterschiedliche Anlagen dürfen als weitere Quellen in die Liste. Nach der Konfigurationsprüfung und dem Laden des Packages kannst du unter **Entwicklerwerkzeuge → Zustände** das Attribut `stunden_wh` überprüfen. Der Sensor aktualisiert sich beim Start, beim Neuladen der Templates und alle 15 Minuten. [Forecast.Solar-Aktion und Antwortformat](https://www.home-assistant.io/actions/forecast_solar.get_forecast/)

Alternativ kann ein vorhandener Prognosesensor mit demselben Attributformat eingetragen werden. Die Prognose erzeugt keine Ladebefehle.

## Preisprognose

Im Automations-Package genügen die dort dokumentierten aktuellen Preis- und Tarifsensoren. Die Diagramme verwenden zusätzliche Prognosen. Im folgenden Beispiel sind die Zeitpunkte und Preise fiktiv. Die Attribute müssen vom eigenen Preislieferanten oder einem Template bereitgestellt werden.

```yaml
# Beispielattribute auf sensor.electricity_price
outlook_quarters:
  start: "2030-06-05T12:00:00+02:00"
  minutes: 15
  prices: [23.4, 21.8, 24.7, 22.1]
  levels: [normal, cheap, normal, cheap]
outlook_hours:
  - start: "2030-06-05T12:00:00+02:00"
    end: "2030-06-05T13:00:00+02:00"
    price_mean: 23.0
    level: normal
```

- `outlook_quarters` liefert die zusammenhängenden Preisintervalle für die textliche Vorschau. Die beiden Listen folgen derselben aufsteigenden Zeitachse. Unterstützte Stufen sind `very_cheap`, `cheap`, `normal`, `expensive` und `very_expensive`.
- `outlook_hours` liefert die Stundenbalken. Gib `price_mean` in **Cent/kWh** an. Preise müssen als Zahlen vorliegen, Beginn und Ende als Zeitstempel mit Zeitzone.
- `sensor.electricity_best_period_start` und `sensor.electricity_best_period_end` liefern Beginn und Ende des Bestpreiszeitraums. `sensor.electricity_peak_period_start` und `sensor.electricity_peak_period_end` tun dasselbe für den Spitzenpreiszeitraum. Erwartet wird jeweils ein ISO-Zeitstempel als Zustand. Diese vier Zeitpunkte dienen der Prognose. Für die aktuelle Ladeentscheidung verwendet das Package die aktuellen Tarifzustände.

Ohne Prognosedaten zeigt der Expertenbereich die fehlende Vorschau an. Für die Ladezeit- und Reichweitenschätzungen stehen die Parameter `capacity_kwh`, `efficiency`, `fast_kw`, `departure_kw` und `buffer_minutes` oben im Markdown-Template der erweiterten Ansicht. Die Vorgaben sind 77 kWh, 90 % Wirkungsgrad, 11 kW Schnellladeleistung, 4,14 kW für die Abfahrtsplanung und 20 Minuten Puffer. Passe sie passend zu Fahrzeug, Anschluss und den gleichartigen Werten in `packages/auto_rs485.yaml` an.
