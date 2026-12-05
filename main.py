import os, json, uuid, datetime, time
from flask import Flask, request, render_template, jsonify
from google import genai
from google.genai import types, errors
from google.cloud import bigquery

# 1. Configuration (variables d'environnement de Cloud Run)
PROJECT_ID = os.environ["PROJECT_ID"]
# Modèles et points d'accès essayés dans l'ordre (chacun a son propre quota)
MODELES = os.environ.get("MODELES", "gemini-4-hydrogen gemini-4-neon").split()
LIEUX = ["global", "europe-west1"]
TABLE = f"{PROJECT_ID}.route_libre.signalements"

# 2. Clients : Gemini (Gemini Platform) + BigQuery (identité = compte de service)
app = Flask(__name__)
clients = {lieu: genai.Client(vertexai=True, project=PROJECT_ID, location=lieu)
           for lieu in LIEUX}
bq = bigquery.Client(project=PROJECT_ID)

# 3. Prompt + schéma, mis au point dans le Studio de Gemini Platform
PROMPT = """Tu es un ingénieur des travaux publics au Bénin.
Analyse cette photo de route.
- est_degradation : true si on voit un nid de poule ou une dégradation de la chaussée.
- type : nid de poule, fissure, route ensablée, inondation, autre ou aucun.
- gravite : de 1 (gêne légère) à 5 (danger immédiat pour une moto).
- description : une phrase en français simple.
Si la photo n'est pas une route, mets est_degradation à false et gravite à 0.
Ne décris jamais les personnes ni les plaques d'immatriculation."""

SCHEMA = {
    "type": "object",
    "properties": {
        "est_degradation": {"type": "boolean"},
        "type": {"type": "string",
                 "enum": ["nid de poule", "fissure", "route ensablée",
                          "inondation", "autre", "aucun"]},
        "gravite": {"type": "integer"},
        "description": {"type": "string"},
    },
    "required": ["est_degradation", "type", "gravite", "description"],
}


# Appel à Gemini avec plan B : si un modèle ou un point d'accès est saturé (429),
# on essaie le suivant ; si tout est saturé, on attend un peu et on recommence.
def appeler_gemini(**kwargs):
    for attente in (0, 3, 8):
        time.sleep(attente)
        for modele in MODELES:
            for lieu in LIEUX:
                try:
                    reponse = clients[lieu].models.generate_content(model=modele, **kwargs)
                    print(f"Analyse faite par {modele} ({lieu})")
                    return reponse
                except errors.APIError as e:
                    if e.code not in (429, 404):   # 404 = modèle absent à cet endroit
                        raise
                    print(f"{modele} ({lieu}) : erreur {e.code}, on essaie le suivant…")
    return None   # tout est saturé depuis ~11 s : la page affiche « Réessayez »


# 4. Page de signalement (téléphone)
@app.get("/")
def index():
    return render_template("index.html")


# 5. Réception d'un signalement : photo -> Gemini -> BigQuery
@app.post("/signaler")
def signaler():
    photo = request.files["photo"]
    lat = float(request.form["lat"])
    lng = float(request.form["lng"])

    image = types.Part.from_bytes(data=photo.read(),
                                  mime_type=photo.mimetype or "image/jpeg")
    response = appeler_gemini(
        contents=[image, PROMPT],
        config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=SCHEMA,
            temperature=0.1,
        ),
    )
    if response is None:
        return jsonify({"erreur": "Trop de demandes en même temps. Réessayez dans une minute."}), 429
    analyse = json.loads(response.text)

    # La photo n'est jamais stockée : seules les données utiles le sont.
    if analyse["est_degradation"]:
        row = {
            "id": str(uuid.uuid4()),
            "horodatage": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "position": f"POINT({lng} {lat})",
            "type": analyse["type"],
            "gravite": analyse["gravite"],
            "description": analyse["description"],
        }
        errors_bq = bq.insert_rows_json(TABLE, [row])
        if errors_bq:
            print("BigQuery:", errors_bq)
    return jsonify(analyse)


# 6. La carte en direct (écran géant) + son API
@app.get("/carte")
def carte():
    return render_template("carte.html")


@app.get("/api/signalements")
def api_signalements():
    query = f"""
        SELECT id,
               FORMAT_TIMESTAMP('%Y-%m-%dT%H:%M:%SZ', horodatage) AS horodatage,
               ST_Y(position) AS lat, ST_X(position) AS lng,
               type, gravite, description
        FROM `{TABLE}`
        ORDER BY horodatage DESC
        LIMIT 500"""
    rows = [dict(r) for r in bq.query(query).result()]
    return jsonify(rows)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)), debug=True)
