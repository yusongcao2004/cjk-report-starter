#!/bin/sh
set -eu

tests_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P)

if [ -n "${PYTHON:-}" ]; then
    interpreter=$PYTHON
elif [ -x /usr/bin/python3 ]; then
    interpreter=/usr/bin/python3
else
    interpreter=python3
fi

export PYTHONDONTWRITEBYTECODE=1
export PYTHONOPTIMIZE=0
exec "$interpreter" -B "$tests_dir/test_report.py"
