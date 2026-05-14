# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Overview

This is an MCP (Model Context Protocol) server and HTTP API for development tooling. It provides two primary functions:

1. **Rules Management**: Load and merge project coding guidelines from on-disk Markdown files for different agent types (planner, coder, reviewer, test-writer).
2. **PR Review Tools**: Azure DevOps PR operations (diffs, comments, approvals).

## Development Commands

### Setup

```bash
# Configure Poetry to create .venv in project
poetry config virtualenvs.in-project true

# Install dependencies
poetry install
```

### Running Servers

**IMPORTANT**: The application runs BOTH MCP and REST API servers concurrently via `main.py`.

```bash
# Run both servers concurrently (recommended)
poetry run python main.py

# MCP Server: port 8000
# REST API Server: port 8080

# View API documentation
# http://localhost:8080/docs
```

For development/testing, individual servers can be run:

```bash
# Run only MCP server (port 8000)
poetry run python mcp_server.py

# Run only HTTP API server (port 8080)
poetry run python http_server.py
```

### Testing

```bash
# Test rules service directly
poetry run python -c "
from services import RulesService
rules_service = RulesService()
print(rules_service.load_rules('coder')[:100])
"

# Test HTTP endpoints (server must be running)
curl http://localhost:8080/health
curl -X POST http://localhost:8080/api/load_rules \
  -H "Content-Type: application/json" \
  -d '{"agent_type":"coder"}'
```

### Type Checking

```bash
poetry run mypy .
```

## Architecture

### Concurrent Server Architecture

The application runs **both MCP and REST API servers concurrently** using multiprocessing:

- **Entry Point**: `main.py` spawns two processes
  - MCP Server process (port 8000)
  - REST API Server process (port 8080)
- Both servers share the same service layer implementation
- Graceful shutdown handling with signal handlers

### Three-Layer Design

The codebase follows a three-layer architecture to enable dual server interfaces (MCP + HTTP):

1. **Tools Layer** (`tools/`): Core functionality implementations
   - `tools/rules/rules_manager.py`: Rule file merging logic
   - `tools/pr_reviewer/reviewer.py`: PR review operations

2. **Service Layer** (`services/`): Business logic facade
   - `services/rules_service.py`: Rules loading/merging
   - `services/comment_service.py`: Comment formatting with emoji prefixes
   - `services/signature_service.py`: Method signature utilities
   - Services act as a facade to avoid code duplication between servers

3. **Server Layer**: Protocol-specific interfaces
   - `main.py`: Unified entry point running both servers concurrently
   - `mcp_server.py`: FastMCP server exposing tools/prompts
   - `http_server.py`: FastAPI REST API with same functionality

### Common Utilities (`common/`)

Shared utilities used across all layers:

- `azure_client.py`: Azure DevOps SDK client with DefaultAzureCredential
- `azure_pr_diff.py`: PR diff operations (separated for maintainability)
- `file_utils.py`: File operations
- `logger.py`: Logging setup and LoggerMixin

### Rules Directory Structure

Rules are organized by framework and category:

```
rules/
└── spring/
    ├── architecture/  # High-level design patterns
    ├── coder/         # Coder-specific guidelines
    ├── core/          # Fundamental principles
    ├── implementation/# Implementation details
    ├── reviewer/      # Review-specific rules
    ├── style/         # Code style guidelines
    └── testing/       # Testing standards
```

Rules are merged dynamically based on agent type:
- **planner**: core, architecture, style
- **coder**: core, architecture, style, implementation, coder, testing
- **reviewer**: core, architecture, style, review, reviewer
- **test-writer**: core, architecture, style, testing

## Azure DevOps Integration

### Authentication

The Azure client uses `DefaultAzureCredential` which tries authentication methods in order:
1. Environment variables (AZURE_CLIENT_ID, AZURE_TENANT_ID, AZURE_CLIENT_SECRET)
2. Workload Identity (Kubernetes, GitHub Actions OIDC)
3. Managed Identity (Azure VMs, App Service, Container Instances)
4. Azure CLI (`az login`)
5. Visual Studio Code
6. Azure PowerShell
7. Interactive browser (optional)

### PR Operations

- PR diffs use unified diff format with 10 lines of context (instead of default 3)
- Line numbers are included in diff output for easier navigation
- Comment operations require `changeTrackingId` from file metadata
- The bot only replies to threads it created (enforced in `reply_to_pr_thread`)

### Key Implementation Details

- **Iteration Tracking**: PR comments are tied to specific iterations. Use `get_pr_file_diff_at_iteration` to check if comments from earlier iterations are still valid.
- **File Paths**: Must start with `/` for Azure DevOps API
- **Change Tracking IDs**: Required when adding comments - obtained from `get_pr_files` or `get_pr_file_diff`
- **Approval Votes**: Maps string votes to numeric values (approve=10, approve-with-suggestions=5, wait-for-author=-5, reject=-10, reset=0)

## Environment Variables

- `LOG_LEVEL`: Logging level (default: INFO)
- `MCP_SERVER_PORT`: MCP server port (default: 8000)
- `HTTP_API_PORT`: HTTP API server port (default: 8080)
- `AZURE_CLIENT_ID`: Azure service principal client ID (for authentication)
- `AZURE_TENANT_ID`: Azure tenant ID (for authentication)
- `AZURE_CLIENT_SECRET`: Azure service principal secret (for authentication)

## Coding Standards

### __init__.py Pattern

**ALL** `__init__.py` files must:
Import all public classes/functions from the package

This enables clean imports throughout the codebase:

```python
# Good: Clean import enabled by __init__.py
from services import RulesService, CommentService

# Bad: Direct module imports (avoid)
from services.rules_service import RulesService
```

Example `__init__.py`:
```python
from .rules_service import RulesService
from .comment_service import CommentService
```

### Type Hints

- **Required** on all function signatures (parameters and return types)
- Use `typing` module for complex types (`Optional`, `Union`, `List`, `Dict`, etc.)
- Use `from __future__ import annotations` for forward references if needed
- Run `mypy` to verify type correctness

## Important Patterns

### Service Layer Pattern

When adding new functionality:
1. Implement core logic in `tools/`
2. Create service wrapper in `services/`
3. Add to `services/__init__.py` with `__all__` export
4. Expose via both `mcp_server.py` and `http_server.py`

This ensures both interfaces stay in sync without code duplication.

### Error Handling

- Use `AzureDevOpsError` for Azure API failures
- Services should raise `ValueError` for validation errors
- Use `FileNotFoundError` for missing resources
- HTTP endpoints catch exceptions and return appropriate status codes

### Diff Context

PR diffs use `n=10` context lines to show class annotations, method signatures, and surrounding context. This is critical for understanding changes in Spring applications where annotations significantly affect behavior.

## Running in Production

Intended to be deployed to Kubernetes (manifests are not bundled — bring your own):

- Uses Azure Workload Identity (or any `DefaultAzureCredential` source) for authentication; no secrets in code.
- Runs both servers concurrently via `main.py`.
