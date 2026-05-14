#!/usr/bin/env python

import logging
import multiprocessing
import os
import signal
import sys
from typing import NoReturn

import uvicorn

from common import setup_logging
from servers import mcp, app

setup_logging(level=os.getenv("LOG_LEVEL", "INFO"))
logger = logging.getLogger(__name__)


def run_mcp_server() -> None:
    logger.info(f"Starting MCP server on...")
    logger.info("MCP Tools available:")
    logger.info("  - load_rules, get_rule_group")
    logger.info("  - plan_enhanced (prompt)")
    logger.info("  - get_pr_details, get_pr_diff, get_pr_files")
    logger.info("  - get_pr_file_diff, get_pr_file_diff_at_iteration")
    logger.info("  - add_pr_comment, set_pr_approval")
    logger.info("  - get_pr_comments, reply_to_pr_thread")

    mcp.run(transport="streamable-http")


def run_http_server() -> None:
    port = int(os.getenv("HTTP_API_PORT", "8080"))

    logger.info(f"Starting REST API server on port {port}...")
    logger.info("REST API endpoints available at:")
    logger.info("  - GET  /health")
    logger.info("  - POST /api/load_rules")
    logger.info("  - POST /api/get_rule_group")
    logger.info("  - POST /api/get_pr_details")
    logger.info("  - POST /api/get_pr_diff")
    logger.info("  - POST /api/get_pr_files")
    logger.info("  - POST /api/get_pr_file_diff")
    logger.info("  - POST /api/get_pr_file_diff_at_iteration")
    logger.info("  - POST /api/add_pr_comment")
    logger.info("  - POST /api/set_pr_approval")
    logger.info("  - POST /api/get_pr_comments")
    logger.info("  - POST /api/reply_to_pr_thread")

    uvicorn.run(
        app,
        host="0.0.0.0",
        port=port,
        limit_concurrency=200,
        backlog=500,
        timeout_keep_alive=30,
        timeout_graceful_shutdown=10
    )


def signal_handler(signum: int, frame) -> NoReturn:
    logger.info(f"Received signal {signum}, shutting down...")
    sys.exit(0)


def main() -> None:
    logger.info("=" * 60)
    logger.info("Starting RIXO Dev MCP - Unified Server")
    logger.info("=" * 60)

    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    mcp_process = multiprocessing.Process(target=run_mcp_server, name="MCP-Server")
    http_process = multiprocessing.Process(target=run_http_server, name="HTTP-Server")

    try:
        mcp_process.start()
        http_process.start()

        logger.info("Both servers started successfully!")
        logger.info(f"  - MCP Server PID: {mcp_process.pid}")
        logger.info(f"  - REST API Server PID: {http_process.pid}")
        logger.info("=" * 60)

        mcp_process.join()
        http_process.join()

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
    except Exception as e:
        logger.error(f"Error running servers: {e}")
    finally:
        if mcp_process.is_alive():
            logger.info("Terminating MCP server...")
            mcp_process.terminate()
            mcp_process.join(timeout=5)

        if http_process.is_alive():
            logger.info("Terminating REST API server...")
            http_process.terminate()
            http_process.join(timeout=5)

        logger.info("Shutdown complete")


if __name__ == "__main__":
    multiprocessing.set_start_method("spawn", force=True)
    main()