# Portrait Studio Pro

Offline-Retusche für Porträts: Culling, Haut, Gesicht und Körper, Augen, Zähne, Haare, Make-up,
Kleidung, Hintergrund, Farbe, Objektentfernung und Batch-Export in Originalauflösung.

**Starten:** Doppelklick auf `Portrait Studio Pro.app` auf dem Schreibtisch.
Wird der Projektordner verschoben, die App mit `build_mac_app.py` neu erstellen.

## Einmalige Einrichtung (online)

```bash
python3 -m venv .venv.nosync && ln -sfn .venv.nosync .venv && mkdir -p models.nosync && ln -sfn models.nosync models
.venv/bin/pip install --only-binary=:all: --no-binary=proxy_tools -r requirements.txt
.venv/bin/python setup_offline.py
.venv/bin/python build_mac_app.py
```

`.nosync` hält Umgebung und Modelle aus iCloud heraus. `setup_offline.py` ist die einzige Datei mit
Netzwerkzugriff; `--check` prüft die Modelle, `--matting hq` lädt die 1024-px-Freistellung
(wird ab 16 GB RAM automatisch verwendet).

## Prüfen

```bash
.venv/bin/python tests/verify_offline.py          # alle Regler und Abläufe, Netzwerk vom System gesperrt
.venv/bin/python desktop_launcher.py --smoke-test # Fenster öffnen und schließen
```

## Aufbau

| Datei | Aufgabe |
|---|---|
| `app.py` | Oberfläche |
| `batch_processor.py` | Export, Presets, Watch-Folder, Pinsel-Versionen |
| `modules/params.py` | Alle Regler an einer Stelle; Oberfläche, Presets und Tests entstehen daraus |
| `modules/pipeline.py` | Reihenfolge der Bearbeitung, gleich für Vorschau und Export |
| `modules/common.py` | Modelle, Bildanalyse, Inpainting, MLS-Verformung |
| `modules/imageio.py` | JPEG, PNG, TIFF, RAW, EXIF, ICC |

Eigene `.cube`-LUTs in `luts/` ablegen.

## Lizenzen der Modelle

Vor kommerzieller Nutzung die Lizenzen der Gewichte selbst prüfen, besonders GFPGAN (nutzt
StyleGAN2-Bestandteile) und BiSeNet (trainiert auf CelebAMask-HQ, nur für nicht kommerzielle Forschung).
