# SENEC.Wallbox pro s in Home Assistant

**SENEC.Wallbox pro s – RS485** verbindet eine Wallbox über einen USB-RS485-Adapter direkt mit Home Assistant. Die Verbindung funktioniert lokal ohne SENEC-Webdienst.

Auf der Geräteseite **Wallbox RS485** stehen 21 Entitäten zur Verfügung. Du kannst den Steckerstatus, die Phasenströme und die geschätzte Ladeleistung ablesen, die Wallbox freigeben oder sperren und das Stromlimit pro Phase einstellen.

## Voraussetzungen

- Home Assistant ab 2026.6 mit Zugriff auf den seriellen Adapter.
- Eine SENEC.Wallbox pro s, die für externes Energiemanagement als Follower eingerichtet ist. Das bekannte Registerlayout ist 1.0.8 (Wert 264). Die Einrichtung akzeptiert auch höhere Layoutnummern mit passender Registerantwort. Diese Versionen sind separat zu prüfen.
- Ein eigener RS485-Bus mit genau einem Modbus-Master. Hinweise zu Gerätepfad und Anschluss findest du in der [Betriebsanleitung](INSTALLATION.md#anschluss).

## Installation über HACS oder Marketplace

**Bei einer bestehenden YAML-Installation** zuerst den [Bestandsmodus](INSTALLATION.md#bestandsmodus) lesen. Das bisherige Modbus-Package behält den Zugriff auf den Adapter.

1. Öffne im **Marketplace** den Dialog **Über Link hinzufügen** und füge die folgende Adresse ein. In HACS kannst du alternativ [das Repository öffnen](https://my.home-assistant.io/redirect/hacs_repository/?owner=dan-stephan&repository=senec-pro-s-wallbox&category=integration) oder die Adresse unter **HACS → ⋮ → Benutzerdefinierte Repositories** mit der Kategorie **Integration** eintragen.

   ```text
   https://github.com/dan-stephan/senec-pro-s-wallbox
   ```

2. Installiere **SENEC.Wallbox pro s – RS485** und starte Home Assistant neu.
3. Suche bei einer Neuinstallation unter **Einstellungen → Geräte & Dienste → Integration hinzufügen** nach **SENEC.Wallbox pro s**. Gib den seriellen Gerätepfad und die Modbus-Adresse ein. Die Einrichtung liest die Register, ohne einen Ladebefehl zu senden.
4. Öffne **Wallbox RS485** und [prüfe die Messwerte](INSTALLATION.md#erste-prüfung-ohne-ladebefehl).

Für eine manuelle Installation kopierst du den vollständigen Ordner [custom_components/wallbox_rs485](custom_components/wallbox_rs485/) nach `/config/custom_components/wallbox_rs485`. Starte Home Assistant neu und fahre bei Schritt 3 fort.

## Updates und Wiederherstellung

Erstelle vor dem Update eine Sicherung. HACS kann den Inhalt von `/config/custom_components/wallbox_rs485` ersetzen. Behalte bei einer bestehenden Installation die lokalen YAML-Dateien und den bisherigen Konfigurationseintrag. Damit bleiben die bisherigen Entitäts-IDs erhalten. Die [Anleitung zur Wiederherstellung](INSTALLATION.md#bestandsmodus) beschreibt die Einbindung der Modbus-Vorlage.

## Tests

Die [Testanleitung](tests/README.md) beschreibt die Protokolltests und die Prüfung beider Einrichtungswege mit Home Assistant Core. Der simulierte Ladepunkt prüft auch Schreibbefehle und die Rückmeldung der Register. Der Bestandsmodus wurde mit einer realen Wallbox geprüft. Der physische Test der nativen seriellen Verbindung steht noch aus.
