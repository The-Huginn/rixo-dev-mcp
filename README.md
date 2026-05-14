# RIXO Development MCP

MCP (Model Context Protocol) server and HTTP API for development tooling.

Developed in cooperation with [Rixo](https://www.rixo.cz).

## Features

- **Rules Management**: Load and merge project coding guidelines from
  on-disk Markdown files for different agent types (planner, coder,
  reviewer, test-writer).
- **PR Review Tools**: Azure DevOps PR diff, comments, and approval
  management.
- **Service Layer**: Centralized business logic shared between MCP and HTTP
  servers.

## Project Structure

```
.
├── common/              # Shared utilities (logging, file utils, Azure client)
├── services/            # Business logic layer
│   ├── rules_service.py
│   └── comment_service.py
├── tools/               # Tool implementations
│   ├── pr_reviewer/     # PR review functionality
│   └── rules/           # Rule merging functionality
├── rules/               # On-disk Markdown rule library (placeholder content — see below)
│   └── spring/          # Per-framework subdirectory
├── mcp_server.py        # MCP server
├── http_server.py       # HTTP API server
└── docker-compose.yml   # Docker orchestration
```

## Installation

### Local Development

```bash
# Configure Poetry to create .venv in project
poetry config virtualenvs.in-project true

# Install dependencies
poetry install
```

### Docker

```bash
# Build and start services
docker-compose up -d

# View logs
docker-compose logs -f

# Stop services
docker-compose down
```

## Usage

### MCP Server

```bash
poetry run python mcp_server.py
# Starts on port 8000 (configurable via MCP_SERVER_PORT)
```

### HTTP API Server

```bash
poetry run python http_server.py
# Starts on port 8080 (configurable via HTTP_API_PORT)
```

**API Documentation**: http://localhost:8080/docs

### Available Tools

#### Rules Management

- `load_rules(agent_type)` — Load merged rules for a specific agent
  (`planner`, `coder`, `reviewer`, `test-writer`, or `all`).
- `get_rule_group(group, framework="spring")` — Return the raw Markdown for
  a single rule group as a `{filename: content}` map.

#### PR Review

- `get_pr_details(pr_url)` — Get PR metadata
- `get_pr_diff(pr_url)` — Get complete PR diff
- `get_pr_files(pr_url)` — List changed files
- `get_pr_file_diff(pr_url, file_path)` — Get specific file diff
- `get_pr_file_diff_at_iteration(pr_url, file_path, iteration)` — Get file diff at iteration
- `add_pr_comment(pr_url, file_path, line_start, comment, change_tracking_id)` — Add inline comment
- `set_pr_approval(pr_url, vote)` — Set PR approval vote
- `get_pr_comments(pr_url)` — Get unresolved comments
- `reply_to_pr_thread(pr_url, thread_id, comment, resolve)` — Reply to comment thread

## Configuration

Deployment-specific details (internal hostnames, secrets, real coding
guidelines) are kept out of the repository and must be supplied via
environment variables or by editing the indicated placeholders.

### Environment variables

The table below reflects env vars consumed by the application code
(verified by grepping the sources).

| Variable               | Default | Purpose                                                |
| ---------------------- | ------- | ------------------------------------------------------ |
| `LOG_LEVEL`            | `INFO`  | Log level for both servers.                            |
| `HTTP_API_PORT`        | `8080`  | Port for the FastAPI HTTP API server.                  |
| `MCP_SERVER_PORT`      | `8000`  | Port for the FastMCP server.                           |
| `AZURE_CLIENT_ID`      | —       | Azure service-principal client ID (or use Workload / Managed Identity). |
| `AZURE_TENANT_ID`      | —       | Azure AD tenant ID.                                    |
| `AZURE_CLIENT_SECRET`  | —       | Service-principal secret.                              |

Azure DevOps authentication uses `DefaultAzureCredential`, so any of its
standard sources work (env vars, Workload Identity, Managed Identity,
`az login`, …).

### Rule library (the `rules/` directory)

The `rules/` tree mirrors the layout
`rules/{framework}/{group}/{rule_name}.md`. The bundled `RulesService`
loads, merges and serves these Markdown files based on the requesting
agent's declared rule groups.

**The 30 rule files bundled here are placeholders.** They preserve the
expected directory layout and file naming so the loader works out of the
box, but the body of each file is a stub comment. Drop your team's real
coding-standard text into each file (or rename / add groups as needed) —
the format is free-form Markdown.

### What you need to supply

- **CI / build pipeline**: no pipeline definition or container-registry
  push script is bundled. Wire up your own (GitHub Actions, Azure
  Pipelines, …).
- **Kubernetes manifests**: not bundled either. Deploy however suits your
  environment.
- **Real coding-standard content** in `rules/spring/**/*.md` — see above.

## Testing

### Local Testing

```bash
# Test services
poetry run python -c "
from services import RulesService
rules_service = RulesService()
print(rules_service.load_rules('coder')[:200])
"

# Test HTTP endpoints
curl http://localhost:8080/health
curl -X POST http://localhost:8080/api/load_rules \
  -H "Content-Type: application/json" \
  -d '{"agent_type":"coder"}'
```

## Architecture

### Service Layer

The service layer (`services/`) provides centralized business logic:

- **RulesService**: Merges and loads rules from the on-disk `rules/`
  directory.
- **CommentService**: Formats PR comments with emoji prefixes.

Both `mcp_server.py` and `http_server.py` use these services to avoid
code duplication.

### Rules Directory

Rules are organized by framework and category:

```
rules/
└── spring/
    ├── architecture/
    ├── coder/
    ├── core/
    ├── implementation/
    ├── reviewer/
    ├── style/
    └── testing/
```
