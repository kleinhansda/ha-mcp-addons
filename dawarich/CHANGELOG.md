# Änderungen

## 1.26.6 (2026-12-29)

- Dawarich 1.26.5 → 1.26.6, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.26.6)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.26.5 (2026-12-28)

- Dawarich 1.26.4 → 1.26.5, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.26.5)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.26.4 (2026-12-26)

- Dawarich 1.26.1 → 1.26.4, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.26.4)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.26.1 (2026-12-22)

- Dawarich 1.26.0 → 1.26.1, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.26.1)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.26.0 (2026-12-20)

- Dawarich 1.25.0 → 1.26.0, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.26.0)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.25.0 (2026-12-11)

- Dawarich 1.24.0 → 1.25.0, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.25.0)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.24.0 (2026-12-02)

- Dawarich 1.23.0 → 1.24.0, [Release-Notes](https://github.com/Freika/dawarich/releases/tag/1.24.0)
- Vor dem Update ein Backup anlegen lassen: Datenbank-Migrationen lassen sich nicht rückgängig machen

## 1.23.0 (2026-11-15)

- Erste Version im Repo: Dawarich 1.23.0 mit PostgreSQL 17/PostGIS, Redis und nginx für Ingress,
  Startskripte aus thomdev-j/dawarich-home-assistant-addon 1.15.3-2 (AGPL-3.0).
- Start bricht nicht mehr ab, wenn der Geocoder nicht erreichbar ist (nur Warnung).
- `rails db:seed` nach dem Anlegen des Admin-Kontos: Ländertabelle, Regionen, Standard-Tags.
- `rake data:migrate` bei jedem Start wie im offiziellen Image.
- Hintergrundaufgaben eingebettet (`SIDEKIQ_EMBEDDED`), kein eigener Sidekiq-Dienst mehr.
- Umzug aus einer anderen Dawarich-App über `/share/dawarich_umzug.tar.gz`, inklusive
  `secret_key_base`.
- curl nachinstalliert (fehlt im Image seit Dawarich 1.23), kein Asset-Precompile beim Start.
- Neue Option `photon_language`; Photon-Server ohne Standard (statt photon.komoot.io).
- Neue Dawarich-Versionen trägt der Update-Workflow nach bestandenem Test selbst ein.
