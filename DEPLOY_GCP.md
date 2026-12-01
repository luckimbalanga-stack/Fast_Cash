# Guide complet : Google Cloud + Firebase + Play Store (Fast-Cash)

Ce document te guide **du début à la fin** :

1. Créer le projet dans la console Google Cloud / Firebase  
2. Déployer le **backend** (Cloud Run)  
3. Déployer le **frontend** admin (Firebase Hosting)  
4. Brancher un **nom de domaine**  
5. Publier l’**application mobile** sur **Google Play**

> **Important (jour 1)** : l’API tourne encore principalement sur **Postgres** (Neon ou Cloud SQL).  
> Mets `DB_BACKEND=postgres` + `DATABASE_URL` pour démarrer en production tout de suite.  
> Firestore est préparé (`DB_BACKEND=firestore`) pour la bascule plus tard (voir fin du guide).

```
Téléphone / Play Store ──HTTPS──► Cloud Run (API)
Navigateur admin      ──HTTPS──► Firebase Hosting (frontend)
                                      │
                         Postgres (Neon) ou Firestore
```

Remplace partout :
- `VOTRE-PROJET` → ID projet GCP (ex. `fast-cash-prod`)
- `europe-west1` → région (Belgique, proche Afrique/Europe)
- `api.votredomaine.com` / `app.votredomaine.com` → tes sous-domaines

---

## Étape 0 — Ce qu’il te faut

| Élément | Pourquoi |
|---------|----------|
| Compte Google | Console Cloud + Firebase + Play Console |
| Carte bancaire | GCP exige la facturation (crédits gratuits souvent offerts aux nouveaux comptes) |
| Domaine (ex. Namecheap, Google Domains, OVH) | API + site admin en HTTPS pro |
| Compte **Google Play Console** (25 USD une fois) | Publier l’APK/AAB |
| Git + ce dépôt Fast-Cash | Build depuis ton PC ou Cloud Build |
| Outils PC | `gcloud`, `firebase`, Node.js, Flutter, Java/JDK |

Sur Windows (PowerShell) :

```powershell
# Google Cloud SDK : https://cloud.google.com/sdk/docs/install
gcloud --version

# Firebase CLI
npm install -g firebase-tools
firebase --version

# Flutter déjà installé pour l’APK
flutter --version
```

---

## Étape 1 — Créer le projet dans la console Google Cloud

### 1.1 Console web

1. Va sur [https://console.cloud.google.com](https://console.cloud.google.com)  
2. Connecte-toi avec ton compte Google  
3. En haut : **Sélectionner un projet** → **Nouveau projet**  
4. Nom : `Fast-Cash` (l’ID sera du type `fast-cash-xxxxx`)  
5. Crée le projet et **sélectionne-le**

### 1.2 Activer la facturation

1. Menu ☰ → **Facturation** → lier un compte de facturation  
2. Sans ça, Cloud Run / Firestore ne démarrent pas vraiment

### 1.3 Activer les API

Menu ☰ → **API et services** → **Bibliothèque**, active :

- Cloud Run API  
- Artifact Registry API  
- Cloud Build API  
- Cloud Firestore API  
- Secret Manager API (recommandé)  
- Firebase Management API  

Ou en une commande (après `gcloud auth login`) :

```powershell
gcloud auth login
gcloud config set project VOTRE-PROJET

gcloud services enable `
  run.googleapis.com `
  artifactregistry.googleapis.com `
  cloudbuild.googleapis.com `
  firestore.googleapis.com `
  secretmanager.googleapis.com `
  firebase.googleapis.com
```

### 1.4 Lier Firebase au même projet

1. Va sur [https://console.firebase.google.com](https://console.firebase.google.com)  
2. **Ajouter un projet** → choisis le projet GCP déjà créé  
3. Active **Google Analytics** (optionnel)  
4. Dans Firebase : **Créer une base Firestore** → mode **Production** → région `europe-west1` (ou la même que Cloud Run)

---

## Étape 2 — Préparer le code sur ton PC

```powershell
cd C:\Fast_Cash

# Fichier projet Firebase
Copy-Item .firebaserc.example .firebaserc
# Édite .firebaserc → "default": "VOTRE-PROJET"

firebase login
firebase use VOTRE-PROJET
```

Déploie règles + indexes Firestore :

```powershell
firebase deploy --only firestore:rules,firestore:indexes
```

### Base de données jour 1 (recommandé)

Garde **Neon Postgres** (déjà utilisé) :

1. Récupère `DATABASE_URL` (pooled) depuis Neon / `.env.local`  
2. Tu la mettras dans Cloud Run (étape 3)

> Firestore-only : seulement après migration complète des services (voir fin).

---

## Étape 3 — Déposer et lancer le **backend** (Cloud Run)

### 3.1 Créer le dépôt d’images Docker

```powershell
gcloud artifacts repositories create fast-cash `
  --repository-format=docker `
  --location=europe-west1 `
  --description="Images Fast-Cash"
```

### 3.2 Build + deploy automatique (Cloud Build)

Depuis la racine du repo :

```powershell
cd C:\Fast_Cash

gcloud builds submit --config cloudbuild.yaml `
  --substitutions=_REGION=europe-west1,_SERVICE=fast-cash-api,_REPO=fast-cash
```

Le fichier `cloudbuild.yaml` pousse l’image et déploie `fast-cash-api`.

### 3.3 Configurer les variables d’environnement (console)

1. Console GCP → **Cloud Run** → service `fast-cash-api` → **Modifier et déployer une nouvelle révision**  
2. Onglet **Variables et secrets** → ajoute :

| Variable | Exemple | Note |
|----------|---------|------|
| `PYTHONUNBUFFERED` | `1` | |
| `DB_BACKEND` | `postgres` | jour 1 |
| `DATABASE_URL` | `postgresql://...` | Neon pooled |
| `GCP_PROJECT` | `VOTRE-PROJET` | |
| `SERDIPAY_MODE` | `console` | puis `live` plus tard |
| `FASTCASH_SMS` | `console` | OTP affiché en test ; passer à un provider SMS ensuite |

3. Mémoire **1 GiB**, CPU **1**, port conteneur **8080**  
4. Authentification : **Autoriser les invocations non authentifiées** (API publique HTTPS)  
5. Déploie

### 3.4 Récupérer l’URL de l’API

Dans Cloud Run → service → **URL** du type :

`https://fast-cash-api-xxxxxx-ew.a.run.app`

Test :

```powershell
curl https://fast-cash-api-xxxxxx-ew.a.run.app/api/health
```

Tu dois voir `"gateway": true`.

**Note cette URL** : elle servira au frontend et à l’APK.

### 3.5 (Option) Droits Firestore pour plus tard

Cloud Run → service → compte de service → rôles :

- *Cloud Datastore User*  
- ou *Firebase Admin SDK Administrator Service Agent*

---

## Étape 4 — Déposer et lancer le **frontend** (Firebase Hosting)

Le front admin est dans `frontend/` (Vite + React).

### 4.1 Build avec l’URL de l’API Cloud Run

```powershell
cd C:\Fast_Cash\frontend

# Crée / mets à jour .env.production
Set-Content .env.production "VITE_API_BASE=https://fast-cash-api-xxxxxx-ew.a.run.app"

npm install
npm run build
```

Le dossier `frontend/dist` est généré. `firebase.json` pointe déjà vers `frontend/dist`.

### 4.2 Déployer sur Firebase Hosting

```powershell
cd C:\Fast_Cash
firebase deploy --only hosting
```

Firebase te donne une URL :

`https://VOTRE-PROJET.web.app`  
ou `https://VOTRE-PROJET.firebaseapp.com`

Ouvre-la dans le navigateur : c’est ton **admin Fast-Cash** en ligne.

### 4.3 Via la console Firebase (équivalent)

1. Firebase console → **Hosting** → **Get started**  
2. Suis les commandes `firebase init` / `deploy` (déjà fait si tu as `firebase.json`)

---

## Étape 5 — Nom de domaine personnalisé

Objectif typique :

| Usage | Domaine |
|-------|---------|
| API | `https://api.fastcash.cd` |
| Admin web | `https://admin.fastcash.cd` |

### 5.1 Domaine pour le **frontend** (Firebase Hosting)

1. Firebase console → **Hosting** → **Ajouter un domaine personnalisé**  
2. Entre `admin.fastcash.cd`  
3. Firebase affiche un enregistrement **TXT** (vérification) puis **A/AAAA** ou **CNAME**  
4. Dans ton registrar (OVH, Namecheap…) ajoute ces DNS  
5. Attends la validation SSL (souvent 15 min – quelques heures)  
6. Ton admin sera sur `https://admin.fastcash.cd`

### 5.2 Domaine pour l’**API** (Cloud Run)

1. Console GCP → **Cloud Run** → `fast-cash-api` → **Gérer les domaines personnalisés**  
   (ou **Cloud Load Balancing** / domain mapping)  
2. Ajoute `api.fastcash.cd`  
3. Crée l’enregistrement DNS demandé (souvent **CNAME** vers `ghs.googlehosted.com` ou l’hôte indiqué)  
4. Attends le certificat HTTPS géré par Google  

Puis mets à jour :

- Frontend : `VITE_API_BASE=https://api.fastcash.cd` → rebuild + `firebase deploy --only hosting`  
- Mobile : `api_base.local` = `https://api.fastcash.cd` → rebuild APK  

### 5.3 Checklist DNS

Chez ton registrar :

```
admin  → (enregistrements fournis par Firebase Hosting)
api    → (enregistrements fournis par Cloud Run / Load Balancer)
```

Propagation : jusqu’à 24–48 h (souvent beaucoup plus vite).

---

## Étape 6 — Application mobile → **Google Play**

### 6.1 Build AAB (Android App Bundle) pointant vers ton API

```powershell
cd C:\Fast_Cash\mobile

# URL HTTPS finale de l’API (Cloud Run ou domaine custom)
Set-Content api_base.local "https://api.fastcash.cd"

# Ou :
# $env:FASTCASH_API_BASE = "https://api.fastcash.cd"

flutter build appbundle --release --dart-define="API_BASE=https://api.fastcash.cd"
```

Fichier produit :

`mobile/build/app/outputs/bundle/release/app-release.aab`

> Pour un test interne tu peux encore utiliser l’APK (`build_render.ps1`), mais **Play Store exige un AAB**.

### 6.2 Signature (keystore)

Si ce n’est pas déjà fait :

```powershell
keytool -genkey -v -keystore C:\secrets\fastcash-upload.jks -keyalg RSA -keysize 2048 -validity 10000 -alias fastcash
```

Configure `mobile/android/key.properties` (ne jamais committer) et le `build.gradle` signing — standard Flutter.

### 6.3 Compte Play Console

1. [https://play.google.com/console](https://play.google.com/console)  
2. Payer les **25 USD** une fois  
3. **Créer une application** → nom `Fast-Cash`, langue français, application / gratuit ou payant  

### 6.4 Fiche Store (obligatoire)

Prépare :

- Titre, description courte / longue  
- Icône 512×512  
- Captures d’écran téléphone (au moins 2)  
- Politique de confidentialité (URL HTTPS — tu peux l’héberger sur Firebase Hosting)  
- Catégorie (Finance)  
- Questionnaire contenu / confidentialité des données  

### 6.5 Déposer le bundle

1. Play Console → ton app → **Production** (ou **Test interne** d’abord — recommandé)  
2. **Créer une version** → upload `app-release.aab`  
3. Notes de version  
4. **Examiner la version** → **Commencer le déploiement**  

**Test interne** : ajoute des emails testeurs → lien d’installation en quelques heures.  
**Production** : revue Google (souvent 1–7 jours).

### 6.6 Brancher l’API de prod dans l’APK / AAB

Sans `--dart-define=API_BASE=https://...` l’app pointe vers `127.0.0.1` et **ne se connecte pas**.  
Toujours builder avec l’URL Cloud Run ou ton domaine `api.*`.

---

## Étape 7 — Ordre recommandé le jour J

1. Projet GCP + facturation + Firebase + Firestore  
2. Cloud Run API avec `DATABASE_URL` Neon (`DB_BACKEND=postgres`)  
3. Tester `/api/health`  
4. Build frontend → Firebase Hosting  
5. Domaines `api.` et `admin.`  
6. Rebuild front + mobile avec les URLs finales  
7. Test interne Play Store  
8. Production Play Store  

---

## Coûts (rappel premier temps)

Environ **40–80 USD / mois** en usage réel léger (Cloud Run + Firestore/logs), parfois moins au tout début grâce au free tier.  
Play Console : **25 USD une seule fois**.  
Domaine : ~10–15 USD / an.

---

## SMS OTP — APIs gratuites / freemium (question à part)

Aujourd’hui Fast-Cash est en `FASTCASH_SMS=console` (code affiché dans l’app / logs). Pour envoyer de vrais SMS :

| Provider | Gratuit / essai | Zone Afrique / RDC | Commentaire |
|----------|-----------------|--------------------|-------------|
| **Twilio** | Crédit d’essai (~15 USD) | Oui (payant ensuite) | Très fiable, docs excellentes |
| **Vonage (Nexmo)** | Crédit d’essai | Oui | Similaire à Twilio |
| **MessageBird** | Essai | Oui | Bon pour l’international |
| **Termii** | Free tier limité | Fort sur l’Afrique | Souvent cité pour NG/Afrique |
| **Africa's Talking** | Sandbox gratuit | Orienté Afrique (Kenya+, couverture variable RDC) | Bien pour prototyper Afrique |
| **Firebase Phone Auth** | Quotas gratuits limités | Via Google | Auth téléphone, pas un SMS OTP “métier” libre comme ton flux actuel |
| **Brevo (ex-Sendinblue)** | Free limité | SMS payant au-delà | Plus email que SMS massifs |

### Recommandation pratique pour démarrer

1. **Court terme (dev)** : garde `FASTCASH_SMS=console` + `preview_code`  
2. **Premier vrai SMS** :  
   - **Twilio** si tu veux robustesse internationale rapidement  
   - **Africa's Talking** ou **Termii** si tu priorises l’Afrique / coût  
3. Dans le backend : `FASTCASH_SMS=twilio` (à brancher) + variables `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM`  
4. Vérifie la **couverture SMS RDC (+243)** chez le provider avant de payer

> Aucun provider sérieux n’est “illimité gratuit” en production. Le free = sandbox / crédit de départ.

Si tu veux, on peut enchaîner ensuite sur le branchement concret **Twilio** ou **Africa's Talking** dans `identity/services.py`.

---

## Feuille de route Firestore (plus tard)

| Phase | Action |
|-------|--------|
| A | Cloud Run + Hosting + domaine + Play (ce guide) |
| B | Modules Firebase déjà dans le repo |
| C | `python scripts/migrate_to_firestore.py` |
| D | Adapter les services SQLAlchemy → Firestore |
| E | `DB_BACKEND=firestore` seul, sans Postgres |

---

## Fichiers utiles dans le repo

| Fichier | Rôle |
|---------|------|
| `DEPLOY_GCP.md` | Ce guide |
| `backend/Dockerfile` | Image API |
| `cloudbuild.yaml` | Build/deploy Cloud Run |
| `firebase.json` | Firestore + **Hosting** (`frontend/dist`) |
| `firestore.rules` / `firestore.indexes.json` | Sécurité & perfs |
| `backend/.env.gcp.example` | Variables prod |
| `mobile/scripts/build_render.ps1` | Build APK avec `API_BASE` |
| `mobile/api_base.local` | URL API (gitignored) |

---

## Sécurité

- Ne committe jamais : `.env`, `DATABASE_URL`, keystore, `google-services.json` secrets, JSON compte de service  
- Play : utilise **Play App Signing**  
- API : HTTPS uniquement, secrets dans **Secret Manager** si possible  
