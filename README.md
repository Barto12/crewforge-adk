# CrewForge — Equipo de Desarrollo Multi-Agente con Google ADK

> Created by **[DevNexAI.com](https://DevNexAI.com)** · By **Nazir Rosas**

Proyecto multi-agente construido con **Google Agent Development Kit (`google-adk`)** que simula un equipo completo de desarrollo de software capaz de analizar requisitos, diseñar arquitectura, escribir código real en `workspace_output/` y ejecutar pruebas.

## Jerarquía del Equipo (8 Agentes)

```text
engineering_manager (root_agent)
├── business_analyst          -> Historias de usuario y criterios en docs/requirements.md
└── tech_lead                 -> Arquitectura en docs/architecture.md y Code Review
    ├── senior_dev_1          -> Core, lógica de negocio y persistencia
    ├── senior_dev_2          -> APIs, interfaces (CLI/Web), integraciones y seguridad
    ├── junior_dev_1          -> Módulos acotados, helpers y correcciones puntuales
    ├── junior_dev_2          -> Pruebas unitarias/integración y README del proyecto
    └── devops_engineer       -> Docker, docker-compose, CI/CD (GitHub Actions) y despliegue
```

## Herramientas Incluidas

Todas las herramientas operan de forma aislada dentro de `workspace_output/` para no modificar el código del propio equipo:

- **Archivos:** `list_files`, `read_file`, `write_file`, `replace_in_file`, `delete_file`
- **Ejecución:** `run_command` (para correr `pytest`, `unittest`, linters, etc.)
- **Tablero Kanban:** `create_task`, `update_task`, `list_tasks` (persistido en `workspace_output/.team_board.json`)

## Configuración

1. Instala las dependencias:
   ```powershell
   uv sync
   ```
2. Crea tu archivo `.env` a partir de `.env.example`:
   ```powershell
   Copy-Item .env.example .env
   ```
3. Abre `.env` y coloca tu API key de Google AI Studio en `GOOGLE_API_KEY`.

## Cómo Ejecutarlo

### Opción 1: Interfaz Web personalizada (CrewForge)
```powershell
uv run python -m web_ui.server
```
Abre `http://127.0.0.1:8080` para usar el estudio visual con el panel de los 8 agentes en vivo, chat con streaming, tablero Kanban y explorador/visor de archivos de `workspace_output/`.

### Opción 2: Interfaz Web oficial de Google ADK
```powershell
uv run adk web
```
Abre la URL local que muestre la terminal (normalmente `http://localhost:8000`) y selecciona el agente **`dev_team`**.

### Opción 3: Consola (CLI)
```powershell
uv run adk run dev_team
```

## Ejemplo de Prompt para Probarlo

> "Necesito una aplicación CLI en Python para gestionar gastos personales con categorías, resumen mensual en tabla y exportación a CSV, con pruebas unitarias en pytest."

## Despliegue en Google Cloud Run

El proyecto incluye `Dockerfile` (multi-stage con `uv` y usuario no-root) listo para **Google Cloud Run**:

```powershell
gcloud run deploy crewforge `
  --source . `
  --region us-central1 `
  --allow-unauthenticated `
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=FALSE,ADK_MIN_REQUEST_INTERVAL_SEC=0" `
  --set-secrets "GOOGLE_API_KEY=GEMINI_API_KEY:latest"
```

- **BYOK (Bring Your Own Key):** si publicas CrewForge como demo abierta, cada usuario puede pegar su propia `GOOGLE_API_KEY` temporal en el modal **Ajustes** (se envía por cabecera `X-Gemini-Api-Key` sin guardarse en disco).
- **Vertex AI corporativo:** cambia `GOOGLE_GENAI_USE_VERTEXAI=TRUE` y asigna el rol `Vertex AI User` a la Service Account de Cloud Run para operar sin API keys.

