#!/usr/bin/env python3
"""
Apply Alembic migrations.
This script is used by Docker container startup.
"""
import sys
from pathlib import Path

# Add /app to path
sys.path.insert(0, "/app")

from alembic import command
from alembic.config import Config

from src.shared.log_config import get_logger

logger = get_logger(__name__)

def main():
    # Get the alembic.ini path
    alembic_ini = Path(__file__).parent / "alembic.ini"

    # Create Alembic config
    alembic_cfg = Config(str(alembic_ini))

    logger.info("Applying migrations...")
    logger.info(f"Config file: {alembic_ini}")

    try:
        # Apply all pending migrations
        command.upgrade(alembic_cfg, "head")
        logger.info("✓ Migrations applied successfully")
        return 0
    except Exception as e:
        logger.error(f"✗ Error applying migrations: {e}", exc_info=True)
        return 1

if __name__ == "__main__":
    sys.exit(main())
