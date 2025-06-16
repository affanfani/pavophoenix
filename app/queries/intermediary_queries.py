# carrier_queries.py

active_inactive_base_where = """
WHERE (i.deleted_at IS NULL AND (i.approved = 1 OR (i.approved = 0 AND pi.policy_uid IN :policy_uids AND pi.deleted_at IS NULL)))
"""

def get_count_sql():
    return f"""
        SELECT COUNT(DISTINCT i.intermediary_uid) 
        FROM intermediaries i
        LEFT JOIN policy_intermediaries pi ON TRIM(i.intermediary_uid) = TRIM(pi.intermediary_uid)
        {{base_where}}
    """

def get_query_sql():
    return f"""
        SELECT i.intermediary_uid, i.name, i.approved, 
        GROUP_CONCAT(pi.policy_uid) AS policies
        FROM intermediaries i
        LEFT JOIN policy_intermediaries pi ON TRIM(i.intermediary_uid) = TRIM(pi.intermediary_uid)
        {{base_where}} 
        GROUP BY i.intermediary_uid, i.name, i.approved 
        ORDER BY
            CASE 
                WHEN i.name = 'Direct Appointment - No Wholesaler/GA' THEN 0 
                WHEN i.name = 'Not Found' THEN 1 
                ELSE 2
            END,
            i.name                
        LIMIT :limit OFFSET :offset
    """
