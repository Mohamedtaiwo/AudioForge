# 🔥 AudioForge

**Convertissez du texte ou des documents (PDF, TXT, DOCX) en audio MP3 — 100 % en local, sans cloud, sans clé d'API.**

AudioForge est une application web auto-hébergée qui s'appuie sur [Piper](https://github.com/OHF-Voice/piper1-gpl), un moteur de synthèse vocale neuronale open source qui tourne **hors-ligne, sur CPU** (pas de GPU requis). Vos textes et vos fichiers ne quittent jamais votre machine.

![CI](https://github.com/VOTRE_COMPTE/audioforge/actions/workflows/ci.yml/badge.svg)
![Licence MIT](https://img.shields.io/badge/licence-MIT-amber)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)
![Next.js 14](https://img.shields.io/badge/next.js-14-black)

> 📸 *Capture d'écran à venir — placez votre image dans `docs/screenshot.png`.*

---

## ✨ Fonctionnalités

- 📝 **Coller du texte** ou **glisser-déposer un fichier** (PDF, TXT, DOCX)
- 🗣️ **Choix de la voix** (multilingue, dont le français — `fr_FR-siwis-medium`) et de la **vitesse** (0.5× à 2×)
- 🔊 **Aperçu de voix** : écoutez un échantillon de ~2 s avant de lancer une longue génération
- ⬇️ **Téléchargement des voix depuis l'interface** (catalogue intégré, sans ligne de commande)
- ✂️ **Découpage automatique** des textes longs en segments, puis **concaténation propre** des audios
- 🧹 **Texte préparé pour l'oral** : nombres, pourcentages, montants, acronymes et abréviations
  convertis en mots (fr/en) ; PDF nettoyés (césures recollées, en-têtes/pieds/numéros de page retirés)
- 🏷️ **Tags ID3** sur les MP3 (titre, artiste, date) — propre dans un lecteur ou un podcast
- ⏳ **Traitement asynchrone** avec progression détaillée (segment X/Y + temps restant estimé)
- 💪 **Robuste sur les longs documents** : jobs persistés en SQLite, **reprise automatique** après
  redémarrage/crash (le travail déjà synthétisé n'est jamais reperdu), et **annulation** en un clic
- 🎧 **Lecteur audio intégré** + **téléchargement MP3**
- ▶️ **Écoute progressive** : écoutez le début pendant que la suite se génère
- 🔔 **Notification de fin** (onglet en arrière-plan) et **raccourcis clavier**
  (Ctrl/Cmd+Entrée pour générer, Espace pour lecture/pause)
- 🕘 **Historique des générations** (SQLite) : ré-écoute, re-téléchargement, suppression
- 🔌 **Interface `TTSEngine` abstraite** : Piper aujourd'hui, Kokoro/XTTS branchables demain
- 🛡️ **Validation robuste** : formats, taille max, longueur de texte, messages d'erreur clairs (en français)

## 🧱 Stack

| Couche | Technologie |
|---|---|
| Backend | FastAPI · Python 3.11+ · Uvicorn |
| TTS | Piper (ONNX, offline, CPU) via interface `TTSEngine` — moteur **XTTS-v2** réaliste branchable en option |
| Extraction | PyMuPDF (PDF) · python-docx (DOCX) · lecture directe (TXT) |
| Audio | pydub + ffmpeg (concaténation, export MP3) |
| Frontend | Next.js 14 (App Router) · TypeScript strict · Tailwind CSS |
| Persistance | SQLite (historique) · système de fichiers local (`storage/`) |

## 📦 Prérequis

- **Python 3.11+** (3.11 ou 3.12 recommandé)
- **Node.js 18+** (20 recommandé)
- **ffmpeg** (pour l'export MP3) :
  - Windows : `winget install Gyan.FFmpeg` (ou téléchargez le zip sur [gyan.dev](https://www.gyan.dev/ffmpeg/builds/) et renseignez `FFMPEG_PATH=...\bin\ffmpeg.exe` dans `.env` — pas besoin de toucher au PATH)
  - macOS : `brew install ffmpeg`
  - Debian/Ubuntu : `sudo apt install ffmpeg`
  - *Pas de ffmpeg ? Mettez `OUTPUT_FORMAT=wav` dans `.env` — tout fonctionne, en WAV.*
- *(optionnel)* `make` et/ou Docker

## 🚀 Installation

```bash
git clone https://github.com/VOTRE_COMPTE/audioforge.git
cd audioforge
```

### Option A — avec `make` (Linux / macOS / WSL)

```bash
make install   # venv Python + pip install + npm install
make voices    # télécharge les voix par défaut (fr + en, ~120 Mo)
make dev       # démarre backend (:8000) + frontend (:3000)
```

### Option B — à la main (toutes plateformes, dont Windows)

**1. Backend**

```bash
cd backend
python -m venv .venv

# Linux / macOS :
source .venv/bin/activate
# Windows (PowerShell) :
.venv\Scripts\Activate.ps1

pip install -e ".[dev]"
```

**2. Voix Piper** (téléchargement unique ~120 Mo, ensuite tout est hors-ligne)

```bash
python scripts/download_voices.py                      # fr_FR-siwis-medium + en_US-lessac-medium
python scripts/download_voices.py de_DE-thorsten-medium  # ajouter d'autres voix
python scripts/download_voices.py --list               # catalogue suggéré
```

Les modèles sont placés dans `models/` (ignoré par git).

**3. Frontend**

```bash
cd ../frontend
npm install
```

**4. Lancer** (deux terminaux)

```bash
# Terminal 1 — API sur http://localhost:8000
cd backend && uvicorn app.main:app --reload

# Terminal 2 — UI sur http://localhost:3000
cd frontend && npm run dev
```

Ouvrez **http://localhost:3000** 🎉

### Option C — Docker

```bash
# Télécharger d'abord les voix (montées en volume) :
python backend/scripts/download_voices.py
docker compose up --build
```

## ⚙️ Configuration

Copiez `.env.example` vers `.env` (à la racine) pour personnaliser. Tout a une valeur par défaut saine — **aucun secret n'est nécessaire**.

| Variable | Défaut | Description |
|---|---|---|
| `TTS_ENGINE` | `piper` | `piper` (léger), `xtts` (réaliste, lourd) ou `fake` |
| `TTS_DEVICE` | `cpu` | `cpu` ou `cuda` (pour XTTS avec GPU NVIDIA) |
| `VOICES_DIR` | `./models` | Dossier des modèles `.onnx` |
| `STORAGE_DIR` | `./storage` | Fichiers audio générés + base SQLite |
| `MAX_UPLOAD_MB` | `20` | Taille max d'un fichier uploadé |
| `MAX_TEXT_CHARS` | `500000` | Longueur max du texte (≈ un livre entier) |
| `CHUNK_CHAR_LIMIT` | `800` | Taille des segments envoyés au moteur TTS |
| `OUTPUT_FORMAT` | `mp3` | `mp3` (ffmpeg requis) ou `wav` |
| `FFMPEG_PATH` | *(vide)* | Chemin explicite vers `ffmpeg.exe` s'il n'est pas dans le PATH |
| `CORS_ORIGINS` | `http://localhost:3000` | Origines autorisées |
| `NEXT_PUBLIC_API_URL` | `http://localhost:8000` | URL de l'API vue par le frontend |

### 🎙️ Voix réalistes (XTTS-v2, optionnel)

Par défaut AudioForge utilise **Piper** : léger, rapide, 100 % offline. Pour des voix
**beaucoup plus naturelles** (homme/femme, multilingue), vous pouvez activer le moteur
[Coqui **XTTS-v2**](https://github.com/idiap/coqui-ai-TTS) :

```bash
cd backend
pip install -e ".[xtts]"        # installe PyTorch + coqui-tts (lourd)
```

Puis, dans `.env` à la racine :

```env
TTS_ENGINE=xtts
# TTS_DEVICE=cuda   # si vous avez un GPU NVIDIA (sinon CPU, plus lent)
```

Au premier lancement, le modèle (~2 Go) se télécharge automatiquement. Quatre voix
apparaissent alors dans l'interface : **Homme/Femme** en français et en anglais.

> ⚠️ **À savoir** :
> - **Lent sur CPU** : comptez plusieurs secondes de calcul par phrase (réservez XTTS
>   aux textes courts, ou utilisez un GPU). Piper reste recommandé pour les longs livres.
> - **Licence** : le code d'AudioForge est MIT, mais le **modèle XTTS-v2** est sous
>   [licence CPML](https://coqui.ai/cpml) (**usage non commercial**). Activer ce moteur
>   implique d'accepter cette licence (`COQUI_TOS_AGREED=1` est posé automatiquement).

## 🔌 API

Documentation interactive : **http://localhost:8000/docs** (Swagger généré par FastAPI).

| Méthode | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | État du service, moteur actif, nombre de voix |
| `GET` | `/api/voices` | Voix installées |
| `GET` | `/api/voices/catalog` | Catalogue de voix (avec drapeau « installée ») |
| `GET` | `/api/voices/{id}/preview` | Échantillon audio d'une voix (`?speed=`) |
| `POST` | `/api/voices/download` | Télécharge une voix (`{voice_id}`) en arrière-plan |
| `GET` | `/api/voices/download/{id}` | Progression du téléchargement d'une voix |
| `POST` | `/api/generate` | Lance une génération (multipart : `text` **ou** `file`, `voice`, `speed`) → `202 {job_id}` |
| `GET` | `/api/status/{job_id}` | Statut, progression, segment X/Y, ETA, texte en cours, résultat |
| `POST` | `/api/jobs/{job_id}/cancel` | Annule une génération en cours |
| `GET` | `/api/jobs/{job_id}/partial` | Écoute progressive : segments déjà synthétisés (WAV) |
| `GET` | `/api/audio/{filename}` | Fichier audio (`?download=true` pour forcer le téléchargement) |
| `GET` | `/api/history` | Historique des générations |
| `DELETE` | `/api/history/{id}` | Supprime une génération (fichier inclus) |

## 🗂️ Structure du projet

```
audioforge/
├── backend/
│   ├── app/
│   │   ├── api/routes.py        # Endpoints HTTP
│   │   ├── core/
│   │   │   ├── tts/             # TTSEngine (ABC) + PiperEngine + FakeEngine
│   │   │   ├── extraction.py    # PDF / TXT / DOCX -> texte
│   │   │   ├── chunking.py      # Découpage en segments
│   │   │   └── audio.py         # Concaténation + export MP3/WAV
│   │   ├── jobs.py              # Tâches de fond + suivi de progression
│   │   ├── db.py                # Historique SQLite
│   │   ├── config.py            # Settings (pydantic-settings)
│   │   ├── schemas.py           # Modèles Pydantic
│   │   └── main.py              # Fabrique d'application FastAPI
│   ├── scripts/download_voices.py
│   ├── tests/                   # pytest — moteur TTS mocké, zéro modèle requis
│   └── pyproject.toml
├── frontend/
│   ├── app/                     # Next.js App Router (layout, page, styles)
│   ├── components/              # Dropzone, lecteur, historique…
│   └── lib/                     # Client API typé + helpers
├── models/                      # Voix Piper (gitignoré)
├── storage/                     # Audios générés + SQLite (gitignoré)
├── .github/workflows/ci.yml     # Lint + tests + build
├── docker-compose.yml
├── Makefile
└── README.md
```

## 🧪 Tests & qualité

Les tests **n'exigent ni modèles Piper ni ffmpeg** (moteur factice injecté, sortie WAV) :

```bash
cd backend
pytest                    # 35 tests : extraction, chunking, API de bout en bout
ruff check app tests scripts
ruff format app tests scripts

cd ../frontend
npm run lint
npm run typecheck
```

La CI GitHub Actions ([.github/workflows/ci.yml](.github/workflows/ci.yml)) rejoue tout cela à chaque push.

## 🗺️ Roadmap

- [x] MVP : texte/fichier → MP3, voix/vitesse, player + téléchargement
- [x] Traitement asynchrone + progression détaillée (segment X/Y, ETA)
- [x] Jobs persistés + reprise après redémarrage/crash + annulation
- [x] Historique SQLite (ré-écoute, re-téléchargement, suppression)
- [x] Normalisation du texte pour l'oral + nettoyage PDF + tags ID3
- [x] Aperçu de voix + téléchargement des voix depuis l'UI
- [x] Écoute progressive + notification de fin + raccourcis clavier
- [x] Moteur réaliste XTTS-v2 branchable via `TTSEngine` (`TTS_ENGINE=xtts`)
- [ ] Autres moteurs (Kokoro…)
- [ ] Export par chapitres (un MP3 par section de document)
- [ ] File d'attente persistante (reprise après redémarrage)

## 🤝 Contributing

Les contributions sont bienvenues !

1. Forkez le dépôt et créez une branche : `git checkout -b feat/ma-fonctionnalite`
2. Codez (type hints Python + TypeScript strict exigés)
3. Vérifiez : `make lint && make test`
4. Ouvrez une Pull Request claire et concise

Pour brancher un nouveau moteur TTS, implémentez simplement [`TTSEngine`](backend/app/core/tts/base.py) (`list_voices` + `synthesize_to_wav`) et déclarez-le dans [`registry.py`](backend/app/core/tts/registry.py).

## 📄 Licence

[MIT](LICENSE) — utilisez, modifiez, partagez librement.
