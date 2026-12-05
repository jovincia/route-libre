# Route Libre

Cartographier les routes abîmées de Cotonou et Abomey-Calavi avec Gemini et Google Cloud.

Atelier présenté au **DevFest 2026 du GDG Abomey-Calavi** par **Danielle Assogba** (Cloud Engineer, Tamebi AI).

## Comment ça marche

1. Un participant photographie une route abîmée et place le point sur la carte.
2. **Gemini** (`gemini-4-hydrogen`, modèle de secours `gemini-4-neon`) analyse la photo : type de dégradation et gravité de 1 à 5.
3. L'app, hébergée sur **Cloud Run**, enregistre le résultat dans **BigQuery** (colonne `GEOGRAPHY`). La photo n'est jamais stockée.
4. La page `/carte` affiche les signalements en direct.

## Fichiers

| Fichier | Rôle |
| --- | --- |
| `main.py` | Serveur Flask : Gemini, BigQuery, gestion des quotas |
| `templates/index.html` | Page Signaler (téléphone) |
| `templates/carte.html` | Carte en direct (écran géant) |
| `test_charge.py` | Mesure le nombre d'analyses Gemini simultanées possibles |
| `presentation/` | Les slides de l'atelier |

## Déployer

```bash
gcloud services enable aiplatform.googleapis.com run.googleapis.com \
  cloudbuild.googleapis.com artifactregistry.googleapis.com bigquery.googleapis.com
bq --location=EU mk --dataset $PROJECT_ID:route_libre
bq mk --table $PROJECT_ID:route_libre.signalements \
  id:STRING,horodatage:TIMESTAMP,position:GEOGRAPHY,type:STRING,gravite:INTEGER,description:STRING
gcloud run deploy route-libre --source . --region europe-west1 \
  --service-account $SA --set-env-vars PROJECT_ID=$PROJECT_ID --allow-unauthenticated
```

Le compte de service `$SA` a besoin des rôles `aiplatform.user`, `bigquery.dataEditor` et `bigquery.jobUser`.

## Licence

MIT
