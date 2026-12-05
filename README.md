# Pronosticador (se actualiza solo, sin claves ni créditos)

Cada 3 horas, GitHub Actions ejecuta `update.py` y publica la página. No hay que tocar nada.

## De dónde salen los datos
Todo viene de **football-data.co.uk** (gratis, sin clave, sin límite de créditos): resultados con tiros, córners y tarjetas de la temporada actual y la anterior, y el calendario próximo con cuotas de varias casas (Pinnacle, media del mercado, mejor cuota y Bet365).
22 divisiones de 11 países: LaLiga y LaLiga 2; Premier, Championship, League One, League Two y National League; las 4 divisiones escocesas; Bundesliga y 2. Bundesliga; Serie A y Serie B; Ligue 1 y Ligue 2; Eredivisie; Bélgica; Primeira Liga; Süper Lig y Grecia. Si la web publica una división nueva en `fixtures.csv`, se añade sola.

## Cómo funciona el modelo
1. **Ratings de ataque y defensa por equipo** (modelo de Poisson tipo Dixon-Coles): se ajustan con todos los partidos de la liga, dando más peso a los recientes (la importancia de un partido cae a la mitad cada 110 días) y regularizando hacia la media de la liga cuando hay pocos datos.
2. **Goles + calidad de ocasiones**: el 35 % del rating sale de los tiros a puerta (más estables que los goles).
3. **Ventaja de local y corrección de marcadores bajos** por liga. Mismo ajuste para córners y tarjetas amarillas.
4. **Mercado**: se mezcla el modelo con las cuotas de Pinnacle/mercado (sin margen). El peso de cada parte se elige **por liga** con una validación fuera de muestra (se ajusta el modelo solo con partidos anteriores a cada partido de prueba y se mide el error). Esa validación se ve en la pestaña «Partidos».
5. A partir de las probabilidades de marcador salen ~65 apuestas por partido: 1X2, doble oportunidad, empate no apuesta, hándicap asiático (incluida la línea real de las casas), goles totales, goles por equipo, ambos marcan, ganar sin encajar, combinadas, 1ª parte, córners y tarjetas.
6. Se clasifican por **cuota real** (la mejor del mercado cuando existe) en tranquilas (≈1.15–1.55), medias (1.65–3.00) y arriesgadas (>3.00), y se marca si **merece la pena** (valor esperado = probabilidad × cuota − 1).
7. El historial **se corrige solo** cuando llegan los resultados, y calcula tu beneficio y ROI.
8. **Seguimiento real (pestaña «Modelo»)**: cada vez que aparece un partido nuevo, `update.py` apunta lo que predice y las cuotas de ese momento (se guarda en `data/data.json`, no lo borres). Cuando se juega, lo corrige y calcula error del modelo frente al mercado, calibración y el ROI de las apuestas de valor simuladas. Es la forma honesta de saber si de verdad funciona: sin mirar el futuro.
9. **CLV** (Closing Line Value): en el historial, cada pick con cuota real se compara con la cuota de cierre de Pinnacle sin margen. Un CLV medio positivo mantenido es la mejor señal de que apuestas con ventaja.
10. **Contexto** en cada partido: días de descanso (⚠ si ≤3), rendimiento en casa/fuera, últimos duelos directos, minutos de validación del modelo.
11. **Herramientas**: búsqueda por equipo, orden por probabilidad/valor/cuota, filtros «solo cuota real» y «solo con valor», fracción de Kelly (⅛, ¼, ½), copia de seguridad del historial (JSON/CSV) y aviso si los datos tienen más de 14 h.
12. **Instalable en el móvil**: abre la página en Chrome → menú → «Añadir a pantalla de inicio».

## Instalación (una sola vez)
Necesitas `git` y `gh` (con `gh auth login` hecho). Desde esta carpeta:
```
git init -b main
git add .
git commit -m "Pronosticador"
gh repo create pronosticador --public --source=. --push
gh api -X POST repos/$(gh api user -q .login)/pronosticador/pages -f build_type=workflow
gh workflow run update.yml
gh run watch
```
Tu página: `https://TU_USUARIO.github.io/pronosticador/`

## Probar en local
```
python3 test_update.py
python3 update.py
python3 -m http.server 8000
```
Abre http://localhost:8000

## Límites que debes conocer
- **Las cuotas no son en directo.** `fixtures.csv` de football-data.co.uk se actualiza un par de veces por semana, así que las cuotas pueden tener horas o días. Antes de apostar, comprueba la cuota real en tu casa; la página te dice a partir de qué cuota compensa.
- Solo hay cuotas reales para 1X2, más/menos 2.5 y hándicap asiático. En el resto de mercados se muestra la cuota justa y la cuota mínima para que tenga valor.
- El modelo no conoce bajas, alineaciones, árbitros ni motivación. Revisa las noticias del partido.
- Con pocos partidos jugados (inicio de temporada, ascendidos) la confianza baja (★).
- Un modelo bien hecho no gana siempre: el margen de las casas es del 3-6 %. Lo realista es descartar muchas apuestas y apostar solo cuando hay valor.

## Ligas
Las ligas se descubren solas a partir de `fixtures.csv`: solo se procesan las que tienen partidos próximos. Para quitar alguna, bórrala de `LEAGUE_INFO` en `update.py` (o añade un `continue`); en la página puedes filtrar por liga, por «primeras divisiones» o por «segundas divisiones y ligas menores» (donde suele haber más errores de cuota).

**Ligas que no se pueden añadir con esta fuente:** Brasil, Argentina, MLS, México, Japón, China, países nórdicos, Suiza, Austria, Polonia, Rusia, Irlanda y Rumanía. football-data.co.uk solo publica sus resultados pasados, sin calendario próximo, así que no habría partidos sobre los que dar picks. Para ellas haría falta otra fuente de calendario (por ejemplo la API gratuita de API-Football, con límite de 100 peticiones al día).

## Si algo falla
`gh run list` y `gh run view --log-failed`. Los avisos por liga salen también en la página (⚠). Si una liga da error, el resto sigue funcionando.

## Aviso
Son estimaciones, no certezas. Juega solo lo que puedas permitirte perder; +18. Ayuda: jugarbien.es / 900 200 225.
