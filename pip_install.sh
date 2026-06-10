#!/bin/bash
set -e

MIRRORS=(
    "https://pypi.tuna.tsinghua.edu.cn/simple pypi.tuna.tsinghua.edu.cn"
    "https://mirrors.aliyun.com/pypi/simple/ mirrors.aliyun.com"
    "https://mirrors.tencent.com/pypi/simple/ mirrors.tencent.com"
    "https://pypi.org/simple/ pypi.org"
)

for entry in "${MIRRORS[@]}"; do
    url=$(echo $entry | awk '{print $1}')
    host=$(echo $entry | awk '{print $2}')
    echo ">>> Trying mirror: $url"
    pip install --no-cache-dir \
        --retries 3 \
        --timeout 30 \
        -r requirements.txt \
        -i "$url" \
        --trusted-host "$host" \
    && echo "✓ Success: $url" && exit 0
    echo "✗ Failed: $url, trying next..."
done

echo "All mirrors failed!" && exit 1