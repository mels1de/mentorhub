#!/bin/sh
# Idempotent: creates the bucket if it is missing and (re)applies its rules.
set -eu

aws s3api head-bucket --bucket "$S3_BUCKET" 2>/dev/null || aws s3 mb "s3://$S3_BUCKET"

# Browsers upload straight to storage, which in dev is another origin than the SPA.
if [ -n "${CORS_ORIGINS:-}" ]; then
  ORIGINS="\"$CORS_ORIGINS\""
else
  ORIGINS="\"http://localhost:${FRONTEND_PORT}\", \"http://localhost:${WEB_PORT}\""
fi
aws s3api put-bucket-cors --bucket "$S3_BUCKET" --cors-configuration "{
  \"CORSRules\": [{
    \"AllowedOrigins\": [$ORIGINS],
    \"AllowedMethods\": [\"PUT\", \"GET\"],
    \"AllowedHeaders\": [\"content-type\"],
    \"MaxAgeSeconds\": 3600
  }]
}"

# Uploads that were never confirmed.
aws s3api put-bucket-lifecycle-configuration --bucket "$S3_BUCKET" --lifecycle-configuration '{
  "Rules": [{
    "ID": "expire-unconfirmed-uploads",
    "Status": "Enabled",
    "Filter": {"Prefix": "uploads/"},
    "Expiration": {"Days": 1}
  }]
}'
