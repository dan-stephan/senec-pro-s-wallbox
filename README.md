# SENEC.Wallbox pro s in Home Assistant

Die Integration **SENEC.Wallbox pro s – RS485** bindet eine Wallbox über einen USB-RS485-Adapter lokal in Home Assistant ein. Die Geräteseite bündelt 21 Entitäten für den Ladestatus, den Stecker, Phasenströme, Leistung, Stromgrenzen und die Fernfreigabe. Die Verbindung zur Wallbox benötigt keinen SENEC-Webdienst.

Auf Wunsch installiert der Einrichtungsdialog auch **Auto Ladesteuerung RS485**, das Dashboard **Auto-RS485** und eine stündliche Solarprognose. Für die Ladeentscheidung verwendet Home Assistant die Fahrzeug-, Hausenergie- und optionalen Preissensoren der eigenen Anlage.

## Installation über HACS

HACS kann das Repository als benutzerdefinierte **Integration** einbinden, sobald es öffentlich zugänglich ist. Bei privater Sichtbarkeit funktioniert der manuelle Installationsweg. [HACS zu privaten Repositories](https://www.hacs.xyz/docs/faq/private_repositories/)

[In HACS öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=dan-stephan&repository=senec-pro-s-wallbox&category=integration)

1. In **HACS → ⋮ → Benutzerdefinierte Repositories** die URL `https://github.com/dan-stephan/senec-pro-s-wallbox` eintragen und die Kategorie **Integration** wählen.
2. **SENEC.Wallbox pro s – RS485** herunterladen und Home Assistant neu starten.
3. Unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **SENEC.Wallbox pro s** suchen. Den seriellen Gerätepfad und die Modbus-Adresse eingeben. Die Einrichtung prüft die Verbindung durch Lesezugriffe.
4. Auf der Geräteseite **Wallbox RS485** die Werte nach der [ersten Prüfung](INSTALLATION.md#erste-prüfung-ohne-ladebefehl) kontrollieren. Für die reine Gerätefunktion ist die Einrichtung damit abgeschlossen.

Bei manueller Installation den vollständigen Ordner [custom_components/wallbox_rs485](custom_components/wallbox_rs485/) einschließlich seiner Unterordner nach `/config/custom_components/wallbox_rs485` kopieren. Danach bei Schritt 2 mit dem Neustart fortfahren.

### Vorhandene RS485-Installation aktualisieren

Wer schon das Modbus-Package und die Geräteintegration mit `wallbox_rs485: {}` verwendet, behält diese Konfiguration. Vor dem Update eine Sicherung anlegen. HACS verwaltet den Ordner der Integration und kann dessen Inhalt ersetzen. Nach dem Neustart nutzt der bisherige Eintrag die vorhandenen Modbus- und Template-Entitäten mit ihren bisherigen IDs. Der serielle Anschluss bleibt in diesem Modus beim Modbus-Package. Vorhandene Automationen und Dashboards können weiterverwendet werden. [Details zum Bestandsmodus](INSTALLATION.md#bestandsmodus)

## Voraussetzungen

- Eine **SENEC.Wallbox pro s** mit Registerlayout 1.0.8 (Wert 264). Die Einrichtung akzeptiert auch höhere Layoutnummern mit passender Registerantwort. Diese Versionen sind separat zu prüfen.
- Ein dedizierter RS485-Adapter, der für Home Assistant Core sichtbar ist. Die Wallbox muss als Follower für externes Energiemanagement eingerichtet sein. Das Beispiel verwendet Adresse 1 und 19 200 Baud, 8E1. [Anschluss und Busbetrieb](INSTALLATION.md#anschluss)
- Home Assistant ab 2026.6. Die Integration wurde mit Core 2026.12.2 in einer isolierten Testumgebung geprüft. Das zugrundeliegende Registerschema stammt aus dem Betrieb der YAML-Variante an einer realen Wallbox.

## Erweiterungen nachinstallieren

Öffne **Einstellungen → Geräte & Dienste → SENEC.Wallbox pro s – RS485 → Konfigurieren**. Wähle nur die gewünschten Ergänzungen. Für die Ladeautomation ordnest du die lokalen Entitäten im Dialog zu. Weitere Hinweise zu Sensoren, Einheiten und den beiden Dashboards stehen in der [Betriebsanleitung](INSTALLATION.md) und in der [Dashboard-Anleitung](dashboard/README.md).

| Auswahl | Dateien unter `/config/` |
| --- | --- |
| Ladeautomation mit Helfern | `packages/auto_rs485.yaml` |
| Standard- oder erweitertes Dashboard | `wallbox_rs485/auto-rs485.yaml` und `packages/auto_rs485_dashboard.yaml` |
| Bei der erweiterten Ansicht zusätzlich | `www/tuerstation-collapsible.js` und `www/tuerstation-price-slider.js` |
| Optionale Forecast.Solar-Prognose | `packages/auto_rs485_pv_prognose.yaml` |

Die Standardansicht läuft mit Home-Assistant-Karten. Für die erweiterte Ansicht zusätzlich **Button Card** über HACS installieren und die [zwei mitgelieferten JavaScript-Module registrieren](dashboard/README.md#ressourcen-für-die-erweiterte-variante). Die Dashboard-URL `auto-rs485` muss frei sein. Auf einer Anlage mit bestehendem Dashboard diesen Baustein bei der Nachinstallation auslassen.

**Einmalig für die Erweiterungen** den Ordner `packages` in der bestehenden `configuration.yaml` einbinden, sofern er noch nicht eingebunden ist. Einen vorhandenen `homeassistant:`-Block erweitern.

```yaml
homeassistant:
  packages: !include_dir_named packages
```

Wer Packages einzeln einbindet, ergänzt stattdessen nur die ausgewählten Dateien am bestehenden Ort. [Beispiel für einzelne Includes](INSTALLATION.md#packages-einzeln-einbinden)

Danach die Konfiguration prüfen und Home Assistant neu starten. Die RS485-Automation startet **ausgeschaltet**. Vor dem ersten Aktivieren am Dashboard Ladeziel, Mindest-Solaranteil und Preisgrenze prüfen. **0 % Mindest-Solaranteil erlaubt Laden mit Maximalstrom auch ohne PV-Überschuss.** Überprüfe, dass nur eine aktive Ladesteuerung Befehle sendet.

## Updates und Wiederherstellung

HACS aktualisiert die Integration samt ihrer Vorlagen. Installierte Kopien im Konfigurationsverzeichnis bleiben eigenständig. Der Dialog ergänzt fehlende Dateien und schützt abweichende Dateien vor Überschreiben. Eigene Anpassungen lassen sich mit den [ausgelieferten Vorlagen](custom_components/wallbox_rs485/bundle/) vergleichen. Für die Wiederherstellung die lokale Entitätszuordnung und das Home-Assistant-Backup aufbewahren. Beim Entfernen zuerst die Ladeautomation stoppen und die [Rückkehr zur bisherigen Steuerung](INSTALLATION.md#funktionsprobe-und-rückkehr-zur-bisherigen-steuerung) beachten.

## Tests

Die [Testanleitung](tests/README.md) beschreibt die Offline-Tests sowie den Integrationstest mit Home Assistant Core. Der simulierte Ladepunkt prüft auch Schreibbefehle und die Rückmeldung der Register. Ein physischer Test der neuen seriellen Implementierung steht aus.
