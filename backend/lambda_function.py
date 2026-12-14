"""Fairy Quest - ranking global. Una sola Lambda atiende POST /score, GET /ranking y POST /speak (Amazon Polly)."""
import base64, html, json, os, re, time
from decimal import Decimal
import boto3

T = boto3.resource("dynamodb").Table(os.environ.get("TABLE_NAME", "fairyquest-scores"))
H = {"Content-Type": "application/json", "Access-Control-Allow-Origin": "*"}
MAX_SCORE = 500  # tope razonable de una partida; evita valores absurdos


POLLY = boto3.client("polly")
ENGINE = os.environ.get("POLLY_ENGINE", "neural")
# Solo estas voces pueden pedirse (evita abusos). Cambia la lista con la variable ALLOWED_VOICES.
VOICES = set(os.environ.get("ALLOWED_VOICES",
    "Joanna,Matthew,Ivy,Kevin,Justin,Kendra,Joey,Salli,Kimberly,Stephen,Ruth,Danielle,Gregory").split(","))
OK_TEXT = re.compile(r"^[A-Za-z0-9 ,.!?'-]{1,80}$")  # frases cortas en inglés


def resp(code, body):
    enc = lambda o: int(o) if isinstance(o, Decimal) else str(o)
    return {"statusCode": code, "headers": H, "body": json.dumps(body, default=enc)}


def save(b):
    pid = str(b.get("id", ""))[:64]
    name = "".join(c for c in str(b.get("name", "")) if c.isalnum() or c in " _-")[:12].strip() or "Anónimo"
    try:
        score = int(b.get("score", 0))
    except (TypeError, ValueError):
        return resp(400, {"error": "invalid"})
    if not pid or score < 0 or score > MAX_SCORE:
        return resp(400, {"error": "invalid"})
    names = {"#n": "name"}
    try:  # solo reemplaza el puntaje si es mejor que el guardado
        T.update_item(
            Key={"id": pid},
            UpdateExpression="SET #n=:n, best=:s, updated=:t",
            ConditionExpression="attribute_not_exists(best) OR best < :s",
            ExpressionAttributeNames=names,
            ExpressionAttributeValues={":n": name, ":s": score, ":t": int(time.time())},
        )
    except T.meta.client.exceptions.ConditionalCheckFailedException:
        T.update_item(Key={"id": pid}, UpdateExpression="SET #n=:n",
                      ExpressionAttributeNames=names, ExpressionAttributeValues={":n": name})
    return resp(200, {"ok": True})


def ranking():
    items = T.scan(ProjectionExpression="#n, best", ExpressionAttributeNames={"#n": "name"}).get("Items", [])
    items = [i for i in items if i.get("best", 0) > 0]
    items.sort(key=lambda i: i["best"], reverse=True)
    return resp(200, {"top": [{"name": i["name"], "score": i["best"]} for i in items[:10]]})


def speak(b):
    text, voice = str(b.get("text", "")).strip(), str(b.get("voice", ""))
    if not OK_TEXT.match(text) or voice not in VOICES:
        return resp(400, {"error": "invalid"})
    inner = html.escape(text)
    if b.get("slow"):
        inner = f'<prosody rate="slow">{inner}</prosody>'
    out = POLLY.synthesize_speech(Text=f"<speak>{inner}</speak>", TextType="ssml", OutputFormat="mp3",
                                  VoiceId=voice, Engine=ENGINE, LanguageCode="en-US")
    return resp(200, {"audio": base64.b64encode(out["AudioStream"].read()).decode()})


def handler(event, context):
    route = event.get("routeKey", "")
    try:
        if route == "GET /ranking":
            return ranking()
        if route == "POST /score":
            return save(json.loads(event.get("body") or "{}"))
        if route == "POST /speak":
            return speak(json.loads(event.get("body") or "{}"))
    except Exception as e:  # no exponer detalles al cliente
        print("error:", repr(e))
        return resp(500, {"error": "server"})
    return resp(404, {"error": "not found"})
