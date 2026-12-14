# Fairy Quest 🧚

Un RPG por turnos en el navegador para **aprender inglés hablando**, pensado para hispanohablantes. Para atacar a un monstruo tienes que decir una frase en inglés en voz alta; un hada te enseña cada frase y te corrige con consejos de pronunciación para errores típicos del español. Para esquivar, tienes que **entender** lo que el monstruo dice.

> Hackatón AWS · Reto 4: Videojuegos

## Demo en línea

**https://fairyquest.amplify.app**

Desplegado en AWS (región us-east-2). Usa Chrome o Edge y permite el micrófono.

## Cómo se juega
1. El hada te enseña una frase (puedes oírla normal y lenta).
2. La dices con el micrófono (o la escribes si prefieres). Si se entiende, atacas y ganas puntos.
3. El monstruo contraataca con una frase en inglés: elige qué dijo.
4. Vence a todos los monstruos de cada nivel. Tu progreso y tu puntaje se guardan, y compites en un **ranking global**.

Funciona mejor en **Chrome o Edge** (reconocimiento de voz del navegador).

## Arquitectura

```mermaid
flowchart LR
  U[Jugador<br/>navegador] -->|HTML / JS| A[AWS Amplify Hosting]
  U -->|POST /score · GET /ranking| G[Amazon API Gateway<br/>HTTP API]
  G --> L[AWS Lambda<br/>Python 3.12]
  L --> D[(Amazon DynamoDB)]
  L --> P[Amazon Polly<br/>voces]
```

| Servicio de AWS | Para qué se usa |
|---|---|
| **AWS Amplify Hosting** | Publica el juego (sitio estático) mediante despliegue manual con `.zip`, con HTTPS (necesario para el micrófono) y una dirección pública |
| **Amazon API Gateway** (HTTP API) | Expone `POST /score` y `GET /ranking` |
| **AWS Lambda** | Valida y guarda puntajes; devuelve el top 10 |
| **Amazon DynamoDB** | Guarda el mejor puntaje de cada jugador (pago por uso) |
| **Amazon Polly** | Voces en inglés para el hada y cada monstruo, pedidas a través de la Lambda (motor estándar; si Polly falla, el juego usa la voz del navegador) |

Es una arquitectura **serverless**: sin servidores que administrar, escala sola y casi no cuesta cuando nadie juega. Sin la API configurada, el juego sigue funcionando con guardado local (`localStorage`).

## Estructura
```
index.html              Juego completo (HTML + CSS + JS, sin dependencias)
backend/lambda_function.py   Lambda del ranking
template.yaml           Plantilla AWS SAM (tabla + API + Lambda)
```

## Ejecutar en local
Abre `index.html` en Chrome o Edge. Sin `API_URL` el ranking en línea queda desactivado, pero todo lo demás funciona.

## Despliegue en AWS

### Opción A: AWS SAM (un comando)
Requiere AWS CLI y SAM CLI con credenciales configuradas.
```bash
sam build
sam deploy --guided      # elige región; al final muestra ApiUrl
```
Copia el valor de `ApiUrl`.

### Opción B: consola de AWS
1. **DynamoDB** → crear tabla `fairyquest-scores`, clave de partición `id` (String), modo bajo demanda.
2. **Lambda** → crear función Python 3.12, pegar `backend/lambda_function.py`, variable de entorno `TABLE_NAME=fairyquest-scores`, y dar a su rol permiso sobre esa tabla (`GetItem`, `UpdateItem`, `Scan`) y permiso `polly:SynthesizeSpeech` (recurso `*`).
3. **API Gateway** → crear una *HTTP API* con integración a esa Lambda y las rutas `GET /ranking`, `POST /score` y `POST /speak`. Activar CORS (origen `*`, métodos `GET, POST, OPTIONS`, cabecera `content-type`). Copiar la *Invoke URL*.

### Conectar el juego y publicarlo
1. En `index.html`, pegar la URL en `const API_URL='https://xxxx.execute-api.REGION.amazonaws.com';` (sin `/` final).
2. Publicar `index.html` en **AWS Amplify Hosting** (ver la siguiente sección).

### Publicar el juego en AWS Amplify Hosting
El frontend es un sitio estático (un solo archivo), así que se publica con un despliegue manual, sin Git ni compilación:
1. Comprime **solo `index.html`** en un `.zip`, con el archivo suelto en la raíz (sin carpeta dentro).
2. En la consola de **AWS Amplify**, crea una app nueva subiendo un `.zip` (*Deploy with .zip*).
3. Marca la opción **«My file contains built assets»** (el archivo ya está listo; no necesita compilarse) y no agregues base de datos ni autenticación.
4. Despliega. Al terminar, Amplify entrega una dirección pública con HTTPS (`https://...amplifyapp.com`): esa es la demo en línea.
5. Para actualizar el juego, crea un nuevo despliegue con un `.zip` nuevo.

### Probar la API
```bash
curl -X POST "$API_URL/score" -H "content-type: application/json" \
  -d '{"id":"prueba","name":"Test","score":50}'
curl "$API_URL/ranking"
```

## Voces con Amazon Polly
Con `API_URL` puesta, el hada y los monstruos hablan con voces de Polly; si Polly falla o no hay red, el juego usa la voz del navegador.
1. En la consola de Polly (pestaña de prueba, inglés de EE. UU.) escucha las voces y elige. El motor es `standard` por defecto (variable `POLLY_ENGINE`) porque el motor `neural` no está disponible en todas las regiones (no lo está en us-east-2); en una región que lo tenga puedes poner `neural`, que suena mejor y admite más voces.
2. Pon la voz del hada en `FAIRY_VOICE` y la de cada enemigo en su campo `polly:` dentro de `LEVELS`.
3. Si usas una voz que no está en la lista permitida de la Lambda, agrégala en la variable de entorno `ALLOWED_VOICES` (nombres separados por comas).
4. La Lambda solo acepta frases cortas en inglés y voces permitidas, y la API limita la tasa de peticiones para cuidar el costo.

## Agregar niveles y enemigos
Todo el contenido está en el bloque comentado `LEVELS` de `index.html`: copia un enemigo o un nivel y cambia sus datos (nombre, sprite, paleta, voz y frases con su consejo de pronunciación). No hay que tocar el motor del juego.

## Notas y límites
- El puntaje se envía desde el navegador: la validación del servidor solo acota valores absurdos, no es antitrampas.
- No se guardan datos personales: solo un identificador aleatorio, el nombre elegido y el mejor puntaje.
- El reconocimiento de voz depende del navegador (Chrome/Edge); hay un campo para escribir la frase como alternativa.

## Próximos pasos
Consejos personalizados con Amazon Bedrock, repaso espaciado con las estadísticas por frase y más niveles.
