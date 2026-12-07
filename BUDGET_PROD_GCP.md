# Budget production Fast-Cash — Google Cloud (~10 000 utilisateurs)

Document de référence pour dimensionner et provisionner l’environnement **production** de Fast-Cash sur **Google Cloud + Firebase**.

| | |
|---|---|
| **Cible** | ~10 000 utilisateurs (clients + PDR) |
| **Région recommandée** | `europe-west1` (proche RDC / Europe) |
| **Devise** | USD (indicatif) |
| **Taux de conversion app** | 1 USD ≈ **2 880 CDF** |
| **Hors périmètre** | Commissions SerdiPay / Mobile Money (coût métier), salaires support, marketing |

> Les montants sont **estimatifs** (listes publiques Cloud Run / Neon / SMS, mars 2026). Recalcule avec le [Pricing Calculator](https://cloud.google.com/products/calculator) et le devis SMS RDC de ton provider.

---

## 1. Synthèse — trois scénarios

| Scénario | Mensuel USD | Mensuel CDF (approx.) | Annuel USD | Pour qui |
|----------|-------------|------------------------|------------|----------|
| **Lean** | **280 $** | ~806 000 CDF | **3 360 $** | Démarrage maîtrisé, trafic encore bas |
| **Recommandé** | **520 $** | ~1 498 000 CDF | **6 240 $** | Production réelle à ~10k utilisateurs |
| **Confort** | **950 $** | ~2 736 000 CDF | **11 400 $** | Marge, SLA, pics, monitoring poussé |

### Budget à provisionner (pratique)

| Période | Montant |
|---------|---------|
| **3 premiers mois** (tests, pics OTP, réglages) | **600 – 700 USD / mois** |
| **Ensuite (cible stable)** | **~520 USD / mois** |
| **Réserve annuelle (recommandé × 12)** | **~6 240 USD** (~18 M CDF) |

---

## 2. Architecture facturée

```
Téléphones (Play Store) ──HTTPS──► Cloud Run (API Fast-Cash)
Navigateur admin        ──HTTPS──► Firebase Hosting (frontend)
                                         │
                    ┌────────────────────┼────────────────────┐
                    ▼                    ▼                    ▼
              Neon Postgres         Redis (cache)         SMS OTP
           (ou Cloud SQL plus        Upstash /              (AT / Twilio)
            tard 100 % GCP)         Memorystore)
                    │
                    ▼
            Logs / Monitoring / Secret Manager / Artifact Registry
```

Référence déploiement : `DEPLOY_GCP.md`.

---

## 3. Hypothèses de charge (10 000 utilisateurs)

| Paramètre | Valeur retenue |
|-----------|----------------|
| Utilisateurs inscrits | ~10 000 (clients + PDR) |
| Actifs mensuels (MAU) | ~4 000 – 7 000 |
| Actifs journaliers (DAU) | ~1 500 – 3 000 |
| Opérations cash / mois | ~15 000 – 40 000 |
| Requêtes API / mois | ~8 – 25 millions (polling PDR inclus) |
| Base de données J1 | Neon Postgres (`DB_BACKEND=postgres`) |
| Admin web | Firebase Hosting |
| OTP | SMS réel (pas `FASTCASH_SMS=console`) |
| Config Cloud Run reco | 1–2 vCPU · 1–2 GiB · concurrency 40–80 · min instances ≥ 1 · max 5–10 |

**Pourquoi le polling compte :** l’app PDR interroge régulièrement les demandes. Cela multiplie les requêtes Cloud Run même sans transaction cash.

---

## 4. Détail des postes mensuels (USD)

| Poste | Lean | Recommandé | Confort | Contenu |
|-------|------|------------|---------|---------|
| **Cloud Run (API)** | 45 | 110 | 220 | CPU/RAM, requêtes, min instances, cold start évité |
| **Postgres (Neon)** | 70 | 120 | 250 | Compute always-on + stockage + restore |
| **Redis (cache)** | 10 | 25 | 55 | Sessions / settings / stats (Upstash → Memorystore) |
| **Firebase Hosting + Firestore (préparé)** | 5 | 15 | 40 | Admin SPA + quotas Firestore si activé |
| **Logs / Monitoring / Secrets** | 10 | 25 | 50 | Cloud Logging, alertes, Secret Manager |
| **Build / Artifact Registry / egress** | 15 | 30 | 50 | Cloud Build, images Docker, trafic sortant |
| **SMS OTP (variable)** | 100 | 160 | 220 | Codes login / inscription RDC |
| **Domaine + divers** | 5 | 10 | 15 | DNS, certificats, petits frais |
| **Marge / imprévus (~10–15 %)** | 20 | 25 | 50 | Pics, erreurs de config, essais |
| **TOTAL** | **280** | **520** | **950** | |

### Équivalent CDF (approx., × 2 880)

| Scénario | Mensuel CDF | Annuel CDF |
|----------|-------------|------------|
| Lean | ~806 400 | ~9 676 800 |
| Recommandé | ~1 497 600 | ~17 971 200 |
| Confort | ~2 736 000 | ~32 832 000 |

---

## 5. Détail par composant

### 5.1 Cloud Run (API)

| Élément | Recommandation 10k |
|---------|-------------------|
| Service | `fast-cash-api` |
| Région | `europe-west1` (Tier 2 ≈ +40 % vs Iowa sur CPU/RAM request-based) |
| Min instances | **1** (évite les cold starts type Render free) |
| Max instances | 5 – 10 |
| CPU / RAM | 1–2 vCPU · 1–2 GiB |
| Concurrency | 40 – 80 |

**Ordre de grandeur :**

- Lean (souvent scale-to-zero ou min 0–1, trafic bas) : **~45 $/mois**
- Recommandé (min 1, polling réel) : **~110 $/mois**
- Confort (2–3 instances chaudes, pics) : **~220 $/mois**

Free tier Cloud Run : aide en début de mois, **insuffisant** à 10k avec polling.

### 5.2 Base de données — Neon Postgres (J1)

| Plan | Idée | Coût indicatif |
|------|------|----------------|
| **Launch** (recommandé) | Always-on ~0,5–1,5 CU · ~0,106 $/CU-h | **70 – 150 $/mois** + stockage |
| **Scale** | SLA / compliance · ~0,222 $/CU-h | **200 – 300+ $/mois** |
| Stockage | ~0,35 $/GB-mois | 10–50 GB selon historique ops |

**Alternative 100 % GCP :** Cloud SQL (petite instance HA) ≈ **80 – 200+ $/mois** — un seul facturier GCP, souvent un peu plus cher au même niveau.

### 5.3 Redis

| Option | Usage | Coût indicatif |
|--------|-------|----------------|
| **Upstash** (Lean / Recommandé) | Cache settings, stats admin | **10 – 25 $/mois** |
| **Memorystore** (Confort) | Redis managé GCP | **40 – 60+ $/mois** |

Sans Redis, l’API fonctionne mais Postgres et Cloud Run coûtent plus (moins de cache).

### 5.4 Firebase Hosting + Firestore

| Élément | Coût |
|---------|------|
| Hosting (SPA admin) | Quasi gratuit / quelques $ |
| Firestore | Préparé dans le repo ; **ne pas basculer** tant que `DB_BACKEND=postgres` |
| Quotas Firestore (si migration) | Surveiller lectures/écritures — peut monter vite |

Scénario recommandé Hosting + préparation : **~15 $/mois**.

### 5.5 Observabilité & sécurité

| Service | Rôle | Coût indicatif |
|---------|------|----------------|
| Cloud Logging | Logs API | Inclus partiellement puis payant |
| Cloud Monitoring | Alertes CPU / erreurs 5xx | Quelques $ |
| Secret Manager | `DATABASE_URL`, clés SMS, etc. | Négligeable |
| **Total reco** | | **~25 $/mois** |

### 5.6 Build, images, réseau

| Élément | Coût indicatif |
|---------|----------------|
| Artifact Registry (images Docker) | Quelques $ |
| Cloud Build (déploiements) | Selon fréquence |
| Egress Internet (API → mobiles) | Variable |
| **Total reco** | **~30 $/mois** |

### 5.7 SMS OTP (levier n°1 du budget)

| Hypothèse | Calcul |
|-----------|--------|
| Volume | ~3 000 – 5 000 SMS / mois |
| Prix unitaire RDC / Afrique | ~**0,03 – 0,06 USD** / SMS (selon opérateur & provider) |
| Budget SMS recommandé | **~160 $/mois** |

Providers cités dans `DEPLOY_GCP.md` : Africa’s Talking, Termii, Twilio, etc.

**Optimisations pour ne pas exploser :**

1. OTP surtout à l’**inscription** / récupération, pas à chaque ouverture d’app  
2. Sessions longues côté mobile  
3. Rate-limit + anti-abus  
4. Provider orienté Afrique plutôt que Twilio « full price » RDC si le coût est élevé  

Si chaque login force un SMS, le poste peut **doubler**.

### 5.8 Domaine & divers

| Élément | Coût |
|---------|------|
| Domaine `.cd` / `.com` | ~10 – 20 USD **/an** (étalé ≈ 1–2 $/mois) |
| Sous-domaines `api.` / `app.` | Inclus (DNS) |
| Divers | Petits frais console |

---

## 6. Frais une fois (setup)

| Élément | Coût | Note |
|---------|------|------|
| **Google Play Console** | **25 USD** | Une seule fois |
| **Nom de domaine** | **~15 USD** | Par an |
| Compte facturation GCP | 0 $ | Carte requise ; crédits souvent offerts aux nouveaux comptes |
| Keystore Android / signature | 0 $ | Gratuit — **à sauvegarder hors machine** |
| Page politique de confidentialité | 0 $ | Hébergeable sur Firebase Hosting |

**Total cash setup année 1 (hors cloud) :** ≈ **40 USD** (+ temps de déploiement).

---

## 7. Hors budget infra (métier)

Ces postes **ne sont pas** dans les 520 $/mois cloud :

| Poste | Ordre de grandeur | Commentaire |
|-------|-------------------|-------------|
| Frais **SerdiPay** / Mobile Money | % ou forfait / transaction | Coût direct des recharges solde PDR — à négocier |
| Support / ops humain | 0,5 – 2 personnes | Admin, litiges PDR, assistance |
| Acquisition / marketing Play | Variable | Hors scope technique |
| Sauvegardes / conformité renforcée | +10 – 30 USD | Snapshots Neon + rétention logs 30–90 j |

---

## 8. Checklist de contrôle des coûts

- [ ] Activer **budgets & alertes** GCP (seuils 300 $, 520 $, 700 $)  
- [ ] Cloud Run : **min instances = 1** en prod, pas 5 « au cas où »  
- [ ] Neon : always-on dimensionné, pas Scale trop tôt  
- [ ] Redis activé pour limiter la charge Postgres  
- [ ] SMS : wallet séparé + alerte solde bas  
- [ ] Logs : rétention raisonnable (ex. 7–30 j)  
- [ ] Surveiller le **polling** mobile (intervalle PDR)  
- [ ] Recalculer après **30 jours** de prod réelle  

---

## 9. Feuille de route budgétaire

| Phase | Infra | Budget mensuel cible |
|-------|-------|----------------------|
| **A** — Mise en prod (ce guide + `DEPLOY_GCP.md`) | Cloud Run + Neon + Hosting + domaine + Play | Lean → Recommandé (280 → 520 $) |
| **B** — SMS OTP réel | Wallet Africa’s Talking / Twilio | +100 à 220 $ selon volume |
| **C** — Stabilisation 10k | Min instances, Redis, alertes | **~520 $** |
| **D** — Option Firestore-only | Migration SQL → Firestore | Recalculer lectures/écritures avant bascule |
| **E** — Confort / SLA | Neon Scale ou Cloud SQL HA, Memorystore | **~950 $** |

---

## 10. Résumé exécutif

| Question | Réponse |
|----------|---------|
| Combien pour lancer sérieusement à 10k ? | **~520 USD / mois** |
| Combien provisionner au début ? | **600 – 700 USD / mois** (3 mois) |
| Quoi surveiller en priorité ? | **SMS OTP** + **Postgres always-on** + **polling Cloud Run** |
| Setup hors cloud ? | **~40 USD** la 1re année (Play + domaine) |
| Document déploiement | `DEPLOY_GCP.md` |

---

*Dernière mise à jour : mars 2026 · Estimations non contractuelles · Fast-Cash*
