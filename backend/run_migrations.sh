#!/bin/bash

# Run database migrations
alembic upgrade head

# Initialize the database with sample data
python -m app.db.init_db_script 