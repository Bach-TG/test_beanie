# Migration Guide

## Create new migration script

- See [here](https://beanie-odm.dev/tutorial/migrations/) for the official documentation on how to create migration scripts using [Beanie ODM](https://beanie-odm.dev/).

## Executing Migration Script

1\. **Backup Your Data**: Before starting the migration, ensure you have a complete backup of your existing data, since the migration process may involve irreversible changes. See [here](https://www.mongodb.com/docs/manual/tutorial/backup-and-restore-tools/) for MongoDB backup instructions.

***Recommended***: using `mongodump` and `mongorestore` commands for MongoDB databases.

2\. **Run Migration Script**: Execute the migration script to update your database schema and data. This script will handle all necessary changes to ensure compatibility with the new version.

```bash
./migration/migration.sh
```

***TIPS***: If you see the log message like below

```
Building migration list
Running migrations without limit
Running migration twitter_id from module **.py
```

which means the migration script is running successfully.
