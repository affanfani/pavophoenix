import os
import re

def update_migration_file(directory):
    # Get all migration files in the directory, ignoring __pycache__
    files = [f for f in os.listdir(directory) if os.path.isfile(os.path.join(directory, f)) and not f.startswith('__')]
    if not files:
        print("No migration files found.")
        return

    # Sort files by modification time and get the latest one
    files = sorted(files, key=lambda x: os.path.getmtime(os.path.join(directory, x)))
    latest_file = os.path.join(directory, files[-1])

    # Read the content of the latest migration file
    with open(latest_file, 'r') as file:
        content = file.read()

    # Replace the column definition
    updated_content = re.sub(
        r"sa\.Column\('updated_at', sa\.DateTime\(\), nullable=True\)",
        "sa.Column('updated_at', sa.DateTime(), server_onupdate=sa.text('now()'), nullable=True)",
        content
    )

    # Define the pattern to find tables with updated_at column
    table_pattern = re.compile(
        r"op\.create_table\(\s*'([^']+)',([\s\S]+?)\)\n",
        re.DOTALL
    )
    matches = table_pattern.findall(updated_content)
    print(f"Found {len(matches)} tables with updated_at column.")


    foreign_keys = []
    # Add ALTER TABLE statement after each table creation
    for match in matches:
        table_name = match[0]
        print(f"Table: {table_name}")
        columns_block = match[1]
        print(f"Columns: {columns_block}")
        if "sa.Column('updated_at', sa.DateTime()," in columns_block:
            print(f"Adding ON UPDATE CURRENT_TIMESTAMP to updated_at column in {table_name}")
            alter_statement = f"op.execute(\n    \"ALTER TABLE {table_name} MODIFY COLUMN updated_at DATETIME DEFAULT NULL ON UPDATE CURRENT_TIMESTAMP\"\n"
            updated_content = re.sub(
                rf"(op\.create_table\(\s*'{table_name}',[\s\S]+?\)\n)",
                rf"\1\n)\n    # Add ON UPDATE CURRENT_TIMESTAMP to updated_at\n    {alter_statement}",
                updated_content
            )
        
        # Find foreign key constraints
        fk_pattern = re.compile(
            r"sa\.ForeignKeyConstraint\(\[\'([^\']+)\'\], \[\'([^\']+)\'\], name=\'([^']+)'\)"
        )
        fk_matches = fk_pattern.findall(columns_block)
        for fk_match in fk_matches:
            foreign_key_name = fk_match[2]
            foreign_keys.append((foreign_key_name, table_name))

    # Update the downgrade function to drop foreign key constraints
    downgrade_pattern = re.compile(
        r"(def downgrade\(\) -> None:\n\s*)"
    )
    downgrade_match = downgrade_pattern.search(updated_content)
    if downgrade_match:
        downgrade_start = downgrade_match.end()
        downgrade_statements = "\n" + "\n".join(
            [f"    op.drop_constraint('{fk[0]}', '{fk[1]}', type_='foreignkey')" for fk in foreign_keys]
        )
        
        updated_content = updated_content[:downgrade_start] + downgrade_statements + "\n" + updated_content[downgrade_start:]
    
    # Write the updated content back to the file
    with open(latest_file, 'w') as file:
        file.write(updated_content)

    print(f"Updated migration file: {latest_file}")

if __name__ == "__main__":
    migration_directory = 'app/db/migrations/versions'
    update_migration_file(migration_directory)
