# Cloud Execution Engine — CEE-03
Prueba de ejecución no interactiva mediante GitHub Actions. Solo contiene código; la imagen de café se obtiene del catálogo público de scikit-image en el runner. No incluye archivos del usuario, tokens, acceso a Drive ni datos privados.

## Uso
El push de los archivos de prueba activa una ejecución; también se permite Actions → CEE-03 VTracer benchmark → Run workflow. No hay cron. Máximo 10 minutos por job, retención de artefactos 3 días. Usa un ejecutor Linux estándar en este repositorio público.

## Resultado
El artifact cee-vie-report contiene report.json, fuente, referencia, SVG y PNG por perfil. El informe distingue éxito técnico de calidad visual (SSIM >= 0.90 es umbral experimental). El conector GitHub permite recuperar runs, logs y artifacts si está autorizado. No hay servicio HTTP ni ejecución arbitraria. El código usa las tres configuraciones del ensayo Colab exitoso; comparación estricta exige misma fuente, versión, referencia y dimensiones. La fuente se genera de nuevo y su hash puede diferir por codificación PNG.

## Estado
Prueba inicial; consultar Actions y los informes antes de declarar validada la ejecución. El presupuesto de cuenta no se modifica desde este proyecto. No cargar obras privadas a un repo público. Para trabajos privados se definirá una transferencia de entradas autenticada y límites de recursos en una fase posterior.
