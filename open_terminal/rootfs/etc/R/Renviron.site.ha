
## Ergänzt von der App Open Terminal (ha-addons): eigene Pakete im Home unter /data,
## bleiben bei Updates erhalten und sind im Backup.
R_LIBS_USER=${HOME}/R/library
## Mehrbenutzer: Die R-Pakete aus der Option r_packages liegen im Home von "user" (/data/home).
## Weitere Konten haben ein eigenes Home und sehen sie über diesen Eintrag (nur lesen).
R_LIBS_SITE=/data/home/R/library:${R_LIBS_SITE}
