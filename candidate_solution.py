# candidate_solution.py
import sqlite3
import os
from fastapi import FastAPI, HTTPException
from typing import List, Optional
import uvicorn

# --- Constants ---
DB_NAME = "pokemon_assessment.db"


# --- Database Connection ---
def connect_db() -> Optional[sqlite3.Connection]:
    """
    Task 1: Connect to the SQLite database.
    Implement the connection logic and return the connection object.
    Return None if connection fails.
    """
    if not os.path.exists(DB_NAME):
        print(f"Error: Database file '{DB_NAME}' not found.")
        return None

    connection = None
    try:
        # --- Implement Here ---
        connection = sqlite3.connect(DB_NAME)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        return connection
        # --- End Implementation ---
    except sqlite3.Error as e:
        print(f"Database connection error: {e}")
        return None

    return connection


# --- Data Cleaning ---
def clean_database(conn: sqlite3.Connection):
    """
    Task 2: Clean up the database using the provided connection object.
    Implement logic to:
    - Remove duplicate entries in tables (pokemon, types, abilities, trainers).
      Choose a consistent strategy (e.g., keep the first encountered/lowest ID).
    - Correct known misspellings (e.g., 'Pikuchu' -> 'Pikachu', 'gras' -> 'Grass', etc.).
    - Standardize casing (e.g., 'fire' -> 'Fire' or all lowercase for names/types/abilities).
    """
    if not conn:
        print("Error: Invalid database connection provided for cleaning.")
        return

    cursor = conn.cursor()
    print("Starting database cleaning...")

    try:
                # --- Implement Here ---
        # 1) Standardize casing to Title Case across all four tables
        for table in ("types", "abilities", "trainers", "pokemon"):
            cursor.execute(f"SELECT id, name FROM {table}")
            for row in cursor.fetchall():
                _id = row["id"]
                name = (row["name"] or "").strip()
                # Title-case words; preserve basic spacing
                new_name = " ".join(w.capitalize() for w in name.split())
                if new_name and new_name != name:
                    cursor.execute(f"UPDATE {table} SET name=? WHERE id=?", (new_name, _id))

        # 2) Fix known misspellings / normalizations
        fixes = [
            ("types",    "gras",        "Grass"),
            ("types",    "poision",     "Poison"),
            ("pokemon",  "pikuchu",     "Pikachu"),
            ("pokemon",  "charmanderr", "Charmander"),
            ("pokemon",  "bulbasuar",   "Bulbasaur"),
            ("abilities","static",      "Static"),
        ]
        for table, bad, good in fixes:
            cursor.execute(f"UPDATE {table} SET name=? WHERE LOWER(name)=LOWER(?)", (good, bad))

        # 3) Remove placeholder / junk rows, fixing FKs first
        cursor.execute("SELECT id FROM types WHERE TRIM(LOWER(name)) IN ('', '---', '???')")
        bad_type_ids = [r[0] for r in cursor.fetchall()]
        if bad_type_ids:
            for tid in bad_type_ids:
                cursor.execute("UPDATE pokemon SET type1_id=NULL WHERE type1_id=?", (tid,))
                cursor.execute("UPDATE pokemon SET type2_id=NULL WHERE type2_id=?", (tid,))
            cursor.executemany("DELETE FROM types WHERE id=?", [(tid,) for tid in bad_type_ids])

        # Abilities: 'Remove this ability', ''
        cursor.execute("SELECT id FROM abilities WHERE TRIM(LOWER(name)) IN ('remove this ability', '')")
        bad_ability_ids = [r[0] for r in cursor.fetchall()]
        if bad_ability_ids:
            cursor.executemany("DELETE FROM trainer_pokemon_abilities WHERE ability_id=?", [(aid,) for aid in bad_ability_ids])
            cursor.executemany("DELETE FROM abilities WHERE id=?", [(aid,) for aid in bad_ability_ids])

        # 4) Deduplicate by case-insensitive name, keeping the lowest id and
        #    updating all foreign keys to point to the kept row
        def dedupe_table(table: str):
            cursor.execute(f"SELECT id, name FROM {table}")
            rows = cursor.fetchall()
            first_by_key = {}
            dup_map = {}  # dup_id -> keep_id
            for r in rows:
                rid = r["id"]
                key = (r["name"] or "").strip().lower()
                if not key:
                    continue
                if key not in first_by_key:
                    first_by_key[key] = rid
                else:
                    if rid < first_by_key[key]:
                        dup_map[first_by_key[key]] = rid
                        first_by_key[key] = rid
                    else:
                        dup_map[rid] = first_by_key[key]

            # Update FKs for duplicates
            for dup_id, keep_id in dup_map.items():
                if table == "types":
                    cursor.execute("UPDATE pokemon SET type1_id=? WHERE type1_id=?", (keep_id, dup_id))
                    cursor.execute("UPDATE pokemon SET type2_id=? WHERE type2_id=?", (keep_id, dup_id))
                elif table == "abilities":
                    cursor.execute(
                        "UPDATE trainer_pokemon_abilities SET ability_id=? WHERE ability_id=?",
                        (keep_id, dup_id),
                    )
                elif table == "trainers":
                    cursor.execute(
                        "UPDATE trainer_pokemon_abilities SET trainer_id=? WHERE trainer_id=?",
                        (keep_id, dup_id),
                    )
                elif table == "pokemon":
                    cursor.execute(
                        "UPDATE trainer_pokemon_abilities SET pokemon_id=? WHERE pokemon_id=?",
                        (keep_id, dup_id),
                    )

            # Remove dup rows
            if dup_map:
                cursor.executemany(f"DELETE FROM {table} WHERE id=?", [(dup_id,) for dup_id in dup_map.keys()])

        # Run dedupe in a safe order for FKs
        for tbl in ("types", "abilities", "trainers", "pokemon"):
            dedupe_table(tbl)
        # --- End Implementation ---

        conn.commit()
        print("Database cleaning finished and changes committed.")

    except sqlite3.Error as e:
        print(f"An error occurred during database cleaning: {e}")
        conn.rollback()  # Roll back changes on error

# --- FastAPI Application ---
def create_fastapi_app() -> FastAPI:
    """
    FastAPI application instance.
    Define the FastAPI app and include all the required endpoints below.
    """
    print("Creating FastAPI app and defining endpoints...")
    app = FastAPI(title="Pokemon Assessment API")

    # --- Define Endpoints Here ---
    @app.get("/")
    def read_root():
        """
        Task 3: Basic root response message
        Return a simple JSON response object that contains a `message` key with any corresponding value.
        """
        # --- Implement here ---
        return {"message": "Pokemon Assessment API is up"}
        # --- End Implementation ---

    @app.get("/pokemon/ability/{ability_name}", response_model=List[str])
    def get_pokemon_by_ability(ability_name: str):
        """
        Task 4: Retrieve all Pokémon names with a specific ability.
        Query the cleaned database. Handle cases where the ability doesn't exist.
        """
        # --- Implement here ---
        conn = connect_db()
        if not conn:
            raise HTTPException(status_code=500, detail="Database unavailable")

        try:
            cursor = conn.cursor()

            def table_exists(name: str) -> bool:
                cursor.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (name,),
                )
                return cursor.fetchone() is not None

            ability = ability_name.strip()
            names: List[str] = []

            if table_exists("pokemon_abilities"):
                # schema variant A
                query = """
                    SELECT DISTINCT p.name
                    FROM pokemon p
                    JOIN pokemon_abilities pa ON pa.pokemon_id = p.id
                    JOIN abilities a ON a.id = pa.ability_id
                    WHERE LOWER(a.name) = LOWER(?)
                """
                cursor.execute(query, (ability,))
                rows = cursor.fetchall()
                names = [row[0] if not isinstance(row, sqlite3.Row) else row["name"] for row in rows]

            elif table_exists("trainer_pokemon_abilities"):
                # schema variant B
                query = """
                    SELECT DISTINCT p.name
                    FROM pokemon p
                    JOIN trainer_pokemon_abilities tpa ON tpa.pokemon_id = p.id
                    JOIN abilities a ON a.id = tpa.ability_id
                    WHERE LOWER(a.name) = LOWER(?)
                """
                cursor.execute(query, (ability,))
                rows = cursor.fetchall()
                names = [row[0] if not isinstance(row, sqlite3.Row) else row["name"] for row in rows]

            else:
                # No mapping table at all
                raise HTTPException(status_code=500, detail="No ability mapping table found")

            return names
        finally:
            conn.close()
        # --- End Implementation ---

    @app.get("/pokemon/type/{type_name}", response_model=List[str])
    def get_pokemon_by_type(type_name: str):
        """
        Task 5: Retrieve all Pokémon names of a specific type (considers type1 and type2).
        Query the cleaned database. Handle cases where the type doesn't exist.
        """
        # --- Implement here ---
        conn = connect_db()
        if not conn:
            raise HTTPException(status_code=500, detail="Database unavailable")

        try:
            cursor = conn.cursor()
            query = """
                SELECT DISTINCT p.name
                FROM pokemon p
                JOIN types t1 ON t1.id = p.type1_id
                LEFT JOIN types t2 ON t2.id = p.type2_id
                WHERE LOWER(t1.name) = LOWER(?) OR LOWER(t2.name) = LOWER(?)
            """
            t = type_name.strip()
            cursor.execute(query, (t, t))
            rows = cursor.fetchall()
            return [row[0] if not isinstance(row, sqlite3.Row) else row["name"] for row in rows]
        finally:
            conn.close()
        # --- End Implementation ---

    @app.get("/trainers/pokemon/{pokemon_name}", response_model=List[str])
    def get_trainers_by_pokemon(pokemon_name: str):
        """
        Task 6: Retrieve all trainer names who have a specific Pokémon.
        Query the cleaned database. Handle cases where the Pokémon doesn't exist or has no trainer.
        """
        # --- Implement here ---
        conn = connect_db()
        if not conn:
            raise HTTPException(status_code=500, detail="Database unavailable")

        try:
            cursor = conn.cursor()

            def table_exists(name: str) -> bool:
                cursor.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (name,),
                )
                return cursor.fetchone() is not None

            poke = pokemon_name.strip()

            names: List[str] = []

            if table_exists("trainer_pokemon"):
                # variant A: trainers linked to pokemon via trainer_pokemon
                query = """
                    SELECT DISTINCT t.name
                    FROM trainers t
                    JOIN trainer_pokemon tp ON tp.trainer_id = t.id
                    JOIN pokemon p ON p.id = tp.pokemon_id
                    WHERE LOWER(p.name) = LOWER(?)
                """
                cursor.execute(query, (poke,))
                rows = cursor.fetchall()
                names = [row[0] for row in rows]

            elif table_exists("trainer_pokemon_abilities"):
                # variant B: single mapping table that includes trainer_id + pokemon_id (+ ability_id)
                query = """
                    SELECT DISTINCT t.name
                    FROM trainers t
                    JOIN trainer_pokemon_abilities tpa ON tpa.trainer_id = t.id
                    JOIN pokemon p ON p.id = tpa.pokemon_id
                    WHERE LOWER(p.name) = LOWER(?)
                """
                cursor.execute(query, (poke,))
                rows = cursor.fetchall()
                names = [row[0] for row in rows]
            else:
                raise HTTPException(status_code=500, detail="No trainer→pokemon mapping table found")

            # return unique names (already DISTINCT, but keep it tidy)
            return sorted(names)
        finally:
            conn.close()
        # --- End Implementation ---

    @app.get("/abilities/pokemon/{pokemon_name}", response_model=List[str])
    def get_abilities_by_pokemon(pokemon_name: str):
        """
        Task 7: Retrieve all ability names of a specific Pokémon.
        Query the cleaned database. Handle cases where the Pokémon doesn't exist.
        """
        # --- Implement here ---
        conn = connect_db()
        if not conn:
            raise HTTPException(status_code=500, detail="Database unavailable")

        try:
            cursor = conn.cursor()

            def table_exists(name: str) -> bool:
                cursor.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                    (name,),
                )
                return cursor.fetchone() is not None

            poke = pokemon_name.strip()
            abilities: List[str] = []

            if table_exists("pokemon_abilities"):
                # variant A: direct pokemon↔ability table
                query = """
                    SELECT DISTINCT a.name
                    FROM abilities a
                    JOIN pokemon_abilities pa ON pa.ability_id = a.id
                    JOIN pokemon p ON p.id = pa.pokemon_id
                    WHERE LOWER(p.name) = LOWER(?)
                """
                cursor.execute(query, (poke,))
                rows = cursor.fetchall()
                abilities = [row[0] for row in rows]

            elif table_exists("trainer_pokemon_abilities"):
                # variant B: mapping table that includes pokemon_id + ability_id (+ trainer_id)
                query = """
                    SELECT DISTINCT a.name
                    FROM abilities a
                    JOIN trainer_pokemon_abilities tpa ON tpa.ability_id = a.id
                    JOIN pokemon p ON p.id = tpa.pokemon_id
                    WHERE LOWER(p.name) = LOWER(?)
                """
                cursor.execute(query, (poke,))
                rows = cursor.fetchall()
                abilities = [row[0] for row in rows]
            else:
                raise HTTPException(status_code=500, detail="No pokemon→ability mapping table found")

            return sorted(abilities)
        finally:
            conn.close()
        # --- End Implementation ---

    # --- Implement Task 8 here ---
    @app.post("/ingest/pokemon/{pokemon_name}")
    def ingest_pokemon(pokemon_name: str):
        """
        Task 8: Create a new record in trainer_pokemon_abilities by
        fetching data from PokeAPI for the given pokemon_name.
        Returns the new record's ID and summary.
        """
        # Local imports so we don't modify global imports area
        import json
        import random
        import sqlite3
        import urllib.request as urlreq
        import urllib.parse as urlparse
        import urllib.error as urlerr

        def pretty(s: str) -> str:
            # "run-away" -> "Run Away", "water" -> "Water"
            return " ".join(w.capitalize() for w in s.replace("-", " ").split())

        name_in = pokemon_name.strip().lower()
        if not name_in:
            raise HTTPException(status_code=400, detail="pokemon_name is required")

        # --- Fetch from PokeAPI ---
        api_url = f"https://pokeapi.co/api/v2/pokemon/{urlparse.quote(name_in)}"
        try:
            with urlreq.urlopen(api_url, timeout=10) as resp:
                if resp.status != 200:
                    raise HTTPException(status_code=resp.status, detail="PokeAPI error")
                payload = json.load(resp)
        except urlerr.HTTPError as e:
            if e.code == 404:
                raise HTTPException(status_code=404, detail="Pokemon not found in PokeAPI")
            raise HTTPException(status_code=502, detail=f"PokeAPI HTTP error: {e.code}")
        except Exception as e:
            # Surface the error to help you debug env/network problems
            raise HTTPException(status_code=502, detail=f"Failed to reach PokeAPI: {e}")

        # Normalize names
        p_name = pretty(payload.get("name", name_in))
        type_names_raw = [t["type"]["name"] for t in payload.get("types", [])]
        type1_name = pretty(type_names_raw[0]) if len(type_names_raw) > 0 else None
        type2_name = pretty(type_names_raw[1]) if len(type_names_raw) > 1 else None

        # Choose first non-hidden ability; fallback to first ability
        abilities_raw = payload.get("abilities", [])
        chosen = next((ab for ab in abilities_raw if not ab.get("is_hidden")), abilities_raw[0] if abilities_raw else None)
        if not chosen:
            raise HTTPException(status_code=422, detail="No abilities found for this Pokémon in PokeAPI")
        ability_name = pretty(chosen["ability"]["name"])

        # --- Upsert into local DB and create mapping ---
        conn = connect_db()
        if not conn:
            raise HTTPException(status_code=500, detail="Database unavailable")

        try:
            cur = conn.cursor()
            # Enforce FK so you get clear errors if IDs are wrong
            cur.execute("PRAGMA foreign_keys = ON")

            def get_or_create_type(tname):
                if not tname:
                    return None
                cur.execute("SELECT id FROM types WHERE LOWER(name)=LOWER(?)", (tname,))
                row = cur.fetchone()
                if row:
                    return row[0]
                cur.execute("INSERT INTO types (name) VALUES (?)", (tname,))
                return cur.lastrowid

            def get_or_create(row_table, n):
                cur.execute(f"SELECT id FROM {row_table} WHERE LOWER(name)=LOWER(?)", (n,))
                row = cur.fetchone()
                if row:
                    return row[0]
                cur.execute(f"INSERT INTO {row_table} (name) VALUES (?)", (n,))
                return cur.lastrowid

            # Types
            t1_id = get_or_create_type(type1_name)
            t2_id = get_or_create_type(type2_name)

            # Pokémon
            cur.execute("SELECT id FROM pokemon WHERE LOWER(name)=LOWER(?)", (p_name,))
            row = cur.fetchone()
            if row:
                pokemon_id = row[0]
                # keep types in sync
                cur.execute("UPDATE pokemon SET type1_id=?, type2_id=? WHERE id=?", (t1_id, t2_id, pokemon_id))
            else:
                cur.execute(
                    "INSERT INTO pokemon (name, type1_id, type2_id) VALUES (?,?,?)",
                    (p_name, t1_id, t2_id),
                )
                pokemon_id = cur.lastrowid

            # Ability
            ability_id = get_or_create("abilities", ability_name)

            # Trainer: pick an existing one randomly (or create a default)
            cur.execute("SELECT id FROM trainers")
            trainers = cur.fetchall()
            if trainers:
                trainer_id = random.choice(trainers)[0]
            else:
                cur.execute("INSERT INTO trainers (name) VALUES ('Random Trainer')")
                trainer_id = cur.lastrowid

            # Create mapping if it doesn't exist
            cur.execute("""
                SELECT id
                FROM trainer_pokemon_abilities
                WHERE pokemon_id=? AND trainer_id=? AND ability_id=?
            """, (pokemon_id, trainer_id, ability_id))
            row = cur.fetchone()
            if row:
                tpa_id = row[0]
            else:
                cur.execute("""
                    INSERT INTO trainer_pokemon_abilities (pokemon_id, trainer_id, ability_id)
                    VALUES (?,?,?)
                """, (pokemon_id, trainer_id, ability_id))
                tpa_id = cur.lastrowid

            conn.commit()
            return {
                "id": tpa_id,
                "pokemon": p_name,
                "type1": type1_name,
                "type2": type2_name,
                "ability": ability_name
            }
        except sqlite3.Error as e:
            conn.rollback()
            # Surface the DB error so you see exactly what's failing
            raise HTTPException(status_code=500, detail=f"DB error: {e}")
        finally:
            conn.close()
    # --- End Implementation ---

    print("FastAPI app created successfully.")
    return app


# --- Main execution / Uvicorn setup (Optional - for candidate to run locally) ---
if __name__ == "__main__":
    # Ensure data is cleaned before running the app for testing
    temp_conn = connect_db()
    if temp_conn:
        clean_database(temp_conn)
        temp_conn.close()

    app_instance = create_fastapi_app()
    uvicorn.run(app_instance, host="127.0.0.1", port=8000)
