# db_manager.py (updated - safer stored procedure handling)
import os
import mysql.connector
from contextlib import contextmanager

# =================================================================
# !! IMPORTANT: move these into environment variables before prod !!
# =================================================================
DB_CONFIG = {
    'user': 'root',
    'password': 'nandani@2024',   # rotate & use env vars (see notes)
    'host': 'localhost',
    'database': 'ott',
    # optional: increase timeout / charset if needed
    'autocommit': False,
    'use_pure': True,
}

@contextmanager
def get_conn():
    conn = mysql.connector.connect(**DB_CONFIG)
    try:
        yield conn
    finally:
        try:
            conn.close()
        except Exception:
            pass

def execute_procedure(procedure_name, args=()):
    """
    Execute a stored procedure and return a list of rows aggregated from
    any result sets returned. If no rows are returned, returns [].
    On error, returns dict: {'status':'error','message':...}
    """
    try:
        with get_conn() as conn:
            cursor = conn.cursor(dictionary=True)
            try:
                # Use callproc which is more robust for stored procedures
                cursor.callproc(procedure_name, args)
            except mysql.connector.Error as e:
                # Some environments prefer CALL ...; try fallback
                try:
                    placeholders = ", ".join(["%s"] * len(args))
                    call_stmt = f"CALL {procedure_name}({placeholders})" if placeholders else f"CALL {procedure_name}()"
                    cursor.execute(call_stmt, args)
                except mysql.connector.Error as e2:
                    cursor.close()
                    return {'status': 'error', 'message': str(e2)}

            results_list = []
            # consume all stored results to avoid "commands out of sync"
            try:
                for result in cursor.stored_results():
                    rows = result.fetchall()
                    if rows:
                        results_list.extend(rows)
            except mysql.connector.Error:
                # some procedures may not expose stored_results the same way;
                # ignore if there are none.
                pass

            conn.commit()
            cursor.close()
            return results_list if results_list else []
    except mysql.connector.Error as err:
        return {'status': 'error', 'message': str(err)}
    except Exception as ex:
        return {'status': 'error', 'message': str(ex)}


def execute_query(query, args=None):
    """
    Execute a simple query. If it's a SELECT, return list of dict rows.
    If it's non-select, return {'status':'ok','affected': n} on success.
    On error, return {'status':'error','message': ...}
    """
    try:
        with get_conn() as conn:
            cursor = conn.cursor(dictionary=True)
            cursor.execute(query, args or ())
            if cursor.with_rows:
                rows = cursor.fetchall()
                cursor.close()
                return rows
            else:
                conn.commit()
                affected = cursor.rowcount
                cursor.close()
                return {'status': 'ok', 'affected': affected}
    except mysql.connector.Error as err:
        return {'status': 'error', 'message': str(err)}
    except Exception as ex:
        return {'status': 'error', 'message': str(ex)}


def execute_sql_file(filepath, forbid_phrases=None):
    """
    Execute an SQL file on DB. **Use only for trusted files**.
    - forbid_phrases: list of upper-case phrases to reject (e.g., ["DROP TABLE"])
    Returns results or raises exception.
    """
    if not os.path.exists(filepath):
        raise FileNotFoundError(filepath)

    forbid = forbid_phrases or ["DROP DATABASE", "SHUTDOWN", "TRUNCATE", "DELETE FROM"]
    with open(filepath, "r", encoding="utf-8") as fh:
        sql = fh.read()

    lower = sql.lower()
    for p in forbid:
        if p.lower() in lower:
            raise RuntimeError(f"SQL contains forbidden phrase: {p}")

    try:
        with get_conn() as conn:
            cursor = conn.cursor()
            results = []
            for result in cursor.execute(sql, multi=True):
                if result.with_rows:
                    results.append(result.fetchall())
                else:
                    results.append({"affected": result.rowcount})
            conn.commit()
            cursor.close()
            return results
    except mysql.connector.Error as err:
        raise