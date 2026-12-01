# Ma Nissan Leaf 🌿⚡

Application web (PWA) pour gérer à distance votre **Nissan Leaf** depuis votre téléphone ou votre ordinateur : climatisation à distance, état de la batterie et autonomie.

## Fonctionnalités

- 🔋 **Batterie** : niveau de charge, autonomie avec et sans climatisation, branchement, charge en cours
- ❄️ **Climatisation à distance** : démarrage/arrêt avec température cible réglable (16–26 °C), état en temps réel, prochain démarrage programmé
- 🔄 **Actualisation** : interrogation directe de la voiture (jusqu'à ~1 min) ou simple rafraîchissement des données Nissan
- 📱 **PWA installable** : ajoutez-la à l'écran d'accueil, elle se comporte comme une application
- 🔐 **Protection par mot de passe** optionnelle
- 🧪 **Mode démo intégré** : essayez l'interface sans compte Nissan

## Prérequis

- Une Nissan Leaf équipée de **NissanConnect Services** (l'app officielle Nissan doit fonctionner avec votre voiture) — Europe uniquement
- Votre email et mot de passe **NissanConnect Services** (ceux de l'app Nissan, pas le code PIN de la voiture)
- Python 3.10+ (ou Docker)

> ⚠️ Interface non officielle : elle s'appuie sur l'API web utilisée par l'application Nissan. Nissan peut la modifier à tout moment.

## Installation (Python)

```bash
git clone https://github.com/dekeirelfrancois/ma-nissan-leaf-.git
cd ma-nissan-leaf-
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Éditez .env : renseignez NISSAN_EMAIL et NISSAN_PASSWORD (et APP_PASSWORD conseillé)
python -m uvicorn app.main:app --host 0.0.0.0 --port 8080
```

Ouvrez http://localhost:8080 — sur mobile, « Ajouter à l'écran d'accueil » pour l'installer comme une app.

## Installation (Docker)

```bash
cp .env.example .env   # éditez .env
docker compose up -d
```

## Mode démo

Sans identifiants configurés, l'application démarre automatiquement avec un **simulateur** (badge « Mode démo ») : vous pouvez tester l'interface et les commandes sans toucher à une vraie voiture.

## Configuration (`.env`)

| Variable | Description |
|---|---|
| `NISSAN_EMAIL` | Email du compte NissanConnect Services (vide → mode démo) |
| `NISSAN_PASSWORD` | Mot de passe du compte Nissan |
| `NISSAN_VIN` | VIN si plusieurs véhicules sur le compte (optionnel) |
| `NISSAN_REGION` | `EU` (par défaut) |
| `APP_PASSWORD` | Mot de passe demandé à l'ouverture de l'interface (recommandé) |
| `PORT` | Port d'écoute (8080 par défaut) |

## API REST

| Méthode | Route | Description |
|---|---|---|
| `GET` | `/api/health` | État du serveur (`demo: true/false`) |
| `POST` | `/api/login` | `{"password": "..."}` → jeton si `APP_PASSWORD` défini |
| `GET` | `/api/status` | État complet (batterie, températures, clim) |
| `POST` | `/api/climate/start` | `{"temperature": 21}` → démarre la clim |
| `POST` | `/api/climate/stop` | Arrête la clim |
| `POST` | `/api/refresh` | Réveille la voiture et récupère des données fraîches (~1 min) |

Avec `APP_PASSWORD` défini, ajoutez l'en-tête `Authorization: Bearer <mot de passe>`.

## Sécurité

- Ne jamais exposer directement le port sur Internet sans HTTPS (utilisez un reverse proxy type Caddy/Nginx ou un VPN type WireGuard/Tailscale).
- Définissez `APP_PASSWORD` si l'interface est accessible hors de votre réseau local.
- Les identifiants Nissan restent dans le `.env` du serveur, jamais dans le navigateur.

## Structure

```
app/
  main.py        Serveur FastAPI (API REST + fichiers statiques)
  nissan.py      Couche service (client réel ou simulateur)
  static/        Interface PWA (HTML/CSS/JS, manifest, service worker, icônes)
kamereon/        Client API NissanConnect Europe (vendu depuis
                 dan-r/HomeAssistant-NissanConnect, lui-même basé sur les travaux
                 de @mitchellrj et @Tobiaswk — voir kamereon/LICENSE.md)
tools/
  generate_icons.py  Régénère les icônes PNG (python3 tools/generate_icons.py)
```

## Dépannage

- **« Aucun véhicule trouvé »** : vérifiez que la voiture apparaît dans l'app Nissan officielle.
- **La clim ne démarre pas** : la voiture doit être verrouillée, branchée ou avec une batterie 12 V en bonne santé ; Nissan refuse parfois la commande si la batterie de traction est très faible. Vérifiez aussi que la clim à distance fonctionne dans l'app officielle.
- **Session expirée** : redémarrez le serveur (il se reconnecte au démarrage).
