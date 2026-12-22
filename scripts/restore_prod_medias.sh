#!/bin/bash

# Restore the latest downloaded medias from production (or staging)
#
# Usage: restore_prod_medias.sh [prod | staging]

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

MEDIA_BACKUP_DIR="${BACKUP_DIR}/${TARGET_APP}-${TARGET_ENV}-medias/"

if [[ ! -d "$MEDIA_BACKUP_DIR" ]]; then
    echo "No media backup found in ${MEDIA_BACKUP_DIR}" 1>&2
    exit 1
fi

echo "Moving media files from ${MEDIA_BACKUP_DIR} to ${MEDIA_ROOT:=medias}"

cd ${SCRIPT_DIR}
rm ../${MEDIA_ROOT}/* -rf

cp -rp ${MEDIA_BACKUP_DIR}/* ../${MEDIA_ROOT}/
