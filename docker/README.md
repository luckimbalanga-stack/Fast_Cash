# Docker — Fast-Cash (Google Cloud)

Ce dossier regroupe les **images Docker** de l’API et du frontend admin, pour **Artifact Registry** et **Cloud Run**.

| Service | Image | Port |
|---------|--------|------|
| API (`backend/`) | `docker/api/Dockerfile` | 8080 |
| Admin web (`frontend/`) | `docker/web/Dockerfile` | 8080 |

L’API lance toujours `run_all.py` (passerelle + microservices internes). Le web sert le build Vite via **nginx** ; l’URL de l’API est figée au build avec `VITE_API_BASE`.

---

## 1. Test local (Docker Compose)

```powershell
cd C:\Fast_Cash\docker
Copy-Item .env.example .env
# Édite .env : DATABASE_URL (Neon ou Postgres local)

docker compose up --build
```

- API : [http://localhost:8080](http://localhost:8080) — test : `/api/health`
- Admin : [http://localhost:8081](http://localhost:8081)

---

## 2. Google Cloud — prérequis

```powershell
gcloud auth login
gcloud config set project VOTRE-PROJET

gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com

gcloud artifacts repositories create fast-cash `
  --repository-format=docker `
  --location=europe-west1 `
  --description="Images Fast-Cash"
```

Dans **Cloud Run → fast-cash-api → Variables**, configure au minimum :

- `DATABASE_URL` (Postgres pooled, ex. Neon)
- `DB_BACKEND=postgres`
- Optionnel : `REDIS_URL`, `SERDIPAY_MODE`, `FASTCASH_SMS`

---

## 3. Build & déploiement (Cloud Build)

### 3.1 API seule (premier déploiement)

```powershell
cd C:\Fast_Cash

gcloud builds submit --config docker/cloudbuild.yaml `
  --substitutions=_REGION=europe-west1,_REPO=fast-cash,_API_SERVICE=fast-cash-api,_WEB_SERVICE=fast-cash-web,_VITE_API_BASE=
```

Récupère l’URL Cloud Run de l’API (ex. `https://fast-cash-api-xxxxx-ew.a.run.app`).

### 3.2 API + frontend admin

```powershell
gcloud builds submit --config docker/cloudbuild.yaml `
  --substitutions=_REGION=europe-west1,_REPO=fast-cash,_API_SERVICE=fast-cash-api,_WEB_SERVICE=fast-cash-web,_VITE_API_BASE=https://fast-cash-api-xxxxx-ew.a.run.app
```

Sans slash final sur `VITE_API_BASE`.

### 3.3 Build manuel (sans Cloud Build)

```powershell
cd C:\Fast_Cash

# API
docker build -f docker/api/Dockerfile -t fast-cash-api backend

# Web (remplace l’URL API)
docker build -f docker/web/Dockerfile `
  --build-arg VITE_API_BASE=https://fast-cash-api-xxxxx-ew.a.run.app `
  -t fast-cash-web .

# Push vers Artifact Registry (exemple)
$REGION = "europe-west1"
$PROJECT = "VOTRE-PROJET"
docker tag fast-cash-api ${REGION}-docker.pkg.dev/${PROJECT}/fast-cash/fast-cash-api:latest
docker push ${REGION}-docker.pkg.dev/${PROJECT}/fast-cash/fast-cash-api:latest

gcloud run deploy fast-cash-api `
  --image ${REGION}-docker.pkg.dev/${PROJECT}/fast-cash/fast-cash-api:latest `
  --region $REGION --port 8080 --allow-unauthenticated
```

Même logique pour `fast-cash-web`.

---

## 4. Fichiers

```
docker/
  README.md
  docker-compose.yml
  cloudbuild.yaml
  .env.example
  api/Dockerfile
  web/Dockerfile
  web/nginx.conf
```

L’ancien `backend/Dockerfile` à la racine de `backend/` reste compatible ; pour GCP, préfère **`docker/api/Dockerfile`** et **`docker/cloudbuild.yaml`**.

Guide produit plus large : [DEPLOY_GCP.md](../DEPLOY_GCP.md) (Firebase Hosting, Play Store, domaines).