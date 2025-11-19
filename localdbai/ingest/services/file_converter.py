"""File format conversion utilities."""
from __future__ import annotations

import csv
import json
import sqlite3
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import logging

logger = logging.getLogger(__name__)


def csv_to_sqlite(csv_path: Path, db_path: Path, table_name: str | None = None) -> None:
    """Convert CSV file to SQLite database."""
    # Use provided table_name or derive from file path
    if table_name is None or table_name.strip() == '':
        table_name = csv_path.stem.replace('-', '_').replace(' ', '_').replace('.', '_')
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            rows = list(reader)
            
            if not rows:
                logger.warning(f"CSV file {csv_path} is empty")
                return
            
            # Get column names
            columns = list(rows[0].keys())
            
            # Create table
            col_defs = [f'"{col}" TEXT' for col in columns]
            col_def_str = ', '.join(col_defs)
            create_sql = f'CREATE TABLE "{table_name}" ({col_def_str})'
            cursor.execute(create_sql)
            
            # Insert data
            placeholders = ', '.join(['?' for _ in columns])
            col_names = ', '.join([f'"{col}"' for col in columns])
            insert_sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
            
            for row in rows:
                values = [row.get(col) for col in columns]
                cursor.execute(insert_sql, values)
            
            conn.commit()
            logger.info(f"Successfully created table '{table_name}' from CSV {csv_path.name}")
    finally:
        conn.close()


def json_to_sqlite(json_path: Path, db_path: Path, table_name: str | None = None) -> None:
    """Convert JSON file to SQLite database."""
    # Use provided table_name or derive from file path
    if table_name is None or table_name.strip() == '':
        table_name = json_path.stem.replace('-', '_').replace(' ', '_').replace('.', '_')
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    # Handle both list and dict formats
    if isinstance(data, dict):
        data = [data]
    elif not isinstance(data, list):
        raise ValueError("JSON must be an object or array of objects")
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        if not data:
            logger.warning(f"JSON file {json_path} contains no data")
            return
        
        # Get all unique keys
        all_keys = set()
        for item in data:
            if isinstance(item, dict):
                all_keys.update(item.keys())
        
        columns = sorted(list(all_keys))
        
        # Create table
        col_defs = [f'"{col}" TEXT' for col in columns]
        col_def_str = ', '.join(col_defs)
        create_sql = f'CREATE TABLE "{table_name}" ({col_def_str})'
        cursor.execute(create_sql)
        
        # Insert data
        placeholders = ', '.join(['?' for _ in columns])
        col_names = ', '.join([f'"{col}"' for col in columns])
        insert_sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
        
        for item in data:
            if isinstance(item, dict):
                values = [str(item.get(col, '')) if item.get(col) is not None else None for col in columns]
                cursor.execute(insert_sql, values)
        
        conn.commit()
        logger.info(f"Successfully created table '{table_name}' from JSON {json_path.name}")
    finally:
        conn.close()


def xml_to_sqlite(xml_path: Path, db_path: Path, table_name: str | None = None) -> None:
    """Convert XML file to SQLite database."""
    # Use provided table_name or derive from file path
    if table_name is None or table_name.strip() == '':
        table_name = xml_path.stem.replace('-', '_').replace(' ', '_').replace('.', '_')
    
    tree = ET.parse(xml_path)
    root = tree.getroot()
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Find all element rows (assumes repeating elements under root)
        rows = list(root)
        if not rows:
            # Try to find nested elements
            for elem in root.iter():
                if len(list(elem)):
                    rows = list(elem)
                    break
        
        if not rows:
            logger.warning(f"XML file {xml_path} contains no recordable data")
            return
        
        # Extract all unique tags/attributes
        columns = set()
        for row in rows:
            for child in row:
                columns.add(child.tag)
            for attr in row.attrib:
                columns.add(f"@{attr}")
        
        columns = sorted(list(columns))
        
        # Create table
        col_defs = [f'"{col}" TEXT' for col in columns]
        col_def_str = ', '.join(col_defs)
        create_sql = f'CREATE TABLE "{table_name}" ({col_def_str})'
        cursor.execute(create_sql)
        
        # Insert data
        placeholders = ', '.join(['?' for _ in columns])
        col_names = ', '.join([f'"{col}"' for col in columns])
        insert_sql = f'INSERT INTO "{table_name}" ({col_names}) VALUES ({placeholders})'
        
        for row in rows:
            values = []
            for col in columns:
                if col.startswith('@'):
                    values.append(row.attrib.get(col[1:]))
                else:
                    elem = row.find(col)
                    values.append(elem.text if elem is not None else None)
            
            cursor.execute(insert_sql, values)
        
        conn.commit()
        logger.info(f"Successfully created table '{table_name}' from XML {xml_path.name}")
    finally:
        conn.close()


def sql_to_sqlite(sql_path: Path, db_path: Path) -> None:
    """Execute SQL file to create tables in SQLite database."""
    with open(sql_path, 'r', encoding='utf-8') as f:
        sql_script = f.read()
    
    conn = sqlite3.connect(db_path)
    cursor = conn.cursor()
    
    try:
        # Split by semicolon and execute each statement
        statements = sql_script.split(';')
        executed_count = 0
        failed_statements = []
        
        for idx, statement in enumerate(statements):
            statement = statement.strip()
            if not statement:
                continue
            
            try:
                cursor.execute(statement)
                executed_count += 1
            except sqlite3.Error as e:
                # Log the error but continue with other statements
                error_msg = f"Statement {idx + 1}: {str(e)}"
                logger.warning(f"SQL execution error in {sql_path.name}: {error_msg}")
                failed_statements.append(error_msg)
                # Don't fail completely, just skip this statement
                continue
        
        conn.commit()
        
        if failed_statements:
            logger.warning(
                f"Executed {executed_count} statements from {sql_path.name}, "
                f"but {len(failed_statements)} failed"
            )
        else:
            logger.info(f"Successfully executed {executed_count} statements from {sql_path.name}")
            
    except Exception as e:
        logger.error(f"Critical error executing SQL file {sql_path.name}: {str(e)}")
        raise
    finally:
        conn.close()

