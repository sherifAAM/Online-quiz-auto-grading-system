"""Generates database/schema.sql (MySQL dialect) and database/seed.sql. Run from src/: python -m database.export_sql"""
import os, re, sqlite3, tempfile
tmp = os.path.join(tempfile.mkdtemp(), "t.db")
os.environ["DATABASE_URL"] = "sqlite:///" + tmp
from sqlalchemy.schema import CreateTable
from sqlalchemy.dialects import mysql
from app import create_app
from models import db as DB
from database.seed import seed

app = create_app()
here = os.path.dirname(__file__)
with app.app_context():
    DB.create_all(); seed()
    ddl = "".join(str(CreateTable(t).compile(dialect=mysql.dialect())).strip() + ";\n\n" for t in DB.metadata.sorted_tables)
open(os.path.join(here, "schema.sql"), "w").write("-- OQAS schema (MySQL 8). Generated from src/models.\n\n" + ddl)
ins = [re.sub(r'INSERT INTO "(\w+)"', r"INSERT INTO \1", l) for l in sqlite3.connect(tmp).iterdump() if l.startswith("INSERT")]
open(os.path.join(here, "seed.sql"), "w").write("SET FOREIGN_KEY_CHECKS=0;\n" + "\n".join(ins) + "\nSET FOREIGN_KEY_CHECKS=1;\n")
