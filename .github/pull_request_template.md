## Qué cambia y por qué

<!-- Una o dos frases. Si arregla un issue: «Arregla #123». -->

## Cómo lo has probado

- [ ] `python -m pytest` pasa
- [ ] `python -m ruff check .` pasa
- [ ] Lo he probado en la app (si toca la interfaz: captura antes/después)

## Comprobaciones

- [ ] Textos nuevos con `tr()` y traducidos (ca y en) · web con `scripts/generar_idiomas.py`
- [ ] Apuntado en `CHANGELOG.md` (*[Sin publicar]*), si se nota al usarlo
- [ ] Sin red nueva, sin telemetría y sin guardar imágenes de la cámara
- [ ] Si cambia una dependencia: `requirements-build.lock` regenerado
