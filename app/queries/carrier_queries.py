# carrier_queries.py

active_inactive_base_where = """
WHERE (c.deleted_at IS NULL AND (c.approved = 1 OR (c.approved = 0 AND p.policy_uid IN :policy_uids AND p.deleted_at IS NULL)))
"""

def get_count_sql():
    return f"""
        SELECT COUNT(DISTINCT c.carrier_uid) 
        FROM carriers c
        LEFT JOIN policies p ON TRIM(c.carrier_uid) = TRIM(p.carrier_uid)
        {{base_where}}
    """

def get_query_sql():
    return f"""
        SELECT c.carrier_uid, c.name, c.approved, 
        GROUP_CONCAT(p.policy_uid) AS policies
        FROM carriers c
        LEFT JOIN policies p ON TRIM(c.carrier_uid) = TRIM(p.carrier_uid)
        {{base_where}} 
        GROUP BY c.carrier_uid, c.name, c.approved 
        ORDER BY
            CASE WHEN c.name = 'Not Found' THEN 1 ELSE 2 END,
            c.name
        LIMIT :limit OFFSET :offset
    """
