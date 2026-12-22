#! /bin/bash

# Get the latest PostgreSQL backup for the production app (or the staging app)
#
# Usage: descend_prod_db.sh [prod | staging]

# Manage environment variables
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" &> /dev/null && pwd )"

set -a
[ -f  ${SCRIPT_DIR}/../.env ] && . ${SCRIPT_DIR}/../.env && echo "Local env variables loaded"
set +a

source "${SCRIPT_DIR}/scalingo_target.sh" "$@"

if [[ -z "$BACKUP_DIR" ]]; then
    echo "Please set BACKUP_DIR to a directory outside of the django path" 1>&2
    exit 1
fi

# Caution, as of the Scalingo CLI app 1.39.0, the pipe separator ('|') has been replaced with a "BOX DRAWINGS LIGHT VERTICAL" ('│')
pg_uuid=`scalingo --region "${TARGET_REGION}" --app "${TARGET_APP}" addons | grep "PostgreSQL" | awk -F ['│'] '{print $3}' | xargs`

if [[ -z "$pg_uuid" ]]; then
    echo "No PostgreSQL add-on found for ${TARGET_APP} (${TARGET_REGION})" 1>&2
    exit 1
fi

echo "Backup UUID: ${pg_uuid}"

cd ${BACKUP_DIR}
scalingo --region "${TARGET_REGION}" --app "${TARGET_APP}" --addon $pg_uuid backups-download
echo "${TARGET_ENV^} backup saved at ${BACKUP_DIR}"
