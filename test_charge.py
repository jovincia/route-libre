"""Teste combien de demandes Gemini passent en même temps.
Usage : python test_charge.py photo.jpg 10
(10 = nombre de « participants » simulés qui envoient au même moment)"""
import os, sys, time
from concurrent.futures import ThreadPoolExecutor
from google import genai
from google.genai import types, errors

PROJECT_ID = os.environ["PROJECT_ID"]
MODEL = os.environ.get("MODEL", "gemini-4-hydrogen")
photo, n = sys.argv[1], int(sys.argv[2])
lieu = sys.argv[3] if len(sys.argv) > 3 else "global"
gemini = genai.Client(vertexai=True, project=PROJECT_ID, location=lieu)
image = types.Part.from_bytes(data=open(photo, "rb").read(), mime_type="image/jpeg")

def un_participant(i):
    t = time.time()
    try:
        gemini.models.generate_content(model=MODEL, contents=[image, "Décris la route en une phrase."])
        return "ok", time.time() - t
    except errors.APIError as e:
        return str(e.code), time.time() - t

with ThreadPoolExecutor(max_workers=n) as pool:
    resultats = list(pool.map(un_participant, range(n)))

ok = [d for r, d in resultats if r == "ok"]
print(f"{MODEL} ({lieu}) — {n} envois simultanés : {len(ok)} réussis, {n - len(ok)} refusés")
print("Codes :", sorted({r for r, _ in resultats}))
if ok:
    print(f"Temps de réponse moyen : {sum(ok) / len(ok):.1f} s")
