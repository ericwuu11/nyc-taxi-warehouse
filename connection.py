import os

import snowflake.connector


def connect(schema):
    options = {
        key: os.environ[f"SNOWFLAKE_{key.upper()}"]
        for key in ("account", "user", "role", "warehouse", "database", "private_key_file")
    }
    passphrase = os.getenv("SNOWFLAKE_PRIVATE_KEY_FILE_PWD")
    if passphrase:
        options["private_key_file_pwd"] = passphrase
    return snowflake.connector.connect(
        **options,
        schema=schema,
        session_parameters={"STATEMENT_TIMEOUT_IN_SECONDS": 1800},
    )
