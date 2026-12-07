# VERIFY de un PR (el número y el head van en la nota del prompt)

Cómo se verifica en este repo: `cb l runbooks/verify` (qué suites corren por área y qué evidencia se pide).
Verifica el head ACTUAL del PR con la CI terminada; si no lo está, `espera-ci <pr> --sha <head> --al-despertar "verificar"` y FIN-SESIÓN. Eres independiente: no escribiste este PR.
Publica un comentario cuya primera línea sea `VERIFY APPROVED <sha>`, `VERIFY CHANGES <sha>` o `VERIFY BLOCKED <sha>`. Debajo van `verifier: <tu nombre de sesión>` y la evidencia: comando, log o captura. El vigía lee solo esa primera línea.
Si el PR toca interfaz, la evidencia es una captura o un video del head, no un log.
Entrega (≤8 líneas): veredicto, head, evidencia clave. FIN-SESIÓN.
