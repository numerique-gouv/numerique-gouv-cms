#! /bin/bash

# Select the Scalingo app targeted by the descend/restore scripts.
# Meant to be sourced after loading the .env: source scalingo_target.sh [prod | staging]
#
# Sets TARGET_ENV, TARGET_APP and TARGET_REGION:
# - prod (default): PROD_APP, PROD_REGION (default: osc-fr1)
# - staging: STAGING_APP, STAGING_REGION (default: PROD_REGION)

TARGET_ENV=${1:-prod}

case "$TARGET_ENV" in
    prod)
        TARGET_APP=${PROD_APP:-}
        TARGET_REGION=${PROD_REGION:-osc-fr1}
        ;;
    staging)
        TARGET_APP=${STAGING_APP:-}
        TARGET_REGION=${STAGING_REGION:-${PROD_REGION:-osc-fr1}}
        ;;
    *)
        echo "Unknown environment: ${TARGET_ENV} (expected: prod or staging)" 1>&2
        exit 1
        ;;
esac

if [[ -z "$TARGET_APP" ]]; then
    echo "Please set ${TARGET_ENV^^}_APP" 1>&2
    exit 1
fi

echo "Target: ${TARGET_APP} (${TARGET_REGION})"
